"""Build the search page and the alerts page for any scene run (planning/GENERIC.md).

Reads ``all_events.json`` written by ``scene_run.py`` and the scene file, and
writes one folder with ``index.html`` (search), ``alerts.html``, a picture and
a 10-second clip per event (people's heads blurred), and ``events.csv``.
The same pages serve the gate log, people counting and stopped vehicles.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/scene_pages.py --scene selection/scenes/g336_plaza.json \
        --run runs/scene_plaza_test --dets runs/gate_dets --videos DIR [DIR ...] --out outputs/scene_plaza
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from build_gate_search import ASPECT, THUMB_W, blurred, context_box, write_clip  # noqa: E402
from gate_side import gate_tracker_config  # noqa: E402
from scenelog.alerts import alerts  # noqa: E402
from scenelog.colour import vehicle_colour  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.redact import boxes_from_tracks  # noqa: E402
from scenelog.scene import load_scene  # noqa: E402
from scenelog.stay import StayConfig, plan_crops  # noqa: E402
from scenelog.tracking import Detections, track_detections  # noqa: E402

BEFORE_S, AFTER_S = 4.0, 6.0


def label(e: dict) -> str:
    if e["event"] == "cross":
        return e.get("dir_word", e["dir"]).capitalize()
    m, s = divmod(int(round(e["duration"])), 60)
    return f"stayed {m} min {s} s" if m else f"stayed {s} s"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    args = ap.parse_args()
    t_start = time.perf_counter()
    scene = load_scene(args.scene)
    run = json.loads((Path(args.run) / "all_events.json").read_text())
    shapes = [p["line"] if p["type"] == "line" else p["polygon"] for p in scene["places"]]
    out = Path(args.out)
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    (out / "clips").mkdir(parents=True, exist_ok=True)
    covered, paused_all, rows = [], [], []
    hms = lambda s: f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"  # noqa: E731
    by_clip: dict[str, list[dict]] = {}
    for e in run["events"]:
        by_clip.setdefault(e["clip"], []).append(e)
    for clip in run["clips"]:
        c = Clip.parse(clip)
        c0 = c.start_time.hour * 3600 + c.start_time.minute * 60 + c.start_time.second
        video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
        cap = cv2.VideoCapture(str(video))
        fps_src = cap.get(cv2.CAP_PROP_FPS) or 30.0
        covered.append([hms(c0), hms(c0 + cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps_src)])
        info = json.loads((Path(args.run) / clip / "events.json").read_text())
        paused_all += [[hms(c0 + max(0, a)), hms(c0 + b)] for a, b in info["paused"]]
        tracks = track_detections(Detections.load(Path(args.dets) / f"{clip}.npz"), gate_tracker_config())
        by_id = {t.track_id: t for t in tracks}
        fw, fh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        for e in by_clip.get(clip, []):
            t_ev = e["time_s"]
            key = f"{clip[:10]}_{e['clock'].replace(':', '')}_{e['event']}_{e['kind']}_{len(rows)}"
            trs = [by_id[i] for i in e["track_ids"] if i in by_id]
            colour = ""
            if e["kind"] == "vehicle" and trs:
                times = np.concatenate([t.times for t in trs])
                boxes = np.concatenate([t.boxes for t in trs])
                samples = []
                for t, box in plan_crops(times, boxes, t_ev, e["box"], StayConfig()).samples:
                    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
                    ok, frame = cap.read()
                    if ok:
                        samples.append((frame, box))
                colour = vehicle_colour(samples)[0]
            cap.set(cv2.CAP_PROP_POS_MSEC, t_ev * 1000.0)
            ok, frame = cap.read()
            frame = blurred(frame, boxes_from_tracks(tracks, t_ev))
            x1, y1, x2, y2 = context_box(e["box"], fw, fh)
            thumb = cv2.resize(frame[y1:y2, x1:x2], (THUMB_W, int(THUMB_W / ASPECT)), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(out / "thumbs" / f"{key}.jpg"), thumb, [cv2.IMWRITE_JPEG_QUALITY, 82])
            write_clip(cap, fps_src, t_ev - BEFORE_S, t_ev + AFTER_S, tracks, shapes, out / "clips" / f"{key}.mp4")
            rows.append({"date": clip[:10], "clock": e["clock"], "s": e["s"], "event": e["event"], "place": e["place"],
                         "kind": e["kind"], "dir": e.get("dir", ""), "label": label(e), "colour": colour,
                         "camera": scene["camera"], "start_s": e.get("start_s"), "duration": e.get("duration"),
                         "end_clock": e.get("end_clock"), "thumb": f"thumbs/{key}.jpg", "clip": f"clips/{key}.mp4",
                         "clip_starts": round(max(0.0, t_ev - BEFORE_S) - t_ev, 1)})
        cap.release()
    rows.sort(key=lambda r: r["s"])
    with open(out / "events.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "time", "place", "what", "event", "until", "colour (guess)", "camera"])
        for r in rows:
            w.writerow([r["date"], r["clock"], r["place"], r["kind"], r["label"], r.get("end_clock") or "",
                        r["colour"], r["camera"]])
    kinds = sorted({p_k for p in scene["places"] for p_k in p.get("look_for", ["vehicle"])})
    thing = kinds[0] if len(kinds) == 1 else "vehicle or person"
    title = args.title or ", ".join(p["name"] for p in scene["places"]).capitalize()
    data = {"rows": rows, "covered": covered, "paused": paused_all, "camera": scene["camera"],
            "date": run["date"], "title": title, "thing": thing, "csv": "events.csv"}
    (out / "data.json").write_text(json.dumps(data) + "\n")
    (out / "index.html").write_text((ROOT / "scripts/gate_search_page.html").read_text().replace("__DATA__", json.dumps(data)))
    found = alerts(rows, scene.get("rules", []))
    (out / "alerts.json").write_text(json.dumps(found, indent=1) + "\n")
    page = (ROOT / "scripts/gate_alerts_page.html").read_text()
    (out / "alerts.html").write_text(page.replace("__DATA__", json.dumps(
        {"rows": rows, "alerts": found, "rules": scene.get("rules", []), "camera": scene["camera"], "date": run["date"]})))
    print(json.dumps({"events": len(rows), "alerts": len(found), "build_minutes": round((time.perf_counter() - t_start) / 60, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
