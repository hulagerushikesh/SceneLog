"""The SceneLog app: one address on this laptop with the diary, alerts and cameras.

A small web server from Python's own library over the one memory file
(``scenelog.store``). It listens on this laptop only. Three checks keep other
web pages out: requests must be addressed to this laptop by name (so an
outside site cannot point its own name here), a request the browser marks as
coming from another site is refused, and anything that changes the diary must
carry a header that only the app's own page sends.

There are two ways to open it. Without a login (how the app starts today), the
page opens straight away, but only with the key in the address SceneLog itself
opens: a new one each time, so another program or another account on this Mac
cannot just ask. With ``login=True`` everyone signs in (``scenelog.access``),
and what each person opens or changes is written in a list. Old video and lines
are deleted after the days that were chosen (``scenelog.keep``).

Pictures and clips are made when first asked for, with heads blurred, and
kept in a folder next to the memory file.
"""
from __future__ import annotations

import csv
import datetime as dt
import fcntl
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import access
from .access import Door
from .keep import Cleaner, Folders, checked, chosen, due, forget_camera, says
from .looks import colour_of
from .moments import AFTER_S, BEFORE_S, FRESH_S, began, cut, film, from_start, joined, span_of
from .names import Namer
from .runner import Runner, already_read
from .search import find
from .setup import SAME_TIME, UNREADABLE, VIDEO, SetupProblem, about, as_kept, at_once, facts_of, picture, pick, plain, scene_from, start_of, trouble_with, videos
from .store import Store, source_at
from .stream import address, one_picture
from .watcher import Watcher
from .which import follow

PAGE = Path(__file__).with_name("app_page.html")
HOSTS = {"localhost", "127.0.0.1", "[::1]"}
MEDIA = re.compile(r"^/media/(\d+)/(start|end)\.(jpg|near\.jpg|mp4)$")
SHOWN = re.compile(r"([0-9]{1,15})-(start|end)")  # a moment named in the address of a clip that shows several
MOST_SHOWN, MOST_NAMED = 4, 50
MAX_BODY = 64 * 1024
ROOM_LEFT = 2_000_000_000  # bytes of disk a new video must leave free
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; media-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"


class Problem(Exception):
    def __init__(self, status: int, text: str):
        super().__init__(text)
        self.status = status


class Pictures:
    """Makes and keeps the picture and clip of a diary line. One at a time: decoding is heavy.

    Heads are blurred for every sighting of a person saved near that moment, also the unsure ones,
    and for everyone a fresh, enlarged search of the picture itself finds."""

    BLUR = "3"  # raised when blurring gets better, so pictures made before are made again
    MARKS = 2  # raised when the marks around vehicles get better, so marked clips are made again
    CUT = 1  # raised when the moment in a clip or picture is found better: older ones are made again when asked for, while their video is there
    LOOK_S = 0.2  # in a clip, a fresh search this often: as often as a video is read

    def __init__(self, folder: Path, detector_path: str | None = None):
        self.folder, self.detector_path = Path(folder), detector_path
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()  # also held while old video is deleted
        self._saved: tuple[str, object] = ("", None)
        self._detector = None
        self.on_screen: dict[str, tuple[Path, dict]] = {}  # the clips opened last, by the name the page gave each opening
        mark = self.folder / "blur.txt"
        if not mark.exists() or mark.read_text() != self.BLUR:
            for p in [*self.folder.glob("*.jpg"), *self.folder.glob("*.mp4")]:
                p.unlink()
            mark.write_text(self.BLUR)

    def _people(self, dets_path: str | None):
        """A function (picture, time) -> boxes of people to blur."""
        import cv2

        from .redact import boxes_from_detector, boxes_from_sightings
        from .tracking import Detections, make_detector

        if not dets_path:
            raise Problem(404, "This video has no saved people boxes, so heads cannot be blurred")
        if self._saved[0] != dets_path:
            self._saved = (dets_path, Detections.load(dets_path))
        if self._detector is None and self.detector_path and Path(self.detector_path).exists():
            self._detector = make_detector(self.detector_path)
        dets = self._saved[1]
        last: list = [None, []]  # when the picture itself was last searched, and who was found

        def people(frame_bgr, t: float) -> list:
            if self._detector and (last[0] is None or abs(t - last[0]) >= self.LOOK_S - 0.01):
                last[:] = [t, boxes_from_detector(self._detector, cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))]
            return boxes_from_sightings(dets, t) + last[1]

        return people

    def get(self, where, kind: str, opening: str = "") -> tuple[bytes, dict]:
        """The picture or clip of a moment, and the moment. ``where`` is asked once it is our turn,
        so a video deleted meanwhile is no longer shown. The moment's ``as_asked`` is False when the clip
        does not mark just what was asked for: an older one, kept after its video went. ``older`` is there when it was
        cut by an older rule, so that where it begins is not known.

        ``opening``: the page's name for one opening of a clip. The same name always gives the same clip: a live
        diary is written anew all the time, and what is saved has to be what was on the screen."""
        try:
            if known := self.on_screen.get(opening):
                return known[0].read_bytes(), known[1]
        except FileNotFoundError:
            raise Problem(404, "This clip is no longer kept") from None
        with self.lock:
            m = where()
            if m is None:
                raise Problem(404, "No video is kept for this line")
            path = self._make(m, kind)
            if opening:
                path, m = self.on_screen.setdefault(opening, (path, m))
                for old in list(self.on_screen)[:-50]:
                    del self.on_screen[old]
            return path.read_bytes(), m

    def _make(self, m: dict, kind: str) -> Path:
        import cv2

        from .media import CLIP_FPS, near_path

        # named by what is shown, not by the line's number, which can change on a re-run
        box = "-".join(str(int(v)) for v in m["box"])
        clip, marks = kind == "mp4", m.get("marks") if kind == "mp4" else None
        there = Path(m["video"]).exists()
        name = lambda b: self.folder / f"{Path(m['video']).stem}_{int(m['t'] * 100)}_{b}--{self.CUT}.{'mp4' if clip else 'jpg'}"  # noqa: E731 - keep.py deletes by this pattern

        def marked(marks: list[dict]) -> Path:  # digits only, for the same reason
            shown = [self.MARKS, *([round(x["t"], 2), *map(int, x["box"]), x["number"]] for x in marks)]
            return name(f"{box}-{int(hashlib.sha256(json.dumps(shown).encode()).hexdigest()[:12], 16)}")

        if marks:
            path = marked(marks)
        elif clip and 0 < cv2.VideoCapture(m["video"]).get(cv2.CAP_PROP_FPS) < CLIP_FPS - 0.5:  # clips of so slow a video once ran too fast: none of those is used
            path = name(f"{box}-{CLIP_FPS}")
        else:
            path = name(box)
        before = lambda p: p.with_name(p.name.replace(f"--{self.CUT}.", "."))  # noqa: E731 - the same, made by an older rule
        fits = near_path if kind == "near.jpg" else lambda p: p
        if clip and not there and not path.exists() and not before(path).exists():  # an older clip of this moment is better than none, but not one whose corners may be on another vehicle
            kept = [marked([m | {"number": ""}]), name(f"{box}-{CLIP_FPS}"), name(box)]
            path, m["as_asked"] = next((p for p in kept if p.exists() or before(p).exists()), path), False
        want, old = fits(path), fits(before(path))
        if want.exists():
            return want
        try:
            if not there:
                raise Problem(404, "The video file is no longer where it was")
            self._write(m, path, clip, marks)
        except Exception:
            if not old.exists():
                raise
            m["older"] = True  # one that cannot be made again is better than none
            return old
        for p in (before(path), near_path(before(path))):
            if p not in [shown for shown, _ in self.on_screen.values()]:
                p.unlink(missing_ok=True)
        return want

    def _write(self, m: dict, path: Path, clip: bool, marks: list[dict] | None) -> None:
        """Make the clip, or the picture and its close-up, from the video."""
        import cv2

        from .media import write_clip, write_thumb

        people = self._people(m["dets"])
        cap = cv2.VideoCapture(m["video"])
        size = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        try:
            if not clip:
                if not write_thumb(cap, m["t"], m["box"], people, path):
                    raise Problem(404, "This moment cannot be read from the video")
            else:
                part = path.with_name(path.stem + ".part.mp4")
                write_clip(cap, cap.get(cv2.CAP_PROP_FPS) or 30.0, m["t"] - BEFORE_S, m["t"] + AFTER_S,
                           people, m["shapes"], part, [(follow(self._saved[1], x["t"], x["box"], size), x["number"]) for x in marks or []])
                part.replace(path)
        finally:
            cap.release()


