"""The diary of one day of a live camera, worked out while the day goes on.

What the detector finds is taken in five-minute stretches, the length the
recorded clips had when the job was tested. The stretch going on now is worked
out again each time the diary is refreshed; finished ones are kept as they are
and saved, so closing the app or a crash loses little. A gap (the camera was
cut off) always ends a stretch, and nothing is made up for it.

Times are seconds since midnight. Nothing here reads video or a clock.
"""
from __future__ import annotations

import json
import os
from collections import deque
from dataclasses import replace
from pathlib import Path

import numpy as np

from .scene import scene_events, stand_events
from .tracking import Detections, gate_tracker_config, track_detections
from .view import off_view_spans

STRETCH_S = 300.0
EDGE_S = 15.0  # as at the start and end of a recorded video (scenelog.scene.visits)
GAP_S = 2.0  # pictures further apart than this are not one stretch
LEAD_S, LATE_S = 20.0, 5.0  # how far to look back past a stretch's start; for lines, what its end leaves to the next


def _write(path: Path, obj) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj))
    os.replace(tmp, path)


def not_seen_at_gaps(visits: list[dict], seams: list[tuple[float, float]]) -> None:
    """Nobody saw what happened while the camera was cut off, so a visit that ends (or starts) right
    there gets no time of leaving (or arriving). ``seams``: (end of a stretch, start of the next)."""
    for a, b in seams:
        if b - a <= GAP_S:
            continue
        for v in visits:
            if a - EDGE_S <= v["end_s"] <= a + 1:
                v["departed"] = False
            if b - 1 <= v["start_s"] <= b + EDGE_S:
                v["arrived"] = False


