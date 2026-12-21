"""Apply the fixed week-2 rule (docs/WEEK2_DEV_VARIANTS.md) to checked answers.

For each variant folder: real alerts kept (out of the rules' real alerts),
false alerts removed, seconds per question (median, slowest) and the server's
peak memory. Then picks a variant by the written rule. An alert is removed only
on a clear NO.

Usage (isolated, it reads downloaded labels)::

    .venv/bin/python -I scripts/compare_variants.py --rules runs/dev_rules \
        --variants A=runs/dev_variant_A B=... --labels LABEL_DIR BOX_DIR \
        [--keep-line 0.80] [--out runs/dev_variants.json]
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import EVENT_TYPES  # noqa: E402
from scenelog.events import Candidate  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402

KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"
ORDER = "ABCD"
TIE = 2  # alerts
GATES = {"median_s": 8.0, "max_s": 30.0, "peak_gb": 3.0}


def label_file(roots: list[Path], clip: str, ext: str) -> Path:
    for root in roots:
        hits = list((root / KITWARE).glob(f"*/*/{clip}.{ext}.yml"))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{clip}.{ext}.yml")


def candidates(events: list[dict]) -> list[Candidate]:
    return [Candidate(e["kind"], e["time_s"], e["vehicle_track_id"], e["person_track_id"],
                      tuple(e["vehicle_box"]), tuple(e["person_box"]) if e["person_box"] else None)
            for e in events]


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    """95% Wilson interval for k out of n, as shares."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return [round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)]


def choose(rows: dict[str, dict], keep_line: float) -> tuple[str, str]:
    ok = {k: r for k, r in rows.items() if r["gates_passed"]}
    if not ok:
        return "", "no variant passed the speed and memory gates"
    over = {k: r for k, r in ok.items() if r["real_kept_share"] >= keep_line}
    if over:
        key, why = "false_removed", f"reached real kept >= {keep_line:.0%}; most false removed"
        pool = over
    else:
        key, why = "real_kept", f"none reached {keep_line:.0%} real kept; most real kept"
        pool = ok
    best = max(r[key] for r in pool.values())
    tied = [k for k in ORDER if k in pool and best - pool[k][key] <= TIE]
    return tied[0], why + (f" (tie within {TIE} alerts among {', '.join(tied)}; simplest first)"
                           if len(tied) > 1 else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--side", choices=["dev", "test"], default="dev")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--variants", nargs="+", required=True, help="NAME=FOLDER")
    ap.add_argument("--labels", nargs="+", required=True)
    ap.add_argument("--keep-line", type=float, default=0.80)
    ap.add_argument("--out")
    args = ap.parse_args()
    roots = [Path(p) for p in args.labels]
    sel = json.loads((ROOT / "selection/clips.json").read_text())
    folders = dict(v.split("=", 1) for v in args.variants)

    # Which rules-only candidates are real (match a label)? Same for every variant.
    real: dict[tuple[str, int], bool] = {}
    for entry in sel[args.side]:
        clip = entry["clip"]
        data = json.loads((Path(args.rules) / clip / "events.json").read_text())
        fps = data["summary"].get("video_fps", 30.0)
        labs = from_meva(label_file(roots, clip, "activities"), label_file(roots, clip, "types"),
                         label_file(roots, clip, "geom"), fps, set(EVENT_TYPES))
        pairs = match(candidates(data["events"]), labs)
        for i in range(len(data["events"])):
            real[(clip, i)] = i in pairs
    n_real = sum(real.values())
    n_false = len(real) - n_real

    rows = {}
    for name, folder in sorted(folders.items()):
        kept_real = removed_false = no_answer = 0
        secs = []
        by_kind = {k: {"real": 0, "real_kept": 0, "false": 0, "false_removed": 0} for k in EVENT_TYPES}
        for entry in sel[args.side]:
            clip = entry["clip"]
            events = json.loads((Path(folder) / clip / "events.json").read_text())["events"]
            for i, e in enumerate(events):
                is_real = real[(clip, i)]
                kept = e.get("vlm_verdict") is not False
                no_answer += e.get("vlm_verdict") is None
                secs.append(e["vlm_seconds"])
                b = by_kind[e["kind"]]
                if is_real:
                    b["real"] += 1
                    b["real_kept"] += kept
                    kept_real += kept
                else:
                    b["false"] += 1
                    b["false_removed"] += not kept
                    removed_false += not kept
        peak_file = Path(folder) / "server_peak.json"
        peak = json.loads(peak_file.read_text())["peak_gb"] if peak_file.exists() else None
        row = {
            "real_kept": kept_real, "real": n_real, "real_kept_share": round(kept_real / n_real, 3),
            "false_removed": removed_false, "false": n_false,
            "false_removed_share": round(removed_false / n_false, 3),
            "no_answer": no_answer,
            "median_s": round(statistics.median(secs), 2), "max_s": round(max(secs), 2),
            "peak_gb": peak, "by_kind": by_kind,
            "real_kept_95ci": wilson(kept_real, n_real),
            "false_removed_95ci": wilson(removed_false, n_false),
        }
        row["gates_passed"] = (row["median_s"] <= GATES["median_s"] and row["max_s"] <= GATES["max_s"]
                               and peak is not None and peak <= GATES["peak_gb"])
        rows[name] = row
        print(name, json.dumps({k: v for k, v in row.items() if k != "by_kind"}))

    pick, why = choose(rows, args.keep_line)
    print(f"chosen: {pick or 'none'} -- {why}")
    if args.out:
        Path(args.out).write_text(json.dumps({"keep_line": args.keep_line, "chosen": pick, "why": why,
                                              "variants": rows}, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