def clip_moment(store: Store, entry_id: int, end: bool, named: str = "") -> dict | None:
    """The moment whose clip is asked for, with ``marks``: the vehicles to show in it, each {t, box, number}.

    ``named``: the moments this clip stands for, as "80-start,81-start". Whatever is not a moment of the same
    camera and video inside this clip, or was removed, is left out (``as_asked`` is False then). The rest gets
    numbers by time, then by line, so the same moments always make the same clip. A person is never marked."""
    m = store.moment(entry_id, end)
    if m is None:
        return None
    asked = {(int(n[1]), n[2] == "end") for part in named.split(",")[:MOST_NAMED] if (n := SHOWN.fullmatch(part))}
    found = {(i, last): store.moment(i, last) for i, last in asked}
    here = [(x["t"], i, x) for (i, _), x in found.items() if x and x["video"] == m["video"] and x["camera"] == m["camera"]
            and not x["removed"] and not x["person"] and m["t"] - BEFORE_S <= x["t"] <= m["t"] + AFTER_S]
    lines: dict[int, dict] = {}  # one mark for each line, also when it both comes and goes in this clip
    for _, i, x in sorted(here, key=lambda h: h[:2]):
        lines.setdefault(i, x)
    shown = list(lines.values())[:MOST_SHOWN] or [m]
    marks = [x | {"number": str(i) if len(shown) > 1 else ""} for i, x in enumerate(shown, 1)]
    return m | {"as_asked": len(lines) == len({i for i, _ in asked}), "marks": [{k: x[k] for k in ("t", "box", "number")} for x in marks if not x["person"]]}


def clip_start(m: dict) -> float:
    """The second of the day of the first picture in the clip of moment ``m`` (``write_clip`` starts no earlier than the video)."""
    return m["s"] - min(m["t"], BEFORE_S)


def is_live(store: Store, camera: str, date: str) -> bool:
    """The day is still going on, and the camera is being watched."""
    return date == time.strftime("%Y-%m-%d") and any(c["watching"] and c["camera"] == camera for c in store.live())


def clips_of(e: dict, sources: list[dict]) -> dict:
    """(line, end or not) -> when the clip of that moment begins and ends, where there is one (as in ``Store.moment``)."""
    out = {}
    for end, field, box in ((False, "start_s", "box"), (True, "end_s", "end_box")):
        s = e["original"].get(field, e[field])  # a clip shows the time SceneLog wrote
        src = None if s is None or not e["detail"].get(box) else source_at(sources, s, None if end else e["detail"].get("clip"))
        if src and src.get("dets"):
            out[e["id"], end] = span_of(s, src)
    return out


def missed_some(places: list[dict], entries: list[dict]) -> bool:
    """Whether our own check of missed stops and departures says something about this day: it was on vehicles, in areas."""
    there = [e["what"] for e in entries if e["kind"] != "crossing" and not e["removed"]]
    return (any(p["type"] == "area" and "vehicle" in p.get("look_for", ["vehicle"]) for p in places)
            and (not there or any(w != "person" for w in there)))


def day(store: Store, camera: str, date: str) -> dict:
    """Everything the page needs for one camera and day."""
    recs = store.recordings(camera, date)
    alerts = store.alerts(camera, date)
    by_entry: dict[int, list] = {}
    for a in (a for a in alerts if not a["hidden"]):
        by_entry.setdefault(a["entry_id"], []).append(a["name"])
    entries, clips, runs = [], {}, {r["id"]: r for r in recs}
    first, last = min((r["start_s"] for r in recs), default=0), max((r["end_s"] for r in recs), default=0)
    for e in store.diary(camera, date, with_removed=True):
        rec = runs[e["recording_id"]]
        clips |= clips_of(e, rec["sources"])
        source = next((s for r in recs for s in r["sources"] if s["start_s"] <= e["start_s"] <= s["end_s"] + 1), None)
        begin = began(rec, e["start_s"])
        entries.append({k: e[k] for k in ("id", "place", "kind", "what", "direction", "start_s", "end_s", "arrival_seen",
                                          "leaving_seen", "by_person", "corrected_by", "original", "removed", "recording_id")}
                       | {"by": e["corrected_by"] or e["detail"].get("added_by"), "word": e["detail"].get("dir_word"),
                          "sort": (e["detail"].get("look") or {}).get("kind") if e["what"] != "person" else None,
                          "colour": colour_of(e["detail"].get("look")) if e["what"] != "person" else None, "alerts": by_entry.get(e["id"], []),
                          "from_start": from_start(e, begin), "began": begin, **cut(e, rec),
                          "all_day": e["start_s"] <= first + 15 and (rec["end_s"] if e["end_s"] is None else e["end_s"]) >= last - 15,
                          "picture": bool(source and source.get("video") and source.get("dets") and e["detail"].get("box"))})
    gone = {e["id"] for e in entries if e["removed"]}
    alerts = [a for a in alerts if a["entry_id"] not in gone]
    places = next((c["scene"].get("places", []) for c in store.cameras() if c["name"] == camera), [])
    live, newest = is_live(store, camera, date), max((s["end_s"] for r in recs for s in r["sources"]), default=0)
    return {"camera": camera, "date": date, "live": live, "entries": entries, "alerts": alerts, "joined": joined(alerts, entries),
            "film": film(entries, alerts, clips, newest - FRESH_S if live else None)
            | {"video": any(s.get("video") for r in recs for s in r["sources"]), "missed": missed_some(places, entries)},
            "places": [{"name": p["name"], "type": p["type"]} for p in places],
            "covered": [[s["start_s"], s["end_s"]] for r in recs for s in r["sources"]],
            "paused": [[s["start_s"] + max(0.0, a), s["start_s"] + b] for r in recs for s in r["sources"]
                       for a, b in s.get("paused", [])],
            "unseen": [[s["start_s"] + a, s["start_s"] + b] for r in recs for s in r["sources"] for a, b in s.get("unseen", [])]}


