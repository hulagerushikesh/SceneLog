"""Score a visit log against the builder's reference (planning/LOADING_BAY.md).

* Complete visits: a reference visit is found when one logged visit has both
  an arrival and a departure, each within 20 s (closest first, each used once).
* Time stayed is right when within 30 s.
* Partial visits (already there, or still there) are shown right when a
  logged visit has the known time within 20 s and the unknown one marked unknown.
* Every logged visit is then called real or not: matched above, or there the
  whole time (no arrival, no departure) up to the number of such vehicles in
  the reference. Anything else is made up or doubled.

Usage::

    .venv/bin/python scripts/bay_score.py runs/bay_test/visits.json selection/scene_reference/bay_test.json OUT.json
"""
from __future__ import annotations

import json
import sys

TOL_S, STAY_TOL_S = 20.0, 30.0


def sec(hms: str) -> float:
    h, m, s = (int(x) for x in hms.split(":"))
    return h * 3600 + m * 60 + s


def main(log_file: str, ref_file: str, out_file: str) -> int:
    log = json.loads(open(log_file).read())["visits"]
    ref = json.loads(open(ref_file).read())
    used: set[int] = set()
    rows = []
    found = stay_ok = 0
    for r in ref["complete_visits"]:
        a, b = sec(r["arrived"]), sec(r["left"])
        cands = [(abs(v["start_s"] - a) + abs(v["end_s"] - b), i) for i, v in enumerate(log)
                 if i not in used and v["arrived"] and v["departed"]
                 and abs(v["start_s"] - a) <= TOL_S and abs(v["end_s"] - b) <= TOL_S]
        hit = min(cands)[1] if cands else None
        row = {"ref": r["id"], "what": r["what"], "found": hit is not None}
        if hit is not None:
            used.add(hit)
            v = log[hit]
            err = abs((v["end_s"] - v["start_s"]) - (b - a))
            row.update(logged=[v["clock"], v["end_clock"]], stay_error_s=round(err, 1), stay_ok=err <= STAY_TOL_S)
            found += 1
            stay_ok += err <= STAY_TOL_S
        rows.append(row)
    partial_ok = 0
    for r in ref["partial_visits"]:
        cands = []
        for i, v in enumerate(log):
            if i in used:
                continue
            if r["arrived"] is None and v["departed"] and not v["arrived"] and abs(v["end_s"] - sec(r["left"])) <= TOL_S:
                cands.append((abs(v["end_s"] - sec(r["left"])), i))
            if r["left"] is None and v["arrived"] and not v["departed"] and abs(v["start_s"] - sec(r["arrived"])) <= TOL_S:
                cands.append((abs(v["start_s"] - sec(r["arrived"])), i))
        hit = min(cands)[1] if cands else None
        if hit is not None:
            used.add(hit)
            partial_ok += 1
        rows.append({"ref": r["id"], "what": r["what"], "shown_as_partial": hit is not None,
                     **({"logged": [log[hit]["clock"], log[hit]["end_clock"]]} if hit is not None else {})})
    whole_room = len(ref["whole_time"]) + ref.get("either_way_count", 0)
    whole = [i for i, v in enumerate(log) if i not in used and not v["arrived"] and not v["departed"]]
    real_whole = whole[:whole_room]
    real = len(used) + len(real_whole)
    not_real = [{"clock": v["clock"], "end_clock": v["end_clock"], "arrived": v["arrived"], "departed": v["departed"],
                 "box": [round(x) for x in v["box"]]}
                for i, v in enumerate(log) if i not in used and i not in real_whole]
    n_c = len(ref["complete_visits"])
    res = {
        "complete_found": f"{found} of {n_c}", "complete_found_share": round(found / n_c, 3) if n_c else None,
        "logged_real": f"{real} of {len(log)}", "logged_real_share": round(real / len(log), 3) if log else None,
        "stay_ok": f"{stay_ok} of {found}", "partials_shown_right": f"{partial_ok} of {len(ref['partial_visits'])}",
        "whole_time_logged": len(whole), "whole_time_room": whole_room,
        "enough_evidence": n_c >= 6, "rows": rows, "not_real": not_real,
    }
    open(out_file, "w").write(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k not in ("rows",)}, indent=1))
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
