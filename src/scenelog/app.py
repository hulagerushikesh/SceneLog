"""The SceneLog app: one address on this laptop with the diary, alerts and cameras.

A small web server from Python's own library over the one memory file
(``scenelog.store``). It listens on this laptop only. Two checks keep other
web pages out: requests must be addressed to this laptop by name (so an
outside site cannot point its own name here), and anything that changes the
diary must carry a header that only the app's own page sends.

Pictures and clips are made when first asked for, with heads blurred, and
kept in a folder next to the memory file.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .setup import SetupProblem, facts_of, picture, pick, scene_from, start_of, videos
from .store import Store

PAGE = Path(__file__).with_name("app_page.html")
HOSTS = {"localhost", "127.0.0.1", "[::1]"}
MEDIA = re.compile(r"^/media/(\d+)/(start|end)\.(jpg|mp4)$")
MAX_BODY = 64 * 1024
CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; media-src 'self'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"


class Problem(Exception):
    def __init__(self, status: int, text: str):
        super().__init__(text)
        self.status = status


class Pictures:
    """Makes and keeps the picture and clip of a diary line. One at a time: decoding is heavy."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._tracks: tuple[str, list] = ("", [])

    def _people(self, dets_path: str | None) -> list:
        from .tracking import Detections, gate_tracker_config, track_detections

        if not dets_path:
            raise Problem(404, "This video has no saved people boxes, so heads cannot be blurred")
        if self._tracks[0] != dets_path:
            self._tracks = (dets_path, track_detections(Detections.load(dets_path), gate_tracker_config()))
        return self._tracks[1]

    def get(self, m: dict, kind: str) -> Path:
        import cv2

        from .media import AFTER_S, BEFORE_S, write_clip, write_thumb

        # named by what is shown, not by the line's number, which can change on a re-run
        box = "-".join(str(int(v)) for v in m["box"])
        path = self.folder / f"{Path(m['video']).stem}_{int(m['t'] * 100)}_{box}.{kind}"
        with self._lock:
            if path.exists():
                return path
            if not Path(m["video"]).exists():
                raise Problem(404, "The video file is no longer where it was")
            tracks = self._people(m["dets"])
            cap = cv2.VideoCapture(m["video"])
            try:
                if kind == "jpg":
                    if not write_thumb(cap, m["t"], m["box"], tracks, path):
                        raise Problem(404, "This moment cannot be read from the video")
                else:
                    part = path.with_name(path.stem + ".part.mp4")
                    write_clip(cap, cap.get(cv2.CAP_PROP_FPS) or 30.0, m["t"] - BEFORE_S, m["t"] + AFTER_S,
                               tracks, m["shapes"], part)
                    part.replace(path)
            finally:
                cap.release()
        return path


def day(store: Store, camera: str, date: str) -> dict:
    """Everything the page needs for one camera and day."""
    recs = store.recordings(camera, date)
    alerts = store.alerts(camera, date)
    by_entry: dict[int, list] = {}
    for a in alerts:
        by_entry.setdefault(a["entry_id"], []).append(a["name"])
    entries = []
    for e in store.diary(camera, date):
        source = next((s for r in recs for s in r["sources"] if s["start_s"] <= e["start_s"] <= s["end_s"] + 1), None)
        first = min((r["start_s"] for r in recs if r["id"] == e["recording_id"]), default=0)
        entries.append({k: e[k] for k in ("id", "place", "kind", "what", "direction", "start_s", "end_s", "arrival_seen",
                                          "leaving_seen", "by_person", "corrected_by", "original")}
                       | {"word": e["detail"].get("dir_word"), "alerts": by_entry.get(e["id"], []),
                          "from_start": e["start_s"] <= first + 15,
                          "picture": bool(source and source.get("video") and source.get("dets") and e["detail"].get("box"))})
    return {"camera": camera, "date": date, "entries": entries, "alerts": alerts,
            "covered": [[s["start_s"], s["end_s"]] for r in recs for s in r["sources"]],
            "paused": [[s["start_s"] + max(0.0, a), s["start_s"] + b] for r in recs for s in r["sources"]
                       for a, b in s.get("paused", [])]}