class Setup:
    """The folder new videos go in, and stills to draw on (heads blurred, like every other picture)."""

    def __init__(self, folder: Path, views: Path, stills: Path, detector_path: str | None, work: Path | None = None):
        self.work = work
        self.folder, self.views, self.stills, self.detector_path = Path(folder), Path(views), Path(stills), detector_path
        for d in (self.folder, self.views, self.stills):
            d.mkdir(parents=True, exist_ok=True)
        for p in self.folder.glob(".adding-*"):  # half a video, from when SceneLog was closed meanwhile
            p.unlink()
        self._detector = None
        self._lock = threading.Lock()
        self._live: tuple[str, str, object, Path] | None = None  # (number, address, picture, still) being drawn on

    def take(self, name: str, changed_ms: float, size: int, read) -> str:
        """Copy a video chosen on the page into the folder, and say under which name it is there.
        The file's own date goes along, so the same video chosen twice is kept once."""
        name = re.sub(r"[/\\:\x00-\x1f]", "-", name).lstrip(". ")[-120:]
        if Path(name).suffix.lower() not in VIDEO:
            raise Problem(400, "That is not a video SceneLog can read. Choose a file that ends in .mp4, .mov, .avi or .dav")
        if size <= 0:
            raise Problem(400, "That file is empty")
        stem, suffix, changed = Path(name).stem, Path(name).suffix, int(changed_ms) * 1_000_000
        for i in range(1, 1000):
            to = self.folder / (f"{stem} {i}{suffix}" if i > 1 else name)
            if not to.exists():
                break
            if to.stat().st_size == size and abs(to.stat().st_mtime_ns - changed) < 2_000_000_000:
                while size > 0 and (data := read(min(size, 1 << 20))):
                    size -= len(data)  # a browser that is not listened to until the end says the copying failed
                return as_kept(to).name  # it is here already
        if shutil.disk_usage(self.folder).free - size < ROOM_LEFT:
            raise Problem(507, f"There is not enough free space on this Mac. This video needs {(size + ROOM_LEFT) / 1e9:.0f} GB")
        part = self.folder / f".adding-{secrets.token_hex(8)}"
        try:
            with open(part, "wb") as f:
                left = size
                while left:
                    data = read(min(left, 1 << 20))
                    if not data:
                        raise Problem(400, "The video did not arrive in full. Choose it again")
                    f.write(data)
                    left -= len(data)
            os.utime(part, ns=(changed, changed))
            if trouble := trouble_with(part):
                raise Problem(400, trouble)
            try:
                picture(part, 0)
            except Exception as e:  # noqa: BLE001 - whatever the reason, it is of no use here
                raise Problem(400, UNREADABLE) from e
            os.replace(part, to)
        finally:
            part.unlink(missing_ok=True)
        return as_kept(to).name

    def _blurred_still(self, rgb, out: Path) -> None:
        import cv2

        from .media import blurred
        from .redact import boxes_from_detector
        from .tracking import make_detector

        if not self.detector_path or not Path(self.detector_path).exists():
            raise Problem(500, "The people finder is missing, so heads cannot be blurred")
        self._detector = self._detector or make_detector(self.detector_path, chip="cpu")
        bgr = blurred(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), boxes_from_detector(self._detector, rgb))
        cv2.imwrite(str(out), bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])

    def still(self, name: str, at_s: float) -> Path:
        path = pick(self.folder, name)
        out = self.stills / f"setup_{path.stem}_{path.stat().st_mtime_ns}_{int(at_s)}.jpg"
        with self._lock:
            if not out.exists():
                self._blurred_still(picture(path, at_s), out)
        return out

    def live_look(self, url: str) -> dict:
        """One picture from a camera to draw on. Its address stays here; the page gets a number for it."""
        rgb = one_picture(url)
        number = secrets.token_hex(8)
        out = self.stills / f"setup_live_{number}.jpg"
        with self._lock:
            self._blurred_still(rgb, out)
            self._live = (number, url, rgb, out)
        return {"live": number, "size": [rgb.shape[1], rgb.shape[0]]}

    def _looked(self, number) -> tuple[str, str, object, Path]:
        live = self._live
        if live is None or live[0] != number or not live[3].exists():
            raise SetupProblem("Ask the camera for its picture again")
        return live

    def live_still(self, number: str) -> Path:
        return self._looked(number)[3]

    def save_live(self, store: Store, body: dict) -> str:
        """Keep a live camera with its drawing and address, and start watching it."""
        _, url, rgb, _ = self._looked(body["live"])
        size = (rgb.shape[1], rgb.shape[0])
        scene = self._keep_drawing(store, body, scene_from(body, size), size, rgb)
        cam = store.camera(scene["camera"], scene)
        store.set_live(cam, url)
        for c in store.live():  # one at a time
            store.watch(c["camera_id"], c["camera_id"] == cam)
        return scene["camera"]

    def save(self, store: Store, body: dict) -> int:
        """Keep the camera with its drawing and home view, and put its videos in line to be read, the oldest first.
        ``more`` in ``body``: other videos of the same camera, each {video, started}. They share the drawing, each
        has a home view of its own (the light changes over a day), and nothing is kept unless all of them are in order."""
        path = pick(self.folder, body["video"])
        facts = facts_of(path)
        size = (facts.width, facts.height)
        scene, started = scene_from(body, size), start_of(body, facts)
        line = self._line(path, started, facts, body.get("more") or [])
        if body.get("existing"):
            self._new_hours(store, scene["camera"], line)
        scene = self._keep_drawing(store, body, scene, size, lambda: picture(path, float(body.get("at") or 0)))
        views = {path: scene["home_view"]}
        for _, p, seconds in line:
            before = already_read(store, self.work, str(p.resolve())) if self.work else None
            if before:  # the same home view, so what was seen in this video can be used again
                views[p] = before["scene"]["home_view"]
            elif p != path:
                try:
                    views[p] = self._home_view(scene["camera"], size, picture(p, min(60.0, seconds / 2)))
                except Exception as e:  # noqa: BLE001 - whatever the reason, it cannot be read
                    raise SetupProblem(f"{p.name}: {UNREADABLE}") from e
        scene["home_view"] = views[path]
        cam = store.camera(scene["camera"], scene)
        return [store.add_job(cam, scene | {"home_view": views[p]}, str(p.resolve()), t.isoformat(sep=" ")) for t, p, _ in line][0]

    def _line(self, path: Path, started: dt.datetime, facts, more: list[dict]) -> list[tuple[dt.datetime, Path, float]]:
        """(when it was filmed, where it is, seconds) of every video, the oldest first; they must be able to come from one camera."""
        line = {path: (started, path, facts.duration_s)}
        if facts.trouble:
            raise SetupProblem(facts.trouble)
        for m in more:
            p = pick(self.folder, m["video"])
            if p in line:  # chosen twice
                continue
            try:
                f = facts_of(p)
            except Exception as e:  # noqa: BLE001 - whatever the reason, it cannot be read
                raise SetupProblem(f"{p.name}: {UNREADABLE}") from e
            if f.trouble:
                raise SetupProblem(f"{p.name}: {f.trouble}")
            if (f.width, f.height) != (facts.width, facts.height):
                raise SetupProblem(f"{p.name} has another picture size. Add it by itself")
            try:
                line[p] = (start_of(m, f), p, f.duration_s)
            except SetupProblem as e:
                raise SetupProblem(f"{p.name} does not say when it was filmed. Add it by itself") from e
        out = sorted(line.values())
        if any(at_once((a[0], a[2]), (b[0], b[2])) for a, b in combinations(out, 2)):
            raise SetupProblem(SAME_TIME)
        return out

    def _new_hours(self, store: Store, name: str, line: list[tuple[dt.datetime, Path, float]]) -> None:
        """Another video of hours this camera already has, read or in line, would write them down twice.
        The same video again is fine: its drawing or its time was changed."""
        name = next((c["name"] for c in store.cameras() if c["name"].lower() == name.lower()), name)
        mine, labels = {str(p.resolve()) for _, p, _ in line}, tuple(f".phone.{p.stem}" for _, p, _ in line)
        there = []
        for r in store.db.execute("SELECT r.date, r.sources FROM recordings r JOIN cameras c ON c.id = r.camera_id WHERE c.name = ?", (name,)):
            sources = [s for s in json.loads(r["sources"]) if isinstance(s, dict)]
            for s in sources:  # its video may be deleted by now: then only its name tells, and a file among others cannot be written anew
                if s["video"] not in mine if s.get("video") else len(sources) > 1 or not s.get("name", "").endswith(labels):
                    there.append((dt.datetime.fromisoformat(r["date"]) + dt.timedelta(seconds=s["start_s"]), s["end_s"] - s["start_s"]))
        for j in store.jobs():
            if j["camera"] == name and j["state"] in ("waiting", "running", "resting", "paused") and j["video"] not in mine:
                try:
                    there.append((dt.datetime.fromisoformat(j["started"]), facts_of(Path(j["video"])).duration_s))
                except Exception:  # noqa: BLE001 - it cannot be read either; its own line says so
                    continue
        for t, p, seconds in line:
            if was := next((w for w in there if at_once((t, seconds), w)), None):
                raise SetupProblem(f"{name} already has video from {hours(*was)}, so {p.name} cannot be added to it. "
                                   "Check the day and time, or choose another camera")

    def spare(self, store: Store) -> set[Path]:
        """SceneLog's own copies that no reading and no recording uses. The files themselves are compared, and their names
        as a Mac sees them; what cannot be looked at counts as used."""
        kept = {j["video"] for j in store.jobs()}
        for r in store.db.execute("SELECT sources FROM recordings"):
            kept |= {s["video"] for s in json.loads(r["sources"]) if isinstance(s, dict) and s.get("video")}
        files, names = set(), {plain(Path(v).name) for v in kept}
        for v in kept:
            try:
                files.add((os.stat(v).st_dev, os.stat(v).st_ino))
            except FileNotFoundError:
                continue  # deleted by now
            except OSError:
                return set()
        return {p for p in self.folder.iterdir() if p.is_file() and not p.is_symlink() and plain(p.name) not in names
                and (p.stat().st_dev, p.stat().st_ino) not in files}

    def remove(self, store: Store, name: str) -> None:
        """Delete a copy that is used by nothing. Only files directly in SceneLog's own folder can be named."""
        path = pick(self.folder, name)
        if path not in self.spare(store):
            raise SetupProblem("A diary or a video in line uses this copy, so it stays. To delete it, remove its camera in Settings")
        path.unlink()

    def example(self, store: Store, folder: Path) -> int:
        """The video that comes with the app, with its drawing, put in line to be read like any other."""
        d = json.loads((folder / "example.json").read_text())
        src = folder / d["video"]
        with open(src, "rb") as f:
            d["video"] = self.take(src.name, src.stat().st_mtime * 1000, src.stat().st_size, f.read)
        return self.save(store, d)

    def _keep_drawing(self, store: Store, body: dict, scene: dict, size: tuple[int, int], still) -> dict:
        """The scene under the camera's own name, with the alerts this screen does not offer and its home view."""
        cams = {c["name"].lower(): c for c in store.cameras()}
        old = cams.get(scene["camera"].lower())
        if old:
            if not body.get("existing"):
                raise SetupProblem("There is already a camera with this name. Choose it from the list, or use another name")
            scene["camera"] = old["name"]
            places = {p["name"] for p in scene["places"]}  # alerts the drawing screen does not offer are kept
            scene["rules"] += [r for r in old["scene"].get("rules", [])
                               if r["type"] not in ("stay_longer", "closed") and r.get("place") in places]
        scene["home_view"] = self._home_view(scene["camera"], size, still() if callable(still) else still)
        return scene

    def _home_view(self, camera: str, size: tuple[int, int], still) -> str:
        """Keep what the camera looks at in ``still``, to notice when it looks elsewhere."""
        import numpy as np
        from PIL import Image

        from .tracking import VideoInfo, detect_size
        from .view import edges

        small = detect_size(VideoInfo(*size, 0.0, 0.0), 640)  # what a run looks at
        view = self.views / f"{re.sub(r'[^a-z0-9]+', '-', camera.lower()).strip('-') or 'camera'}-{time.time_ns()}.npy"
        np.save(view, edges(np.asarray(Image.fromarray(still).resize(small, Image.BILINEAR))))
        return str(view.resolve())

    def show_folder(self) -> None:
        if sys.platform != "darwin":
            raise Problem(501, f"Open this folder yourself: {self.folder.resolve()}")
        subprocess.run(["open", str(self.folder.resolve())], check=False)


