"""Score the gate alerts on the test half-hour (planning/GATE_ALERTS.md).

Expected alerts = the same rules applied to the builder's reference marks
(reference colour words: red and maroon are red, anything else is not).
An alert shown and an expected alert match when they have the same rule and
are at most 5 s apart, closest first, each used once.

Usage::

    .venv/bin/python -I scripts/alerts_score.py --site outputs/gate_search \
        --reference selection/stay_reference/test.json --out runs/alerts_test_score.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.alerts import alerts, clock_s  # noqa: E402

PAIR_S = 5
BAR = {"shown_of_expected": 0.90, "right_of_shown": 0.90}


def match(shown: list[dict], expected: list[dict]) -> list[tuple[int, int]]:
    cands = sorted((abs(a["s"] - e["s"]), i, j) for i, a in enumerate(shown) for j, e in enumerate(expected)
                   if a["rule"] == e["rule"] and abs(a["s"] - e["s"]) <= PAIR_S)
    ui, uj, out = set(), set(), []
    for _, i, j in cands:
        if i not in ui and j not in uj:
            ui.add(i)
            uj.add(j)
            out.append((i, j))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--rules", default=str(ROOT / "selection/gate_alert_rules.json"))
    ap.add_argument("--out")
    args = ap.parse_args()
    rules = json.loads(Path(args.rules).read_text())["rules"]
    ref = json.loads(Path(args.reference).read_text())
    base = clock_s("15:30:00")  # the test half-hour starts here (block_s counts from it)
    marks = [{"s": base + m["block_s"], "dir": m["dir"],
              "colour": "red" if m["vehicle"].split()[0] in ("red", "maroon") else "other"} for m in ref["marks"]]
    expected = alerts(marks, rules)
    shown = [a for a in json.loads((Path(args.site) / "alerts.json").read_text())
             if base <= a["s"] <= base + 1800]
    pairs = match(shown, expected)
    hh = lambda s: f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"  # noqa: E731
    res = {
        "expected": len(expected), "shown": len(shown), "matched": len(pairs),
        "shown_of_expected": round(len(pairs) / len(expected), 3) if expected else None,
        "right_of_shown": round(len(pairs) / len(shown), 3) if shown else None,
        "missed": [(e["rule"], hh(e["s"])) for j, e in enumerate(expected) if j not in {p[1] for p in pairs}],
        "extra": [(a["rule"], hh(a["s"])) for i, a in enumerate(shown) if i not in {p[0] for p in pairs}],
        "by_rule": {r["id"]: {"expected": sum(e["rule"] == r["id"] for e in expected),
                              "shown": sum(a["rule"] == r["id"] for a in shown)} for r in rules},
        "bars": BAR,
    }
    res["verdict"] = "pass" if all(res[k] is not None and res[k] >= v for k, v in BAR.items()) else "fail"
    text = json.dumps(res, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