class Setup:
    """The folder new videos go in, and stills to draw on (heads blurred, like every other picture)."""

    def __init__(self, folder: Path, views: Path, stills: Path, detector_path: str | None):
        self.folder, self.views, self.stills, self.detector_path = Path(folder), Path(views), Path(stills), detector_path
        for d in (self.folder, self.views, self.stills):
            d.mkdir(parents=True, exist_ok=True)
        self._detector = None
        self._lock = threading.Lock()

    def still(self, name: str, at_s: float) -> Path:
        import cv2

        from .media import blurred
        from .redact import boxes_from_detector
        from .tracking import make_detector

        path = pick(self.folder, name)
        out = self.stills / f"setup_{path.stem}_{path.stat().st_mtime_ns}_{int(at_s)}.jpg"
        with self._lock:
            if not out.exists():
                if not self.detector_path or not Path(self.detector_path).exists():
                    raise Problem(500, "The people finder is missing, so heads cannot be blurred")
                self._detector = self._detector or make_detector(self.detector_path, chip="cpu")
                rgb = picture(path, at_s)
                bgr = blurred(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), boxes_from_detector(self._detector, rgb))
                cv2.imwrite(str(out), bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return out

    def save(self, store: Store, body: dict) -> int:
        """Keep the camera with its drawing and home view, and put the video in line to be read."""
        import numpy as np
        from PIL import Image

        from .tracking import VideoInfo, detect_size
        from .view import edges

        path = pick(self.folder, body["video"])
        facts = facts_of(path)
        scene, started = scene_from(body, (facts.width, facts.height)), start_of(body, facts)
        cams = {c["name"].lower(): c for c in store.cameras()}
        old = cams.get(scene["camera"].lower())
        if old:
            if not body.get("existing"):
                raise SetupProblem("There is already a camera with this name. Choose it from the list, or use another name")
            scene["camera"] = old["name"]
            places = {p["name"] for p in scene["places"]}  # alerts the drawing screen does not offer are kept
            scene["rules"] += [r for r in old["scene"].get("rules", [])
                               if r["type"] not in ("stay_longer", "closed") and r.get("place") in places]
        small = detect_size(VideoInfo(facts.width, facts.height, facts.fps, facts.duration_s), 640)  # what a run looks at
        still = Image.fromarray(picture(path, float(body.get("at") or 0)))
        view = self.views / f"{re.sub(r'[^a-z0-9]+', '-', scene['camera'].lower()).strip('-') or 'camera'}-{time.time_ns()}.npy"
        np.save(view, edges(np.asarray(still.resize(small, Image.BILINEAR))))
        scene["home_view"] = str(view.resolve())
        return store.add_job(store.camera(scene["camera"], scene), scene, str(path.resolve()), started.isoformat(sep=" "))

    def show_folder(self) -> None:
        if sys.platform != "darwin":
            raise Problem(501, f"Open this folder yourself: {self.folder.resolve()}")
        subprocess.run(["open", str(self.folder.resolve())], check=False)


def make_handler(store_path: Path, pictures: Pictures, setup: Setup):
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "SceneLog", ""

        def log_message(self, *args):
            pass

        def _send(self, status: int, body: bytes, kind: str, extra: dict | None = None):
            self.send_response(status)
            for k, v in {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                         "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                         "Content-Security-Policy": CSP, **(extra or {})}.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, obj, status: int = 200):
            self._send(status, json.dumps(obj).encode(), "application/json")

        def _answer(self, work):
            store = None
            try:
                host = self.headers.get("Host", "")
                if (host.rsplit(":", 1)[0] if not host.endswith("]") else host) not in HOSTS:
                    raise Problem(403, "SceneLog answers only on this laptop")
                store = Store(store_path)
                work(store)
            except Problem as e:
                self._json({"error": str(e)}, e.status)
            except (KeyError, ValueError, TypeError) as e:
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
            if url.path == "/":
                return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if url.path == "/api/cameras":
                return self._json([{"name": c["name"], "days": c["days"], "places": [
                    {"name": p["name"], "type": p["type"]} for p in c["scene"].get("places", [])],
                    "rules": [r["name"] for r in c["scene"].get("rules", [])],
                    "drawing": {k: c["scene"].get(k) for k in ("size", "places", "rules")}} for c in store.cameras()])
            if url.path == "/api/videos":
                return self._json({"videos": videos(setup.folder)})
            if url.path == "/setup/still.jpg":
                return self._file(setup.still(q["video"], float(q.get("at", 0))), "image/jpeg")
            if url.path == "/api/jobs":
                return self._json([{k: j[k] for k in ("id", "camera", "started", "state", "done", "parts", "note")}
                                   | {"video": Path(j["video"]).name} for j in store.jobs()])
            if url.path == "/api/day":
                return self._json(day(store, q["camera"], q["date"]))
            m = MEDIA.match(url.path)
            if m:
                where = store.moment(int(m[1]), end=m[2] == "end")
                if where is None:
                    raise Problem(404, "No video is kept for this line")
                return self._file(pictures.get(where, m[3]), {"jpg": "image/jpeg", "mp4": "video/mp4"}[m[3]])
            raise Problem(404, "There is no such page")

        def _file(self, path: Path, kind: str):
            data = path.read_bytes()
            keep = {"Cache-Control": "private, max-age=600"}  # the page's address names the moment, not only the line
            want = re.match(r"bytes=(\d+)-(\d*)$", self.headers.get("Range", ""))  # browsers ask for video in parts
            if not want or int(want[1]) >= len(data):
                return self._send(200, data, kind, {"Accept-Ranges": "bytes", **keep})
            a, b = int(want[1]), min(int(want[2] or len(data) - 1), len(data) - 1)
            self._send(206, data[a:b + 1], kind, {"Accept-Ranges": "bytes", **keep,
                                                  "Content-Range": f"bytes {a}-{b}/{len(data)}"})

        def _post(self, store: Store):
            if self.headers.get("X-SceneLog") != "1":
                raise Problem(403, "Changes can only be made from the SceneLog page")
            size = int(self.headers.get("Content-Length") or 0)
            if size > MAX_BODY:
                raise Problem(413, "Too much text")
            body = json.loads(self.rfile.read(size) or b"{}")
            if self.path == "/api/click":
                if not any(a["id"] == body["alert"] for a in store.alerts()):
                    raise Problem(404, "That alert is no longer in the diary; reload the page")
                store.click(int(body["alert"]), bool(body["useful"]), "owner")
            elif self.path == "/api/correct":
                store.correct(int(body["entry"]), body["field"], body["value"], "owner")
            elif self.path == "/api/undo":
                store.undo(int(body["entry"]))
            elif self.path == "/api/setup":
                return self._json({"ok": True, "job": setup.save(store, body)})
            elif self.path == "/api/open-folder":
                setup.show_folder()
            else:
                raise Problem(404, "There is no such page")
            self._json({"ok": True})

    return Handler


def make_server(store_path: Path, port: int = 8780, detector: str | None = None) -> ThreadingHTTPServer:
    store_path = Path(store_path)
    Store(store_path).close()  # made now if new, and refused now if from another version
    pictures = Pictures(store_path.with_suffix(".pictures"))
    setup = Setup(store_path.with_suffix(".videos"), store_path.with_suffix(".views"), pictures.folder, detector)
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(store_path, pictures, setup))