def clock(s: float | None) -> str:
    return "" if s is None else f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"


def time_word(date: str, s: float) -> str:
    """2026-12-24-3-40-53-pm; a recording that runs past midnight has its later moments on the next day."""
    t = dt.datetime.fromisoformat(date) + dt.timedelta(seconds=int(s))
    return f"{t:%Y-%m-%d}-{t.hour % 12 or 12}-{t:%M-%S}-{'am' if t.hour < 12 else 'pm'}"


def hours(start: dt.datetime, seconds: float) -> str:
    """9:00 am to 10:00 am on 20 December 2026, for people."""
    end = start + dt.timedelta(seconds=seconds)
    hour, day = (lambda t: f"{t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"), (lambda t: f"{t.day} {t:%B %Y}")
    return f"{hour(start)}{'' if start.date() == end.date() else f' on {day(start)}'} to {hour(end)} on {day(end)}"


def file_name(kind: str, *words: str) -> dict:
    """The header that makes a browser save a file, under a name that is safe on any computer."""
    name = "-".join(w for w in (re.sub(r"[^A-Za-z0-9]+", "-", w).strip("-")[:60] for w in words) if w)
    return {"Content-Disposition": f'attachment; filename="scenelog-{name}.{kind}"'}


def spreadsheet(store: Store, camera: str, date: str) -> bytes:
    """The day's diary as a spreadsheet, corrections applied."""
    def safe(v):  # a name starting like a formula must stay text in Excel
        return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
    seen = {1: "yes", 0: "no", None: ""}
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["date", "camera", "place", "what", "colour", "event", "direction", "from", "until", "minutes", "arrival seen",
                "leaving seen", "alerts", "changed by a person", "SceneLog wrote from", "SceneLog wrote until", "alert number"])
    d = day(store, camera, date)
    number = {i: n for n, j in enumerate((j for j in d["joined"] if not j["hidden"]), 1) for i in j["alerts"]}  # of the alerts as the page shows them
    numbers: dict[int, list] = {}
    for a in (a for a in d["alerts"] if a["id"] in number):  # in the order of the names
        numbers.setdefault(a["entry_id"], []).append(str(number[a["id"]]))
    for e in (e for e in d["entries"] if not e["removed"]):
        cross = e["kind"] == "crossing"
        minutes = "" if cross or e["end_s"] is None else round((e["end_s"] - e["start_s"]) / 60, 1)
        w.writerow([safe(v) for v in (
            date, camera, e["place"], e["sort"] or e["what"] or "vehicle", e["colour"] or "", e["kind"], e["direction"] or "", clock(e["start_s"]),
            "" if cross else clock(e["end_s"]), minutes, seen[e["arrival_seen"]], seen[e["leaving_seen"]],
            "; ".join(e["alerts"]), "added" if e["by_person"] else "corrected" if e["corrected_by"] else "",
            clock(e["original"].get("start_s")), clock(e["original"].get("end_s")), "; ".join(numbers.get(e["id"], [])))])
    return b"\xef\xbb\xbf" + f.getvalue().encode()  # the mark makes Excel read names in any script


