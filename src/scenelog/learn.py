"""Learn from "useful" and "not useful" clicks which alerts to hide (planning/ALERT_LEARNING.md).

A small, readable way: a handful of facts about each alert (what kind, how big,
how long it was followed, whether the vehicle really drove, how fast the person
walked) are weighed and added up to a chance that the alert is useful. The
weights start from labelled old video of other cameras and are pulled towards
what the person clicked. An alert under ``HIDE_BELOW`` is hidden.
"""
from __future__ import annotations

import numpy as np

from .events import Candidate, RuleConfig, Track, _centers, _end_speed, _rejoined, _sizes

KINDS = ("vehicle_stops", "vehicle_starts", "person_enters_vehicle", "person_exits_vehicle")
FACTS = ("height", "followed", "drove", "came_back", "walking")
AROUND_S = 8.0  # how long before or after the alert to look
START_PULL, CLICK_PULL = 3.0, 10.0  # how hard the weights are held back: at the start towards 0, later towards the start
HIDE_BELOW = 0.24


def facts(c: Candidate, tracks: list[Track]) -> list[float]:
    """1, the kind (one of four), then FACTS."""
    person = c.person_box is not None
    t = next(t for t in tracks if t.track_id == (c.person_track_id if person else c.vehicle_track_id))
    box = c.person_box or c.vehicle_box
    drove = came_back = walking = 0.0
    if person:
        end = 0 if c.kind == "person_exits_vehicle" else -1
        people = [p for p in tracks if p.kind == "person"]
        came_back = float(_rejoined(t, end, people, RuleConfig(rejoin_s=AROUND_S, rejoin_heights=2.0), c.vehicle_box))
        walking = min(3.0, _end_speed(t, end, 1.0))
    else:
        a, b = (c.time_s - AROUND_S, c.time_s) if c.kind == "vehicle_stops" else (c.time_s, c.time_s + AROUND_S)
        at, near = _centers(t.boxes), (t.times >= a) & (t.times <= b)
        here = at[int(np.argmin(np.abs(t.times - c.time_s)))]
        if near.any():
            drove = float(np.log1p(np.hypot(*(at[near] - here).T).max() / np.median(_sizes(t.boxes))))
    return [1.0, *(float(c.kind == k) for k in KINDS), float(np.log(max(box[3] - box[1], 1.0) / 60)),
            float(np.log1p(t.end - t.start)), drove, came_back, walking]


def _chance(x: np.ndarray, w: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(x @ w, -30, 30)))


def _fit(x: np.ndarray, y: np.ndarray, pull: float, start: np.ndarray) -> np.ndarray:
    w = start.copy()
    for _ in range(60):
        p = _chance(x, w)
        step = np.linalg.solve((x * (p * (1 - p))[:, None]).T @ x + pull * np.eye(x.shape[1]),
                               x.T @ (p - y) + pull * (w - start))
        w = w - step
        if np.abs(step).max() < 1e-6:
            break
    return w


def begin(rows: list[list[float]], useful: list[bool]) -> dict:
    """The starting knowledge, from labelled alerts of other cameras."""
    x = np.array(rows, float)
    mean, spread = x.mean(0), x.std(0) + 1e-9
    n = 1 + len(KINDS)
    mean[:n], spread[:n] = 0.0, 1.0
    w = _fit((x - mean) / spread, np.array(useful, float), START_PULL, np.zeros(x.shape[1]))
    return {"mean": mean.tolist(), "spread": spread.tolist(), "weights": w.tolist()}


def after_clicks(start: dict, rows: list[list[float]], useful: list[bool]) -> dict:
    """The same knowledge, moved towards what a person clicked."""
    if not rows:
        return start
    x = (np.array(rows, float) - start["mean"]) / start["spread"]
    return start | {"weights": _fit(x, np.array(useful, float), CLICK_PULL, np.array(start["weights"])).tolist()}


def chance_useful(know: dict, rows: list[list[float]]) -> np.ndarray:
    return _chance((np.array(rows, float).reshape(len(rows), -1) - know["mean"]) / know["spread"], np.array(know["weights"]))
