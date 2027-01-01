"""Run SceneLog on one long phone recording (planning/PHONE_READY.md).

The video is read in 5-minute parts. Each part's detections are saved as soon
as it is done, so a run that stops (laptop closed, power cut) carries on from
the next part instead of starting again. The laptop works at most
``--work-min`` minutes in a row, then rests ``--rest-min`` minutes. When every
part is done, the detections of the whole recording are tracked in one go (no
seams between parts) and turned into the scene's log on the clock the video
was filmed.

Usage (isolated, it reads a video file)::

    .venv/bin/python -I scripts/phone_run.py --scene selection/scenes/phone_bay.json \
        --video ~/Downloads/IMG_1234.MOV --out runs/phone_bay
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import VIEW_THRESHOLD, gate_tracker_config  # noqa: E402
from scenelog.files import CLOSER, detector_file  # noqa: E402
from scenelog.newer import Newer, only_vehicles  # noqa: E402
from scenelog.phone import parts, video_facts  # noqa: E402
from scenelog.scene import load_scene, scene_events, stand_events, write_log  # noqa: E402
from scenelog.tracking import Detections, VideoInfo, closer_squares, detect_views, make_detector, track_detections  # noqa: E402
from scenelog.view import edges, match, off_view_spans  # noqa: E402

DETECTOR, NEWER = detector_file(ROOT), detector_file(ROOT, CLOSER)
CUT_S = 5.0  # a file whose pictures stop this long before its claimed end was cut off


def same_eyes(dets: Path, name: str) -> None:
    """One video is read by one detector: parts that another one read are read again."""
    mark = dets / "detector.txt"
    if (mark.read_text() if mark.exists() else DETECTOR.name) != name:
        for f in dets.glob("part-*.npz"):
            f.unlink()
    mark.write_text(name)


def detect_part(video: str, detector, info: VideoInfo, squares: list, start: float, length: float,
                fps: float, ref: np.ndarray | None) -> dict:
    """Detections (times from the start of the video) and, with a home view, how well each frame matches it."""
    rows, times, views = [], [], []
    looks = detector.views(video, info, fps, start, length) if isinstance(detector, Newer) else \
        detect_views(detector, video, info, fps, squares, start, length)
    for n, (frame, found) in enumerate(looks):
        t = start + n / fps
        times.append(t)
        rows += [[t, *r] for r in found]
        if ref is not None and n % max(1, int(round(fps / 2))) == 0:  # about 2 view checks a second
            views.append((t, match(edges(frame), ref)))
    v = np.array(views, dtype=float).reshape(-1, 2)
    return {"rows": np.array(rows, dtype=float).reshape(-1, 7), "frame_times": np.array(times, dtype=float),
            "view_times": v[:, 0], "view_scores": v[:, 1]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--detector", default=str(DETECTOR))
    ap.add_argument("--newer", default=str(NEWER), help="used instead where only vehicles are looked for, if the file is there")
    ap.add_argument("--start", help="when recording started, 'YYYY-MM-DD HH:MM:SS' (default: from the file)")
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--part-min", type=float, default=5.0)
    ap.add_argument("--work-min", type=float, default=35.0, help="longest stretch of work before a rest")
    ap.add_argument("--rest-min", type=float, default=5.0)
    args = ap.parse_args()

    scene = load_scene(args.scene)
    facts = video_facts(args.video)
    started = dt.datetime.fromisoformat(args.start) if args.start else facts.started
    if started is None:
        print("The file does not say when recording started; give --start 'YYYY-MM-DD HH:MM:SS'.")
        return 2
    out = Path(args.out)
    (out / "dets").mkdir(parents=True, exist_ok=True)
    use_newer = only_vehicles(scene) and Path(args.newer).is_file()
    same_eyes(out / "dets", Path(args.newer if use_newer else args.detector).name)
    plan = parts(facts.duration_s, args.part_min * 60)
    about = {"video": Path(args.video).name, "size": [facts.width, facts.height], "codec": facts.codec,
             "fps": round(facts.fps, 2), "variable_fps": facts.variable_fps, "rotation": facts.rotation,
             "hdr": facts.hdr, "minutes": round(facts.duration_s / 60, 1),
             "seconds": round(facts.duration_s, 2), "started": started.isoformat(sep=" "),
             "parts": len(plan), "parts_done": sum((out / "dets" / f"part-{i:03d}.npz").exists() for i in range(len(plan))),
             "warnings": facts.warnings}
    (out / "video.json").write_text(json.dumps(about, indent=1) + "\n")
    print(json.dumps(about), flush=True)

    ref = None
    if scene.get("home_view"):
        hv = Path(scene["home_view"])
        ref = np.load(hv if hv.is_absolute() else ROOT / hv).astype(np.float32)
    detector = Newer(args.newer) if use_newer else make_detector(args.detector)
    info = VideoInfo(facts.width, facts.height, facts.fps, facts.duration_s)
    squares = closer_squares(scene, (facts.width, facts.height))

    worked = 0.0  # seconds of work since the last rest
    t_all = time.perf_counter()
    for i, (start, length) in enumerate(plan):
        f = out / "dets" / f"part-{i:03d}.npz"
        if f.exists():
            continue  # done in an earlier run
        if worked >= args.work_min * 60:
            print(json.dumps({"rest_minutes": args.rest_min}), flush=True)
            time.sleep(args.rest_min * 60)
            worked = 0.0
        t0 = time.perf_counter()
        part = detect_part(args.video, detector, info, squares, start, length, args.fps, ref)
        tmp = f.with_name(f"{f.stem}.{os.getpid()}.tmp.npz")
        np.savez_compressed(tmp, **part)
        os.replace(tmp, f)  # a part is either fully saved or not there
        took = time.perf_counter() - t0
        worked += took
        print(json.dumps({"part": i + 1, "of": len(plan), "seconds": round(took, 1),
                          "frames": len(part["frame_times"])}), flush=True)

    # whole recording, tracked in one go
    zs = [np.load(out / "dets" / f"part-{i:03d}.npz") for i in range(len(plan))]
    dets = Detections(np.concatenate([z["rows"] for z in zs]), np.concatenate([z["frame_times"] for z in zs]))
    seconds = float(dets.frame_times.max()) + 1 / args.fps
    if seconds < facts.duration_s - CUT_S:  # so the diary does not say the rest was watched
        about |= {"seconds": round(seconds, 2), "minutes": round(seconds / 60, 1), "stops_early": True}
    else:
        seconds = facts.duration_s
    paused = []
    if ref is not None:
        paused = off_view_spans(np.concatenate([z["view_times"] for z in zs]),
                                np.concatenate([z["view_scores"] for z in zs]), VIEW_THRESHOLD)
    dets.save(out / "dets.npz")  # kept so the app can blur heads in pictures and clips
    tracks = track_detections(dets, gate_tracker_config())
    events = scene_events(scene, tracks, paused) + stand_events(scene, dets, paused)
    date = started.date().isoformat()
    label = f"{date}.phone.{Path(args.video).stem}"
    c0 = started.hour * 3600 + started.minute * 60 + started.second + started.microsecond / 1e6
    for e in events:
        e["clip"] = label
    (out / "events.json").write_text(json.dumps({"clip": label, "events": events}) + "\n")  # for when another file follows on
    write_log(scene, Path(args.scene).name, date, [label], [(c0, c0 + seconds, events)], out,
              (facts.width, facts.height))
    (out / "run.json").write_text(json.dumps(
        {**about, "paused": [[round(a, 1), round(b, 1)] for a, b in paused], "tracks": len(tracks),
         "events": sum(e["event"] != "stand" for e in events), "minutes_this_run": round((time.perf_counter() - t_all) / 60, 1)}, indent=1) + "\n")
    print(f"done in {(time.perf_counter() - t_all) / 60:.1f} min", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
