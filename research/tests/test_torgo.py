import hashlib
import io

import numpy as np
import pytest
import soundfile as sf

from pt11.phase1 import check_file
from pt11.torgo import Recording, choose_one_per_utterance, decode, find_problem, parse_name

QUALITY = {"min_seconds": 0.4, "max_seconds": 30.0, "min_peak": 0.001}
MICS = ["arrayMic", "headMic"]


def rec(mic="arrayMic", problem="", utt="0001", text="yes", speaker="M04"):
    return Recording(f"{speaker}_2_{mic}_{utt}.wav", speaker, 2, mic, utt, text, 1.0, 0.5, problem)


# Real file names from the dataset.
@pytest.mark.parametrize(
    "name, speaker, session, mic, utterance, control",
    [
        ("M04_2_arrayMic_0137.wav", "M04", 2, "arrayMic", "0137", False),
        ("F04_1_arrayMic_0134.wav", "F04", 1, "arrayMic", "0134", False),
        ("FC01_1_arrayMic_0066.wav", "FC01", 1, "arrayMic", "0066", True),
        ("MC01_3_headMic_0221.wav", "MC01", 3, "headMic", "0221", True),
    ],
)
def test_parses_real_names(name, speaker, session, mic, utterance, control):
    n = parse_name(name)
    assert (n.speaker, n.session, n.mic, n.utterance, n.is_control) == (
        speaker,
        session,
        mic,
        utterance,
        control,
    )


@pytest.mark.parametrize(
    "bad", ["", "M04.wav", "X04_2_arrayMic_0137.wav", "M04_2_otherMic_0137.wav", "M04_2_arrayMic_0137.mp3",
            "M04_2_arrayMic_0137.wav.wav", "M4_2_arrayMic_0137.wav"],
)  # fmt: skip
def test_rejects_unknown_names(bad):
    with pytest.raises(ValueError):
        parse_name(bad)


def test_two_microphones_count_once():
    kept = choose_one_per_utterance([rec("headMic"), rec("arrayMic"), rec("headMic", utt="0002")], MICS)
    assert [(r.utterance, r.mic) for r in kept] == [("0001", "arrayMic"), ("0002", "headMic")]


def test_broken_copy_is_replaced_by_the_other_microphone():
    assert choose_one_per_utterance([rec("arrayMic", "too_short"), rec("headMic")], MICS)[0].mic == "headMic"
    assert choose_one_per_utterance([rec("arrayMic", "too_short"), rec("headMic", "too_long")], MICS) == []


def test_copies_with_different_text_are_an_error():
    with pytest.raises(ValueError, match="different transcripts"):
        choose_one_per_utterance([rec("arrayMic"), rec("headMic", text="no")], MICS)


def test_find_problem():
    assert find_problem(0.15, 0.5, QUALITY) == "too_short"
    assert find_problem(193.8, 0.5, QUALITY) == "too_long"
    assert find_problem(2.0, 0.0, QUALITY) == "silent"
    assert find_problem(2.0, 0.5, QUALITY) == ""


def _wav(rate):
    b = io.BytesIO()
    sf.write(b, np.full(rate, 0.25, dtype=np.float32), rate, format="WAV", subtype="PCM_16")
    return b.getvalue()


def test_decode_checks_sample_rate():
    assert len(decode(_wav(16_000))) == 16_000
    with pytest.raises(ValueError, match="16000"):
        decode(_wav(8_000))


def test_partial_download_is_refused(tmp_path):
    f = tmp_path / "x.parquet"
    f.write_bytes(b"whole file")
    check_file(f, hashlib.sha256(b"whole file").hexdigest())
    f.write_bytes(b"whole")
    with pytest.raises(RuntimeError, match="incomplete"):
        check_file(f, hashlib.sha256(b"whole file").hexdigest())