def _time(v) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v < 2 * 86400:
        raise Problem(400, "Type a time as hours, minutes and seconds, like 11:30:05")
    return float(v)


def fix(store: Store, entry_id: int, changes: dict, who: str) -> dict:
    """A person's correction of one line; SceneLog's own version stays beside it."""
    e = next((e for e in store.diary(with_removed=True) if e["id"] == entry_id), None)
    if e is None:
        raise Problem(404, "That line is no longer in the diary; reload the page")
    ok = {}
    for k, v in changes.items():
        if k in ("start_s", "end_s"):
            ok[k] = _time(v)
        elif k == "direction" and v in ("in", "out") and e["kind"] == "crossing":
            ok[k] = v
        elif k == "removed" and isinstance(v, bool):
            ok[k] = v
        else:
            raise Problem(400, "That cannot be changed on this line")
    end = ok.get("end_s", e["end_s"])
    if end is not None and end < ok.get("start_s", e["start_s"]):
        raise Problem(400, "The end is before the start")
    for k, v in ok.items():
        store.correct(entry_id, k, v, who)
    return e


def add(store: Store, d: dict, who: str) -> int:
    """A line SceneLog missed, written by a person."""
    start = _time(d["start_s"])
    end = _time(d["end_s"]) if d.get("end_s") is not None else None
    if end is not None and end < start:
        raise Problem(400, "The end is before the start")
    place = next((p for c in store.cameras() if c["name"] == d["camera"] for p in c["scene"].get("places", [])
                  if p["name"] == d["place"]), None)
    rec = next((r for r in store.recordings(d["camera"], d["date"]) if r["start_s"] <= start <= r["end_s"]), None)
    if place is None or rec is None:
        raise Problem(400, "There is no video of that place at that time")
    line = place["type"] == "line"
    if line and d.get("direction") not in ("in", "out"):
        raise Problem(400, "Say whether it went in or out")
    return store.add_by_hand(rec["id"], who, place["name"], "crossing" if line else "visit", start,
                             what="person" if d.get("what") == "person" else "vehicle",
                             direction=d["direction"] if line else None, end_s=None if line else end)


OPEN = {"/", "/api/me", "/api/first", "/api/sign-in"}  # what works before signing in
MANAGER = {"/setup/still.jpg", "/api/videos", "/api/setup", "/api/job", "/api/mute", "/api/open-folder", "/api/privacy", "/api/keep",
           "/api/people", "/api/people/remove", "/api/notice", "/api/live/look", "/api/live/do", "/api/add-video", "/api/remove-video",
           "/api/camera/remove", "/api/example"}
WITH_LOGIN = {"/api/first", "/api/sign-in", "/api/sign-out", "/api/password", "/api/people", "/api/people/remove"}
YOU = {"name": "You", "manager": True}  # whoever has SceneLog open, when there is no login
BY_ITSELF = {"/api/jobs", "/api/live"}  # what the page asks for without anyone touching it


