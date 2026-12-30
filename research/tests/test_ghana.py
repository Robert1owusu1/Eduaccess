"""All data here is artificial: beeps and invented codes."""

import os
import re
import socket
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import yaml

from pt11 import ghana
from pt11.ghana import NotAllowed, check, load, load_audio_file, make_demo, parse_name, read_phrases, split
from pt11.torgo import Recording

CFG = yaml.safe_load((ghana.ROOT / "configs" / "phase5.yaml").read_text())


@pytest.fixture(autouse=True)
def own_computer(tmp_path_factory, monkeypatch):
    """The loader refuses Kaggle on purpose, but these tests must also pass there."""
    monkeypatch.setattr(ghana, "KAGGLE", tmp_path_factory.getbasetemp() / "not-kaggle")
    for name in ("KAGGLE_KERNEL_RUN_TYPE", "COLAB_RELEASE_TAG"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def study(tmp_path):
    make_demo(tmp_path)
    return tmp_path


def edit(path: Path, old: str, new: str):
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))


def test_file_names():
    assert parse_name("GD01_S2_P014_T1.wav") == {"code": "GD01", "session": 2, "phrase": "P014", "take": 1}
    for bad in (
        "Kwame_S1_P001_T1.wav",
        "GD1_S1_P001_T1.wav",
        "GD01_P001.wav",
        "GD01_S1_P001_T1.mp3",
        "M04_2_arrayMic_0137.wav",
    ):
        with pytest.raises(ValueError):
            parse_name(bad)


def test_complete_study_loads_without_the_internet(study, monkeypatch):
    def no_internet(*a, **k):
        raise AssertionError("the loader tried to use the internet")

    monkeypatch.setattr(socket.socket, "connect", no_internet)
    rows = check(study, CFG)
    assert len(rows) == 32 and {r["speaker"] for r in rows} == {"GD01", "GC01"}
    assert {r["side"] for r in rows} == {"train", "val", "test"}


@pytest.mark.parametrize(
    "file, old, new, message",
    [
        ("ethics.yaml", "approved: true", "approved: false", "approved study"),
        ("ethics.yaml", "approval_reference: DEMO", "approval_reference:", "approved study"),
        ("participants.csv", "cerebral palsy,yes", "cerebral palsy,no", "adult"),
    ],
)
def test_stops_without_approval_or_for_a_minor(study, file, old, new, message):
    edit(study / file, old, new)
    with pytest.raises(NotAllowed, match=message):
        load(study, CFG["quality"])


@pytest.mark.parametrize("consent", ghana.CONSENTS)
def test_stops_if_any_consent_is_missing(study, consent):
    lines = (study / "participants.csv").read_text().splitlines()
    cells = lines[1].split(",")
    cells[ghana.PARTICIPANT_COLUMNS.index(consent)] = "no"
    (study / "participants.csv").write_text("\n".join([lines[0], ",".join(cells), *lines[2:]]))
    with pytest.raises(NotAllowed, match=consent):
        load(study, CFG["quality"])


def test_stops_if_someone_withdrew_but_files_remain(study):
    edit(study / "participants.csv", "yes,no,no", "yes,no,yes")  # the first person, GD01
    with pytest.raises(NotAllowed, match="GD01 has withdrawn"):
        load(study, CFG["quality"])
    for f in (study / "recordings" / "GD01").iterdir():
        f.unlink()
    assert {r.speaker for r in load(study, CFG["quality"])} == {"GC01"}


def test_stops_for_a_recording_with_no_consent_record(study):
    (study / "recordings" / "GD02").mkdir()
    sf.write(study / "recordings" / "GD02" / "GD02_S1_P001_T1.wav", np.ones(16_000) * 0.1, 16_000)
    with pytest.raises(NotAllowed, match="GD02 is not in participants.csv"):
        load(study, CFG["quality"])


def test_personal_details_are_refused(study):
    edit(study / "participants.csv", "code,", "name,code,")
    with pytest.raises(ValueError, match="Never add names"):
        load(study, CFG["quality"])


