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

5. A car driving past in front can take over a parked car's track, or leave
   its own on it. The parked car then seems to drive off and another to pull in
   at once. One spot does not change vehicles within ``mix_up_s``, so that is
   one stand. The same vehicle followed twice at once is one stand too.

Rules 1 to 4 were frozen in planning/ARRIVAL_TEST.md and tested once. Rule 5 was
added after that test, on videos already used, so no test has judged it yet.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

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
    mix_up_s: float = 3.0  # one vehicle cannot leave a spot and another take it this fast
    mix_up_iou: float = 0.6
    edge_move: float = 0.2  # box heights; enough at the edge of the picture, when its size is given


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


def _at_edge(p: _Path, a: int, b: int, frame: tuple[int, int] | None, cfg: StandConfig) -> tuple[bool, bool]:
    """(came, went) for a vehicle that stands cut by the edge of the picture. It can come and go
    without moving a whole box size, so a smaller move counts when the following began or ended there."""
    if frame is None:
        return False, False
    w, h = frame
    near = lambda x: x[0] <= w * 0.005 or x[1] <= h * 0.005 or x[2] >= w * 0.995 or x[3] >= h * 0.995  # noqa: E731
    t, boxes = p.track.times, p.track.boxes
    if not (near(boxes[a]) or near(boxes[b])):
        return False, False
    ground = foot(boxes)

    def moved(some: np.ndarray, i: int) -> bool:
        return bool(np.hypot(*(ground[some] - ground[i]).T).max() >= cfg.edge_move * (boxes[i][3] - boxes[i][1]))

    return (bool(t[a] - t[0] <= cfg.look_s and moved(t <= t[a] + cfg.look_s, 0)),
            bool(t[-1] - t[b] <= cfg.look_s and moved(t >= t[b] - cfg.look_s, -1)))


def _same_stand(q: Stand, s: Stand, cfg: StandConfig) -> bool:
    """Whether ``s`` is the vehicle of ``q`` standing on, after the following broke or was mixed up."""
    gap = s.start - q.end
    if -1.0 <= gap <= cfg.hidden_s and not q.went and not s.came \
            and max(iou(q.end_box, s.box), iou(q.end_box, s.end_box)) >= cfg.same_spot_iou:  # it may come back half hidden
        return True
    return gap <= cfg.mix_up_s and max(iou(q.box, s.box), iou(q.end_box, s.box)) >= cfg.mix_up_iou


def pieces(tracks: list[Track], cfg: StandConfig | None = None, frame: tuple[int, int] | None = None) -> list[Stand]:
    """Every stand of every followed vehicle, however short, before any joining. ``frame``: width, height."""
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
            cut = _at_edge(p, a, b, frame, cfg)
            came, went = came or cut[0], went or cut[1]
            found.append(Stand(float(t[a]), float(t[b]), bool(came), bool(went), tuple(map(float, p.track.boxes[a])),
                               tuple(map(float, p.track.boxes[b])), (p.track.track_id,)))
    return found


def join(found: list[Stand], cfg: StandConfig | None = None) -> list[Stand]:
    """Pieces that are one vehicle standing in one spot, put together, in time order."""
    cfg = cfg or StandConfig()
    joined: list[Stand] = []
    for s in sorted(found, key=lambda s: s.start):
        q = next((q for q in reversed(joined) if _same_stand(q, s, cfg)), None)
        if q is None:
            joined.append(replace(s))
            continue
        q.came = q.came or s.came and s.start - q.start <= 1.0
        if s.end >= q.end or s.went and not q.went and q.end - s.end <= 1.0:
            q.end, q.went, q.end_box = s.end, s.went, s.end_box
        q.track_ids += s.track_ids
    return joined


def stands(tracks: list[Track], length_s: float, cfg: StandConfig | None = None) -> list[Stand]:
    """Every stand of every vehicle, pauses left out, in time order."""
    cfg = cfg or StandConfig()
    return [s for s in join(pieces(tracks, cfg), cfg) if s.end - s.start >= (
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
