"""School-pickup log: people getting into and out of cars (planning/SCHOOL_PICKUP.md).

``tune`` tries a small grid of get-in/get-out settings on the tuning clips
only, scored against MEVA's labels, and writes the chosen settings.
``test`` runs once on the test clips with those settings and writes the log
and the score. Detections are read from (or saved to) the detections folder.

Usage (isolated, it reads downloaded labels and video)::

    .venv/bin/python -I scripts/pickup_run.py tune --dets runs/bay_dets --out runs/pickup_tune.json
    .venv/bin/python -I scripts/pickup_run.py test --dets runs/bay_dets --videos DIR \
        --settings selection/pickup_settings.json --out runs/pickup_test
"""
from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gate_side import gate_tracker_config  # noqa: E402
from scenelog.events import RuleConfig, propose  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.tracking import Detections, detect_clip, track_detections  # noqa: E402

KINDS = {"person_enters_vehicle", "person_exits_vehicle"}
LABELS = ROOT.parent / "scenelog-data/meva-labels/annotation/DIVA-phase-2/MEVA/kitware"
DETECTOR = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"
SLACK_S = 5.0  # "within 5 s" (planning/SCHOOL_PICKUP.md)
TUNE = [
    "2018-03-11.11-15-01.11-20-01", "2018-03-11.11-20-01.11-25-01", "2018-03-11.11-25-01.11-30-01",
    "2018-03-11.11-30-01.11-35-01", "2018-03-11.11-35-01.11-40-01", "2018-03-11.11-40-01.11-45-01",
    "2018-03-11.11-45-01.11-50-01", "2018-03-11.11-50-01.11-55-01", "2018-03-11.11-55-01.12-00-01",
    "2018-03-13.15-55-02.16-00-02", "2018-03-13.16-00-02.16-05-02", "2018-03-13.16-05-02.16-10-02",
    "2018-03-13.16-10-03.16-15-02", "2018-03-13.16-20-03.16-25-03",
]
TEST = ["2018-03-15.15-10-00.15-15-00", "2018-03-15.15-15-00.15-20-00", "2018-03-15.15-55-00.16-00-00"]
GRID = {
    "rejoin_s": [0.0, 4.0, 8.0],
    "rejoin_heights": [1.0, 2.0],
    "rejoin_vehicle": [False, True],
    "min_person_track_s": [1.0, 2.0],
    "vehicle_margin": [0.1, 0.25],
    "max_end_speed": [0.0, 0.5, 1.0, 2.0],
    "merge_s": [0.0, 5.0],
}
MIN_FOUND = 0.75  # on tuning, keep a little room above the 70% bar


def load(clip: str, dets_dir: Path, videos: list[str]):
    name = f"{clip}.school.G424"
    f = dets_dir / f"{name}.npz"
    info = {}
    if f.exists():
        dets = Detections.load(f)
    else:
        video = next(p for d in videos for p in Path(d).glob(f"{name}*.avi"))
        dets, vi, secs = detect_clip(str(video), str(DETECTOR), 5.0)
        dets.save(f)
        info = {"detect_seconds": round(secs, 1), "video_seconds": round(vi.duration_s, 1)}
    act = list(LABELS.glob(f"*/*/{name}.activities.yml"))
    typ = list(LABELS.glob(f"*/*/{name}.types.yml"))
    labs = from_meva(act[0], typ[0], None, 30.0, KINDS) if act else []
    return name, track_detections(dets, gate_tracker_config()), labs, info


def score(data, cfg: RuleConfig) -> dict:
    n_lab = n_log = n_hit = 0
    for _, tracks, labs, _ in data:
        c = [x for x in propose(tracks, (1920, 1080), 300.0, cfg) if x.kind in KINDS]
        n_lab, n_log = n_lab + len(labs), n_log + len(c)
        n_hit += len(match(c, labs, slack_s=SLACK_S))
    return {"labelled": n_lab, "logged": n_log, "matched": n_hit,
            "found": round(n_hit / n_lab, 3) if n_lab else 0.0,
            "real": round(n_hit / n_log, 3) if n_log else 0.0}


def tune(args) -> int:
    data = [load(c, Path(args.dets), []) for c in TUNE]
    rows = []
    for values in itertools.product(*GRID.values()):
        cfg = dataclasses.replace(RuleConfig(), **dict(zip(GRID, values, strict=True)))
        rows.append((score(data, cfg), {k: getattr(cfg, k) for k in GRID}))
    ok = [r for r in rows if r[0]["found"] >= MIN_FOUND] or rows
    ok.sort(key=lambda r: (-r[0]["real"], -r[0]["found"]))
    print("phase-1 settings:", score(data, RuleConfig()))
    for s, k in ok[:8]:
        print(s, k)
    Path(args.out).write_text(json.dumps({"chosen": ok[0][1], "score": ok[0][0], "grid": GRID,
                                          "min_found": MIN_FOUND, "tried": len(rows)}, indent=1) + "\n")
    return 0


def test(args) -> int:
    settings = json.loads(Path(args.settings).read_text())["settings"]
    cfg = dataclasses.replace(RuleConfig(), **settings)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    data = [load(c, Path(args.dets), args.videos) for c in TEST]
    log, rows = [], []
    for name, tracks, labs, info in data:
        c = [x for x in propose(tracks, (1920, 1080), 300.0, cfg) if x.kind in KINDS]
        pairs = match(c, labs, slack_s=SLACK_S)
        for i, x in enumerate(c):
            log.append({"clip": name, "kind": x.kind, "time_s": round(x.time_s, 1),
                        "person_box": x.person_box, "vehicle_box": x.vehicle_box, "matches_label": i in pairs})
        hit = set(pairs.values())
        for j, lab in enumerate(labs):
            rows.append({"clip": name, "kind": lab.kind, "start_s": round(lab.start_s, 1),
                         "end_s": round(lab.end_s, 1), "found": j in hit})
        if info:
            print(json.dumps({"clip": name, **info}), flush=True)
    result = score(data, cfg) | {"minutes": round((time.perf_counter() - t0) / 60, 1),
                                 "enough_evidence": sum(len(d[2]) for d in data) >= 10}
    (out / "log.json").write_text(json.dumps({"settings": settings, "log": log}, indent=1) + "\n")
    (out / "score.json").write_text(json.dumps({"score": result, "labels": rows}, indent=1) + "\n")
    print(result)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["tune", "test"])
    ap.add_argument("--dets", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--videos", nargs="*", default=[])
    ap.add_argument("--settings")
    args = ap.parse_args()
    return tune(args) if args.mode == "tune" else test(args)


if __name__ == "__main__":
    sys.exit(main())
