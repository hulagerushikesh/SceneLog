"""Which detector is best for stops and departures? (planning/DETECTOR_FOR_STOPS.md)

  detector_stops.py detect   the newer detector on the practice clips it has not read; stops after 30 minutes, run again
  detector_stops.py time     one hour of video, straight through, on a Mac that has cooled down
  detector_stops.py score    today's detector, the newer one, and both together, on the same clips
  detector_stops.py gate     the gate log's two past tests, with the newer detector
  detector_stops.py bay      the 45 minutes of the past loading-bay test, with the newer detector
"""
from __future__ import annotations

import json
import queue
import resource
import subprocess
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import arrival_test as stops  # noqa: E402
import bay_score  # noqa: E402
import new_detector as newer  # noqa: E402
from check_answers import pair_marks  # noqa: E402
from scenelog.tracking import COCO_VEHICLE, Detections, _iou, frames, probe  # noqa: E402

READ, OUT = ROOT / "runs/newdet", ROOT / "runs/detector_stops"  # READ also holds the clips read on 25 December
SETTLED = json.loads((READ / "settings.json").read_text())
SAME = 0.5  # two boxes that overlap this much are one vehicle
WORK_MIN = 30
GATE = {"test": ROOT / "runs/gate_counts_builder_test", "fresh": ROOT / "selection/gate_fresh_counts"}  # what was counted by eye
GATE_DETS, BAY_DETS = ROOT / "runs/gate_dets", ROOT / "runs/bay_dets"
BAY = [ROOT / "runs" / f"{c['clip']}.npz" for c in json.loads((ROOT / "selection/bay_blocks.json").read_text())["test"]["clips"]]


def detect() -> None:
    detector, began = newer.NewDetector(SETTLED["evened"], READ / "cache"), time.time()
    for clip in [p.stem for part in (*stops.practice_clips(), *(sorted(d.glob("*.json")) for d in GATE.values()), BAY) for p in part]:
        out = READ / f"{clip}.npz"
        if out.exists():
            continue
        if time.time() - began > WORK_MIN * 60:
            print("rest now, then run again")
            return
        video, t0 = str(next(stops.DATA.glob(f"meva-video-*/{clip}*.avi"))), time.time()
        info = probe(video)
        size, rows, times = np.array([info.width, info.height] * 2), [], []
        for n, picture in enumerate(frames(video, newer.FPS, (newer.SIDE, newer.SIDE))):
            times.append(n / newer.FPS)
            rows += [[times[-1], c, s, *(np.array(b) * size)] for c, s, *b in detector.detect(picture)]
        Detections(np.array(rows, float).reshape(-1, 7), np.array(times)).save(out)
        print(clip, f"{len(times)} pictures in {time.time() - t0:.0f} s", flush=True)
    print("all read")


def vehicles(d: Detections) -> np.ndarray:
    return d.rows[np.isin(d.rows[:, 1], list(COCO_VEHICLE))]


def together(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """One box for each vehicle, the surer one where both detectors saw it."""
    rows = np.vstack([a, b])
    kept = []
    for t in np.unique(rows[:, 0]):
        now = rows[rows[:, 0] == t]
        now = now[np.argsort(-now[:, 2], kind="stable")]
        mine: list[np.ndarray] = []
        for r in now:
            if not mine or _iou(r[3:7], np.array([m[3:7] for m in mine])).max() < SAME:
                mine.append(r)
        kept += mine
    return np.array(kept).reshape(-1, 7)


def prepare(today: Path) -> None:
    """The newer detector's boxes on today's scale, alone and together with today's."""
    old, new = Detections.load(today), Detections.load(READ / today.name)
    old.rows[:, 0], new.rows[:, 0] = np.round(old.rows[:, 0], 6), np.round(new.rows[:, 0], 6)
    times = np.round(old.frame_times if len(old.frame_times) <= len(new.frame_times) else new.frame_times, 6)
    a, b = vehicles(old), vehicles(new)
    b[:, 2] = np.minimum(1, b[:, 2] * newer.SURE / SETTLED["cut_off"])
    b = b[b[:, 2] >= 0.1]  # today's detector keeps nothing below this either
    a, b = a[a[:, 0] <= times[-1]], b[b[:, 0] <= times[-1]]
    for name, rows in (("today", a), ("newer", b), ("both", together(a, b))):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        Detections(rows, times).save(OUT / name / today.name)


def score() -> None:
    two, other = stops.practice_clips()
    out: dict = {}
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(prepare, two + other))
        jobs = {}
        for name in ("today", "newer", "both"):
            for way, logged in (("diary", stops.by_the_diary), ("rule", stops.by_the_rule)):
                jobs[name, way, "main"] = [pool.submit(stops.judge, p.stem, OUT / name / p.name, logged) for p in two]
                jobs[name, way, "other"] = [pool.submit(stops.judge, p.stem, OUT / name / p.name, logged, stops.WHOLE) for p in other]
        for key, parts in jobs.items():
            rows = [r.result() for r in parts]
            out[" ".join(key)] = stops.total(rows) | {"clips": rows}
            print(*key, stops.total(rows), flush=True)
    (OUT / "score.json").write_text(json.dumps(out) + "\n")


