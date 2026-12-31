"""Keep one live camera being watched while the app is open.

The work happens in its own process (``scripts/live_camera.py``), which tries
a lost camera again by itself. This helper starts it when someone presses
"Start watching" (and again after the app was closed), stops it, starts it
anew if it ever crashes, and puts each refreshed day into the memory file.

One camera at a time: it takes about a quarter of what an 8 GB laptop can do,
and more than one has not been tested.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

from .remember import remember_live
from .store import Store
from .tell import news

LOOK_S = 1.0
AGAIN_S = 10.0  # after a crash
QUIET_S = 60.0  # nothing said for this long means it hangs


class Watcher:
    def __init__(self, store_path: Path, work: Path, script: Path, detector: str, tell=None):
        """``tell`` is called with every new alert worth a notice."""
        self.tell = tell
        self.store_path, self.work, self.script, self.detector = Path(store_path), Path(work), Path(script), str(detector)
        self._proc: subprocess.Popen | None = None
        self._now: dict = {}  # the camera being watched, as it was when this began
        self._state: dict = {}
        self._reader: threading.Thread | None = None
        self._not_before = 0.0
        self._heard = 0.0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=40)

    def state(self, camera_id: int) -> dict:
        """How this camera is doing: state, since (clock time), why, behind, video."""
        return dict(self._state) if self._state.get("camera_id") == camera_id else {}

    # -- work --------------------------------------------------------------------
    def _loop(self) -> None:
        while not self._stop.wait(LOOK_S):
            try:
                store = Store(self.store_path)
                try:
                    want = next((c for c in store.live() if c["watching"]), None)
                finally:
                    store.close()
                self._keep_going(want)
            except Exception as e:  # noqa: BLE001 - a busy file or full disk now must not end the watching for good
                self._set(state="failed", why=f"Watching could not start: {type(e).__name__}")
                self._not_before = time.time() + AGAIN_S
        self._end()

    def _keep_going(self, want: dict | None) -> None:
        if self._proc and want != self._now:  # stopped, drawn again, or another address
            self._end()
        if self._proc and self._proc.poll() is not None:
            self._end()
            self._set(state="failed", why="Watching stopped by itself and starts again")
            self._not_before = time.time() + AGAIN_S
        if self._proc and time.time() - self._heard > QUIET_S:
            self._end()
        if want is None:
            self._state = {}
            self._not_before = 0.0
        elif self._proc is None and time.time() >= self._not_before:
            self._begin(want)

    def _set(self, **what) -> None:
        since = self._state.get("since") if self._state.get("state") == what["state"] else None
        self._state = {"camera_id": self._now.get("camera_id"), "since": since or time.strftime("%H:%M")} | what

    def _begin(self, cam: dict) -> None:
        self._now, self._heard = cam, time.time()
        self._set(state="connecting")
        self.work.mkdir(parents=True, exist_ok=True)
        scene = self.work / f"live-{cam['camera_id']}.json"
        scene.write_text(json.dumps(cam["scene"]))
        with open(self.work / f"live-{cam['camera_id']}.log", "w") as log:
            self._proc = subprocess.Popen(
                [sys.executable, "-I", str(self.script), "--scene", str(scene), "--work", str(self.work),
                 "--camera", str(cam["camera_id"]), "--detector", self.detector],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True)
        self._proc.stdin.write(cam["address"] + "\n")  # not on the command line, which other programs can read
        self._proc.stdin.close()
        self._reader = threading.Thread(target=self._listen, args=(self._proc, cam), daemon=True)
        self._reader.start()
        if sys.platform == "darwin":  # the laptop must not doze off; this ends together with the watching
            awake = subprocess.Popen(["caffeinate", "-i", "-w", str(self._proc.pid)])
            threading.Thread(target=awake.wait, daemon=True).start()

    def _listen(self, proc: subprocess.Popen, cam: dict) -> None:
        for text in proc.stdout:
            self._heard = time.time()
            try:
                d = json.loads(text)
            except ValueError:
                continue
            if "diary" in d:
                self._remember(Path(d["diary"]), cam)
            elif "state" in d:
                self._set(**({"why": self._state.get("why")} if d["state"] == "lost" else {}) | d)

    def _remember(self, folder: Path, cam: dict) -> None:
        try:
            store = Store(self.store_path)
            try:
                remember_live(store, folder, cam["camera_id"], cam["scene"])
                for n in self._news(store, folder, cam) if self.tell else ():
                    self.tell(n)
            finally:
                store.close()
        except Exception as e:  # noqa: BLE001 - it is all in the folder too; the next refresh writes it again
            print(f"The live diary could not be saved this time: {type(e).__name__}", file=sys.stderr)

    def _news(self, store: Store, folder: Path, cam: dict) -> list[dict]:
        try:
            return news(store, cam["camera_id"], cam["camera"], json.loads((folder / "all_events.json").read_text())["date"])
        except Exception as e:  # noqa: BLE001 - the alert is in the diary, and the next refresh tries again
            print(f"No notice could be given this time: {type(e).__name__}", file=sys.stderr)
            return []

    def _end(self) -> None:
        p, self._proc = self._proc, None
        if p is None:
            return
        if p.poll() is None:
            p.terminate()  # it still closes its video file and writes the diary
            try:
                p.wait(timeout=25)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        self._reader.join(timeout=10)
