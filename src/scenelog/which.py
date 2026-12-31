"""Which vehicle a clip is about: where it is in each picture, for the white corners drawn around it.

From the one moment and box a diary line keeps, the vehicle is followed through what the detector
found. A mark on the wrong vehicle is worse than none, so every picture in which another vehicle could
be meant as well is left out (planning/WATCH_DAY.md, "Which vehicle"). ``looks.follow`` is a different
one on purpose: it looks for the clearest pictures of a vehicle and may be a little less careful.
"""
from __future__ import annotations

import numpy as np

from .looks import share_inside
from .moments import AFTER_S, BEFORE_S
from .tracking import COCO_VEHICLE, Detections, _iou

LEAST = 0.1  # sightings less sure than this are not used
SAME = 0.6  # boxes that overlap this much are one vehicle, found twice
NEAR_S, KNOWN = 0.21, 0.4  # the first sighting: this close to the moment, and at least this much on the known box
FITS = 0.3  # the least overlap with the place where the vehicle should be by now
RIVAL = 0.7  # another one that fits this well, compared with the best: either could be it
INSIDE, GROWN = 0.6, 1.25  # a box suddenly this much larger, with this much of a neighbour in it, holds two vehicles
LOST_S = 1.0  # not surely seen for this long: not looked for any further; and for this long its neighbours are remembered
OUTGROWN = 1.8  # this much larger than less than that ago, beside another one: it may be the other one by now
BRIDGE_S, BEYOND_S = 0.6, 0.1  # the mark moves smoothly over a gap this long, and stays this long past a sighting

Path = list[tuple[float, np.ndarray]]  # (time, box) in time order


def _at_each_time(dets: Detections, t: float, size: tuple[int, int]) -> dict[float, np.ndarray]:
    """Time -> the vehicles found then, one row each (the surest), cut to the picture."""
    r = dets.rows
    r = r[(r[:, 0] >= t - BEFORE_S - 0.01) & (r[:, 0] < t + AFTER_S + 0.01) & np.isin(r[:, 1], list(COCO_VEHICLE)) & (r[:, 2] >= LEAST)].copy()
    r[:, 3:7] = np.clip(r[:, 3:7], 0, [*size, *size])
    out = {}
    for now in np.unique(r[:, 0]):
        kept: list[np.ndarray] = []
        for row in sorted(r[r[:, 0] == now], key=lambda x: -x[2]):
            if not kept or _iou(row[3:7], np.array(kept)[:, 3:7]).max() < SAME:
                kept.append(row)
        out[float(now)] = np.array(kept)
    return out


def _start(found: dict[float, np.ndarray], t: float, box: np.ndarray) -> tuple[float, int] | None:
    """The sighting near the moment that lies best on the known box: its time and its row."""
    best = None
    for now, rows in found.items():
        same = _iou(box, rows[:, 3:7])
        k = int(same.argmax())
        worth = same[k] - abs(now - t)
        if abs(now - t) <= NEAR_S and same[k] >= KNOWN and (best is None or worth > best[0]):
            best = worth, now, k
    return best and best[1:]


def _area(b: np.ndarray) -> float:
    return (b[2] - b[0]) * (b[3] - b[1])


def _swallowed(o: np.ndarray, b: np.ndarray, was: np.ndarray) -> bool:
    """The neighbour ``o`` lies in the box ``b``, and did not when the box was ``was``."""
    return share_inside(o, b) >= INSIDE and share_inside(o, was) < share_inside(o, b) - 0.1 and _area(o) > 0.25 * _area(was)


def _outgrown(b: np.ndarray, lately: list, size: tuple[int, int]) -> bool:
    """``b`` is much larger than the vehicle was, and another one was there: two that pass each other are often found as one.
    A vehicle that was still half out of the picture may well grow."""
    edge = 0.005 * size[0]
    whole = [was for was, _ in lately if was[:2].min() > edge and was[2] < size[0] - edge and was[3] < size[1] - edge]
    return any(_area(b) > OUTGROWN * _area(was) for was in whole) and any(share_inside(o, b) > 0 for _, near in lately for o in near)


