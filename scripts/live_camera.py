"""Watch one network camera and keep its diary up to date, until told to stop.

The app starts this (``scenelog.watcher``). The camera's address comes through
standard input, never on the command line, and is never printed. What it says
goes to standard output, one JSON object per line: how the camera is doing,
and which day's diary was just refreshed.

A day's work is kept in ``<work>/live-<camera>-<date>-<n>``: video in short
files as the camera sent it, the boxes found in it, and the log. When the
camera is lost it is tried again, and the time without pictures stays a gap.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import shutil
import signal
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import VIEW_THRESHOLD  # noqa: E402
from scenelog.scene import write_log  # noqa: E402
from scenelog.stream import FPS, Connection  # noqa: E402
from scenelog.tracking import VideoInfo, detect_size, make_detector  # noqa: E402
from scenelog.view import edges, match  # noqa: E402
from scenelog.watch import Day, not_seen_at_gaps  # noqa: E402

PART_S = 60.0  # length of one video file
REFRESH_S = 20.0  # how often the diary is worked out again
SAY_S = 2.0
SILENT_S = 15.0  # no picture for this long: connect again
WAITS = (2, 5, 10, 20, 30)  # seconds before trying a lost camera again
LEAST_FREE = 10e9  # below this much free disk, video is no longer kept (the diary goes on)


def say(**what) -> None:
    print(json.dumps(what), flush=True)


def clock_of(epoch: float) -> tuple[str, float]:
    """The date, and the seconds since midnight, on this laptop's clock."""
    t = dt.datetime.fromtimestamp(epoch)
    return t.date().isoformat(), t.hour * 3600 + t.minute * 60 + t.second + t.microsecond / 1e6


def day_folder(work: Path, camera: int, date: str, scene: dict) -> Path:
    """Today's folder: the last one if the drawing is still the same, else a new one."""
    n = 1
    while (work / f"live-{camera}-{date}-{n}").exists():
        n += 1
    last = work / f"live-{camera}-{date}-{n - 1}"
    if n > 1 and (last / "scene.json").exists() and json.loads((last / "scene.json").read_text()) == scene:
        return last
    new = work / f"live-{camera}-{date}-{n}"
    new.mkdir(parents=True)
    (new / "scene.json").write_text(json.dumps(scene))
    return new


def publish(day: Day, scene: dict, date: str) -> None:
    """Write the day's log up to now, and tell the app."""
    stretches, sources = day.save()
    if not stretches or not sources:
        return
    per_clip = []
    for c0, c1, events in stretches:
        events = copy.deepcopy(events)
        for e in events:
            s = c0 + e["time_s"]
            e["clip"] = next((x["name"] for x in sources if x["start_s"] - 0.5 <= s <= x["end_s"] + 0.5), sources[-1]["name"])
        per_clip.append((c0, c1, events))
    write_log(scene, "scene.json", date, [x["name"] for x in sources], per_clip, day.folder, tuple(scene["size"]))
    log = day.folder / "visits.json"
    if log.exists():
        v = json.loads(log.read_text())
        # a vehicle's time is given only when it was seen driving, so a gap beside it changes nothing
        not_seen_at_gaps([x for x in v["visits"] if x["kind"] != "vehicle"], [(a[1], b[0]) for a, b in zip(stretches, stretches[1:], strict=False)])
        log.write_text(json.dumps(v))
    (day.folder / "sources.json").write_text(json.dumps({"start_s": round(stretches[0][0], 2), "sources": sources}))
    say(diary=str(day.folder))


