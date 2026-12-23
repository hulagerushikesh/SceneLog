"""Live alerts: the gate log, colour guess and alert rules, worked out frame by frame.

``LiveGate`` is fed one frame's detections at a time, in time order, as a
camera would deliver them. It follows vehicles with the same tracker settings
as the recorded-video gate log, and after each frame it runs the same gate
log on the tracks seen recently. A crossing that was not reported before is
reported once. Its colour is guessed ``wait_s`` later, when the pictures the
recorded-video colour guess would use (up to 2 s after the crossing) have
arrived. Then the alert rules run on every crossing so far, and alerts not
sent before are returned.

Nothing here reads video: frames come in through :meth:`LiveGate.feed`, so
the same code can sit behind a file played at its own speed or a camera.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np

from .alerts import alerts
from .colour import vehicle_colour
from .events import Track
from .gate import Gate, GateConfig, gate_log
from .stay import StayConfig, plan_crops
from .tracking import COCO_PERSON, PERSON, VEHICLE


@dataclass
class LiveConfig:
    recent_s: float = 60.0  # tracks last seen longer ago than this are no longer looked at
    wait_s: float = 2.0  # colour pictures come from up to this long after the crossing
    keep_frames_s: float = 6.0  # how much past video is kept for pictures


@dataclass
class _Pending:
    time_s: float
    direction: str
    track_ids: tuple[int, ...]
    box: tuple[float, float, float, float]
    reported_at: float  # stream time when the crossing was first seen


@dataclass
class LiveGate:
    gate: Gate
    rules: list[dict]
    clock0_s: float  # clock time (seconds since midnight) of stream time 0
    tracker_config: object = None
    gate_config: GateConfig = field(default_factory=GateConfig)
    config: LiveConfig = field(default_factory=LiveConfig)
    paused: list[tuple[float, float]] = field(default_factory=list)

    def __post_init__(self):
        from visiontrack import ByteTracker, TrackerConfig

        self._tracker = ByteTracker(self.tracker_config or TrackerConfig(), history_limit=30)
        self._hist: dict[int, list[tuple[float, int, np.ndarray]]] = {}
        self._frames: deque[tuple[float, np.ndarray]] = deque()
        self._seen: list[_Pending] = []
        self._waiting: list[_Pending] = []
        self.events: list[dict] = []
        self._sent: set[tuple[str, int]] = set()

    # -- tracks ---------------------------------------------------------------
    def _tracks(self, now: float) -> list[Track]:
        out = []
        for tid, r in self._hist.items():
            if now - r[-1][0] > self.config.recent_s:
                continue
            kinds = [k for _, k, _ in r]
            kind = "vehicle" if kinds.count(VEHICLE) * 2 >= len(kinds) else "person"
            out.append(Track(tid, kind, np.array([x[0] for x in r]), np.stack([x[2] for x in r])))
        return out

    def _forget(self, now: float) -> None:
        old = [tid for tid, r in self._hist.items() if now - r[-1][0] > self.config.recent_s]
        for tid in old:
            del self._hist[tid]
        while self._frames and now - self._frames[0][0] > self.config.keep_frames_s:
            self._frames.popleft()

    def _is_new(self, t: float, direction: str, box) -> bool:
        cx = (box[0] + box[2]) / 2
        return not any(p.direction == direction and abs(p.time_s - t) <= self.gate_config.dedupe_s
                       and abs((p.box[0] + p.box[2]) / 2 - cx) <= self.gate_config.dedupe_px
                       for p in self._seen)

    def frame_near(self, t: float) -> np.ndarray | None:
        if not self._frames:
            return None
        return min(self._frames, key=lambda f: abs(f[0] - t))[1]

    def person_boxes(self, t: float, slack: float = 0.5) -> list[tuple[float, float, float, float]]:
        out = []
        for r in self._hist.values():
            for tt, k, b in reversed(r):
                if abs(tt - t) <= slack:
                    if k == PERSON:
                        out.append(tuple(float(v) for v in b))
                    break
        return out

    # -- main step --------------------------------------------------------------
    def feed(self, t: float, rows: np.ndarray, frame_bgr: np.ndarray | None = None) -> list[dict]:
        """One frame at stream time ``t``: detector rows (class, score, x1, y1, x2, y2), source pixels.

        Returns the alerts first raised now: {rule, name, s, key, event}."""
        from visiontrack import Detection

        dets = [Detection(np.asarray(r[2:6], float), score=float(r[1]),
                          class_id=PERSON if int(r[0]) in COCO_PERSON else VEHICLE) for r in rows]
        for obs in self._tracker.update(dets):
            self._hist.setdefault(obs.track_id, []).append((t, obs.class_id, np.asarray(obs.xyxy, float)))
        if frame_bgr is not None:
            self._frames.append((t, frame_bgr))
        tracks = self._tracks(t)
        for c in gate_log(tracks, self.gate, self.gate_config, self.paused):
            if self._is_new(c.time_s, c.direction, c.box):
                p = _Pending(c.time_s, c.direction, c.track_ids, c.box, t)
                self._seen.append(p)
                self._waiting.append(p)
        ready = [p for p in self._waiting if t >= p.time_s + self.config.wait_s]
        for p in ready:
            self._waiting.remove(p)
            self.events.append(self._event(p, tracks))
        self._forget(t)
        if not ready:
            return []
        new = []
        for a in alerts(self.events, self.rules):
            k = (a["rule"], a["index"])
            if k not in self._sent:
                self._sent.add(k)
                new.append(a | {"event": self.events[a["index"]]})
        return new

    def _event(self, p: _Pending, tracks: list[Track]) -> dict:
        by_id = {tr.track_id: tr for tr in tracks}
        trs = [by_id[i] for i in p.track_ids if i in by_id]
        colour, info = "unknown", {}
        if trs:
            times = np.concatenate([tr.times for tr in trs])
            boxes = np.concatenate([tr.boxes for tr in trs])
            plan = plan_crops(times, boxes, p.time_s, p.box, StayConfig())
            samples = [(f, box) for tt, box in plan.samples if (f := self.frame_near(tt)) is not None]
            colour, info = vehicle_colour(samples)
        return {"s": self.clock0_s + p.time_s, "time_s": round(p.time_s, 2), "dir": p.direction,
                "colour": colour, "box": [round(v, 1) for v in p.box],
                "seen_at_s": round(p.reported_at, 2)}
