import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from stay_score import score, true_pairs  # noqa: E402


def mark(t, d, v):
    return {"clip": "c", "block_s": t, "dir": d, "vehicle": v}


def test_true_pairs_need_in_then_out_of_same_vehicle():
    marks = [mark(0, "out", "A"), mark(10, "in", "B"), mark(20, "in", "A"), mark(90, "out", "B"),
             mark(95, "out", "A")]
    assert set(true_pairs(marks)) == {(1, 3), (2, 4)}


def test_score_counts_right_and_wrong_matches():
    marks = [mark(10, "in", "B"), mark(20, "in", "A"), mark(90, "out", "B"), mark(95, "out", "A")]
    entries = [{"clip": "c", "block_s": t} for t in (11, 21, 89, 96)]
    stays = {"entries": entries, "seconds": 5.0, "stays": [
        {"in_entry": 0, "out_entry": 2, "arrived": "a", "left": "b", "stayed_s": 78.0},
        {"in_entry": 1, "out_entry": 3, "arrived": "a", "left": "b", "stayed_s": 75.0},
    ]}
    r = score(stays, {"marks": marks}, 600.0)
    assert r["true_pairs"] == 2 and r["matches_right"] == 1.0 and r["pairs_found"] == 1.0
    assert r["stay_on_time"] == 1.0 and r["verdict"] == "not enough evidence"
    stays["stays"][0]["out_entry"], stays["stays"][1]["out_entry"] = 3, 2  # swapped: both wrong
    r = score(stays, {"marks": marks}, 600.0)
    assert r["correct"] == 0 and r["matches_right"] == 0.0
