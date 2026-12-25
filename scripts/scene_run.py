"""Run SceneLog on video for any scene file (planning/GENERIC.md).

For each clip: detect (or reuse saved detections), track, check whether the
camera is on its home view (when the scene gives one), and turn the tracks
into the scene's events. Writes ``events.json`` per clip and one
spreadsheet-ready ``events.csv`` for all clips.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/scene_run.py --scene selection/scenes/g336_plaza.json \
        --clips CLIP [CLIP ...] --videos DIR [DIR ...] --detector yolox_s.onnx \
        --dets runs/gate_dets --out runs/scene_plaza
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import VIEW_THRESHOLD, gate_tracker_config  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.scene import join_clips, load_scene, scene_events, stand_events, stand_visits, visits  # noqa: E402
from scenelog.tracking import Detections, detect_clip, track_detections  # noqa: E402
from scenelog.view import off_view_spans, view_scores  # noqa: E402


def clock(clip: str, s: float) -> str:
    return (Clip.parse(clip).start_time + dt.timedelta(seconds=s)).strftime("%H:%M:%S")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--clips", nargs="+", required=True)
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--detector", required=True)
    ap.add_argument("--dets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=5.0)
    args = ap.parse_args()
    scene = load_scene(args.scene)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    Path(args.dets).mkdir(parents=True, exist_ok=True)
    rows, t_start = [], time.perf_counter()
    for clip in args.clips:
        video = None
        det_file = Path(args.dets) / f"{clip}.npz"
        info_s = {}
        if det_file.exists():
            dets = Detections.load(det_file)
        else:
            video = next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
            dets, info, secs = detect_clip(str(video), args.detector, args.fps)
            dets.save(det_file)
            info_s = {"detect_seconds": round(secs, 1), "video_seconds": round(info.duration_s, 1)}
        paused = []
        if scene.get("home_view"):
            view_file = Path(args.dets) / f"{clip}.view.npz"
            if view_file.exists():
                z = np.load(view_file)
                vt, vs = z["times"], z["scores"]
            else:
                video = video or next(p for d in args.videos for p in Path(d).glob(f"{clip}*.avi"))
                ref = np.load(ROOT / scene["home_view"]).astype(np.float32)
                vt, vs = view_scores(str(video), ref)
                np.savez_compressed(view_file, times=vt, scores=vs)
            paused = off_view_spans(vt, vs, VIEW_THRESHOLD)
        tracks = track_detections(dets, gate_tracker_config())
        events = scene_events(scene, tracks, paused) + stand_events(scene, tracks, paused)
        for e in events:
            e["clip"], e["clock"] = clip, clock(clip, e["time_s"])
            if "end" in e:
                e["end_clock"] = clock(clip, e["end"])
        (out / clip).mkdir(exist_ok=True)
        (out / clip / "events.json").write_text(json.dumps(
            {"clip": clip, "scene": Path(args.scene).name, **info_s,
             "paused": [[round(a, 1), round(b, 1)] for a, b in paused], "events": events}, indent=1) + "\n")
        rows += events
        print(json.dumps({"clip": clip, "events": len(events), **info_s}), flush=True)
    # one clock for all clips, stays cut by a clip boundary joined
    per_clip = []
    for clip in args.clips:
        ev = json.loads((out / clip / "events.json").read_text())["events"]
        c = Clip.parse(clip)
        c0 = c.start_time.hour * 3600 + c.start_time.minute * 60 + c.start_time.second
        e0 = dt.datetime.strptime(c.end, "%H-%M-%S")
        c1 = e0.hour * 3600 + e0.minute * 60 + e0.second
        per_clip.append((c0, c1, ev))
    write_log(scene, Path(args.scene).name, args.clips[0][:10], args.clips, per_clip, out)
    print(f"done in {(time.perf_counter() - t_start) / 60:.1f} min", flush=True)
    return 0


# Arrival and departure times are given only when seen happening (planning/PHONE_READY.md):
# a person moved at least this share of their box height in their first or last seconds.
# Vehicles have a stricter rule of their own (scenelog.stands).
SEEN_MOVE = 0.2


def write_log(scene: dict, scene_name: str, date: str, clips: list[str],
              per_clip: list[tuple[float, float, list[dict]]], out: Path,
              frame_wh: tuple[int, int] = (1920, 1080)) -> None:
    """Put all clips on one clock (stays cut by a clip boundary joined) and write
    ``all_events.json``, ``visits.json`` (scenes with an area) and ``events.csv``."""
    everything = join_clips(per_clip)
    joined = [e for e in everything if e["event"] != "stand"]  # those are only for the visits
    hms = lambda s: f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"  # noqa: E731
    for e in joined:
        e["clock"] = hms(e["s"])
        if e["event"] == "stay":
            e["end_clock"] = hms(e["end_s"])
    (out / "all_events.json").write_text(json.dumps(
        {"scene": scene_name, "camera": scene["camera"], "date": date,
         "clips": clips, "events": joined}, indent=1) + "\n")
    if any(p["type"] == "area" for p in scene["places"]):  # a log of visits: arrived, left, stayed
        vis = visits([e for e in joined if e["kind"] != "vehicle"], per_clip[0][0], per_clip[-1][1],
                     seen_move=SEEN_MOVE, frame_w=frame_wh[0], frame_h=frame_wh[1])
        vis = sorted(vis + stand_visits(scene, everything), key=lambda v: v["start_s"])
        for v in vis:
            v["clock"], v["end_clock"] = hms(v["start_s"]), hms(v["end_s"])
        (out / "visits.json").write_text(json.dumps(
            {"scene": scene_name, "camera": scene["camera"], "date": date,
             "start": hms(per_clip[0][0]), "end": hms(per_clip[-1][1]), "visits": vis}, indent=1) + "\n")
    with open(out / "events.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "time", "place", "what", "event", "direction", "until", "minutes", "camera"])
        for e in joined:
            w.writerow([date, e["clock"], e["place"], e["kind"], e["event"], e.get("dir_word", ""),
                        e.get("end_clock", ""), round(e["duration"] / 60, 2) if "duration" in e else "", scene["camera"]])


if __name__ == "__main__":
    sys.exit(main())
