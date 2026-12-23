"""Live gate alerts (planning/LIVE_ALERTS.md).

Plays recorded clips at their own speed, as a camera would send them, and
works out the gate log, colour guess and alerts frame by frame. Alerts appear
on a small page (``index.html`` in ``--out``) that refreshes itself; with
``--lan`` it can be opened on a phone on the same Wi-Fi.

Each alert records how long after its moment in the video it was raised
(``delay_s``) and how far behind the video SceneLog was (``status.json``).

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/live_gate.py --camera G336 \
        --clips 2018-03-15.14-50-00.14-55-00.school.G336 ... \
        --videos DIR [DIR ...] --out outputs/live
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import os
import socket
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import VIEW_THRESHOLD, gate_tracker_config  # noqa: E402
from scenelog.gate import Gate  # noqa: E402
from scenelog.live import LiveGate  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.privacy import blur_heads  # noqa: E402
from scenelog.tracking import detect_size, frames, make_detector, probe  # noqa: E402
from scenelog.view import edges, match  # noqa: E402

DETECTOR = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"
FPS = 5.0
THUMB_W, MIN_W, ASPECT = 480, 560, 1.6


def context_box(box, fw, fh):
    x1, y1, x2, y2 = box
    w = min(max(MIN_W, (x2 - x1) * 2.2), fw, fh * ASPECT)
    h = w / ASPECT
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = min(max(0, cx - w / 2), fw - w)
    top = min(max(0, cy - h / 2), fh - h)
    return int(left), int(top), int(left + w), int(top + h)


def write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1) + "\n")
    os.replace(tmp, path)


def lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # no packet is sent; picks the Wi-Fi address
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def serve(out: Path, port: int, lan: bool) -> str:
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    host = "0.0.0.0" if lan else "127.0.0.1"
    httpd = ThreadingHTTPServer((host, port), functools.partial(Quiet, directory=str(out)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return f"http://{lan_ip() if lan else '127.0.0.1'}:{port}/"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", required=True)
    ap.add_argument("--clips", nargs="+", required=True, help="clip names in time order, back to back")
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--rules", default=str(ROOT / "selection/gate_alert_rules.json"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--lan", action="store_true", help="also reachable from a phone on the same Wi-Fi")
    ap.add_argument("--no-serve", action="store_true")
    ap.add_argument("--speed", type=float, default=1.0, help="1 = the video's own speed, as live")
    args = ap.parse_args()

    out = Path(args.out)
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    gates = json.loads((ROOT / "selection/gates.json").read_text())
    gate = Gate.from_json(args.camera, gates[args.camera])
    rules = json.loads(Path(args.rules).read_text())["rules"]
    view_ref = np.load(ROOT / "selection/gate_views" / f"{args.camera}.npy").astype(np.float32)
    starts = [Clip.parse(c).start_time for c in args.clips]
    day0 = starts[0].replace(hour=0, minute=0, second=0, microsecond=0)
    clock0 = (starts[0] - day0).total_seconds()
    live = LiveGate(gate, rules, clock0, tracker_config=gate_tracker_config())
    detector = make_detector(str(DETECTOR))
    (out / "index.html").write_text((ROOT / "scripts/live_alerts_page.html").read_text()
                                    .replace("__RULES__", json.dumps(rules)).replace("__CAMERA__", args.camera))
    sent: list[dict] = []
    status = {"camera": args.camera, "date": args.clips[0][:10], "state": "starting", "video_clock": "",
              "behind_s": 0.0, "lag": [], "frames": 0}
    write_json(out / "alerts.json", sent)
    write_json(out / "status.json", status)
    if not args.no_serve:
        print(json.dumps({"page": serve(out, args.port, args.lan)}), flush=True)

    wall0 = time.monotonic()
    next_lag = 0.0
    for clip, start in zip(args.clips, starts, strict=True):
        video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
        info = probe(str(video))
        dw, dh = detect_size(info, detector.input_size)
        scale = np.array([info.width / dw, info.height / dh] * 2)
        offset = (start - starts[0]).total_seconds()
        # one full-size frame, as a camera sends it; shrunk here for the detector, kept for pictures
        for n, rgb in enumerate(frames(str(video), FPS, (info.width, info.height))):
            t = offset + n / FPS
            wait = wall0 + t / args.speed - time.monotonic()
            if wait > 0:  # a camera cannot send a frame before its moment
                time.sleep(wait)
            small = cv2.resize(rgb, (dw, dh), interpolation=cv2.INTER_AREA)
            rows = np.array([[d.class_id, d.score, *(d.xyxy * scale)] for d in detector.detect(small)],
                            dtype=float).reshape(-1, 6)
            if n % 2 == 0 and match(edges(small), view_ref) < VIEW_THRESHOLD:
                live.paused.append((t - 1.0, t + 1.0))  # camera looking elsewhere: log nothing here
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
            new = live.feed(t, rows, bgr)
            now = time.monotonic()
            for a in new:
                e = a["event"]
                frame = live.frame_near(e["time_s"])
                key = f"{len(sent):03d}"
                if frame is not None:
                    img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                    img = blur_heads(img, live.person_boxes(e["time_s"]))
                    x1, y1, x2, y2 = context_box(e["box"], info.width, info.height)
                    img.crop((x1, y1, x2, y2)).resize((THUMB_W, int(THUMB_W / ASPECT))).save(
                        out / "thumbs" / f"{key}.jpg", quality=82)
                moment_wall = wall0 + e["time_s"] / args.speed
                sent.append({"rule": a["rule"], "name": a["name"], "s": a["s"], "key": a["key"],
                             "clock": (day0 + dt.timedelta(seconds=a["s"])).strftime("%H:%M:%S"),
                             "dir": e["dir"], "colour": e["colour"], "thumb": f"thumbs/{key}.jpg",
                             "time_s": e["time_s"], "seen_s": e["seen_at_s"],
                             "delay_s": round((now - moment_wall) * args.speed, 1)})
            if new:
                write_json(out / "alerts.json", sent)
            behind = (now - (wall0 + t / args.speed)) * args.speed
            status.update(state="watching", frames=status["frames"] + 1, behind_s=round(behind, 1),
                          video_clock=(day0 + dt.timedelta(seconds=clock0 + t)).strftime("%H:%M:%S"))
            if t >= next_lag:
                status["lag"].append([round(t, 1), round(behind, 1)])
                next_lag = t + 10.0
                write_json(out / "status.json", status)
    status["state"] = "finished"
    write_json(out / "status.json", status)
    delays = [a["delay_s"] for a in sent]
    print(json.dumps({"alerts": len(sent), "max_delay_s": max(delays, default=None),
                      "behind_end_s": status["behind_s"], "minutes": round((time.monotonic() - wall0) / 60, 1)}))
    if not args.no_serve:
        print("Finished. The page stays up until you press Ctrl+C.", flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
