"""The plainer alerts that SceneLog is compared with (scripts/plain_alerts.py)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import plain_alerts as p  # noqa: E402


def row(t, box):
    return [t, 2, 0.9, *box]


def test_movement_needs_a_second():
    on = np.zeros(50, bool)
    on[5:8] = True  # 0.6 s
    on[20:30] = True
    assert p.spans(on) == [(4.0, 6.0)]


def test_a_new_number_of_vehicles_counts_once_and_a_flicker_does_not():
    assert p.counted(np.array([1] * 10 + [2] * 2 + [1] * 10 + [2] * 10)) == [(22 / 5, 22 / 5)]


def test_a_vehicle_that_comes_stands_and_goes_gives_two_alarms():
    here = [row(t / 5, (100, 100, 200, 160)) for t in range(50, 150)]
    passing = [row(t / 5, (t * 30, 300, t * 30 + 90, 350)) for t in range(60)]
    got = p.still(np.array(here + passing, float), 5)
    assert [(e["event"], e["time_s"]) for e in got] == [("stopped", 10.0), ("left", 29.8)]


def test_a_vehicle_that_was_there_all_the_time_gives_none():
    assert p.still(np.array([row(t / 5, (100, 100, 200, 160)) for t in range(1500)], float), 5) == []


def test_quiet_time_and_clip_length():
    assert p.quieted([(0, 2), (10, 11), (40, 41)], 30) == [(0, 2), (40, 41)]
    assert p.watched([(20, 20)], 30).sum() == 100
    assert p.watched([(20, 90)], 30).sum() == 300
    assert p.watched([(20, 20), (22, 22)], 30).sum() == 120
    assert p.watched([(1, 1)], 30).sum() == 60


def test_the_main_number_is_the_cheapest_way_that_shows_as_many():
    table = np.array([[5, 10, 100, 0], [9, 9, 50, 0], [9, 10, 300, 0], [9, 12, 250, 0]], float)
    assert p.main_number(table, ["SceneLog", "a", "b", "c"]) == (2.5, 3)
    assert p.main_number(table[:2], ["SceneLog", "a"]) == (None, None)


def test_a_parked_vehicle_that_fades_does_not_leave_when_the_spot_is_checked():
    here = [row(t / 5, (100, 100, 200, 160)) for t in range(1500)]
    for r in here[400:600]:
        r[2] = 0.2  # hardly seen for 40 seconds
    every = np.array(here, float)
    sure = every[every[:, 2] >= 0.5]
    spots = p.Spots(p.Detections(every, np.arange(1500) / 5))
    assert [e["event"] for e in p.still(sure, 5)] == ["left", "stopped"]
    assert p.still(sure, 5, spots) == []