def newest_day(store: Store, camera: dict) -> dict:
    """The camera's newest day in short: what was watched, what was seen, and a line whose picture can stand for the camera."""
    if not camera["days"]:
        return {"picture": None, "newest": None}
    d = day(store, camera["name"], max(d["date"] for d in camera["days"]))
    entries = [e for e in d["entries"] if not e["removed"]]
    return {"picture": next((e["id"] for e in entries if e["picture"]), None),
            "newest": {"date": d["date"], "covered": d["covered"], "clips": len(d["film"]["clips"]), "alerts": d["film"]["counts"]["alerts"], "entries": [
                {k: e[k] for k in ("kind", "what", "sort", "colour", "direction", "word", "place", "start_s", "end_s", "arrival_seen", "leaving_seen")}
                | {"alert": len(e["alerts"])} for e in entries]}}


def notice_of(d: dict) -> dict:
    """What the wall notice says about this place; the days come from the chosen settings."""
    text = {k: " ".join(str(d.get(k) or "").split())[:120] for k in ("who", "contact")}
    if not all(text.values()):
        raise Problem(400, "Say who runs the camera and whom to contact")
    why = [w for w in ("security", "vehicles") if w in (d.get("why") or [])]
    if not why:
        raise Problem(400, "Choose why the camera records")
    return text | {"why": why}


def line_about(e: dict) -> str:
    return f"{e['camera']}, {e['date']}, {e['place']} at {clock(e['start_s'])}"