class Watch:
    def __init__(self, args, url: str):
        self.url, self.work, self.camera = url, Path(args.work), args.camera
        self.scene = json.loads(Path(args.scene).read_text())
        self.w, self.h = self.scene["size"]
        self.ref = np.load(self.scene["home_view"]).astype(np.float32) if self.scene.get("home_view") else None
        self.detector = make_detector(args.detector)
        self.small = detect_size(VideoInfo(self.w, self.h, 0.0, 0.0), self.detector.input_size)
        self.scale = np.array([self.w / self.small[0], self.h / self.small[1]] * 2)
        self.detector.detect(np.zeros((self.small[1], self.small[0], 3), np.uint8))  # the first look is slow
        self.day: Day | None = None
        self.conn: Connection | None = None
        self.date = ""
        self.behind = 0.0

    def run(self) -> None:
        tries = 0
        while True:
            say(state="connecting" if not tries else "lost")
            seen, why = self.connection()
            tries = 0 if seen else tries + 1
            if why:  # None: ended on purpose, at midnight or because its clock had drifted
                say(state="lost", why=why)
                time.sleep(WAITS[min(tries, len(WAITS) - 1)])

    def open_day(self) -> str:
        date, _ = clock_of(time.time())
        if self.day is None or date != self.date:
            self.date, self.day = date, Day(day_folder(self.work, self.camera, date, self.scene), self.scene, VIEW_THRESHOLD)
        return date

    def connection(self) -> tuple[bool, str | None]:
        """Watch until the connection ends; (were there pictures?, why it ended)."""
        date, s = clock_of(time.time())
        self.open_day()
        name = f"{self.day.folder.name}-{int(s) // 3600:02d}{int(s) // 60 % 60:02d}{int(s) % 60:02d}"
        conn = self.conn = Connection(self.url, self.small, self.day.folder / name, PART_S)
        seen, why, n, dropped = False, None, 0, 0
        said, fresh = 0.0, time.time()
        try:
            while True:
                got = conn.next(1.0)
                now = time.time()
                if got:
                    t, picture = got
                    today, s = clock_of(conn.start + t)
                    if today != date:
                        break  # midnight: the next day gets its own diary
                    if n % 3 == 0 or not seen:  # about 2 view checks a second
                        view = match(edges(picture), self.ref) if self.ref is not None else None
                    else:
                        view = None
                    rows = [[d.class_id, d.score, *(d.xyxy * self.scale)] for d in self.detector.detect(picture)]
                    self.day.feed(s, rows, view)
                    self.behind = time.time() - (conn.start + t)
                    seen, n = True, n + 1
                elif conn.ended:
                    why = conn.why()
                    break
                elif now - conn.newest > SILENT_S:
                    why = "The camera does not answer"
                    break
                self.take(conn.parts(), conn)
                if seen and now - said >= SAY_S:
                    said = now
                    say(state="watching", behind=round(self.behind, 1), dropped=conn.dropped - dropped, video=self.room())
                    dropped = conn.dropped
                if seen and now - fresh >= REFRESH_S:
                    publish(self.day, self.scene, date)
                    fresh = time.time()
                if conn.drifted():
                    break
        finally:
            self.finish()
        return seen, why

    def finish(self) -> None:
        """The connection is over: its last video file, the end of the stretch, the diary."""
        conn, self.conn = self.conn, None
        if conn is None:
            return
        conn.close()
        self.take(conn.last_parts(), conn)
        for left in self.day.folder.glob("*.mkv"):  # cut off before it could be finished
            if left.stat().st_size == 0:
                left.unlink()
        self.day.cut()
        publish(self.day, self.scene, self.date)

    def room(self) -> bool:
        return shutil.disk_usage(self.work).free > LEAST_FREE

    def take(self, parts: list, conn: Connection) -> None:
        for path, a, b in parts:
            keep = conn.start is not None and self.room()
            if conn.start is not None:
                self.day.video(path, clock_of(conn.start + a)[1], clock_of(conn.start + a)[1] + b - a, keep)
            if not keep:
                path.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--camera", required=True, type=int)
    ap.add_argument("--detector", required=True)
    args = ap.parse_args()
    url = sys.stdin.readline().strip()
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(0))
    os.umask(0o077)  # no other account on the laptop can look at the video
    try:
        Watch(args, url).run()
    except BrokenPipeError:  # the app is gone
        sys.stdout = None
    return 0


if __name__ == "__main__":
    assert FPS == 5.0  # the speed the whole job was tuned at
    sys.exit(main())
