"""Delete video, pictures and diary lines after the days the manager chose (D8).

Two ages can be chosen: how long video is kept (the video file in SceneLog's
own folder, its pictures and clips, and the boxes found in it), and how long
the written diary is kept. Nothing is deleted until a manager has chosen.
Days are counted from when the video was added to SceneLog.

Only files inside SceneLog's own folders are ever deleted. A video read from
anywhere else is left where it is; SceneLog only forgets about it.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .access import APP, forget_old, note
from .store import Store

MAX_DAYS = 3650
EVERY_S = 3600.0
READING = ("waiting", "running", "resting", "paused", "failed")


@dataclass(frozen=True)
class Folders:
    """SceneLog's own folders, beside the memory file."""

    videos: Path
    pictures: Path
    work: Path

    @classmethod
    def beside(cls, store_path: Path) -> Folders:
        p = Path(store_path)
        return cls(p.with_suffix(".videos"), p.with_suffix(".pictures"), p.with_suffix(".work"))


def chosen(store: Store) -> dict:
    """{"video_days", "line_days"}: a number of days, or None for "keep for good"."""
    return {"video_days": None, "line_days": None} | store.setting("keep", {})


def checked(video_days, line_days) -> dict:
    for d in (video_days, line_days):
        if d is not None and (isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= MAX_DAYS):
            raise ValueError(f"Choose a whole number of days, from 1 to {MAX_DAYS}")
    if line_days is not None and (video_days is None or video_days > line_days):
        raise ValueError("The diary has to be kept at least as long as the video")
    return {"video_days": video_days, "line_days": line_days}


def _own_file(path: str | None, folder: Path) -> Path | None:
    """The file, if it lies directly in SceneLog's own folder (links are not followed out of it)."""
    if not path:
        return None
    p, folder = Path(path), folder.resolve()
    return p if p.parent.resolve() == folder and p.is_file() and not p.is_symlink() else None


def _own_run(dets: str | None, work: Path) -> Path | None:
    """The folder of one read video or one day of a live camera, if it is SceneLog's own."""
    if not dets:
        return None
    d = Path(dets).parent
    return d if d.parent.resolve() == work.resolve() and re.fullmatch(r"video-\d+|live-\d+-\d{4}-\d\d-\d\d-\d+", d.name) and d.is_dir() \
        and not d.is_symlink() else None


def _pictures_of(video: str, folder: Path) -> list[Path]:
    name = re.compile(rf"{re.escape(Path(video).stem)}_\d+_[\d-]+\.(near\.jpg|jpg|mp4)")
    return [p for p in folder.iterdir() if name.fullmatch(p.name)] if folder.is_dir() else []


def tidy_stills(folder: Path, older_s: float = 86400.0) -> None:
    """Stills made for drawing on are only needed while drawing; they can be made again."""
    for p in folder.glob("setup_*.jpg") if folder.is_dir() else []:
        if time.time() - p.stat().st_mtime > older_s:
            p.unlink(missing_ok=True)


def due(store: Store, keep: dict, folders: Folders, now: dt.datetime | None = None, camera: str | None = None) -> dict:
    """What would be deleted now under ``keep``, without deleting anything; with ``camera``, everything of that camera instead."""
    now = now or dt.datetime.now()
    busy = {j["video"] for j in store.jobs() if j["state"] in READING}
    old = lambda added, days: days is not None and dt.datetime.fromisoformat(added) <= now - dt.timedelta(days=days)  # noqa: E731
    rows = store.db.execute("SELECT r.*, c.name AS camera, (SELECT count(*) FROM entries WHERE recording_id = r.id) AS lines "
                            "FROM recordings r JOIN cameras c ON c.id = r.camera_id ORDER BY r.date, r.start_s").fetchall()
    video, lines, still_used = [], [], set(busy)
    for r in rows:
        sources = json.loads(r["sources"])
        with_video = [s for s in sources if isinstance(s, dict) and s.get("video")]
        if any(s["video"] in busy for s in with_video):
            continue
        if with_video and (r["camera"] == camera if camera else old(r["added_at"], keep["video_days"])):
            video.append({"id": r["id"], "camera": r["camera"], "date": r["date"], "sources": sources})
        else:
            still_used |= {s["video"] for s in with_video}
        if r["camera"] == camera if camera else old(r["added_at"], keep["line_days"]):
            lines.append({"id": r["id"], "camera": r["camera"], "date": r["date"], "lines": r["lines"]})
    files: dict[Path, None] = {}
    runs: dict[Path, None] = {}
    for v in video:
        for s in v["sources"]:
            path = s.get("video") if isinstance(s, dict) else None
            if not path:
                continue
            if run := _own_run(s.get("dets"), folders.work):
                runs[run] = None
            if path in still_used:  # the same file also belongs to a younger recording
                continue
            files |= dict.fromkeys(_pictures_of(path, folders.pictures))
            if f := _own_file(path, folders.videos):
                files[f] = None
    size = sum(f.stat().st_size for f in files) + sum(f.stat().st_size for d in runs for f in d.rglob("*") if f.is_file())
    return {"video": video, "lines": lines, "files": list(files), "runs": list(runs), "bytes": size}


