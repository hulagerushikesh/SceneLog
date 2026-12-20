"""Track rules that propose candidate events (stage 2 of the pipeline).

Input is a set of finished tracks (times in seconds, boxes in pixels). Output
is a list of :class:`Candidate` events of the four SceneLog types. The rules
are deliberately simple and readable; every threshold lives in
:class:`RuleConfig` so the values can be frozen before the test.

* **vehicle_stops / vehicle_starts:** a vehicle's speed, measured in its own
  box sizes per second, goes from moving to still (or back), and each state
  lasts long enough.
* **person_enters_vehicle:** a person track ends next to a still vehicle, away
  from the picture edge and before the video ends.
* **person_exits_vehicle:** a person track begins next to a still vehicle,
  away from the picture edge and after the video starts.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class RuleConfig:
    # Values tuned on dev clips only (docs/RULES_TUNING.md, 2026-12-20). MEVA
    # counts brief stops, so a stop needs only 0.4 s of standing still.
    # Speed, in box sizes (sqrt of box area) per second.
    moving_speed: float = 0.15
    still_speed: float = 0.06
    speed_window_s: float = 0.6
    smooth_samples: int = 5
    # How long each state must last around a stop/start.
    min_moving_s: float = 1.0
    min_still_s: float = 0.4
    # Person next to a vehicle: the vehicle box grown by this share per side.
    vehicle_margin: float = 0.25
    # Ignore people appearing/vanishing this close to the picture edge.
    edge_margin: float = 0.02
    # Ignore tracks that begin/end this close to the video's start/end.
    clip_guard_s: float = 2.0
    # A person track must last at least this long to count.
    min_person_track_s: float = 1.0
    # Look this far around the person's first/last moment for a still vehicle.
    vehicle_time_slack_s: float = 1.0


@dataclass
class Track:
    track_id: int
    kind: str  # "person" or "vehicle"
    times: np.ndarray  # (N,) seconds, increasing
    boxes: np.ndarray  # (N, 4) x1, y1, x2, y2 in pixels

    @property
    def start(self) -> float:
        return float(self.times[0])

    @property
    def end(self) -> float:
        return float(self.times[-1])


@dataclass
class Candidate:
    kind: str  # one of scenelog.EVENT_TYPES
    time_s: float
    vehicle_track_id: int
    person_track_id: int | None = None
    vehicle_box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    person_box: tuple[float, float, float, float] | None = None
    notes: dict = field(default_factory=dict)


def _centers(boxes: np.ndarray) -> np.ndarray:
    return np.stack([(boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2], axis=1)


def _sizes(boxes: np.ndarray) -> np.ndarray:
    w = np.clip(boxes[:, 2] - boxes[:, 0], 1.0, None)
    h = np.clip(boxes[:, 3] - boxes[:, 1], 1.0, None)
    return np.sqrt(w * h)


def _running_median(x: np.ndarray, k: int) -> np.ndarray:
    if k <= 1 or len(x) < k:
        return x.copy()
    half = k // 2
    padded = np.pad(x, ((half, half), (0, 0)), mode="edge")
    windows = np.stack([padded[i : i + len(x)] for i in range(k)], axis=0)
    return np.median(windows, axis=0)


def relative_speed(track: Track, cfg: RuleConfig) -> np.ndarray:
    """Speed at each sample, in box sizes per second (NaN where undefined)."""
    n = len(track.times)
    speed = np.full(n, np.nan)
    if n < 2:
        return speed
    c = _running_median(_centers(track.boxes), cfg.smooth_samples)
    size = _running_median(_sizes(track.boxes)[:, None], cfg.smooth_samples)[:, 0]
    t = track.times
    half = cfg.speed_window_s / 2
    lo = np.searchsorted(t, t - half, side="left")
    hi = np.searchsorted(t, t + half, side="right") - 1
    for i in range(n):
        a, b = lo[i], hi[i]
        if b <= a or t[b] - t[a] < cfg.speed_window_s * 0.5:
            continue
        dist = float(np.hypot(*(c[b] - c[a])))
        speed[i] = dist / (t[b] - t[a]) / max(size[i], 1.0)
    return speed


def motion_states(track: Track, cfg: RuleConfig) -> np.ndarray:
    """Per sample: +1 moving, -1 still, 0 in between or unknown."""
    s = relative_speed(track, cfg)
    state = np.zeros(len(s), dtype=int)
    state[s >= cfg.moving_speed] = 1
    state[s <= cfg.still_speed] = -1
    return state


def _runs(state: np.ndarray, times: np.ndarray) -> list[tuple[int, float, float]]:
    """Collapse non-zero states into runs (state, start_time, end_time)."""
    runs: list[tuple[int, float, float]] = []
    for i, s in enumerate(state):
        if s == 0:
            continue
        if runs and runs[-1][0] == s:
            runs[-1] = (s, runs[-1][1], float(times[i]))
        else:
            runs.append((int(s), float(times[i]), float(times[i])))
    return runs


def _box_at(track: Track, t: float) -> np.ndarray:
    i = int(np.clip(np.searchsorted(track.times, t), 0, len(track.times) - 1))
    if i > 0 and abs(track.times[i - 1] - t) < abs(track.times[i] - t):
        i -= 1
    return track.boxes[i]


def vehicle_motion_events(track: Track, cfg: RuleConfig) -> list[Candidate]:
    out = []
    runs = _runs(motion_states(track, cfg), track.times)
    for prev, nxt in zip(runs, runs[1:], strict=False):
        prev_len = prev[2] - prev[1]
        next_len = nxt[2] - nxt[1]
        if prev[0] == 1 and nxt[0] == -1 and prev_len >= cfg.min_moving_s and next_len >= cfg.min_still_s:
            kind, t = "vehicle_stops", nxt[1]
        elif prev[0] == -1 and nxt[0] == 1 and prev_len >= cfg.min_still_s and next_len >= cfg.min_moving_s:
            kind, t = "vehicle_starts", nxt[1]
        else:
            continue
        box = tuple(float(v) for v in _box_at(track, t))
        out.append(Candidate(kind, t, track.track_id, vehicle_box=box,
                             notes={"before_s": round(prev_len, 2), "after_s": round(next_len, 2)}))
    return out


def _near_edge(box: np.ndarray, frame_wh: tuple[int, int], margin: float) -> bool:
    w, h = frame_wh
    mx, my = w * margin, h * margin
    return box[0] <= mx or box[1] <= my or box[2] >= w - mx or box[3] >= h - my


def _still_vehicle_near(
    point: np.ndarray, t: float, vehicles: list[Track], states: dict[int, np.ndarray], cfg: RuleConfig
) -> tuple[Track, np.ndarray] | None:
    """The still vehicle whose grown box holds ``point`` around time ``t``, if any."""
    best = None
    best_dist = np.inf
    for v in vehicles:
        if v.end < t - cfg.vehicle_time_slack_s or v.start > t + cfg.vehicle_time_slack_s:
            continue
        near = np.abs(v.times - t) <= cfg.vehicle_time_slack_s
        if not near.any() or not (states[v.track_id][near] == -1).any():
            continue
        box = _box_at(v, t)
        bw, bh = box[2] - box[0], box[3] - box[1]
        grown = (box[0] - cfg.vehicle_margin * bw, box[1] - cfg.vehicle_margin * bh,
                 box[2] + cfg.vehicle_margin * bw, box[3] + cfg.vehicle_margin * bh)
        if grown[0] <= point[0] <= grown[2] and grown[1] <= point[1] <= grown[3]:
            centre = np.array([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2])
            dist = float(np.hypot(*(centre - point)))
            if dist < best_dist:
                best, best_dist = (v, box), dist
    return best


def person_vehicle_events(
    persons: list[Track], vehicles: list[Track], frame_wh: tuple[int, int],
    clip_len_s: float, cfg: RuleConfig,
) -> list[Candidate]:
    out = []
    states = {v.track_id: motion_states(v, cfg) for v in vehicles}
    for p in persons:
        if p.end - p.start < cfg.min_person_track_s:
            continue
        for kind, idx in (("person_exits_vehicle", 0), ("person_enters_vehicle", -1)):
            t = float(p.times[idx])
            if kind == "person_exits_vehicle" and t < cfg.clip_guard_s:
                continue
            if kind == "person_enters_vehicle" and t > clip_len_s - cfg.clip_guard_s:
                continue
            pbox = p.boxes[idx]
            if _near_edge(pbox, frame_wh, cfg.edge_margin):
                continue
            feet = np.array([(pbox[0] + pbox[2]) / 2, pbox[3]])
            hit = _still_vehicle_near(feet, t, vehicles, states, cfg)
            if hit is None:
                continue
            v, vbox = hit
            out.append(Candidate(kind, t, v.track_id, p.track_id,
                                 vehicle_box=tuple(float(x) for x in vbox),
                                 person_box=tuple(float(x) for x in pbox)))
    return out


def propose(
    tracks: list[Track], frame_wh: tuple[int, int], clip_len_s: float,
    cfg: RuleConfig | None = None,
) -> list[Candidate]:
    """All candidate events from a clip's tracks, in time order."""
    cfg = cfg or RuleConfig()
    vehicles = [t for t in tracks if t.kind == "vehicle"]
    persons = [t for t in tracks if t.kind == "person"]
    out: list[Candidate] = []
    for v in vehicles:
        out.extend(vehicle_motion_events(v, cfg))
    out.extend(person_vehicle_events(persons, vehicles, frame_wh, clip_len_s, cfg))
    return sorted(out, key=lambda c: (c.time_s, c.kind))
