"""Build the gate-log search page (planning/GATE_SEARCH.md).

One self-contained folder: ``index.html``, a ``thumbs/`` folder with one
picture per crossing, a ``clips/`` folder with 10 s of video per crossing
(4 s before to 6 s after), and ``gate_log.csv``. Every person's head is
blurred in pictures and clips, using the person boxes the detector already
found. The page filters by time window, a time to look around, direction
and colour, and says plainly when a window has no crossing, or no video.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/build_gate_search.py --logs runs/gate_stay --dets runs/gate_dets \
        --videos DIR [DIR ...] --out outputs/gate_search
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import gate_tracker_config  # noqa: E402
from scenelog.colour import vehicle_colour  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.privacy import blur_heads  # noqa: E402
from scenelog.redact import boxes_from_tracks  # noqa: E402
from scenelog.stay import StayConfig, plan_crops  # noqa: E402
from scenelog.tracking import Detections, track_detections  # noqa: E402

BEFORE_S, AFTER_S, CLIP_FPS, CLIP_W = 4.0, 6.0, 10, 960
THUMB_W, MIN_W, ASPECT = 480, 560, 1.6


def context_box(box, fw, fh):
    x1, y1, x2, y2 = box
    w = min(max(MIN_W, (x2 - x1) * 2.2), fw, fh * ASPECT)
    h = w / ASPECT
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    left = min(max(0, cx - w / 2), fw - w)
    top = min(max(0, cy - h / 2), fh - h)
    return int(left), int(top), int(left + w), int(top + h)


def blurred(frame_bgr: np.ndarray, persons) -> np.ndarray:
    if not persons:
        return frame_bgr
    img = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    return cv2.cvtColor(np.asarray(blur_heads(img, persons)), cv2.COLOR_RGB2BGR)


def write_clip(cap, fps_src: float, t0: float, t1: float, tracks, shapes, path: Path) -> None:
    """``shapes``: lines (2 points) and areas (3+ points) to draw on the clip."""
    w_out = CLIP_W
    h_out = int(round(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) * w_out / cap.get(cv2.CAP_PROP_FRAME_WIDTH) / 2) * 2)
    proc = subprocess.Popen(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{w_out}x{h_out}", "-r", str(CLIP_FPS), "-i", "-", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
        stdin=subprocess.PIPE)
    start = max(0.0, t0)
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000.0)
    t_next, step = start, 1.0 / CLIP_FPS
    polys = [np.array(s, np.int32).reshape(-1, 1, 2) for s in shapes]
    while t_next <= t1:
        ok, frame = cap.read()
        if not ok:
            break
        t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0
        if t + 0.5 / fps_src < t_next:
            continue
        frame = blurred(frame, boxes_from_tracks(tracks, t))
        for p in polys:
            cv2.polylines(frame, [p], len(p) > 2, (40, 40, 230), 3)
        small = cv2.resize(frame, (w_out, h_out), interpolation=cv2.INTER_AREA)
        proc.stdin.write(small.tobytes())
        t_next += step
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {path}")


PAGE = (ROOT / "scripts" / "gate_search_page.html")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    t_start = time.perf_counter()
    blocks = json.loads((ROOT / "selection/stay_blocks.json").read_text())
    gates = json.loads((ROOT / "selection/gates.json").read_text())
    clips = [e["clip"] for b in ("tune", "test") for e in blocks[b]["clips"]]
    out = Path(args.out)
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    rows, covered, paused_all = [], [], []
    for clip in clips:
        cam = clip.rsplit(".", 1)[1]
        log = json.loads((Path(args.logs) / clip / "gate_log.json").read_text())
        c0 = Clip.parse(clip).start_time
        video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
        cap = cv2.VideoCapture(str(video))
        fps_src = cap.get(cv2.CAP_PROP_FPS) or 30.0
        dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps_src
        covered.append([c0.strftime("%H:%M:%S"), (c0 + dt.timedelta(seconds=dur)).strftime("%H:%M:%S")])
        for a, b in log["paused"]:
            paused_all.append([(c0 + dt.timedelta(seconds=max(0, a))).strftime("%H:%M:%S"),
                               (c0 + dt.timedelta(seconds=b)).strftime("%H:%M:%S")])
        tracks = track_detections(Detections.load(Path(args.dets) / f"{clip}.npz"), gate_tracker_config())
        by_id = {t.track_id: t for t in tracks}
        fw, fh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        for c in log["crossings"]:
            key = f"{clip[:10]}_{c['clock'].replace(':', '')}_{c['direction']}"
            trs = [by_id[i] for i in c["track_ids"] if i in by_id]
            times = np.concatenate([t.times for t in trs])
            boxes = np.concatenate([t.boxes for t in trs])
            plan = plan_crops(times, boxes, c["time_s"], c["box"], StayConfig())
            samples = []
            for t, box in plan.samples:
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
                ok, frame = cap.read()
                if ok:
                    samples.append((frame, box))
            colour, info = vehicle_colour(samples)
            cap.set(cv2.CAP_PROP_POS_MSEC, c["time_s"] * 1000.0)
            ok, frame = cap.read()
            frame = blurred(frame, boxes_from_tracks(tracks, c["time_s"]))
            x1, y1, x2, y2 = context_box(c["box"], fw, fh)
            thumb = cv2.resize(frame[y1:y2, x1:x2], (THUMB_W, int(THUMB_W / ASPECT)), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(out / "thumbs" / f"{key}.jpg"), thumb, [cv2.IMWRITE_JPEG_QUALITY, 82])
            write_clip(cap, fps_src, c["time_s"] - BEFORE_S, c["time_s"] + AFTER_S, tracks,
                       [gates[cam]["line"]], out / "clips" / f"{key}.mp4")
            rows.append({"date": clip[:10], "clock": c["clock"], "dir": c["direction"], "camera": cam,
                         "colour": colour, "colour_info": info, "thumb": f"thumbs/{key}.jpg",
                         "clip": f"clips/{key}.mp4", "clip_starts": round(max(0.0, c["time_s"] - BEFORE_S) - c["time_s"], 1)})
        cap.release()
        print(json.dumps({"clip": clip, "crossings": len(log["crossings"]),
                          "minutes_so_far": round((time.perf_counter() - t_start) / 60, 1)}), flush=True)
    rows.sort(key=lambda r: (r["date"], r["clock"]))
    with open(out / "gate_log.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "time", "direction", "colour (guess)", "camera"])
        for r in rows:
            w.writerow([r["date"], r["clock"], r["dir"].capitalize(), r["colour"], r["camera"]])
    data = {"rows": rows, "covered": covered, "paused": paused_all, "camera": "G336",
            "date": clips[0][:10]}
    (out / "data.json").write_text(json.dumps(data) + "\n")  # for the alerts page
    page = PAGE.read_text().replace("__DATA__", json.dumps(data))
    (out / "index.html").write_text(page)
    secs = time.perf_counter() - t_start
    (out / "build.json").write_text(json.dumps({"crossings": len(rows), "build_minutes": round(secs / 60, 1)}) + "\n")
    print(json.dumps({"crossings": len(rows), "build_minutes": round(secs / 60, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
