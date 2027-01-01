import json
from types import SimpleNamespace

import numpy as np
import pytest

from pt11.check import decide, hear, load_choices, on_test, usable
from pt11.metrics import score

BOOT = {"samples": 500, "seed": 1}
SAID = [f"{x}ame cat dog bird" for x in "bcdfghjklmnpqrstvwxz"]  # no numbers: the scorer joins those
RIGHT, BAD = SAID, ["nothing like it at"] * 20


def scored(wrote, speaker="F01"):
    return [{"speaker": speaker, "utterance_id": f"{speaker}{i}", **score(s, w)}
            for i, (s, w) in enumerate(zip(SAID, wrote, strict=True))]  # fmt: skip


def test_the_personalised_system_is_used_only_when_clearly_better():
    assert decide(scored(BAD), scored(RIGHT), BOOT)["system"] == "C"
    assert decide(scored(RIGHT), scored(BAD), BOOT)["system"] == "A"  # worse
    assert decide(scored(BAD), scored(BAD), BOOT)["system"] == "A"  # the same
    one = decide(scored([BAD[0], *RIGHT[1:]]), scored(RIGHT), BOOT)  # better, but on one phrase only
    assert one["personalised_errors"] < one["general_errors"] and one["system"] == "A"


def test_two_systems_must_read_the_same_recordings():
    with pytest.raises(ValueError, match="same recordings"):
        decide(scored(BAD), scored(RIGHT)[1:], BOOT)


def test_chosen_takes_each_speakers_own_system():
    both = {"A": scored(BAD, "F01") + scored(RIGHT, "M03"), "C": scored(RIGHT, "F01") + scored(BAD, "M03")}
    t = on_test({"F01": {"system": "C"}, "M03": {"system": "A"}}, both, BOOT)
    assert t["chosen"]["value"] == 0 and t["general"]["value"] == t["personalised"]["value"] == 0.5


def test_reading_continues_after_a_stop(tmp_path):
    rows = [{"utterance_id": f"u{i}", "speaker": "F01"} for i in range(4)]
    path, calls = tmp_path / "x" / "heard.jsonl", []

    def read(r):
        if len(calls) == 2:
            raise OSError("engine stopped")
        calls.append(r["utterance_id"])
        return {"A": "a", "C": "é"}

    with pytest.raises(OSError):
        hear(rows, read, path, {"k": 1})
    with open(path, "a", encoding="utf-8") as f:
        f.write('{"id": "u2", "wr')  # cut off while writing
    again = []
    done = hear(rows, lambda r: again.append(r["utterance_id"]) or {"A": "b", "C": "b"}, path, {"k": 1})
    assert again == ["u2", "u3"] and done["u1"]["C"] == "é" and len(done) == 4
    assert len(hear(rows, None, path, {"k": 1})) == 4  # nothing left to read
    with pytest.raises(RuntimeError, match="different settings"):
        hear(rows, read, path, {"k": 2})


def test_choices_for_other_models_do_not_count(tmp_path):
    study = SimpleNamespace(runs=tmp_path, quick=False, model_cfg={"name": "m"})
    assert load_choices(study, {"C": {"epoch": 4}}) == {}
    (tmp_path / "check").mkdir()
    saved = {"model": {"name": "m"}, "personalised": {"epoch": 4}, "real_result": True, "choices": {"F01": {}}}
    (tmp_path / "check" / "check.json").write_text(json.dumps(saved))
    assert load_choices(study, {"C": {"epoch": 4}}) == {"F01": {}}
    assert load_choices(study, {"C": {"epoch": 5}}) == {}
    study.model_cfg = {"name": "other"}
    assert load_choices(study, {"C": {"epoch": 4}}) == {}


def test_recordings_the_engine_refuses_are_named_not_hidden():
    rows = [{"utterance_id": u, "file": u} for u in ("fine", "quiet", "short")]
    audio = {"fine": np.full(16_000, 0.3), "quiet": np.full(16_000, 0.005), "short": np.full(100, 0.3)}
    kept, left_out = usable(rows, audio)
    assert [r["utterance_id"] for r in kept] == ["fine"] and left_out == {"quiet": "silent", "short": "too_short"}
