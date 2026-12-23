"""Bring the past test runs into the one memory file, so the app opens with a diary in it.

Usage::

    .venv/bin/python -I scripts/remember_runs.py --store outputs/scenelog.db
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.remember import remember_run  # noqa: E402
from scenelog.scene import load_scene  # noqa: E402
from scenelog.store import Store  # noqa: E402

PAST = [  # camera name in the app, scene file, run folder
    ("Main gate", "g336_gate", "scene_gate"),
    ("Drop-off plaza", "g336_plaza", "scene_plaza_test"),
    ("Loading bay", "g424_bay", "bay_tune_seen"),
    ("Loading bay", "g424_bay", "bay_test_seen"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    args = ap.parse_args()
    store = Store(args.store)
    for name, scene, run in PAST:
        _, n = remember_run(store, ROOT / "runs" / run, load_scene(ROOT / f"selection/scenes/{scene}.json"), name,
                            videos=sorted((ROOT.parent / "scenelog-data").glob("meva-video-*")),
                            dets=[ROOT / "runs/gate_dets", ROOT / "runs/bay_dets"])
        print(json.dumps({"camera": name, "run": run, "diary_lines": n}))
    print(json.dumps({"diary_lines": len(store.diary()), "alerts": len(store.alerts())}))
    store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
