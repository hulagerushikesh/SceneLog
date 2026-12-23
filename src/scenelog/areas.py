"""Area events: entering, leaving and staying in a drawn area (planning/GENERIC.md).

An area is a polygon on the screen. An object (vehicle or person) is inside
when the middle of its box's bottom edge (where it touches the ground) is in
the polygon. Short flickers are smoothed: a change counts only when the
object stays on the new side for ``min_side_s``. Tracks often break while an
object stands still behind something; a track that ends inside and another
of the same kind that starts inside, close by and soon after, are one stay.

Everything here follows one object while it stays in view, so it never has to
tell two similar vehicles apart.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .events import Track
from .gate import foot


@dataclass(frozen=True)
class Area:
    name: str
    polygon: tuple[tuple[float, float], ...]
    kinds: tuple[str, ...] = ("vehicle",)

    def contains(self, pts: np.ndarray) -> np.ndarray:
        """Even-odd ray test for each (x, y) point."""
        poly = np.asarray(self.polygon, float)
        x, y = pts[:, 0][:, None], pts[:, 1][:, None]
        x1, y1 = poly[:, 0][None, :], poly[:, 1][None, :]
        x2, y2 = np.roll(poly[:, 0], -1)[None, :], np.roll(poly[:, 1], -1)[None, :]
        crosses = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / np.where(y2 == y1, 1e-9, y2 - y1) + x1)
        return (crosses.sum(axis=1) % 2) == 1


@dataclass(frozen=True)
class AreaConfig:
    min_side_s: float = 1.0  # time inside (or outside) before it counts
    min_track_s: float = 1.0  # ignore very short tracks
    join_gap_s: float = 6.0  # a broken track inside the area: largest gap to join
    join_dist_px: float = 80.0  # ... and largest jump of the ground point
    move_window_s: float = 10.0  # how far into (and before the end of) a stay to look for movement


@dataclass
class Stay:
    area: str
    kind: str
    start: float  # first time seen inside
    end: float  # last time seen inside
    entered: bool  # seen coming in (False: already inside when first seen)
    left: bool  # seen going out (False: still inside when last seen)
    track_ids: tuple[int, ...]
    box: tuple[float, float, float, float]  # box when it was first inside
    end_box: tuple[float, float, float, float] = field(default=(0, 0, 0, 0))
    # How far the ground point moved in the first and last ``move_window_s`` of
    # the stay (pixels). Near zero: the object was standing still when first or
    # last seen, so its arrival or departure itself was not seen.
    start_move: float = 0.0
    end_move: float = 0.0

    @property
    def duration(self) -> float:
        return self.end - self.start


def _inside_runs(times: np.ndarray, inside: np.ndarray, min_side_s: float):
    """Runs of samples inside, after dropping inside/outside flickers shorter than min_side_s."""
    runs = []  # [value, i0, i1]
    for i, v in enumerate(inside):
        if runs and runs[-1][0] == v:
            runs[-1][2] = i
        else:
            runs.append([bool(v), i, i])
    changed = True
    while changed and len(runs) > 1:  # absorb short middle runs into their neighbours
        changed = False
        for k in range(1, len(runs) - 1):
            v, i0, i1 = runs[k]
            if times[i1] - times[i0] < min_side_s - 1e-6:
                runs[k - 1][2] = runs[k + 1][2]
                del runs[k:k + 2]
                changed = True
                break
    return [(i0, i1) for v, i0, i1 in runs if v and times[i1] - times[i0] >= min_side_s - 1e-6]


def track_stays(tr: Track, area: Area, cfg: AreaConfig) -> list[Stay]:
    if tr.kind not in area.kinds or tr.end - tr.start < cfg.min_track_s:
        return []
    ground = foot(tr.boxes)
    inside = area.contains(ground)
    out = []
    for i0, i1 in _inside_runs(tr.times, inside, cfg.min_side_s):
        t, g = tr.times[i0:i1 + 1], ground[i0:i1 + 1]
        first = g[t <= t[0] + cfg.move_window_s]
        last = g[t >= t[-1] - cfg.move_window_s]
        out.append(Stay(area.name, tr.kind, float(tr.times[i0]), float(tr.times[i1]),
                        entered=i0 > 0, left=i1 < len(tr.times) - 1, track_ids=(tr.track_id,),
                        box=tuple(float(v) for v in tr.boxes[i0]),
                        end_box=tuple(float(v) for v in tr.boxes[i1]),
                        start_move=float(np.hypot(*(first - first[0]).T).max()),
                        end_move=float(np.hypot(*(last - last[-1]).T).max())))
    return out


def _ground(box) -> np.ndarray:
    return np.array([(box[0] + box[2]) / 2, box[3]])


def area_stays(tracks: list[Track], area: Area, cfg: AreaConfig | None = None,
               paused: list[tuple[float, float]] | None = None) -> list[Stay]:
    """Stays in time order, broken tracks joined. Stays starting while the
    camera was turned away (``paused``) are dropped."""
    cfg = cfg or AreaConfig()
    stays = sorted((s for t in tracks for s in track_stays(t, area, cfg)), key=lambda s: s.start)
    joined: list[Stay] = []
    for s in stays:
        best = None
        for p in joined:
            gap = s.start - p.end
            if p.kind != s.kind or p.left or s.entered or not (0 < gap <= cfg.join_gap_s):
                continue
            jump = float(np.hypot(*(_ground(s.box) - _ground(p.end_box))))
            if jump <= cfg.join_dist_px and (best is None or jump < best[0]):
                best = (jump, p)
        if best:
            p = best[1]
            p.end, p.left, p.end_box, p.end_move = s.end, s.left, s.end_box, s.end_move
            p.track_ids = p.track_ids + s.track_ids
        else:
            joined.append(s)
    if paused:
        joined = [s for s in joined if not any(a <= s.start <= b for a, b in paused)]
    return joined


def occupancy(stays: list[Stay], times: np.ndarray) -> np.ndarray:
    """How many objects are inside at each time."""
    return np.array([sum(1 for s in stays if s.start <= t <= s.end) for t in times])
