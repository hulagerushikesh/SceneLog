"""Read the videos waiting in line, one at a time, while the app is open.

The heavy work happens in its own process (``scripts/phone_run.py``), which
saves each 5-minute part as soon as it is done and rests by itself. So a pause,
a closed laptop or a crash costs at most the part being read: the next start
carries on from the first part not yet saved. When a video is finished its
diary lines go into the memory file.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .remember import remember_run
from .store import Store

LOOK_S = 1.0  # how often to look for a new video in line


def _mark(video: str) -> str:
    """Tells a video file from another one put in its place under the same name."""
    st = Path(video).stat()
    return f"{st.st_size} {st.st_mtime_ns}"


def already_read(store: Store, work: Path, video: str) -> dict | None:
    """The newest finished reading of this very video file. What was seen in it can be used again
    when only the drawing changed, because the drawing plays no part in the looking."""
    for j in store.jobs():
        if j["state"] == "done" and j["video"] == video:
            mark = Path(work) / f"video-{j['id']}" / "file.txt"
            same = mark.exists() and Path(video).exists() and mark.read_text() == _mark(video)
            return j if same and j["scene"].get("home_view") and not j["scene"].get("closer_look") else None
    return None


class Runner:
    def __init__(self, store_path: Path, work: Path, script: Path):
        self.store_path, self.work, self.script = Path(store_path), Path(work), Path(script)
        self.work.mkdir(parents=True, exist_ok=True)
        self._proc: subprocess.Popen | None = None
        self._job: int | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        store = Store(self.store_path)
        for j in store.jobs():  # the app was closed while reading: carry on
            if j["state"] in ("running", "resting"):
                store.update_job(j["id"], state="waiting")
        store.close()
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        self._end_process()
        if self._thread.is_alive():
            self._thread.join(timeout=15)

    # -- buttons -----------------------------------------------------------------
    def pause(self, store: Store, job_id: int) -> None:
        with self._lock:
            store.update_job(job_id, state="paused", note=None)
            if self._job == job_id:
                self._end_process()

    def carry_on(self, store: Store, job_id: int) -> None:
        store.update_job(job_id, state="waiting", note=None)

    def remove(self, store: Store, job_id: int) -> None:
        """Take a video out of the line, with what was already read of it. The video file stays."""
        with self._lock:
            if self._job != job_id:
                store.remove_job(job_id)
                shutil.rmtree(self.work / f"video-{int(job_id)}", ignore_errors=True)

    def _end_process(self) -> None:
        p = self._proc
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()

    # -- work --------------------------------------------------------------------
    def _loop(self) -> None:
        while not self._stop.wait(LOOK_S):
            store = Store(self.store_path)
            try:
                line = [j for j in store.jobs() if j["state"] == "waiting"]
                if line:
                    job = line[-1]  # oldest first
                    try:
                        self._read(store, job)
                    except Exception as e:  # noqa: BLE001 - one bad video must not stop the ones after it
                        self._job = None
                        store.update_job(job["id"], state="failed", note=f"Reading could not start: {e}")
            finally:
                store.close()

    def _read(self, store: Store, job: dict) -> None:
        out = self.work / f"video-{job['id']}"
        out.mkdir(exist_ok=True)
        (out / "scene.json").write_text(json.dumps(job["scene"], indent=1))
        before = already_read(store, self.work, job["video"])
        if before and before["scene"]["home_view"] == job["scene"].get("home_view") and not (out / "dets").exists():
            parts = self.work / f"video-{before['id']}" / "dets"
            if parts.is_dir():
                shutil.copytree(parts, out / "dets")
        if Path(job["video"]).exists():
            (out / "file.txt").write_text(_mark(job["video"]))
        cmd = [sys.executable, "-I", str(self.script), "--scene", str(out / "scene.json"), "--video", job["video"],
               "--out", str(out), "--start", job["started"]]
        with self._lock:
            now = next((j for j in store.jobs() if j["id"] == job["id"]), None)
            if self._stop.is_set() or not now or now["state"] != "waiting":  # paused a moment ago
                return
            store.update_job(job["id"], state="running", note=None)
            log = open(out / "log.txt", "a")  # noqa: SIM115 - closed below, after the process ends
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, text=True)
            self._job = job["id"]
        awake = subprocess.Popen(["caffeinate", "-i", "-w", str(self._proc.pid)]) if sys.platform == "darwin" else None
        try:
            for text in self._proc.stdout:
                log.write(text)
                self._progress(store, job["id"], text)
            code = self._proc.wait()
        finally:
            log.close()
            if awake:
                awake.wait(timeout=10)
        with self._lock:
            self._job = None
            state = next((j["state"] for j in store.jobs() if j["id"] == job["id"]), "paused")
            if state == "paused" or self._stop.is_set():
                return
            if code != 0:
                store.update_job(job["id"], state="failed", note="Reading stopped with an error. Carry on to try again.")
                return
        try:
            self._remember(store, job, out)
            store.update_job(job["id"], state="done", note=None)
        except Exception as e:  # noqa: BLE001 - the reason is kept for the person to see
            store.update_job(job["id"], state="failed", note=f"The diary could not be written: {e}")

    def _progress(self, store: Store, job_id: int, text: str) -> None:
        try:
            d = json.loads(text)
        except ValueError:
            return
        if not isinstance(d, dict):
            return
        if "parts" in d:
            store.update_job(job_id, parts=d["parts"], done=d.get("parts_done", 0))
        elif "part" in d:
            store.update_job(job_id, state="running", done=d["part"], parts=d["of"], part_s=d.get("seconds"))
        elif "rest_minutes" in d:
            until = dt.datetime.fromtimestamp(time.time() + d["rest_minutes"] * 60)
            store.update_job(job_id, state="resting", note=until.strftime("%H:%M"))

    def _remember(self, store: Store, job: dict, out: Path) -> None:
        run = json.loads((out / "run.json").read_text())
        t = dt.datetime.fromisoformat(job["started"])
        a = t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6
        source = {"start_s": a, "end_s": a + run["seconds"], "paused": run["paused"], "video": job["video"],
                  "dets": str((out / "dets.npz").resolve())}
        for r in store.db.execute("SELECT r.id, r.date, r.start_s, r.sources FROM recordings r JOIN cameras c ON c.id = r.camera_id "
                                  "WHERE c.name = ?", (job["camera"],)).fetchall():
            same = [s for s in json.loads(r["sources"]) if isinstance(s, dict) and s.get("video") == job["video"]]
            if same and (r["date"], r["start_s"]) != (t.date().isoformat(), a):
                store.forget_recording(r["id"])  # the same video with its start time put right: not a second day
        drawing = next(c["scene"] for c in store.cameras() if c["name"] == job["camera"])
        remember_run(store, out, job["scene"], job["camera"], sources=[source])
        store.camera(job["camera"], drawing)  # it may have been drawn again while this video was read
