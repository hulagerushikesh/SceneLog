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

from .remember import remember_files, remember_run
from .store import Store

LOOK_S = 1.0  # how often to look for a new video in line
FOLLOWS_S = 10.0  # a file that begins this soon after another ended follows on; after a longer break another vehicle may be there
OVERLAP_S = 60.0  # a recorder lets a file run this far into the next one
IN_LINE = ("waiting", "running", "resting", "paused")


def _mark(video: str) -> str:
    """Tells a video file from another one put in its place under the same name."""
    st = Path(video).stat()
    return f"{st.st_size} {st.st_mtime_ns}"


def _long(s: float) -> str:
    """As the page says it: 40 seconds, 7 min, 2 h 5 min."""
    m = round(s / 60)
    return f"{s:.0f} seconds" if s < 90 else f"{m} min" if s < 5400 else f"{m // 60} h {m % 60} min"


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
        self._writing = threading.Lock()  # one recording's lines are written at a time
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
                gone = next((j for j in store.jobs() if j["id"] == job_id), None)
                store.remove_job(job_id)
                shutil.rmtree(self.work / f"video-{int(job_id)}", ignore_errors=True)
                if gone:
                    self._without(store, gone)

    def _failed(self, store: Store, job: dict, note: str) -> None:
        store.update_job(job["id"], state="failed", note=note)
        self._without(store, job)

    def _without(self, store: Store, gone: dict) -> None:
        """The files read beside one that failed or was taken out need not wait for it any more: write their lines."""
        held = self._holding(store, gone["camera"], {gone["video"]})
        beside = {s.get("video") for r in held if len(r["sources"]) > 1 for s in r["sources"]}
        last = next((j for j in store.jobs() if j["state"] == "done" and j["camera"] == gone["camera"] and j["video"] in beside), None)
        try:
            if last:
                self._remember(store, last, self.work / f"video-{last['id']}")
        except Exception as e:  # noqa: BLE001 - the reason is kept for the person to see
            store.update_job(last["id"], state="failed", note=f"The diary could not be written: {e}")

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
                        self._failed(store, job, f"Reading could not start: {e}")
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
        if code != 0:
            return self._without(store, job)
        try:
            run = self._remember(store, job, out)
            store.update_job(job["id"], state="done", note=f"The file stops after {_long(run['seconds'])}, before its end" if run.get("stops_early") else None)
        except Exception as e:  # noqa: BLE001 - the reason is kept for the person to see
            self._failed(store, job, f"The diary could not be written: {e}")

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

    def _reading(self, job: dict) -> dict:
        """What a finished reading left: its day, its source and its length."""
        out = self.work / f"video-{job['id']}"
        run = json.loads((out / "run.json").read_text())
        t = dt.datetime.fromisoformat(job["started"])
        a = t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6
        return {"job": job, "out": out, "run": run, "date": t.date().isoformat(),
                "source": {"start_s": a, "end_s": a + run["seconds"], "paused": run["paused"], "video": job["video"],
                           "dets": str((out / "dets.npz").resolve())}}

    def _following(self, store: Store, job: dict) -> list[list[dict]]:
        """The newest readings of this camera's videos, those that follow each other together: on one day, with one drawing,
        without a longer break. Files read before SceneLog kept their events stand by themselves."""
        drawn = lambda r: {k: v for k, v in r["job"]["scene"].items() if k not in ("home_view", "camera")}  # noqa: E731
        newest: dict[str, dict] = {job["video"]: job}
        for j in store.jobs():
            if j["camera"] == job["camera"] and j["state"] == "done":
                newest.setdefault(j["video"], j)
        found = [self._reading(j) for j in newest.values() if j is job or (self.work / f"video-{j['id']}" / "run.json").exists()]
        out: list[list[dict]] = []
        for r in sorted(found, key=lambda r: (r["date"], r["source"]["start_s"])):
            last = out[-1][-1] if out else None
            if last and last["date"] == r["date"] and drawn(last) == drawn(r) \
                    and -OVERLAP_S <= r["source"]["start_s"] - max(x["source"]["end_s"] for x in out[-1]) <= FOLLOWS_S \
                    and all((x["out"] / "events.json").exists() for x in (last, r)):
                out[-1].append(r)
            else:
                out.append([r])
        return out

    def _holding(self, store: Store, camera: str, videos: set[str]) -> list[dict]:
        """The camera's recordings that one of these videos is part of."""
        rows = store.db.execute("SELECT r.id, r.date, r.start_s, r.sources FROM recordings r JOIN cameras c ON c.id = r.camera_id "
                                "WHERE c.name = ?", (camera,)).fetchall()
        rows = [dict(r) | {"sources": [s for s in json.loads(r["sources"]) if isinstance(s, dict)]} for r in rows]
        return [r for r in rows if any(s.get("video") in videos for s in r["sources"])]

    def _remember(self, store: Store, job: dict, out: Path) -> dict:
        """Write the lines of a finished reading: a file by itself, or together with the files it follows on from."""
        with self._writing:
            mine = self._reading(job)
            groups = self._following(store, job)
            video = lambda g: {r["job"]["video"] for r in g}  # noqa: E731
            group = next(g for g in groups if job["video"] in video(g))
            now, held = [group], []
            while True:  # what was written together with these may have to be written anew, and so on
                old, held = held, self._holding(store, job["camera"], set().union(*map(video, now)))
                before = {s["video"] for r in held for s in r["sources"] if s.get("video")}
                now = [g for g in groups if g is group or video(g) & before]
                if len(held) == len(old):
                    break
            if (before - video(group)) & {j["video"] for j in store.jobs() if j["camera"] == job["camera"] and j["state"] in IN_LINE}:
                return mine["run"]  # files of one recording are being read again: its lines are written anew when all are there
            self._not_over_deleted(store, job["camera"], now)
            drawing = next(c["scene"] for c in store.cameras() if c["name"] == job["camera"])
            if len(now) == len(group) == 1:
                for r in held:
                    if (r["date"], r["start_s"]) != (mine["date"], mine["source"]["start_s"]):
                        store.forget_recording(r["id"])  # the same video with its start time put right: not a second day
                remember_run(store, out, job["scene"], job["camera"], sources=[mine["source"]])
            else:
                kept = set()
                for i, g in enumerate(now):  # first every line goes to its new recording, with what people did to it
                    sources = [r["source"] for r in g]
                    a, b = sources[0]["start_s"], max(s["end_s"] for s in sources)
                    kept.add(rec := store.recording(job["camera_id"], g[0]["date"], a, b, sources))
                    store.take_over(rec, [r["id"] for r in held if r["date"] == g[0]["date"]], a,
                                    min([b + 1, *(x[0]["source"]["start_s"] for x in now[i + 1:] if x[0]["date"] == g[0]["date"])]))
                for g in now:
                    self._write(store, g)
                for r in held:
                    if r["id"] not in kept:
                        store.forget_recording(r["id"])
            store.camera(job["camera"], drawing)  # it may have been drawn again while this video was read
            return mine["run"]

    def _write(self, store: Store, group: list[dict]) -> None:
        job, sources = group[-1]["job"], [r["source"] for r in group]
        if len(group) == 1:
            remember_run(store, group[0]["out"], job["scene"], job["camera"], sources=sources)
            return
        kept = [json.loads((r["out"] / "events.json").read_text()) for r in group]
        files = [{"source": {"name": k["clip"]} | s, "events": k["events"]} for k, s in zip(kept, sources, strict=True)]
        remember_files(store, files, group[0]["date"], job["scene"], job["camera"])

    def _not_over_deleted(self, store: Store, camera: str, groups: list[list[dict]]) -> None:
        """A recording of several files whose videos were deleted after the chosen days still holds their lines;
        one of them added again must not wipe those out, or write them twice."""
        for r in store.db.execute("SELECT r.date, r.sources FROM recordings r JOIN cameras c ON c.id = r.camera_id WHERE c.name = ?", (camera,)):
            old = [s for s in json.loads(r["sources"]) if isinstance(s, dict)]
            if len(old) > 1 and any(not s.get("video") and g[0]["date"] == r["date"] and s["start_s"] < x["source"]["end_s"] - OVERLAP_S
                                    and x["source"]["start_s"] < s["end_s"] - OVERLAP_S for s in old for g in groups for x in g):
                raise ValueError("these hours are in the diary already, with videos that were deleted since")
