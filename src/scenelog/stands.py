"""When a vehicle stopped in a drawn area, and when it drove off again.

``scene.visits`` takes the moment a vehicle comes into an area as its arrival.
That is right for a small bay, but wrong for a wide one, where a vehicle can
drive around first or only pass through. Here an arrival is the moment the
vehicle comes to a stand, and leaving is the moment it drives off:

1. A vehicle **stands** while its middle hardly moves (``rate``, in box sizes a
   second). Small shifts of the box do not end a stand; driving away does.
2. Standing in the same spot before and after a break in the following is one
   stand.
3. A time is given only for what was seen: the vehicle must have come from (or
   gone) at least one box size away. When the following broke while it drove
   up, the piece that drove up to that spot counts too.
4. Stands shorter than ``min_stand_s`` are pauses, not arrivals.

Settled on old clips and frozen in planning/ARRIVAL_TEST.md.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .areas import Area, foot
from .events import Track, _centers, _running_median, _sizes
from .matching import iou


@dataclass(frozen=True)
class StandConfig:
    window_s: float = 1.0  # speed is measured over this long
    rate: float = 0.15  # box sizes a second; slower is standing
    same_place: float = 0.4  # box sizes; a shift smaller than this does not end a stand
    min_stand_s: float = 5.0  # shorter is a pause
    edge_stand_s: float = 2.0  # enough when the video begins or ends during the stand
    look_s: float = 8.0  # how long before and after a stand to look for driving
    drove: float = 1.0  # box sizes driven that count as coming or going
    hand_over_s: float = 4.0  # longest break between driving up and standing
    hidden_s: float = 60.0  # longest break inside one stand
    same_spot_iou: float = 0.5


@dataclass
class Stand:
    start: float
    end: float
    came: bool  # its arrival was seen
    went: bool  # its leaving was seen
    box: tuple  # when it came to a stand
    end_box: tuple  # when it drove off
    track_ids: tuple


@dataclass
class _Path:
    track: Track
    c: np.ndarray  # middle of the box, smoothed
    size: np.ndarray


def _path(track: Track) -> _Path:
    size = _running_median(_sizes(track.boxes)[:, None], 9)[:, 0]
    return _Path(track, _running_median(_centers(track.boxes), 5), np.maximum(size, 1.0))


def _runs(p: _Path, cfg: StandConfig) -> list[list[int]]:
    """First and last sample of each stand of one followed vehicle."""
    t = p.track.times
    lo = np.searchsorted(t, t - cfg.window_s / 2 - 1e-6)
    hi = np.searchsorted(t, t + cfg.window_s / 2 + 1e-6) - 1
    dt = t[hi] - t[lo]
    speed = np.hypot(*(p.c[hi] - p.c[lo]).T) / np.maximum(dt, 1e-6) / p.size
    runs: list[list[int]] = []
    for i in np.flatnonzero((speed <= cfg.rate) & (dt >= cfg.window_s * 0.4)):
        if runs and (i == runs[-1][1] + 1
                     or np.hypot(*(p.c[i] - p.c[runs[-1][1]])) <= cfg.same_place * p.size[i]):
            runs[-1][1] = int(i)
        else:
            runs.append([int(i), int(i)])
    return runs


def _far(p: _Path, picks: np.ndarray, i: int, cfg: StandConfig) -> bool:
    return bool(len(picks) and np.hypot(*(p.c[picks] - p.c[i]).T).max() >= cfg.drove * p.size[i])


def _handed_over(p: _Path, i: int, others: list[_Path], cfg: StandConfig, coming: bool) -> bool:
    """Another piece of the following drove up to this spot just before (or away just after)."""
    here, size, at = p.c[i], p.size[i], p.track.times[i]
    for o in others:
        if o is p:
            continue
        t = o.track.times
        k = -1 if coming else 0
        gap = at - t[-1] if coming else t[0] - at
        if not -0.5 <= gap <= cfg.hand_over_s or np.hypot(*(o.c[k] - here)) > size \
                or not 0.5 <= o.size[k] / size <= 2.0:
            continue
        near = np.flatnonzero(t >= t[-1] - cfg.look_s) if coming else np.flatnonzero(t <= t[0] + cfg.look_s)
        if _far(o, near, k, cfg):
            return True
    return False


def stands(tracks: list[Track], length_s: float, cfg: StandConfig | None = None) -> list[Stand]:
    """Every stand of every vehicle, pauses left out, in time order."""
    cfg = cfg or StandConfig()
    paths = [_path(t) for t in tracks if t.kind == "vehicle" and len(t.times) > 1]
    found: list[Stand] = []
    for p in paths:
        t = p.track.times
        for a, b in _runs(p, cfg):
            before = np.flatnonzero((t >= t[a] - cfg.look_s) & (t < t[a]))
            after = np.flatnonzero((t > t[b]) & (t <= t[b] + cfg.look_s))
            came = _far(p, before, a, cfg) or (t[a] - t[0] <= 1.5 and _handed_over(p, a, paths, cfg, True))
            went = _far(p, after, b, cfg) or (t[-1] - t[b] <= 1.5 and _handed_over(p, b, paths, cfg, False))
            found.append(Stand(float(t[a]), float(t[b]), came, went, tuple(map(float, p.track.boxes[a])),
                               tuple(map(float, p.track.boxes[b])), (p.track.track_id,)))
    found.sort(key=lambda s: s.start)
    joined: list[Stand] = []
    for s in found:
        prev = next((q for q in reversed(joined) if not q.went and not s.came
                     and -1.0 <= s.start - q.end <= cfg.hidden_s and iou(q.end_box, s.box) >= cfg.same_spot_iou), None)
        if prev is None:
            joined.append(s)
            continue
        if s.end >= prev.end:
            prev.end, prev.went, prev.end_box = s.end, s.went, s.end_box
        prev.track_ids += s.track_ids
    return [s for s in joined if s.end - s.start >= (
        cfg.edge_stand_s if s.start <= 1.0 or s.end >= length_s - 1.0 else cfg.min_stand_s)]


def inside(box, areas: list[Area]) -> str | None:
    """The first area a vehicle's box stands in (the middle of its bottom edge)."""
    return next((a.name for a in areas if a.contains(foot(np.array([box], dtype=float)))[0]), None)


def stops_and_leaves(tracks: list[Track], areas: list[Area], length_s: float,
                     cfg: StandConfig | None = None) -> list[dict]:
    """The log: ``{event: "stopped" | "left", time_s, place, box}`` in time order, each moment once."""
    log: list[dict] = []
    for s in stands(tracks, length_s, cfg):
        for event, seen, at, box in (("stopped", s.came, s.start, s.box), ("left", s.went, s.end, s.end_box)):
            place = inside(box, areas) if seen else None
            if place:
                log.append({"event": event, "time_s": round(at, 2), "place": place, "box": [round(v, 1) for v in box]})
    log.sort(key=lambda e: e["time_s"])
    once: list[dict] = []
    for e in log:  # one vehicle can be followed twice at the same time
        if not any(k["event"] == e["event"] and e["time_s"] - k["time_s"] <= 3.0 and iou(k["box"], e["box"]) >= 0.3
                   for k in once):
            once.append(e)
    return once