def make_handler(store_path: Path, pictures: Pictures, setup: Setup, runner: Runner | None, door: Door, cleaner: Cleaner,
                 watcher: Watcher | None = None, key: str | None = None, example: Path | None = None):
    """``key``: there is no login, and whoever brings this key is in. ``example``: a folder with a video to try."""
    def note(*args, **more):  # a list of who opened what says nothing when nobody signs in
        if key is None:
            access.note(*args, **more)

    def has_example(store: Store) -> bool:
        return bool(example and (example / "example.json").exists()
                    and not any(c["name"] == json.loads((example / "example.json").read_text())["camera"] for c in store.cameras()))

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "SceneLog", ""

        def log_message(self, *args):
            pass

        def _send(self, status: int, body: bytes, kind: str, extra: dict | None = None):
            self.send_response(status)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                         "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin", "Referrer-Policy": "no-referrer",
                         "Content-Security-Policy": CSP, **(extra or {})}.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, obj, status: int = 200, extra: dict | None = None):
            self._send(status, json.dumps(obj).encode(), "application/json", extra)

        # A browser sends cookies for "localhost" to every port, so the name holds ours.
        def _cookie(self) -> str:
            return f"scenelog_{self.server.server_port}"

        def _token(self) -> str | None:
            """Read by hand: Python's own reader gives up on the whole line when another
            program on this laptop has left an odd cookie in it."""
            pairs = (c.strip().partition("=") for c in self.headers.get("Cookie", "").split(";"))
            return next((v for k, _, v in pairs if k == self._cookie()), None)

        def _is_key(self, given: str | None) -> bool:
            return key is not None and hmac.compare_digest((given or "").encode(), key.encode())

        def _signed_in(self, name: str, token: str):
            self._json({"name": name}, extra={"Set-Cookie": f"{self._cookie()}={token}; Path=/; HttpOnly; SameSite=Strict"})

        def _answer(self, work):
            store = None
            try:
                host = self.headers.get("Host", "")
                if (host.rsplit(":", 1)[0] if not host.endswith("]") else host) not in HOSTS:
                    raise Problem(403, "SceneLog answers only on this laptop")
                if self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin"):
                    raise Problem(403, "Another web page asked for this")
                store = Store(store_path)
                path = urlsplit(self.path).path
                # the page asks for the progress of reading by itself, which must not keep it open for hours
                if key is None:
                    self.person = door.who(store, self._token(), by_itself=path in BY_ITSELF)
                else:
                    self.person = YOU if self._is_key(self._token()) else None
                    if path in WITH_LOGIN:
                        raise Problem(404, "There is no such page")
                if path not in OPEN and self.person is None:
                    raise Problem(401, "Sign in first" if key is None else "Open SceneLog from its icon")
                if path in MANAGER and not self.person["manager"]:
                    raise Problem(403, "Only a manager can do that")
                work(store)
            except Problem as e:
                self._json({"error": str(e)}, e.status)
            except (KeyError, TypeError):  # nothing the page itself sends
                self._json({"error": "SceneLog did not understand that. Reload the page and try again"}, 400)
            except ValueError as e:
                self._json({"error": str(e)}, 400)
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                if store:
                    store.close()

        def do_GET(self):
            self._answer(self._get)

        do_HEAD = do_GET

        def do_POST(self):
            self._answer(self._post)

        def _get(self, store: Store):
            url = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path == "/" and self._is_key(q.get("key")):  # kept in a cookie, and out of the address bar
                return self._send(303, b"", "text/plain", {"Location": "/", "Set-Cookie": f"{self._cookie()}={key}; Path=/; HttpOnly; SameSite=Strict"})
            if url.path == "/":
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/me":
                p = self.person
                return self._json({"login": key is None, "first": key is None and not access.anyone(store), "name": p and p["name"],
                                   "manager": bool(p and p["manager"]), "example": bool(p) and has_example(store)})
            if url.path == "/api/privacy":
                keep = chosen(store)
                return self._json({"people": access.people(store), "keep": keep, "trouble": cleaner.trouble, "notice": store.setting("notice"),
                                   "opened": access.opened(store, int(q["before"]) if "before" in q else None)})
            if url.path == "/api/cameras":
                return self._json([{"name": c["name"], "days": c["days"], **newest_day(store, c), "places": [
                    {"name": p["name"], "type": p["type"]} for p in c["scene"].get("places", [])],
                    "rules": [r["name"] for r in c["scene"].get("rules", [])],
                    "drawing": {k: c["scene"].get(k) for k in ("size", "places", "rules")}} for c in store.cameras()])
            if url.path == "/api/videos":
                spare = {p.name for p in setup.spare(store)}
                return self._json({"videos": [v | {"spare": v["name"] in spare} for v in videos(setup.folder)]})
            if url.path == "/setup/still.jpg":
                path = setup.live_still(q["live"]) if "live" in q else setup.still(q["video"], float(q.get("at", 0)))
                return self._bytes(path.read_bytes(), "image/jpeg")
            if url.path == "/api/live":
                return self._json([{"camera": c["camera"], "watching": c["watching"]}
                                   | {k: v for k, v in (watcher.state(c["camera_id"]) if watcher and c["watching"] else {}).items()
                                      if k in ("state", "since", "why", "behind", "dropped", "video")} for c in store.live()])
            if url.path == "/api/jobs":
                return self._json([{k: j[k] for k in ("id", "camera", "started", "state", "done", "parts", "part_s", "note")}
                                   | {"video": Path(j["video"]).name} for j in store.jobs()])
            if url.path == "/api/day":
                note(store, self.person["name"], "Opened the diary", f"{q['camera']}, {q['date']}")
                return self._json(day(store, q["camera"], q["date"]))
            if url.path == "/api/day.csv":
                note(store, self.person["name"], "Downloaded the spreadsheet", f"{q['camera']}, {q['date']}")
                return self._send(200, spreadsheet(store, q["camera"], q["date"]), "text/csv; charset=utf-8", file_name("csv", q["camera"], q["date"]))
            m = MEDIA.match(url.path)
            if m:
                i, end = int(m[1]), m[2] == "end"
                data, moment = pictures.get(lambda: clip_moment(store, i, end, q.get("show", "")) if m[3] == "mp4"
                                            else store.moment(i, end, near=m[3] == "near.jpg"), m[3], q.get("opening", "")[:40])
                if m[3] == "mp4" and self.command != "HEAD":  # HEAD only makes the clip ready: nothing is sent, so nobody watched it
                    note(store, self.person["name"], "Saved a clip" if "save" in q else "Played a clip", moment["about"])
                if m[3] != "mp4":
                    return self._bytes(data, "image/jpeg")
                # a saved clip is named by the time SceneLog wrote, which is what it shows
                right = moment.get("as_asked", True)  # an older clip, kept after its video went, may play at another speed: no start is given
                return self._bytes(data, "video/mp4", {"X-Marks": "as asked" if right else "other"}
                                   | ({"X-Starts": f"{clip_start(moment):.2f}"} if right and not moment.get("older") else {})
                                   | (file_name("mp4", moment["camera"], time_word(moment["date"], moment["s"])) if "save" in q else {}))
            raise Problem(404, "There is no such page")

        def _bytes(self, data: bytes, kind: str, extra: dict | None = None):
            """Not kept by the browser, so nothing is left behind after signing out."""
            want = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))  # browsers ask for video in parts
            if not want or int(want[1]) >= len(data):
                return self._send(200, data, kind, {"Accept-Ranges": "bytes", **(extra or {})})
            a, b = int(want[1]), min(int(want[2] or len(data) - 1), len(data) - 1)
            self._send(206, data[a:b + 1], kind, {"Accept-Ranges": "bytes", "Content-Range": f"bytes {a}-{b}/{len(data)}", **(extra or {})})

        def _post(self, store: Store):
            if self.headers.get("X-SceneLog") != "1":
                raise Problem(403, "Changes can only be made from the SceneLog page")
            size = int(self.headers.get("Content-Length") or 0)
            if self.path == "/api/add-video":  # the file itself, straight to disk; what is done with it is noted when it is set up
                self.close_connection = True
                name = setup.take(unquote(self.headers.get("X-Name", "")), float(self.headers.get("X-Changed") or 0), size, self.rfile.read)
                return self._json({"video": name, "about": about(setup.folder / name)})
            if size > MAX_BODY:
                raise Problem(413, "Too much text")
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/api/first":
                name = access.add_person(store, body["name"], body["password"], True, first=True)
                note(store, name, "Made the first login", again=True)
                return self._signed_in(name, door.let_in(access.person(store, name)))
            if self.path == "/api/sign-in":
                name, token = door.sign_in(store, body["name"], body["password"])
                note(store, name, "Signed in", again=True)
                return self._signed_in(name, token)
            me = self.person["name"]
            if self.path == "/api/sign-out":
                door.sign_out(self._token())
                note(store, me, "Signed out", again=True)
            elif self.path == "/api/password":
                if not access.matches(self.person, body["old"]):
                    raise Problem(400, "Your present password is not right")
                access.set_password(store, me, body["new"])
                note(store, me, "Changed their password", again=True)
                return self._signed_in(me, door.let_in(access.person(store, me)))  # other sign-ins of theirs end here
            elif self.path == "/api/people":
                name = access.add_person(store, body["name"], body["password"], bool(body.get("manager")))
                note(store, me, "Added a login", name + (", manager" if body.get("manager") else ""), again=True)
            elif self.path == "/api/people/remove":
                access.remove_person(store, body["name"])
                note(store, me, "Removed a login", body["name"], again=True)
            elif self.path == "/api/keep":
                return self._json(self._keep(store, me, body))
            elif self.path == "/api/notice":
                store.set_setting("notice", notice_of(body))
            elif self.path == "/api/click":
                ids = set(body["alerts"]) if "alerts" in body else {body["alert"]}
                marked = [a for a in store.alerts() if a["id"] in ids]
                if not ids or len(marked) < len(ids):  # all of a joined alert, or nothing
                    raise Problem(404, "That alert is no longer in the diary; reload the page")
                if len({a["camera"] for a in marked}) > 1:
                    raise Problem(400, "These alerts are not of one camera")
                store.click([a["id"] for a in marked], bool(body["useful"]), me)
                a, more = marked[0], len(marked) - 1
                note(store, me, f"Marked an alert {'useful' if body['useful'] else 'not useful'}",
                     f"{a['camera']}, {a['date']}, {a['name']} at {clock(a['s'])}{f' and {more} more' if more else ''}", again=True)
            elif self.path == "/api/find":  # changes nothing; what was typed is not written in the list of who did what
                return self._json(find(store, str(body["text"])[:200], body["camera"], body["date"]))
            elif self.path == "/api/mute":  # hide alerts like this one from now on, or show them again
                a = next((a for a in store.alerts() if a["id"] == body["alert"]), None)
                if a is None:
                    raise Problem(404, "That alert is no longer in the diary; reload the page")
                store.mute(a["camera"], a["like"], a["alike"], bool(body["hide"]), me)
                note(store, me, "Hid alerts of one kind" if body["hide"] else "Showed alerts of one kind again",
                     f"{a['camera']}: {a['alike']}", again=True)
            elif self.path == "/api/fix":
                e = fix(store, int(body["entry"]), body["changes"], me)
                note(store, me, "Removed a line" if body["changes"].get("removed") else "Corrected a line", line_about(e), again=True)
            elif self.path == "/api/add":
                add(store, body, me)
                note(store, me, "Added a line", line_about(body), again=True)
            elif self.path == "/api/undo":  # back to SceneLog's own version
                e = next((e for e in store.diary(with_removed=True) if e["id"] == int(body["entry"])), None)
                while store.undo(int(body["entry"])):
                    pass
                if e:
                    note(store, me, "Put back SceneLog's version", line_about(e), again=True)
            elif self.path == "/api/live/look":
                return self._json(setup.live_look(self._address(store, body)))
            elif self.path == "/api/live/do":
                self._live(store, me, body)
            elif self.path == "/api/remove-video":
                setup.remove(store, body["video"])
                note(store, me, "Deleted an unused copy of a video", body["video"], again=True)
            elif self.path == "/api/setup" and body.get("live"):
                camera = setup.save_live(store, body)
                note(store, me, "Set up a live camera", camera, again=True)
            elif self.path == "/api/setup":
                job = setup.save(store, body)
                more = len(body.get("more") or [])
                note(store, me, "Added a video", f"{body['camera']}, {body['video']}{f' and {more} more' if more else ''}", again=True)
                return self._json({"ok": True, "job": job})
            elif self.path == "/api/example":
                if not has_example(store):
                    raise Problem(404, "The example is not here, or it is already in SceneLog")
                return self._json({"ok": True, "job": setup.example(store, example)})
            elif self.path == "/api/camera/remove":
                with pictures.lock:  # so no picture is being made of a video while it is deleted
                    forget_camera(store, cleaner.folders, setup.views, body["camera"])
                note(store, me, "Removed a camera", body["camera"], again=True)
            elif self.path == "/api/job":
                return self._json(self._job(store, int(body["job"]), body["do"]))
            elif self.path == "/api/open-folder":
                setup.show_folder()
            else:
                raise Problem(404, "There is no such page")
            self._json({"ok": True})

        def _address(self, store: Store, body: dict) -> str:
            """What was typed, or the address already kept for a camera (it is never sent to the page)."""
            if not body.get("camera"):
                return address(body.get("address"), body.get("name"), body.get("password"))
            return self._live_camera(store, body["camera"])["address"]

        def _live_camera(self, store: Store, name: str) -> dict:
            cam = next((c for c in store.live() if c["camera"] == name), None)
            if cam is None:
                raise Problem(404, "SceneLog has no address for that camera")
            return cam

        def _live(self, store: Store, me: str, body: dict) -> None:
            cam, do = self._live_camera(store, body["camera"]), body["do"]
            if do == "start":
                if any(c["watching"] and c["camera_id"] != cam["camera_id"] for c in store.live()):
                    raise Problem(409, "SceneLog watches one live camera at a time. Stop the other one first")
                store.watch(cam["camera_id"], True)
                note(store, me, "Started watching", cam["camera"], again=True)
            elif do == "stop":
                store.watch(cam["camera_id"], False)
                note(store, me, "Stopped watching", cam["camera"], again=True)
            elif do == "forget" and not cam["watching"]:
                store.forget_live(cam["camera_id"])
                note(store, me, "Removed a camera's address", cam["camera"], again=True)
            else:
                raise Problem(409, "Stop watching first")

        def _keep(self, store: Store, me: str, body: dict) -> dict:
            """Choose how long things are kept. What would be deleted at once is said first, and needs a yes."""
            keep = checked(body["video_days"], body["line_days"])
            plan = says(due(store, keep, cleaner.folders))
            if (plan["recordings"] or plan["lines"]) and body.get("yes") != [plan["recordings"], plan["lines"]]:
                return {"ok": False, "would_delete": plan}
            store.set_setting("keep", keep)
            words = [f"{what} {'until deleted by hand' if d is None else f'{d} days'}"
                     for what, d in (("video", keep["video_days"]), ("diary", keep["line_days"]))]
            note(store, me, "Chose how long to keep", ", ".join(words), again=True)
            return {"ok": True, "deleted": cleaner.clean(store)}

        def _job(self, store: Store, job_id: int, do: str) -> dict:
            what = next((j for j in store.jobs() if j["id"] == job_id), None)
            if what is None or runner is None:
                raise Problem(404, "That video is no longer in line")
            state = what["state"]
            if do == "pause" and state in ("waiting", "running", "resting"):
                runner.pause(store, job_id)
            elif do == "carry on" and state in ("paused", "failed"):
                runner.carry_on(store, job_id)
            elif do == "remove" and state in ("paused", "failed"):
                runner.remove(store, job_id)
                note(store, self.person["name"], "Took a video out of the line", what["camera"] + ", " + Path(what["video"]).name, again=True)
            else:
                raise Problem(409, "That video has moved on meanwhile; look again")
            return {"ok": True}

    return Handler


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    helpers: tuple = ()  # what works in the background while the app is open
    only = None  # held while this memory file is in use
    page = ""

    def server_close(self):
        for h in self.helpers:
            h.close()
        super().server_close()
        if self.only:
            self.only.close()


