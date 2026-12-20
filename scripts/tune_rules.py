"""Tune the track-rule thresholds on dev clips only, from saved tracks.

The rules alone are the baseline the language model must beat, so they are
tuned for their own best F1 (balance of precision and recall) on dev, not
left weak. Two small grids, decided before running:

1. vehicle stop/start settings, scored on the two vehicle event types;
2. with the best of (1), the person get-in/get-out settings, scored on the
   two person event types.

Usage (isolated, it reads downloaded labels)::

    .venv/bin/python -I scripts/tune_rules.py --runs runs/dev_rules --labels LABEL_DIR BOX_DIR
"""
from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import EVENT_TYPES  # noqa: E402
from scenelog.events import RuleConfig, propose  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.tracking import TrackingResult  # noqa: E402

KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"
VEHICLE_GRID = {
    "moving_speed": [0.15, 0.20, 0.30],
    "still_speed": [0.06, 0.10, 0.15],
    "min_still_s": [0.4, 1.0, 2.0, 3.0],
    "min_moving_s": [1.0, 2.0],
    "speed_window_s": [0.6, 1.0],
}
PERSON_GRID = {
    "vehicle_margin": [0.25, 0.5],
    "min_person_track_s": [0.4, 1.0],
    "vehicle_time_slack_s": [1.0, 3.0],
    "edge_margin": [0.0, 0.02],
}


def label_file(roots, clip, ext):
    for root in roots:
        hits = list((root / KITWARE).glob(f"*/*/{clip}.{ext}.yml"))
        if hits:
            return hits[0]
    raise FileNotFoundError(clip)


def score(data, cfg: RuleConfig, kinds: set[str]) -> dict:
    n_lab = n_cand = n_hit = 0
    for result, labs in data:
        cands = [c for c in propose(result.tracks, (result.info.width, result.info.height),
                                    result.frames / 5.0, cfg) if c.kind in kinds]
        ls = [lab for lab in labs if lab.kind in kinds]
        n_lab += len(ls)
        n_cand += len(cands)
        n_hit += len(match(cands, ls))
    p = n_hit / n_cand if n_cand else 0.0
    r = n_hit / n_lab if n_lab else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"labelled": n_lab, "candidates": n_cand, "matched": n_hit,
            "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


def search(data, base: RuleConfig, grid: dict, kinds: set[str]):
    rows = []
    for values in itertools.product(*grid.values()):
        cfg = dataclasses.replace(base, **dict(zip(grid, values, strict=True)))
        if cfg.still_speed >= cfg.moving_speed:
            continue
        rows.append((score(data, cfg, kinds), cfg))
    rows.sort(key=lambda x: (-x[0]["f1"], -x[0]["recall"]))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--labels", required=True, nargs="+")
    ap.add_argument("--out", default="runs/rules_tuning.json")
    args = ap.parse_args()
    roots = [Path(p) for p in args.labels]
    sel = json.loads((ROOT / "selection/clips.json").read_text())

    data = []
    for entry in sel["dev"]:
        clip = entry["clip"]
        result = TrackingResult.load(Path(args.runs) / clip / "tracks.npz")
        labs = from_meva(label_file(roots, clip, "activities"), label_file(roots, clip, "types"),
                         label_file(roots, clip, "geom"), result.info.fps, set(EVENT_TYPES))
        data.append((result, labs))

    vkinds = {"vehicle_stops", "vehicle_starts"}
    pkinds = {"person_enters_vehicle", "person_exits_vehicle"}
    base = RuleConfig()
    print("defaults, vehicle:", score(data, base, vkinds))
    print("defaults, person: ", score(data, base, pkinds))
    vrows = search(data, base, VEHICLE_GRID, vkinds)
    best_v = vrows[0][1]
    prows = search(data, best_v, PERSON_GRID, pkinds)
    best = prows[0][1]
    for name, rows in (("vehicle", vrows), ("person", prows)):
        print(f"top {name} settings:")
        for s, cfg in rows[:5]:
            keys = VEHICLE_GRID if name == "vehicle" else PERSON_GRID
            print("  ", s, {k: getattr(cfg, k) for k in keys})
    final = {k: score(data, best, {k}) for k in EVENT_TYPES} | {"all": score(data, best, set(EVENT_TYPES))}
    for k, v in final.items():
        print(k, v)
    Path(args.out).write_text(json.dumps({
        "defaults": dataclasses.asdict(base), "best": dataclasses.asdict(best), "best_scores": final,
        "vehicle_grid": VEHICLE_GRID, "person_grid": PERSON_GRID, "configs_tried": len(vrows) + len(prows),
    }, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
