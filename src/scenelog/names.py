"""Says which kind each vehicle in the diary is, while nothing else is being read.

Every line about a vehicle gets one closer look (``scenelog.looks``), lines written
before this existed too, as long as their video is kept.
"""
from __future__ import annotations

import threading
from pathlib import Path

from .store import Store

LOOK_S = 5.0  # how often to see whether there is a new line


class Namer:
    def __init__(self, store_path: Path, model: Path, every_s: float = LOOK_S):
        self.store_path, self.model, self.every_s = Path(store_path), Path(model), every_s
        self._skip: set[int] = set()  # their video is no longer kept
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=15)

    def _loop(self) -> None:
        while not self._stop.wait(self.every_s):
            store = Store(self.store_path)
            try:
                self.name_all(store)
            except Exception as e:  # noqa: BLE001 - the diary works without the names; tried again later
                print(f"Vehicles could not be named: {e}", flush=True)
                self._stop.wait(60)
            finally:
                store.close()

    def name_all(self, store: Store) -> int:
        """Look at every vehicle not looked at yet; how many were. Stops when a video starts being read."""
        closer, saved, done = None, ("", None), 0
        for i in store.unnamed():
            if self._stop.is_set() or any(j["state"] == "running" for j in store.jobs()):
                break
            if i in self._skip:
                continue
            m = store.moment(i)
            if m is None or not Path(m["video"]).exists():
                self._skip.add(i)
                continue
            if not m["dets"] or not Path(m["dets"]).exists():  # a live camera's video, still being written
                continue
            import cv2

            from .looks import CloserLook, look
            from .tracking import Detections

            closer = closer or CloserLook(self.model, threads=2)  # let go again after this round
            if saved[0] != m["dets"]:
                saved = (m["dets"], Detections.load(m["dets"]))
            cap = cv2.VideoCapture(m["video"])
            try:
                store.save_look(i, m["box"], look(cap, saved[1], m["t"], m["box"], closer, colour=False))
            finally:
                cap.release()
            done += 1
        return done