class Day:
    def __init__(self, folder: Path, scene: dict, view_threshold: float):
        self.folder, self.scene, self.view_threshold = Path(folder), scene, view_threshold
        self.folder.mkdir(parents=True, exist_ok=True)
        self._state = self.folder / "state.json"
        kept = json.loads(self._state.read_text()) if self._state.exists() else {}
        self.stretches: list[list] = kept.get("stretches", [])  # [start, end, events], finished
        self.sources: list[dict] = kept.get("sources", [])  # video files, finished
        self._c0: float | None = None  # start of the stretch going on now
        self._lead = False  # does it follow the one before without a gap?
        self._frames: deque[tuple[float, np.ndarray]] = deque()  # (time, rows without their time)
        self._views: deque[tuple[float, float]] = deque()
        self._open: float | None = None  # start of the video file being written now
        self._last: float | None = None
        self._unseen: list[tuple[float, float]] = []  # without pictures, though the connection went on

    # -- what comes in ---------------------------------------------------------------
    def feed(self, s: float, rows: list, view: float | None = None) -> None:
        """What was found in the picture taken at ``s``, and how well it matches the home view."""
        if self._last is not None and s <= self._last:
            return
        if self._c0 is None:
            self._c0, self._lead = s, False
        elif s - self._last > GAP_S:  # pictures are missing, but the video file goes on
            self._finish(goes_on=False)
            self._unseen.append((self._last, s))
            self._c0, self._lead = s, False
        elif s - self._c0 >= STRETCH_S:
            self._finish(goes_on=True)
            self._c0, self._lead = s, True
        self._open = s if self._open is None else self._open
        self._frames.append((s, np.array(rows, float).reshape(-1, 6)))
        if view is not None:
            self._views.append((s, view))
        self._last = s

    def video(self, path: Path, start: float, end: float, keep: bool = True) -> None:
        """A video file is finished; its boxes go beside it, so heads can be blurred later."""
        source = {"name": path.stem, "start_s": round(start, 2), "end_s": round(end, 2), "paused": self._paused(start, end)}
        source |= self._missing(start, end)
        self._unseen = [x for x in self._unseen if x[1] > end]
        if keep:
            dets = path.with_name(path.stem + ".npz")
            self._found(start, start - 0.5, end + 0.5).save(dets)
            source |= {"video": str(path.resolve()), "dets": str(dets.resolve())}
        self.sources.append(source)
        self._open = end

    def cut(self) -> None:
        """The camera is gone: the stretch ends here."""
        if self._c0 is None:
            return
        self._finish(goes_on=False)
        if self._last - self._open > 0.5:  # its video file was never finished
            self.sources.append(self._unfinished())
        self._c0 = self._open = None
        self._unseen = []
        self._lead = False
        self._frames.clear()
        self._views.clear()

    # -- what comes out --------------------------------------------------------------
    def save(self) -> tuple[list, list[dict]]:
        """(stretches, sources) up to now, also kept on disk."""
        stretches, sources = list(self.stretches), list(self.sources)
        if self._c0 is not None and self._last > self._c0:
            stretches.append([self._c0, self._last, self._events()])
            if self._last - self._open > 0.5:
                sources.append(self._unfinished())
        _write(self._state, {"stretches": stretches, "sources": sources})
        return stretches, sources

    def _unfinished(self) -> dict:
        return {"name": f"open-{self._open:.0f}", "start_s": round(self._open, 2), "end_s": round(self._last, 2),
                "paused": self._paused(self._open, self._last)} | self._missing(self._open, self._last)

    def _missing(self, a: float, b: float) -> dict:
        """The times in a video file that nobody looked at, counted from its start."""
        some = [[round(max(p, a) - a, 1), round(min(q, b) - a, 1)] for p, q in self._unseen if p < b and q > a]
        return {"unseen": some} if some else {}

    def _finish(self, goes_on: bool) -> None:
        if self._last > self._c0:
            events, end = self._events(), self._last - self._c0
            if goes_on:  # the next stretch looks back, and sees these from both sides
                events = [e for e in events if e["event"] != "cross" or e["time_s"] < end - LATE_S]
            self.stretches.append([self._c0, self._last, events])
        first = min(self._last - LEAD_S, self._open)
        while self._frames and self._frames[0][0] < first:
            self._frames.popleft()
        while self._views and self._views[0][0] < first:
            self._views.popleft()

    def _found(self, zero: float, a: float, b: float) -> Detections:
        """Everything found from ``a`` to ``b``, with times counted from ``zero``."""
        some = [(s - zero, r) for s, r in self._frames if a <= s <= b]
        rows = [np.column_stack([np.full(len(r), t), r]) for t, r in some if len(r)]
        return Detections(np.concatenate(rows) if rows else np.zeros((0, 7)), np.array([t for t, _ in some], float))

    def _paused(self, a: float, b: float) -> list:
        v = np.array([x for x in self._views if a <= x[0] <= b], float).reshape(-1, 2)
        return [[round(p, 1), round(q, 1)] for p, q in off_view_spans(v[:, 0] - a, v[:, 1], self.view_threshold)]

    def _events(self) -> list[dict]:
        """The events of the stretch going on now, with times counted from its start."""
        c0, back = self._c0, LEAD_S if self._lead else 0.0
        lines, areas = ([p for p in self.scene["places"] if p["type"] == kind] for kind in ("line", "area"))
        found = self._found(c0, c0 - back, self._last)
        tracks = track_detections(found, gate_tracker_config())
        paused = [(p - back, q - back) for p, q in self._paused(c0 - back, self._last)]
        out = [e for e in scene_events(self.scene | {"places": lines}, tracks, paused)
               if e["time_s"] >= (-LATE_S if self._lead else 0.0) and not self._told(e)]
        if areas:
            here = [replace(t, times=t.times[k], boxes=t.boxes[k]) for t in tracks if (k := t.times >= 0).any()]
            out += scene_events(self.scene | {"places": areas}, here, paused)
            # looking back joins a vehicle that comes or goes right at a seam to where it stood before
            out += stand_events(self.scene, found, paused)
        return sorted(out, key=lambda e: e["time_s"])

    def _told(self, e: dict) -> bool:
        """Was this crossing, right at the seam, already in the stretch before?"""
        if not self._lead or e["time_s"] > 1 or not self.stretches:
            return False
        before, s = self.stretches[-1], self._c0 + e["time_s"]
        middle = lambda b: (b[0] + b[2]) / 2  # noqa: E731
        return any(x["event"] == "cross" and x["place"] == e["place"] and x["dir"] == e["dir"] and abs(before[0] + x["time_s"] - s) <= 1.0
                   and abs(middle(x["box"]) - middle(e["box"])) <= 60 for x in before[2])
