"""Stopping and leaving in a drawn area, on made-up drives."""
import sys
from pathlib import Path

import numpy as np

from scenelog.areas import Area
from scenelog.events import Track
from scenelog.matching import LabelledEvent
from scenelog.stands import stands, stops_and_leaves

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import arrival_test  # noqa: E402

EVERYWHERE = [Area("yard", ((0, 0), (2000, 0), (2000, 1100), (0, 1100)), ("vehicle",))]


def drive(points, tid=1, kind="vehicle", fps=5.0):
    """A 100 x 100 box whose middle goes through (time, x) points at y = 500."""
    ts, xs = zip(*points, strict=True)
    t = np.arange(ts[0], ts[-1] + 1e-6, 1 / fps)
    x = np.interp(t, ts, xs)
    return Track(tid, kind, t, np.stack([x - 50, np.full_like(x, 450), x + 50, np.full_like(x, 550)], axis=1))


def said(tracks, areas=EVERYWHERE):
    return [(e["event"], round(e["time_s"])) for e in stops_and_leaves(tracks, areas, 300.0)]


def test_comes_stands_and_leaves():
    assert said([drive([(10, 100), (20, 1100), (60, 1100), (70, 100)])]) == [("stopped", 20), ("left", 60)]


def test_passing_and_pausing_are_not_arrivals():
    assert said([drive([(10, 100), (30, 1900)])]) == []
    assert said([drive([(10, 100), (20, 1100), (22, 1100), (32, 100)])]) == []


def test_parked_all_along_has_no_times():
    assert said([drive([(0, 500), (299.8, 500)])]) == []


def test_only_inside_the_area():
    left_half = [Area("left", ((0, 0), (600, 0), (600, 1100), (0, 1100)), ("vehicle",))]
    assert said([drive([(10, 100), (20, 1100), (60, 1100), (70, 100)])], left_half) == []


def test_a_break_while_standing_is_one_stand():
    a = drive([(10, 100), (20, 1100), (40, 1100)])
    b = drive([(50, 1102), (80, 1102), (90, 100)], tid=2)
    assert len(stands([a, b], 300.0)) == 1
    assert said([a, b]) == [("stopped", 20), ("left", 80)]


def test_a_break_while_driving_up_still_counts():
    up = drive([(10, 100), (19, 1060)])
    parked = drive([(19.8, 1100), (60, 1100)], tid=2)
    assert said([up, parked]) == [("stopped", 20)]
    assert said([parked]) == []  # nobody saw it come


def test_followed_twice_is_logged_once():
    d = [(10, 100), (20, 1100), (60, 1100), (70, 100)]
    assert len(said([drive(d), drive(d, tid=2)])) == 2


def test_people_are_not_vehicles():
    assert said([drive([(10, 100), (20, 1100), (60, 1100)], kind="person")]) == []


def label(kind, a, b, x):
    return LabelledEvent(kind, a, b, {t: (x - 50, 450, x + 50, 550) for t in np.arange(a - 2, b + 2, 0.5).tolist()})


def test_labelled_pauses_are_told_apart():
    ms = arrival_test.moments([label("vehicle_stops", 8, 10, 500), label("vehicle_starts", 12, 14, 500),
                               label("vehicle_stops", 8, 10, 1500), label("vehicle_starts", 40, 42, 1500)])
    assert [m.pause for m in ms] == [True, True, False, False]


def test_each_label_is_used_once_and_kinds_must_agree():
    ms = arrival_test.moments([label("vehicle_stops", 8, 10, 500)])
    line = {"event": "stopped", "time_s": 11.0, "box": [450, 450, 550, 550]}
    assert arrival_test.match([line, dict(line)], ms) == {0: 0}
    assert arrival_test.match([line | {"event": "left"}], ms) == {}
    assert arrival_test.match([line | {"time_s": 13.0}], ms) == {}