def make_server(store_path: Path, port: int = 8780, detector: str | None = None,
                script: Path | None = None, live_script: Path | None = None, login: bool = True,
                example: Path | None = None, closer: Path | None = None, tell=None) -> AppServer:
    """``script`` reads videos (``scripts/phone_run.py``) and ``live_script`` watches a live camera
    (``scripts/live_camera.py``); without them the app only shows the diary. ``closer``
    is the detector that tells cars, trucks, buses and motorbikes apart. ``tell`` is called with
    each new alert of a live camera (``scenelog.tell``). The server's ``page`` is
    the address to open; without a login it holds the key."""
    store_path = Path(store_path)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    only = open(store_path.with_suffix(".lock"), "a+", opener=lambda p, how: os.open(p, how, 0o600))  # noqa: SIM115 - held until the app closes
    try:
        fcntl.flock(only, fcntl.LOCK_EX | fcntl.LOCK_NB)  # two apps must never read the same video
    except OSError:
        only.close()
        raise
    Store(store_path).close()  # made now if new, and refused now if from another version
    folders = Folders.beside(store_path)
    pictures = Pictures(folders.pictures, detector)
    setup = Setup(folders.videos, store_path.with_suffix(".views"), pictures.folder, detector, folders.work)
    runner = Runner(store_path, folders.work, script) if script else None
    watcher = Watcher(store_path, folders.work, live_script, detector, tell) if live_script and detector else None
    cleaner = Cleaner(store_path, folders, pictures.lock)
    namer = Namer(store_path, closer) if closer and Path(closer).exists() else None
    for d in (folders.videos, folders.pictures, folders.work, store_path.with_suffix(".views")):
        if d.exists():
            d.chmod(0o700)  # no other account on the laptop can look in
    key = None if login else secrets.token_urlsafe(24)
    server = AppServer(("127.0.0.1", port), make_handler(store_path, pictures, setup, runner, Door(), cleaner, watcher, key, example))
    server.only = only
    server.page = f"http://localhost:{server.server_port}/" + (f"?key={key}" if key else "")
    os.chmod(only.name, 0o600)
    only.truncate(0)
    only.write(server.page)  # so opening SceneLog twice shows the one that is open
    only.flush()
    server.helpers = tuple(h for h in (cleaner, runner, watcher, namer) if h)
    for h in server.helpers:  # only once the address is ours, so two apps never read the same video
        h.start()
    return server