def says(plan: dict) -> dict:
    """The plan in numbers, for the page."""
    videos = [f for f in plan["files"] if f.parent.name.endswith(".videos")]
    return {"recordings": len(plan["video"]), "videos": len(videos), "gb": round(plan["bytes"] / 1e9, 2),
            "lines": sum(x["lines"] for x in plan["lines"]), "days": sorted({x["date"] for x in plan["video"] + plan["lines"]})}


def delete(store: Store, folders: Folders, now: dt.datetime | None = None) -> dict:
    """Delete what is due under the chosen days, and say so in the list."""
    plan = due(store, chosen(store), folders, now)
    for f in plan["files"]:
        f.unlink(missing_ok=True)
    for d in plan["runs"]:
        shutil.rmtree(d)
    with store.db:
        for v in plan["video"]:
            gone = {s["video"] for s in v["sources"] if isinstance(s, dict) and s.get("video")}
            bare = [{k: x for k, x in s.items() if k not in ("video", "dets")} if isinstance(s, dict) else s for s in v["sources"]]
            store.db.execute("UPDATE recordings SET sources = ? WHERE id = ?", (json.dumps(bare), v["id"]))
            for path in gone:
                store.db.execute("DELETE FROM jobs WHERE video = ? AND state = 'done' AND NOT EXISTS "
                                 "(SELECT 1 FROM recordings WHERE instr(sources, ?) > 0)", (path, json.dumps(path)))
        for x in plan["lines"]:
            store.db.execute("DELETE FROM recordings WHERE id = ?", (x["id"],))
    for v in plan["video"]:
        own = any(Path(s["video"]) in plan["files"] or Path(s["video"]).parent in plan["runs"]
                  for s in v["sources"] if isinstance(s, dict) and s.get("video"))
        note(store, APP, "Deleted old video and pictures" if own else "Deleted old pictures; the video file is kept elsewhere",
             f"{v['camera']}, {v['date']}", again=True)
    for x in plan["lines"]:
        note(store, APP, "Deleted old diary lines", f"{x['camera']}, {x['date']}, {x['lines']} lines", again=True)
    return says(plan)


def forget_camera(store: Store, folders: Folders, views: Path, name: str) -> None:
    """Delete a camera with its diary, pictures and the copies of its videos in SceneLog's own folder."""
    cam = store.db.execute("SELECT id, scene FROM cameras WHERE name = ?", (name,)).fetchone()
    if cam is None:
        raise ValueError("That camera is no longer in SceneLog")
    if any(j["camera"] == name and j["state"] in READING for j in store.jobs()):
        raise ValueError("A video of this camera is still in line. On Home, press Pause and then Do not read it, and try again")
    if any(c["camera"] == name and c["watching"] for c in store.live()):
        raise ValueError("SceneLog is watching this camera now. On Home, press Stop watching, and try again")
    plan = due(store, chosen(store), folders, camera=name)
    for f in plan["files"]:
        f.unlink(missing_ok=True)
    for d in plan["runs"]:
        shutil.rmtree(d)
    if view := _own_file(json.loads(cam["scene"]).get("home_view"), views):
        view.unlink()
    store.set_setting("muted", [m for m in store.muted() if m["camera"] != name])
    store.set_setting("told", [t for t in store.setting("told", []) if t["camera"] != cam["id"]])
    with store.db:
        store.db.execute("DELETE FROM cameras WHERE id = ?", (cam["id"],))  # its recordings, lines and clicks go with it


class Cleaner:
    """Looks once an hour, while the app is open, for what is due."""

    def __init__(self, store_path: Path, folders: Folders, pictures_lock: threading.Lock, every_s: float = EVERY_S):
        self.store_path, self.folders, self.every_s = Path(store_path), folders, every_s
        self._pictures_lock = pictures_lock  # so no picture is being made of a video while it is deleted
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self.trouble: str | None = None  # why the last look failed, shown on the privacy page

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=15)

    def clean(self, store: Store) -> dict:
        with self._pictures_lock:
            return delete(store, self.folders)

    def _loop(self) -> None:
        while True:
            store = Store(self.store_path)
            try:
                self.clean(store)
                tidy_stills(self.folders.pictures)
                forget_old(store)
                self.trouble = None
            except Exception as e:  # noqa: BLE001 - the app stays open; the reason is shown
                self.trouble = f"Old video could not be deleted: {e}"
            finally:
                store.close()
            if self._stop.wait(self.every_s):
                return
