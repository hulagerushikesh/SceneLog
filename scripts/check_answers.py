"""The safety net: replay every past test and say if any answer changed.

Runs the real scripts (gate log, scenes, visits, school pickup, phase-1 rules,
gate alerts) on saved detections in a temporary folder, compares every log
line with the recorded answers in ``selection/expected_answers.json``, and
scores the jobs that have a reference. Ends with an error if anything changed.

With the detections the past tests used, answers must be identical. To check
a new way of detecting, point ``--dets`` at the new detections and allow a
small time difference with ``--slack``.

Usage (isolated, it reads downloaded video for the alert colours)::

    .venv/bin/python -I scripts/check_answers.py --videos DIR [DIR ...]
    .venv/bin/python -I scripts/check_answers.py --videos DIR [DIR ...] \
        --dets runs/chip_dets --slack 0.4 --out runs/chip_answers.json
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import bay_score  # noqa: E402
from alerts_score import match as match_alerts  # noqa: E402
from gate_score import pair as pair_marks  # noqa: E402
from gate_side import gate_tracker_config  # noqa: E402
from scene_score import score_area, score_line  # noqa: E402
from scenelog.alerts import alerts, clock_s  # noqa: E402
from scenelog.answers import compare, unchanged  # noqa: E402
from scenelog.colour import vehicle_colour  # noqa: E402
from scenelog.events import propose  # noqa: E402
from scenelog.meva import Clip  # noqa: E402
from scenelog.stay import StayConfig, plan_crops  # noqa: E402
from scenelog.tracking import Detections, TrackingResult, track_detections  # noqa: E402

EXPECTED = ROOT / "selection/expected_answers.json"
OLD_DETS = [ROOT / "runs/gate_dets", ROOT / "runs/bay_dets"]
PHASE1_TRACKS = [ROOT / "runs/dev_rules", ROOT / "runs/test_rules"]
GATE_ROLES = ("tune", "test", "fresh", "stay")
WORKERS = 4
SCENES = {  # job -> (scene file, clips from (block file, block) or a list)
    "gate as a scene": ("g336_gate", [("stay_blocks", "tune"), ("stay_blocks", "test")]),
    "footpath test": ("g336_footpath", ["2018-03-15.15-35-00.15-40-00.school.G336",
                                        "2018-03-15.15-40-00.15-45-00.school.G336"]),
    "plaza test": ("g336_plaza", [("stay_blocks", "test")]),
    "bay tuning": ("g424_bay", [("bay_blocks", "tune")]),
    "bay test": ("g424_bay", [("bay_blocks", "test")]),
}


def read(path) -> dict:
    return json.loads(Path(path).read_text())


def block_clips(spec: list) -> list[str]:
    out = []
    for s in spec:
        out += [s] if isinstance(s, str) else [e["clip"] for e in read(ROOT / f"selection/{s[0]}.json")[s[1]]["clips"]]
    return out


def run(*args) -> None:
    done = subprocess.run([sys.executable, "-I", *map(str, args)], capture_output=True, text=True, cwd=ROOT)
    if done.returncode:
        raise SystemExit(f"{Path(args[0]).name} failed:\n{done.stderr[-2000:]}")


def answers_from(dets: Path, videos: list[str], tmp: Path, old_tracks: bool) -> dict:
    """Every past job, run by its own script on the detections in ``dets``."""
    out: dict[str, dict] = {}
    detector = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"
    common = ["--videos", *videos, "--detector", detector, "--dets", dets]
    todo = [[ROOT / "scripts/gate_side.py", role, *common, "--out", tmp / f"gate_{role}", "--budget-min", 0]
            for role in GATE_ROLES]
    todo += [[ROOT / "scripts/scene_run.py", "--scene", ROOT / f"selection/scenes/{scene}.json",
              "--clips", *block_clips(spec), *common, "--out", tmp / job.replace(" ", "_")]
             for job, (scene, spec) in SCENES.items()]
    todo.append([ROOT / "scripts/pickup_run.py", "test", "--dets", dets, "--videos", *videos,
                 "--settings", ROOT / "selection/pickup_settings.json", "--out", tmp / "pickup"])
    # small jobs that do not depend on each other (no detector runs here); a failure stops the check
    with ThreadPoolExecutor(WORKERS) as pool:
        rules = pool.submit(phase1, dets, old_tracks)
        list(pool.map(lambda args: run(*args), todo))
        looks = pool.submit(gate_alerts, dets, videos, tmp)
        out["phase-1 rules"], out["gate alerts"] = rules.result(), {"alerts": looks.result()}
    for role in GATE_ROLES:
        out[f"gate log {role}"] = {
            p.parent.name: [{"t": c["time_s"], "what": c["direction"]} for c in read(p)["crossings"]]
            for p in sorted((tmp / f"gate_{role}").glob("*/gate_log.json"))}
    for job in SCENES:
        where = tmp / job.replace(" ", "_")
        out[job] = {"events": [{"t": round(e["s"], 2), "what": f"{e['place']}: {e['event']} {e.get('dir', '')}".strip(),
                                "end": round(e["end_s"], 2) if "end_s" in e else None}
                               for e in read(where / "all_events.json")["events"]]}
        if (where / "visits.json").exists():
            seen = lambda v: ("arrived" if v["arrived"] else "arrival not seen") + ", " + (  # noqa: E731
                "left" if v["departed"] else "leaving not seen")
            out[job]["visits"] = [{"t": round(v["start_s"], 2), "what": seen(v), "end": round(v["end_s"], 2)}
                                  for v in read(where / "visits.json")["visits"]]
    pick: dict[str, list] = {}
    for x in read(tmp / "pickup/log.json")["log"]:
        pick.setdefault(x["clip"], []).append({"t": x["time_s"], "what": x["kind"]})
    out["school pickup test"] = pick
    return out


def phase1(dets: Path, old_tracks: bool) -> dict:
    out = {}
    for side in PHASE1_TRACKS:
        for p in sorted(side.glob("*/tracks.npz")):
            clip = p.parent.name
            r = TrackingResult.load(p)
            tracks, frames = r.tracks, r.frames
            if not old_tracks:
                d = Detections.load(dets / f"{clip}.npz")
                tracks, frames = track_detections(d), len(d.frame_times)
            out[clip] = [{"t": round(c.time_s, 2), "what": c.kind}
                         for c in propose(tracks, (r.info.width, r.info.height), frames / 5.0)]
    return out


def gate_alerts(dets: Path, videos: list[str], tmp: Path) -> list[dict]:
    """The gate log's colours and alerts, as the search and alerts pages work them out."""
    rows = []
    for clip in block_clips([("stay_blocks", "tune"), ("stay_blocks", "test")]):
        log = read(tmp / "gate_stay" / clip / "gate_log.json")
        by_id = {t.track_id: t for t in track_detections(Detections.load(dets / f"{clip}.npz"), gate_tracker_config())}
        c0 = Clip.parse(clip).start_time
        cap = cv2.VideoCapture(str(next(p for d in videos for p in Path(d).glob(f"{clip}*.avi"))))
        for c in log["crossings"]:
            trs = [by_id[i] for i in c["track_ids"] if i in by_id]
            plan = plan_crops(np.concatenate([t.times for t in trs]), np.concatenate([t.boxes for t in trs]),
                              c["time_s"], c["box"], StayConfig())
            samples = []
            for t, box in plan.samples:
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
                ok, frame = cap.read()
                if ok:
                    samples.append((frame, box))
            rows.append({"s": clock_s(c["clock"]), "dir": c["direction"], "colour": vehicle_colour(samples)[0],
                         "date": c0.date().isoformat()})
        cap.release()
    rows.sort(key=lambda r: (r["date"], r["s"]))
    found = alerts(rows, read(ROOT / "selection/gate_alert_rules.json")["rules"])
    return [{"t": a["s"], "what": f"{a['rule']} ({rows[a['index']]['colour']}, {rows[a['index']]['dir']})"} for a in found]


