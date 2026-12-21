"""Score gate logs against human counts (the four usefulness measures).

Matching, fixed before scoring: a log entry and a human mark are paired when
they are at most 5 s apart, closest pairs first, each used once; direction
is not used for pairing. Then:

* found = paired marks / human marks
* real = paired entries / log entries
* direction right = paired entries whose direction matches / paired entries
* on time = paired entries within 3 s of the mark / paired entries

Marks made while the log reports the camera off its home view (``paused``)
are left out and counted separately: the gate is not watched then.

Usage::

    .venv/bin/python -I scripts/gate_score.py --logs runs/gate_test --counts COUNT_DIR \
        [--clips CLIP ...] [--out runs/gate_test_score.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PAIR_S, ON_TIME_S = 5.0, 3.0
BAR = {"found": 0.90, "real": 0.90, "direction_right": 0.95, "on_time": 0.90}


def pair(log: list[dict], marks: list[dict]) -> list[tuple[int, int]]:
    cands = sorted((abs(c["time_s"] - m["t"]), i, j) for i, c in enumerate(log)
                   for j, m in enumerate(marks) if abs(c["time_s"] - m["t"]) <= PAIR_S)
    used_i, used_j, out = set(), set(), []
    for _, i, j in cands:
        if i not in used_i and j not in used_j:
            used_i.add(i)
            used_j.add(j)
            out.append((i, j))
    return out


def share(a: int, b: int) -> float | None:
    return round(a / b, 3) if b else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True)
    ap.add_argument("--counts", required=True)
    ap.add_argument("--clips", nargs="*")
    ap.add_argument("--out")
    args = ap.parse_args()
    clips = args.clips or sorted(p.stem for p in Path(args.counts).glob("*.json"))
    tot = {"marks": 0, "entries": 0, "paired": 0, "direction_right": 0, "on_time": 0}
    per = {}
    for clip in clips:
        counts = json.loads((Path(args.counts) / f"{clip}.json").read_text())
        logj = json.loads((Path(args.logs) / clip / "gate_log.json").read_text())
        log = logj["crossings"]
        # times when the log reports the camera off its home view are not
        # watched by the gate, so human marks inside them are left out
        paused = logj.get("paused", [])
        marks = [m for m in counts["marks"] if not any(a <= m["t"] <= b for a, b in paused)]
        pairs = pair(log, marks)
        row = {"marks": len(marks), "entries": len(log), "paired": len(pairs),
               "direction_right": sum(log[i]["direction"] == marks[j]["dir"] for i, j in pairs),
               "on_time": sum(abs(log[i]["time_s"] - marks[j]["t"]) <= ON_TIME_S for i, j in pairs),
               "finished": counts.get("finished", False),
               "marks_in_unwatched_time": len(counts["marks"]) - len(marks),
               "share_on_home_view": logj.get("share_on_home_view"),
               "missed_marks": [marks[j] for j in range(len(marks)) if j not in {b for _, b in pairs}],
               "extra_entries": [log[i]["time_s"] for i in range(len(log)) if i not in {a for a, _ in pairs}]}
        per[clip] = row
        for k in tot:
            tot[k] += row[k]
        print(clip, {k: v for k, v in row.items() if k not in ("missed_marks", "extra_entries")})
    result = {
        "found": share(tot["paired"], tot["marks"]),
        "real": share(tot["paired"], tot["entries"]),
        "direction_right": share(tot["direction_right"], tot["paired"]),
        "on_time": share(tot["on_time"], tot["paired"]),
    }
    passed = {k: (v is not None and v >= BAR[k]) for k, v in result.items()}
    print("totals", tot)
    print("result", result, "passed", passed, "ALL PASS" if all(passed.values()) else "NOT ALL PASS")
    if args.out:
        Path(args.out).write_text(json.dumps({"totals": tot, "result": result, "bar": BAR,
                                              "passed": passed, "per_clip": per}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
