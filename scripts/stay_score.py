"""Score time-stayed matches against the builder's reference (planning/TIME_STAYED.md).

The reference lists every crossing of the block, each with a vehicle id;
an In and a later Out with the same id are a "true pair". Log entries are
first paired with reference marks the same way as the gate score (at most
5 s apart, closest first, each used once). Then:

* pairs found = true pairs matched correctly / true pairs whose In and Out
  are both paired with a log entry
* matches right = correct matches / all matches SceneLog made
* stay on time = correct matches whose stay is within 10 s of the
  reference / correct matches
* end to end (reported, not a bar) = correct matches / all true pairs
* speed = matching seconds / gate-log detection seconds for the block

Fewer than 5 true pairs in the reference gives "not enough evidence".

Usage::

    .venv/bin/python -I scripts/stay_score.py --stays runs/stay_test/stays.json \
        --reference selection/stay_reference/test.json --logs runs/gate_stay \
        --out runs/stay_test_score.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PAIR_S, STAY_S, MIN_PAIRS = 5.0, 10.0, 5
BAR = {"pairs_found": 0.80, "matches_right": 0.90, "stay_on_time": 0.95, "speed": 0.10}


def pair_marks(entries: list[dict], marks: list[dict]) -> dict[int, int]:
    """log entry index -> reference mark index."""
    cands = sorted((abs(e["block_s"] - m["block_s"]), i, j) for i, e in enumerate(entries)
                   for j, m in enumerate(marks) if abs(e["block_s"] - m["block_s"]) <= PAIR_S)
    used_i, used_j, out = set(), set(), {}
    for _, i, j in cands:
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            out[i] = j
    return out


def true_pairs(marks: list[dict]) -> list[tuple[int, int]]:
    """(in mark, out mark) of the same vehicle, the Out being the next Out after the In."""
    out = []
    for a, m in enumerate(marks):
        if m["dir"] != "in":
            continue
        later = [b for b, n in enumerate(marks) if n["vehicle"] == m["vehicle"] and n["dir"] == "out"
                 and n["block_s"] > m["block_s"]]
        if later:
            b = min(later, key=lambda b: marks[b]["block_s"])
            nxt_in = [c for c, n in enumerate(marks) if n["vehicle"] == m["vehicle"] and n["dir"] == "in"
                      and m["block_s"] < n["block_s"] < marks[b]["block_s"]]
            if not nxt_in:
                out.append((a, b))
    return out


def score(stays: dict, ref: dict, detect_s: float) -> dict:
    entries, marks = stays["entries"], sorted(ref["marks"], key=lambda m: m["block_s"])
    e2m = pair_marks(entries, marks)
    m2e = {j: i for i, j in e2m.items()}
    tp = true_pairs(marks)
    tp_set = set(tp)
    matches = [s for s in stays["stays"] if s["in_entry"] is not None and s["out_entry"] is not None]
    correct, on_time, detail = 0, 0, []
    for s in matches:
        a, b = e2m.get(s["in_entry"]), e2m.get(s["out_entry"])
        ok = a is not None and b is not None and (a, b) in tp_set
        good_time = False
        if ok:
            correct += 1
            ref_stay = marks[b]["block_s"] - marks[a]["block_s"]
            good_time = abs(s["stayed_s"] - ref_stay) <= STAY_S
            on_time += good_time
        detail.append({"arrived": s["arrived"], "left": s["left"], "stayed_s": s["stayed_s"], "right": ok,
                       "vehicle": marks[a]["vehicle"] if a is not None else None, "stay_on_time": good_time})
    logged_tp = [(a, b) for a, b in tp if a in m2e and b in m2e]

    def share(n, d):
        return round(n / d, 3) if d else None

    res = {
        "true_pairs": len(tp), "true_pairs_both_logged": len(logged_tp), "matches": len(matches),
        "correct": correct,
        "pairs_found": share(sum(1 for a, b in logged_tp if any(
            e2m.get(s["in_entry"]) == a and e2m.get(s["out_entry"]) == b for s in matches)), len(logged_tp)),
        "matches_right": share(correct, len(matches)),
        "stay_on_time": share(on_time, correct),
        "end_to_end": share(correct, len(tp)),
        "speed": share(stays["seconds"], detect_s),
        "matches_detail": detail,
    }
    if len(tp) < MIN_PAIRS:
        res["verdict"] = "not enough evidence"
    else:
        ok = all(res[k] is not None and (res[k] <= v if k == "speed" else res[k] >= v) for k, v in BAR.items())
        res["verdict"] = "pass" if ok else "fail"
    res["bars"] = BAR
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stays", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--logs", required=True)
    ap.add_argument("--out")
    args = ap.parse_args()
    stays = json.loads(Path(args.stays).read_text())
    ref = json.loads(Path(args.reference).read_text())
    clips = sorted({e["clip"] for e in stays["entries"]} | {m["clip"] for m in ref["marks"]})
    detect_s = 0.0
    for c in clips:
        p = Path(args.logs) / c / "gate_log.json"
        if p.exists():
            detect_s += json.loads(p.read_text()).get("detect_seconds") or 300.0
    res = score(stays, ref, detect_s or 1.0)
    text = json.dumps(res, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