def scores(ans: dict, tmp: Path) -> dict:
    """The jobs that have a reference, scored the same way as in their own test."""
    out = {}
    for job, counts in (("gate log test", "runs/gate_counts_builder_test"), ("gate log fresh", "selection/gate_fresh_counts")):
        found = marks = logged = right = 0
        for p in sorted((ROOT / counts).glob("*.json")):
            log = read(tmp / f"gate_{job.split()[-1]}" / p.stem / "gate_log.json")
            ms = [m for m in read(p)["marks"] if not any(a <= m["t"] <= b for a, b in log["paused"])]
            pairs = pair_marks(log["crossings"], ms)
            found, marks, logged = found + len(pairs), marks + len(ms), logged + len(log["crossings"])
            right += sum(log["crossings"][i]["direction"] == ms[j]["dir"] for i, j in pairs)
        out[job] = f"found {found} of {marks}, real {found} of {logged}, direction {right} of {found}"
    base = clock_s("15:30:00")
    ref = read(ROOT / "selection/stay_reference/test.json")
    rules = read(ROOT / "selection/gate_alert_rules.json")["rules"]
    expected = alerts([{"s": base + m["block_s"], "dir": m["dir"],
                        "colour": "red" if m["vehicle"].split()[0] in ("red", "maroon") else "other"}
                       for m in ref["marks"]], rules)
    shown = [{"s": a["t"], "rule": a["what"].split()[0]} for a in ans["gate alerts"]["alerts"]
             if base <= a["t"] <= base + 1800]
    hit = len(match_alerts(shown, expected))
    out["gate alerts"] = f"shown {hit} of {len(expected)}, right {hit} of {len(shown)}"
    foot = score_line(read(tmp / "footpath_test/all_events.json")["events"],
                      read(ROOT / "selection/scene_reference/footpath_test.json"))
    out["footpath test"] = f"found {foot['paired']} of {foot['marks']}, real {foot['paired']} of {foot['entries']}"
    plaza = score_area(read(tmp / "plaza_test/all_events.json")["events"],
                       read(ROOT / "selection/scene_reference/plaza_test.json"),
                       read(ROOT / "selection/scenes/g336_plaza.json")["rules"])
    out["plaza test"] = f"found {plaza['real']} of {plaza['stops_over_limit']}, alerts {plaza['alerts']}"
    with contextlib.redirect_stdout(io.StringIO()):
        bay_score.main(str(tmp / "bay_test/visits.json"), str(ROOT / "selection/scene_reference/bay_test.json"),
                       str(tmp / "bay_score.json"))
    bay = read(tmp / "bay_score.json")
    out["bay test"] = f"complete visits {bay['complete_found']}, real {bay['logged_real']}"
    pick = read(tmp / "pickup/score.json")["score"]
    out["school pickup test"] = f"found {pick['matched']} of {pick['labelled']}, real {pick['matched']} of {pick['logged']}"
    return out


