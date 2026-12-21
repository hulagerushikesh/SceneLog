"""Score one side's event lists against MEVA labels (dev only in week 1).

For each event type: labelled events, candidates, matches, precision and
recall, for the track rules alone and, when the language model has checked the
candidates, for the confirmed ones only. Matching follows
``scenelog.matching`` (same type, time inside the labelled span +-2 s, vehicle
boxes overlapping when known).

Usage (isolated, it reads downloaded labels)::

    .venv/bin/python -I scripts/score_side.py dev --runs runs/dev_rules \
        --labels LABEL_DIR BOX_DIR [--out runs/dev_rules_score.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import EVENT_TYPES  # noqa: E402
from scenelog.events import Candidate  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402

KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"


def label_file(roots: list[Path], clip: str, ext: str) -> Path:
    for root in roots:
        hits = list((root / KITWARE).glob(f"*/*/{clip}.{ext}.yml"))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{clip}.{ext}.yml")


def ratio(a: int, b: int) -> float | None:
    return round(a / b, 3) if b else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["dev", "test"])
    ap.add_argument("--runs", required=True)
    ap.add_argument("--labels", required=True, nargs="+")
    ap.add_argument("--out")
    args = ap.parse_args()
    roots = [Path(p) for p in args.labels]
    sel = json.loads((ROOT / "selection/clips.json").read_text())

    tally = {k: {"labelled": 0, "rules": 0, "rules_matched": 0, "checked": 0,
                 "confirmed": 0, "confirmed_matched": 0} for k in EVENT_TYPES}
    for entry in sel[args.side]:
        clip = entry["clip"]
        data = json.loads((Path(args.runs) / clip / "events.json").read_text())
        fps = data["summary"].get("video_fps", 30.0)
        events = data["events"]
        cands = [Candidate(e["kind"], e["time_s"], e["vehicle_track_id"], e["person_track_id"],
                           tuple(e["vehicle_box"]), tuple(e["person_box"]) if e["person_box"] else None)
                 for e in events]
        labs = from_meva(label_file(roots, clip, "activities"), label_file(roots, clip, "types"),
                         label_file(roots, clip, "geom"), fps, set(EVENT_TYPES))
        for lab in labs:
            tally[lab.kind]["labelled"] += 1
        pairs = match(cands, labs)
        for i, (c, e) in enumerate(zip(cands, events, strict=True)):
            t = tally[c.kind]
            t["rules"] += 1
            t["rules_matched"] += i in pairs
            checked = e.get("vlm_verdict") is not None or bool(e.get("vlm_description") or e.get("vlm_raw"))
            t["checked"] += checked
            # An alert is removed only on a clear NO (docs/WEEK2_DEV_VARIANTS.md).
            if checked and e.get("vlm_verdict") is not False:
                t["confirmed"] += 1
        # Confirmed-only is scored as its own list, so a rejected true candidate
        # cannot be replaced by another one.
        kept = [i for i, e in enumerate(events)
                if (e.get("vlm_verdict") is not None or e.get("vlm_description") or e.get("vlm_raw"))
                and e.get("vlm_verdict") is not False]
        pairs_kept = match([cands[i] for i in kept], labs)
        for j in pairs_kept:
            tally[cands[kept[j]].kind]["confirmed_matched"] += 1

    rows = {}
    total = {k: sum(t[k] for t in tally.values()) for k in next(iter(tally.values()))}
    for kind, t in list(tally.items()) + [("all", total)]:
        rows[kind] = t | {
            "rules_precision": ratio(t["rules_matched"], t["rules"]),
            "rules_recall": ratio(t["rules_matched"], t["labelled"]),
            "confirmed_precision": ratio(t["confirmed_matched"], t["confirmed"]),
            "confirmed_recall": ratio(t["confirmed_matched"], t["labelled"]),
        }
        print(kind, json.dumps(rows[kind]))
    if args.out:
        Path(args.out).write_text(json.dumps(rows, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