def gate() -> None:
    dets = OUT / "gate_dets"
    dets.mkdir(parents=True, exist_ok=True)
    for role, counts in GATE.items():
        clips = [p.stem for p in sorted(counts.glob("*.json"))]
        for c in clips:
            prepare(GATE_DETS / f"{c}.npz")
            (dets / f"{c}.npz").write_bytes((OUT / "newer" / f"{c}.npz").read_bytes())
            (dets / f"{c}.view.npz").write_bytes((GATE_DETS / f"{c}.view.npz").read_bytes())
        logs = OUT / f"gate_{role}"
        subprocess.run([sys.executable, "-I", str(ROOT / "scripts/gate_side.py"), role, "--videos", *map(str, stops.DATA.glob("meva-video-*")),
                        "--detector", "none", "--dets", str(dets), "--out", str(logs), "--budget-min", "0"], check=True, capture_output=True)
        found = marks = logged = right = soon = 0
        for c in clips:
            log = json.loads((logs / c / "gate_log.json").read_text())
            ms = [m for m in json.loads((counts / f"{c}.json").read_text())["marks"] if not any(a <= m["t"] <= b for a, b in log["paused"])]
            pairs = pair_marks(log["crossings"], ms)
            found, marks, logged = found + len(pairs), marks + len(ms), logged + len(log["crossings"])
            right += sum(log["crossings"][i]["direction"] == ms[j]["dir"] for i, j in pairs)
            soon += sum(abs(log["crossings"][i]["time_s"] - ms[j]["t"]) <= 3 for i, j in pairs)
            print(c, f"{len(pairs)} of {len(ms)}, {len(log['crossings'])} logged")
        print(role, f"found {found} of {marks}, real {found} of {logged}, direction {right} of {found}, within 3 s {soon} of {found}")


def bay() -> None:
    dets = OUT / "bay_dets"
    dets.mkdir(parents=True, exist_ok=True)
    for p in BAY:
        prepare(BAY_DETS / p.name)
        (dets / p.name).write_bytes((OUT / "newer" / p.name).read_bytes())
        view = f"{p.stem}.view.npz"
        if (BAY_DETS / view).exists():
            (dets / view).write_bytes((BAY_DETS / view).read_bytes())
    subprocess.run([sys.executable, "-I", str(ROOT / "scripts/scene_run.py"), "--scene", str(ROOT / "selection/scenes/g424_bay.json"),
                    "--clips", *(p.stem for p in BAY), "--videos", *map(str, stops.DATA.glob("meva-video-*")),
                    "--detector", "none", "--dets", str(dets), "--out", str(OUT / "bay")], check=True, capture_output=True)
    bay_score.main(str(OUT / "bay/visits.json"), str(ROOT / "selection/scene_reference/bay_test.json"), str(OUT / "bay_score.json"))


def ready(video: str, info, out: queue.Queue) -> None:
    """Get the pictures ready while the graphics chip works on the one before."""
    for n, picture in enumerate(frames(video, newer.FPS, (newer.SIDE, newer.SIDE))):
        x = picture.astype(np.float32) / 255
        out.put((n / newer.FPS, ((x - newer.MEAN) / newer.STD).transpose(2, 0, 1)[None]))
    out.put(None)


def hour() -> None:
    """The same boxes as ``detect`` with less waiting: nothing under the lowest score that counts is looked at,
    and the next picture is made ready meanwhile. Each clip is checked against the boxes saved before."""
    newer.KEEP = 0.1 * SETTLED["cut_off"] / newer.SURE
    detector, began, clips = newer.NewDetector(SETTLED["evened"], READ / "cache"), time.time(), []
    run = detector.session.run
    for p in stops.practice_clips()[0][:12]:
        video, t0, q, rows = str(next(stops.DATA.glob(f"meva-video-*/{p.stem}*.avi"))), time.time(), queue.Queue(8), []
        info = probe(video)
        size = np.array([info.width, info.height] * 2)
        threading.Thread(target=ready, args=(video, info, q), daemon=True).start()
        while (got := q.get()) is not None:
            rows += [[got[0], c, s, *(np.array(b) * size)] for c, s, *b in detector.boxes(*run(["pred_boxes", "logits"], {"pixel_values": got[1]}))]
        before = Detections.load(READ / p.name).rows
        same = np.array(rows).shape == (want := before[before[:, 2] >= newer.KEEP]).shape and np.allclose(rows, want, atol=0.5)
        clips.append({"clip": p.stem, "seconds": round(time.time() - t0, 1), "same_boxes": bool(same)})
        print(clips[-1], flush=True)
    out = {"minutes_for_an_hour": round((time.time() - began) / 60, 1), "heat": newer.heat(),
           "memory_gb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9, 2), "clips": clips}
    (OUT / "time.json").write_text(json.dumps(out, indent=1) + "\n")
    print({k: v for k, v in out.items() if k != "clips"})


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("detect", "time", "score", "gate", "bay"):
        sys.exit(__doc__)
    {"detect": detect, "time": hour, "score": score, "gate": gate, "bay": bay}[sys.argv[1]]()
