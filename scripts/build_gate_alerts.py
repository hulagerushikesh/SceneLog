"""Build the gate alerts page (planning/GATE_ALERTS.md) next to the search page.

Reads the search page's ``data.json`` (run ``build_gate_search.py`` first)
and the rules in selection/gate_alert_rules.json, works out every alert, and
writes ``alerts.html`` into the same folder, reusing its pictures and clips.
"Not useful" choices are kept in the browser, so they survive reopening the
page.

Usage::

    .venv/bin/python -I scripts/build_gate_alerts.py --site outputs/gate_search
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.alerts import alerts, clock_s  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--rules", default=str(ROOT / "selection/gate_alert_rules.json"))
    args = ap.parse_args()
    t0 = time.perf_counter()
    site = Path(args.site)
    data = json.loads((site / "data.json").read_text())
    rules = json.loads(Path(args.rules).read_text())["rules"]
    rows = data["rows"]
    crossings = [{"s": clock_s(r["clock"]), "dir": r["dir"], "colour": r["colour"]} for r in rows]
    found = alerts(crossings, rules)
    page = (ROOT / "scripts/gate_alerts_page.html").read_text()
    page = page.replace("__DATA__", json.dumps({"rows": rows, "alerts": found, "rules": rules,
                                                 "camera": data["camera"], "date": data["date"]}))
    (site / "alerts.html").write_text(page)
    (site / "alerts.json").write_text(json.dumps(found, indent=1) + "\n")
    print(json.dumps({"crossings": len(rows), "alerts": len(found),
                      "seconds": round(time.perf_counter() - t0, 2)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