def _next(rows: np.ndarray, want: np.ndarray, at: np.ndarray, others: np.ndarray, lately: list) -> int | None:
    """Which row is the vehicle last seen at ``at`` and now expected at ``want``; None when that is not sure.
    ``others``: the vehicles that were beside it then. ``lately``: the same of the last second, as (its box, the others)."""
    boxes = rows[:, 3:7]
    fit = _iou(want, boxes)
    k = int((fit * (0.5 + rows[:, 2])).argmax())
    if fit[k] < FITS or (len(boxes) > 1 and np.delete(fit, k).max() >= RIVAL * fit[k]):
        return None
    b = boxes[k]
    if len(others) and _iou(b, others).max() > max(fit[k], _iou(b, at[None])[0]):
        return None  # it lies better on where another one was
    if _area(b) > GROWN * _area(at) and any(_swallowed(o, b, at) for o in others):
        return None
    rest = np.delete(boxes, k, 0)
    if any(_swallowed(o, b, was) and not (len(rest) and _iou(o, rest).max() >= FITS) for was, near in lately for o in near):
        return None  # another one was beside it, went into this box, and is not found by itself
    return k


def follow(dets: Detections, t: float, box, size: tuple[int, int]) -> Path:
    """Where the vehicle at ``box`` at ``t`` is around that time, only where that is sure; [] when it is not found."""
    found = _at_each_time(dets, t, size)
    start = _start(found, t, np.clip(np.array(box, float), 0, [*size, *size]))
    if start is None:
        return []
    t0, k0 = start
    first, speed = found[t0][k0, 3:7], np.zeros(4)  # speed: per second, at the start
    past = [(t0, first, np.delete(found[t0][:, 3:7], k0, 0))]  # every sure sighting, and what was beside it
    for way in (-1, 1):  # backwards first: then what was beside it just before the moment is known on the way forwards
        (seen, at, others), move, known = past[0], speed, way > 0
        for now in sorted((x for x in found if (x - t0) * way > 0), reverse=way < 0):
            if abs(now - seen) > LOST_S + 0.01:
                break
            rows = found[now]
            lately = [x[1:] for x in past if abs(now - x[0]) <= LOST_S + 0.01]
            k = _next(rows, at + move * (now - seen), at, others, lately)
            if k is None:
                continue
            if _outgrown(rows[k, 3:7], lately, size):
                break
            step = (rows[k, 3:7] - at) / (now - seen)
            if not known:  # forwards the first step starts with this speed
                speed, known = step, True
            move = 0.5 * move + 0.5 * step
            at, seen, others = rows[k, 3:7], now, np.delete(rows[:, 3:7], k, 0)
            past.append((now, at, others))
    return sorted(((now, at) for now, at, _ in past), key=lambda x: x[0])


def place(path: Path, t: float) -> np.ndarray | None:
    """The box of the vehicle at ``t``: between two sightings close in time it moves smoothly; None where it was not surely seen."""
    before, after = next((p for p in reversed(path) if p[0] <= t), None), next((p for p in path if p[0] > t), None)
    if before and after and after[0] - before[0] <= BRIDGE_S + 0.01:
        return before[1] + (after[1] - before[1]) * (t - before[0]) / (after[0] - before[0])
    near = min((p for p in (before, after) if p), key=lambda p: abs(p[0] - t), default=None)
    return near[1] if near and abs(near[0] - t) <= BEYOND_S + 0.001 else None


def shown(marks, t: float) -> list[tuple[np.ndarray, str]]:
    """What to draw at ``t``: (box, number) of each of ``marks`` (path, number) that is sure then.

    Two that lie on the same box cannot both be right, so neither is drawn."""
    here = [(b, number) for path, number in marks if (b := place(path, t)) is not None]
    return [(b, n) for i, (b, n) in enumerate(here)
            if not any(_iou(b, o[None])[0] >= SAME for j, (o, _) in enumerate(here) if j != i)]