def test_refuses_git_folders_synced_folders_and_kaggle(tmp_path, monkeypatch):
    with pytest.raises(NotAllowed, match="git repository"):
        ghana.check_place(ghana.ROOT / "ghana_private")
    with pytest.raises(NotAllowed, match="copied to the internet"):
        ghana.check_place(tmp_path / "Dropbox" / "pt11")
    ghana.check_place(tmp_path / "pt11")
    with monkeypatch.context() as m, pytest.raises(NotAllowed, match="Kaggle"):
        m.setattr(ghana, "KAGGLE", tmp_path)  # the folder exists
        ghana.check_place(tmp_path / "pt11")
    monkeypatch.setenv("KAGGLE_KERNEL_RUN_TYPE", "Interactive")
    with pytest.raises(NotAllowed, match="Kaggle"):
        ghana.check_place(tmp_path / "pt11")


def test_last_take_is_used(study):
    sf.write(study / "recordings" / "GD01" / "GD01_S1_P001_T2.wav", np.ones(32_000) * 0.1, 16_000)
    mine = [r for r in load(study, CFG["quality"]) if r.speaker == "GD01" and r.utterance == "P001"]
    assert [(r.file, r.seconds) for r in mine] == [("GD01_S1_P001_T2.wav", 2.0)]


def test_phone_audio_is_converted_to_16_khz_without_changing_the_pitch(tmp_path):
    t = np.arange(48_000) / 48_000
    stereo = np.stack([0.5 * np.sin(2 * np.pi * 440 * t)] * 2, axis=1)
    sf.write(tmp_path / "a.wav", stereo, 48_000)
    x = load_audio_file(tmp_path / "a.wav")
    assert x.shape == (16_000,) and abs(int(np.argmax(np.abs(np.fft.rfft(x)))) - 440) <= 1
    sf.write(tmp_path / "b.wav", stereo, 8_000)
    with pytest.raises(ValueError, match="at least 16000"):
        load_audio_file(tmp_path / "b.wav")


def _recordings(texts):
    return [Recording(f"{i}", s, 1, "phone", f"P{i:03d}", t, 1.0, 0.5)
            for s in ("GD01", "GC01") for i, t in enumerate(texts)]  # fmt: skip


def test_phrases_known_from_torgo_are_never_tested():
    fresh = [f"i am going to town{i} with sister{i * 7}" for i in range(40)]
    ours = ["Yes", "He will allow a rare lie", *fresh]
    sides = split(
        _recordings(ours), ["yes", "he will allow a rare lie today"], {**CFG["split"], "near_duplicate_ratio": 1.0}
    )
    assert sides["yes"] == "train" and sides["he will allow a rare lie"] == "train"
    assert set(sides.values()) == {"train", "val", "test"} and len(sides) == 42


def assert_only_me(folder):
    if os.name != "nt":
        assert folder.stat().st_mode & 0o077 == 0
        return
    (folder / "recordings" / "later.txt").write_text("made afterwards")
    for p in (folder, folder / "recordings", folder / "participants.csv", folder / "recordings" / "later.txt"):
        listed = subprocess.run(["icacls", str(p)], capture_output=True, text=True, check=True).stdout
        allowed = re.findall(r"([^\\\s]+):\(", listed)
        assert [a.lower() for a in allowed] == [os.environ["USERNAME"].lower()], listed
    (folder / "recordings" / "later.txt").unlink()


@pytest.mark.skipif(os.name != "nt", reason="Windows permissions")
def test_folder_that_cannot_be_made_private_is_refused(tmp_path):
    with pytest.raises(NotAllowed, match="could not be made private"):
        ghana.make_private(tmp_path / "missing")


def test_templates_are_blank_and_do_not_pass(tmp_path):
    ghana.new(tmp_path / "private")
    assert_only_me(tmp_path / "private")
    assert len((tmp_path / "private" / "participants.csv").read_text().splitlines()) == 1
    with pytest.raises(NotAllowed):
        load(tmp_path / "private", CFG["quality"])
    with pytest.raises(ValueError, match="replace the example"):
        read_phrases(tmp_path / "private")


def test_phrases_that_are_all_alike_cannot_be_saved_as_a_split(study, capsys):
    lines = [f"P{i:03d},please bring me the cup number {i},demo" for i in range(1, 17)]
    (study / "phrases.csv").write_text("\n".join(["phrase_id,text,category", *lines]))
    check(study, CFG)
    assert "WARNING: no phrases for: val, test" in capsys.readouterr().out
    with pytest.raises(ValueError, match="no phrases for"):
        check(study, CFG, save=True)
    assert not (study / "splits").exists()


def test_saved_split_is_never_changed(study):
    check(study, CFG, save=True)
    assert (study / "splits" / "ghana_v1" / "recordings.csv").exists()
    with pytest.raises(RuntimeError, match="already exists"):
        check(study, CFG, save=True)
