import pytest

from scenelog.answers import compare, unchanged
from scenelog.tracking import detector_session


def a(t, what="in", end=None):
    return {"t": t, "what": what, "end": end}


def test_same_answers_are_unchanged():
    old = {"gate": {"clip": [a(1.0), a(5.0, "out")]}}
    assert unchanged(compare(old, {"gate": {"clip": [a(5.0, "out"), a(1.0)]}}))


def test_a_moved_time_counts_only_beyond_the_slack():
    old, new = {"gate": {"clip": [a(1.0)]}}, {"gate": {"clip": [a(1.2)]}}
    assert not unchanged(compare(old, new))
    assert unchanged(compare(old, new, slack_s=0.2))


def test_a_changed_leaving_time_is_a_change():
    old, new = {"bay": {"visits": [a(1.0, "stay", 60.0)]}}, {"bay": {"visits": [a(1.0, "stay", 90.0)]}}
    r = compare(old, new, slack_s=0.4)["bay"]
    assert (len(r["gone"]), len(r["extra"])) == (1, 1)


def test_a_wrong_direction_a_missing_line_and_a_missing_job_are_changes():
    old = {"gate": {"clip": [a(1.0), a(9.0)]}, "bay": {"x": [a(2.0)]}}
    r = compare(old, {"gate": {"clip": [a(1.0, "out")]}}, slack_s=1.0)
    assert len(r["gate"]["gone"]) == 2 and len(r["gate"]["extra"]) == 1
    assert len(r["bay"]["gone"]) == 1 and not unchanged(r)


def test_unknown_chip_is_refused():
    with pytest.raises(ValueError):
        detector_session("yolox_s.onnx", "toaster")
