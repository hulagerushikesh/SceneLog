"""Score the two new scene jobs against the builder's references (planning/GENERIC.md).

* line (footpath): marks and log entries paired when at most 5 s apart,
  closest first, each used once; spans the reference leaves out are left
  out on both sides. found = paired / marks, real = paired / entries.
* area (plaza): alerts from the scene's stay_longer rule. An alert is real
  when it falls inside a reference stop over the limit (10 s slack), each
  stop used once; an alert on a borderline stop is neither real nor false.

Usage::

    .venv/bin/python -I scripts/scene_score.py line --events runs/scene_foot_test/all_events.json \
        --reference selection/scene_reference/footpath_test.json
    .venv/bin/python -I scripts/scene_score.py area --events runs/scene_plaza_test/all_events.json \
        --reference selection/scene_reference/plaza_test.json --scene selection/scenes/g336_plaza.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.alerts import alerts, clock_s  # noqa: E402

PAIR_S, SLACK_S = 5, 10
BAR = {"found": 0.90, "real": 0.90}


def share(n, d):
    return round(n / d, 3) if d else None


def score_line(events, ref):
    excl = [(clock_s(a), clock_s(b)) for a, b in ref.get("excluded", [])]
    keep = lambda s: not any(a <= s <= b for a, b in excl)  # noqa: E731
    log = [e for e in events if e["event"] == "cross" and keep(e["s"])]
    marks = [dict(m, s=clock_s(m["clock"])) for m in ref["marks"] if keep(clock_s(m["clock"]))]
    cands = sorted((abs(e["s"] - m["s"]), i, j) for i, e in enumerate(log) for j, m in enumerate(marks)
                   if abs(e["s"] - m["s"]) <= PAIR_S)
    ui, uj, pairs = set(), set(), []
    for _, i, j in cands:
        if i not in ui and j not in uj:
            ui.add(i)
            uj.add(j)
            pairs.append((i, j))
    return {"marks": len(marks), "entries": len(log), "paired": len(pairs),
            "found": share(len(pairs), len(marks)), "real": share(len(pairs), len(log)),
            "direction_right": share(sum(log[i]["dir"] == marks[j]["dir"] for i, j in pairs), len(pairs)),
            "missed": [m["clock"] + " " + m["dir"] for j, m in enumerate(marks) if j not in uj],
            "extra": [e["clock"] + " " + e["dir"] for i, e in enumerate(log) if i not in ui],
            "left_out_entries": sum(1 for e in events if e["event"] == "cross" and not keep(e["s"]))}


def score_area(events, ref, rules):
    raised = alerts(events, [r for r in rules if r["type"] == "stay_longer"])
    stops = [(clock_s(x["from"]), clock_s(x["to"])) for x in ref["over_1_min"]]
    border = [(clock_s(x["from"]), clock_s(x["to"])) for x in ref.get("borderline", [])]
    used, real, neutral = set(), 0, 0
    detail = []
    hms = lambda s: f"{int(s) // 3600:02d}:{int(s) // 60 % 60:02d}:{int(s) % 60:02d}"  # noqa: E731
    for a in raised:
        hit = next((k for k, (s0, s1) in enumerate(stops) if k not in used and s0 - SLACK_S <= a["s"] <= s1 + SLACK_S), None)
        if hit is not None:
            used.add(hit)
            real += 1
            verdict = "real"
        elif any(s0 - SLACK_S <= a["s"] <= s1 + SLACK_S for s0, s1 in border):
            neutral += 1
            verdict = "borderline stop"
        else:
            verdict = "false"
        e = events[a["index"]]
        detail.append({"alert_at": hms(a["s"]), "stop": f"{e['clock']}-{e['end_clock']}", "verdict": verdict})
    judged = len(raised) - neutral
    return {"stops_over_limit": len(stops), "alerts": len(raised), "real": real, "borderline": neutral,
            "found": share(len(used), len(stops)), "real_share": share(real, judged), "alerts_detail": detail,
            "stays_seen": len([e for e in events if e["event"] == "stay"])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["line", "area"])
    ap.add_argument("--events", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--scene")
    ap.add_argument("--out")
    args = ap.parse_args()
    events = json.loads(Path(args.events).read_text())["events"]
    ref = json.loads(Path(args.reference).read_text())
    if args.kind == "line":
        res = score_line(events, ref)
        ok = all(res[k] is not None and res[k] >= v for k, v in BAR.items())
    else:
        res = score_area(events, ref, json.loads(Path(args.scene).read_text())["rules"])
        ok = res["found"] is not None and res["found"] >= BAR["found"] and (res["real_share"] or 0) >= BAR["real"]
    res["bars"] = BAR
    res["verdict"] = "pass" if ok else "fail"
    text = json.dumps(res, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
