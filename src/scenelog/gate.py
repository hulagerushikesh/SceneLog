"""The vehicle gate log: which vehicles crossed a line, when, and which way.

A gate is a line segment drawn across a road plus a point on the "in" side.
Each vehicle track is followed by the middle of its box's bottom edge (where
the vehicle touches the road). A crossing is logged when that point moves
from one side of the line to the other close to the segment, and stays on
each side for a short while, so a parked vehicle that jitters on the line is
not logged again and again.

Tracks often break when a vehicle passes behind something. A track that ends
near the line and another that starts near it on the other side, shortly
after, are joined into one crossing.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .events import Track


@dataclass(frozen=True)
class Gate:
    camera: str
    a: tuple[float, float]
    b: tuple[float, float]
    in_point: tuple[float, float]

    @classmethod
    def from_json(cls, camera: str, d: dict) -> Gate:
        (ax, ay), (bx, by) = d["line"]
        return cls(camera, (ax, ay), (bx, by), tuple(d["in_point"]))

    @property
    def length(self) -> float:
        return float(np.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1]))

    def signed(self, pts: np.ndarray) -> np.ndarray:
        """Signed distance in pixels from the line (positive on the in side)."""
        ax, ay = self.a
        dx, dy = self.b[0] - ax, self.b[1] - ay
        cross = (dx * (pts[:, 1] - ay) - dy * (pts[:, 0] - ax)) / self.length
        ref = dx * (self.in_point[1] - ay) - dy * (self.in_point[0] - ax)
        return cross * np.sign(ref)

    def along(self, pts: np.ndarray) -> np.ndarray:
        """Position along the segment: 0 at a, 1 at b."""
        ax, ay = self.a
        dx, dy = self.b[0] - ax, self.b[1] - ay
        return ((pts[:, 0] - ax) * dx + (pts[:, 1] - ay) * dy) / (self.length ** 2)


@dataclass(frozen=True)
class GateConfig:
    min_side_s: float = 0.6  # time spent on each side before and after crossing
    min_offset_px: float = 15.0  # how far from the line counts as "on a side"
    along_slack: float = 0.25  # crossing may happen this far past the segment ends (share of length)
    join_gap_s: float = 3.0  # broken tracks: largest gap to join across the line
    join_dist_px: float = 120.0  # broken tracks: largest jump between end and start
    min_track_s: float = 1.0  # ignore very short vehicle tracks
    dedupe_s: float = 2.0  # same direction within this time and distance -> one crossing
    dedupe_px: float = 150.0
    kinds: tuple[str, ...] = ("vehicle",)  # what to look for: "vehicle", "person" or both
    edge_px: float = 0.0  # >0: also log objects first/last seen this close past the line (edge_crossings)
    edge_move_px: float = 15.0  # ... that move at least this much away from / toward it


@dataclass
class Crossing:
    time_s: float
    direction: str  # "in" or "out"
    track_ids: tuple[int, ...]
    box: tuple[float, float, float, float]  # vehicle box at the crossing


def foot(boxes: np.ndarray) -> np.ndarray:
    return np.stack([(boxes[:, 0] + boxes[:, 2]) / 2, boxes[:, 3]], axis=1)


def _side_runs(times: np.ndarray, d: np.ndarray, cfg: GateConfig):
    """Runs of samples that are clearly on one side: (side, t_start, t_end, i_start, i_end)."""
    side = np.where(d > cfg.min_offset_px, 1, np.where(d < -cfg.min_offset_px, -1, 0))
    runs = []
    for i, s in enumerate(side):
        if s == 0:
            continue
        if runs and runs[-1][0] == s:
            runs[-1][2], runs[-1][4] = times[i], i
        else:
            runs.append([s, times[i], times[i], i, i])
    return runs


def _crossing_time(t0: float, d0: float, t1: float, d1: float) -> float:
    if d0 == d1:
        return (t0 + t1) / 2
    return float(t0 + (t1 - t0) * (0 - d0) / (d1 - d0))


def track_crossings(tr: Track, gate: Gate, cfg: GateConfig) -> list[Crossing]:
    if tr.kind not in cfg.kinds or tr.end - tr.start < cfg.min_track_s:
        return []
    pts = foot(tr.boxes)
    d = gate.signed(pts)
    u = gate.along(pts)
    runs = _side_runs(tr.times, d, cfg)
    # keep only runs long enough, then merge neighbours on the same side
    runs = [r for r in runs if r[2] - r[1] >= cfg.min_side_s - 1e-6 or r[3] == 0 or r[4] == len(d) - 1]
    merged = []
    for r in runs:
        if merged and merged[-1][0] == r[0]:
            merged[-1][2], merged[-1][4] = r[2], r[4]
        else:
            merged.append(list(r))
    out = []
    for prev, nxt in zip(merged, merged[1:]):
        if prev[2] - prev[1] < cfg.min_side_s - 1e-6 or nxt[2] - nxt[1] < cfg.min_side_s - 1e-6:
            continue
        i0, i1 = prev[4], nxt[3]
        mid_u = float(np.mean(u[i0:i1 + 1]))
        if not (-cfg.along_slack <= mid_u <= 1 + cfg.along_slack):
            continue
        t = _crossing_time(tr.times[i0], d[i0], tr.times[i1], d[i1])
        k = int(np.argmin(np.abs(tr.times - t)))
        out.append(Crossing(t, "in" if nxt[0] > 0 else "out", (tr.track_id,),
                            tuple(float(v) for v in tr.boxes[k])))
    return out


def joined_crossings(tracks: list[Track], gate: Gate, cfg: GateConfig) -> list[Crossing]:
    """Crossings made by a track that ends near the line and another that starts across it."""
    vt = [t for t in tracks if t.kind in cfg.kinds and len(t.times) >= 2]
    vt_kind = {t.track_id: t.kind for t in vt}
    out = []
    for e in vt:
        pe = foot(e.boxes[-1:])
        de = float(gate.signed(pe)[0])
        if abs(de) < cfg.min_offset_px or not (-cfg.along_slack <= gate.along(pe)[0] <= 1 + cfg.along_slack):
            continue
        best = None
        for s in vt:
            if s is e or vt_kind[s.track_id] != vt_kind[e.track_id] or not (0 < s.start - e.end <= cfg.join_gap_s):
                continue
            ps = foot(s.boxes[:1])
            ds = float(gate.signed(ps)[0])
            if np.sign(ds) == np.sign(de) or abs(ds) < cfg.min_offset_px:
                continue
            jump = float(np.hypot(*(ps[0] - pe[0])))
            if jump <= cfg.join_dist_px and (best is None or jump < best[0]):
                best = (jump, s, ds)
        if best:
            _, s, ds = best
            t = _crossing_time(e.end, de, s.start, ds)
            out.append(Crossing(t, "in" if ds > 0 else "out", (e.track_id, s.track_id),
                                tuple(float(v) for v in s.boxes[0])))
    return out


def edge_crossings(tracks: list[Track], gate: Gate, cfg: GateConfig, already: list[Crossing]) -> list[Crossing]:
    """Objects first seen just past the line walking away from it, or last seen
    just before it walking toward it. Used for people, who are often hidden
    right at the line (by a pole, or too small to detect on the far side).
    Off unless ``edge_px`` is set."""
    used = {i for c in already for i in c.track_ids}
    out = []
    for tr in tracks:
        if tr.kind not in cfg.kinds or tr.track_id in used or tr.end - tr.start < cfg.min_track_s:
            continue
        pts = foot(tr.boxes)
        d, u = gate.signed(pts), gate.along(pts)
        for end in ("start", "end"):
            if end == "start":
                win = tr.times <= tr.start + cfg.min_side_s * 2
                i = 0
            else:
                win = tr.times >= tr.end - cfg.min_side_s * 2
                i = len(d) - 1
            if not (cfg.min_offset_px < abs(d[i]) <= cfg.edge_px) or not (-cfg.along_slack <= u[i] <= 1 + cfg.along_slack):
                continue
            seg = d[win]
            moving = seg[-1] - seg[0]  # signed change over the first / last stretch
            side = np.sign(d[i])
            # start: moving further from the line on its side; end: moving toward the line
            if end == "start" and np.sign(moving) == side and abs(moving) >= cfg.edge_move_px:
                out.append(Crossing(float(tr.times[0]), "in" if side > 0 else "out", (tr.track_id,),
                                    tuple(float(v) for v in tr.boxes[0])))
            if end == "end" and np.sign(moving) == -side and abs(moving) >= cfg.edge_move_px:
                out.append(Crossing(float(tr.times[-1]), "out" if side > 0 else "in", (tr.track_id,),
                                    tuple(float(v) for v in tr.boxes[-1])))
    return out


def gate_log(tracks: list[Track], gate: Gate, cfg: GateConfig | None = None,
             paused: list[tuple[float, float]] | None = None) -> list[Crossing]:
    """Crossings, in time order. ``paused``: time spans when the camera was not
    on its home view (``scenelog.view``); nothing is logged inside them."""
    cfg = cfg or GateConfig()
    found = [c for t in tracks for c in track_crossings(t, gate, cfg)] + joined_crossings(tracks, gate, cfg)
    if cfg.edge_px > 0:
        found += edge_crossings(tracks, gate, cfg, found)
    if paused:
        found = [c for c in found if not any(a <= c.time_s <= b for a, b in paused)]
    found.sort(key=lambda c: c.time_s)
    kept: list[Crossing] = []
    for c in found:  # two tracks of one vehicle crossing together -> one entry
        cx = (c.box[0] + c.box[2]) / 2
        dup = any(k.direction == c.direction and abs(k.time_s - c.time_s) <= cfg.dedupe_s
                  and abs((k.box[0] + k.box[2]) / 2 - cx) <= cfg.dedupe_px for k in kept)
        if not dup:
            kept.append(c)
    return kept
