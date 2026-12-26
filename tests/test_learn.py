import json
from pathlib import Path

import numpy as np

from scenelog.events import Candidate, Track
from scenelog.learn import FACTS, KINDS, after_clicks, begin, chance_useful, facts

N = 1 + len(KINDS)


def row(kind, height=0.0):
    return [1.0, *(float(i == kind) for i in range(len(KINDS))), height, 1.0, 0.5, 0.0, 0.0]


def test_clicks_move_the_chance_towards_what_was_clicked():
    start = begin([row(0), row(0), row(1), row(1)] * 5, [True, False] * 10)
    before = chance_useful(start, [row(0), row(1)])
    after = chance_useful(after_clicks(start, [row(0)] * 10 + [row(1)] * 10, [False] * 10 + [True] * 10), [row(0), row(1)])
    assert abs(before[0] - 0.5) < 0.05 and after[0] < before[0] and after[1] > before[1]
    assert after_clicks(start, [], []) == start


def test_facts_tell_a_car_that_drove_from_one_that_stood():
    t = np.arange(0, 20, 0.2)
    x = np.interp(t, [0, 5, 10, 20], [100, 900, 900, 900])
    drove = Track(1, "vehicle", t, np.stack([x, x * 0 + 100, x + 200, x * 0 + 200], 1))
    stood = Track(2, "vehicle", t, np.tile([500.0, 400.0, 700.0, 500.0], (len(t), 1)))
    a, b = (dict(zip(FACTS, facts(Candidate("vehicle_stops", 5.0, i, vehicle_box=(900, 100, 1100, 200)), [drove, stood])[N:], strict=True)) for i in (1, 2))
    assert a["drove"] > 1.5 and b["drove"] == 0.0 and a["height"] == b["height"]


def test_the_frozen_knowledge_holds_nothing_from_the_closed_clips():
    root = Path(__file__).resolve().parents[1]
    frozen = json.loads((root / "selection/alert_learning.json").read_text())
    closed = {c["clip"] for c in json.loads((root / "selection/fresh_clips.json").read_text())["closed"]}
    assert not closed & {a["clip"] for a in frozen["old_alerts"]}