def gather(dets: list[Path], into: Path) -> None:
    """One folder with every clip's detections; home-view checks do not depend on the detector,
    so they are taken from the past runs when a new folder has none."""
    into.mkdir()
    for d in [*OLD_DETS, *dets]:
        for p in d.glob("*.npz"):
            if d in dets or p.name.endswith(".view.npz"):
                target = into / p.name
                target.unlink(missing_ok=True)
                os.symlink(p.resolve(), target)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", nargs="+", required=True)
    ap.add_argument("--dets", nargs="*", help="new detections to check; default: the ones the past tests used")
    ap.add_argument("--slack", type=float, default=0.0, help="seconds a time may differ and still count as the same")
    ap.add_argument("--write", action="store_true", help="record these answers as the expected ones")
    ap.add_argument("--out")
    args = ap.parse_args()
    t0 = time.perf_counter()
    dets = [Path(d) for d in args.dets] if args.dets else OLD_DETS
    videos = [str(Path(v).resolve()) for v in args.videos]
    tmp = Path(tempfile.mkdtemp(prefix="scenelog_check_"))
    try:
        gather(dets, tmp / "dets")
        ans = answers_from(tmp / "dets", videos, tmp, old_tracks=not args.dets)
        now = {"answers": ans, "scores": scores(ans, tmp)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if args.write:
        EXPECTED.write_text(json.dumps({"_about": "Every past answer, replayed by scripts/check_answers.py. "
                                        "Times in seconds. Change only when an answer is meant to change.", **now},
                                       indent=None, separators=(",", ":")).replace('"},{"', '"},\n{"') + "\n")
        print(f"recorded {sum(len(u) for j in ans.values() for u in j.values())} answers")
    old = read(EXPECTED)
    result = compare(old["answers"], now["answers"], args.slack)
    for job, r in result.items():
        mark = "same" if not r["gone"] and not r["extra"] else "CHANGED"
        print(f"{mark:8}{job:22} {r['same']} of {r['old']} kept, {len(r['extra'])} new")
        for word in ("gone", "extra"):
            for x in r[word][:12]:
                print(f"           {word}: {x['unit']} {x['t']} {x['what']} {x.get('end') or ''}")
    for job, s in now["scores"].items():
        was = old["scores"].get(job)
        print(f"score   {job:22} {s}" + ("" if s == was else f"   (was: {was})"))
    if args.out:
        Path(args.out).write_text(json.dumps({"slack_s": args.slack, "compare": result, "scores": now["scores"],
                                              "scores_before": old["scores"]}, indent=1) + "\n")
    same = unchanged(result) and now["scores"] == old["scores"]
    print(f"{'NOTHING CHANGED' if same else 'SOMETHING CHANGED'} ({time.perf_counter() - t0:.0f} s)")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
