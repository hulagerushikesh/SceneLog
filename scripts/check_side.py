"""Stage 3 for a whole side: the chosen language model checks every candidate.

Reads the rules-only event lists written by ``run_side.py``, starts one model
server, asks about every candidate, stops the server, and writes the checked
event lists (with each event's verdict and one-line description) to a new
folder. Detection is not running at the same time.

Usage (isolated, it reads downloaded video)::

    .venv/bin/python -I scripts/check_side.py dev --rules runs/dev_rules --videos DIR \
        --model M.gguf --mmproj P.gguf --out runs/dev_full [--budget-min 35]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.pipeline import Event, check_with_vlm, write_outputs  # noqa: E402
from scenelog.vlm import VARIANTS, ModelSpec, Server  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("side", choices=["dev", "test"])
    ap.add_argument("--rules", required=True)
    ap.add_argument("--videos", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--mmproj", required=True)
    ap.add_argument("--extra", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget-min", type=float, default=35.0)
    ap.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    args = ap.parse_args()
    variant = VARIANTS[args.variant]

    sel = json.loads((ROOT / "selection/clips.json").read_text())
    spec = ModelSpec(Path(args.model).stem, Path(args.model), Path(args.mmproj), tuple(args.extra))
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    done = left = 0
    with Server(spec, log_path=out_root / "llama-server.log") as server:
        for entry in sel[args.side]:
            clip = entry["clip"]
            if (out_root / clip / "events.json").exists():
                continue
            if time.perf_counter() - start > args.budget_min * 60:
                left += 1
                continue
            data = json.loads((Path(args.rules) / clip / "events.json").read_text())
            summary = data["summary"]
            fields = Event.__dataclass_fields__
            events = [Event(**{k: v for k, v in e.items() if k in fields}) for e in data["events"]]
            for e in events:
                e.vehicle_box = tuple(e.vehicle_box)
                e.person_box = tuple(e.person_box) if e.person_box else None
            video = next(Path(args.videos).glob(f"{clip}*.avi"))
            t0 = time.perf_counter()
            check_with_vlm(str(video), events, server, (summary["width"], summary["height"]), variant)
            summary |= {
                "vlm": spec.name,
                "variant": variant.name,
                "vlm_median_s": sorted(e.vlm_seconds for e in events)[len(events) // 2] if events else None,
                "vlm_max_s": max((e.vlm_seconds for e in events), default=None),
                "vlm_seconds": round(time.perf_counter() - t0, 1),
                "confirmed": sum(1 for e in events if e.vlm_verdict),
                "rejected": sum(1 for e in events if e.vlm_verdict is False),
                "no_answer": sum(1 for e in events if e.vlm_verdict is None),
            }
            write_outputs(out_root / clip, events, summary)
            done += 1
            print(json.dumps({k: summary[k] for k in ("clip", "candidates", "confirmed", "rejected",
                                                      "no_answer", "vlm_seconds")}), flush=True)
    peak = (server.peak_bytes or 0) / 1e9
    print(f"checked {done} clips in {(time.perf_counter() - start) / 60:.1f} min, {left} left; "
          f"server peak memory {peak:.2f} GB", flush=True)
    (out_root / "server_peak.json").write_text(json.dumps({"peak_gb": round(peak, 3), "variant": variant.name}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
