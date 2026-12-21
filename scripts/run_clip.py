"""Run SceneLog on one video clip: video in, event list out.

Usage (isolated, because it reads downloaded video)::

    .venv/bin/python -I scripts/run_clip.py VIDEO --detector MODEL.onnx --out runs/NAME
        [--vlm-model M.gguf --vlm-mmproj P.gguf] [--max-seconds 60]

Writes ``events.json`` and ``events.md`` to the output folder. Without the
``--vlm-*`` options it reports the track-rule candidates only.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scenelog.pipeline import check_with_vlm, run_rules, to_events, write_outputs  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video")
    ap.add_argument("--detector", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--max-seconds", type=float, default=None)
    ap.add_argument("--vlm-model")
    ap.add_argument("--vlm-mmproj")
    ap.add_argument("--variant", choices=list("ABCD"), default="D",
                    help="how the model is asked (docs/WEEK2_DEV_VARIANTS.md); D is the chosen one")
    args = ap.parse_args()

    t0 = time.perf_counter()
    result, cands = run_rules(args.video, args.detector, args.fps, max_seconds=args.max_seconds)
    events = to_events(args.video, cands)
    summary = {
        "clip": Path(args.video).name,
        "detector": Path(args.detector).name,
        "sample_fps": args.fps,
        "video_seconds": round(result.frames / args.fps, 1),
        "tracking_seconds": round(result.seconds, 1),
        "tracks": len(result.tracks),
        "candidates": len(events),
    }
    if args.vlm_model:
        from scenelog.vlm import VARIANTS, ModelSpec, Server

        spec = ModelSpec(Path(args.vlm_model).stem, Path(args.vlm_model), Path(args.vlm_mmproj))
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        with Server(spec, log_path=out / "llama-server.log") as server:
            check_with_vlm(args.video, events, server, (result.info.width, result.info.height),
                           VARIANTS[args.variant])
        summary["vlm"] = spec.name
        summary["vlm_peak_memory_gb"] = round((server.peak_bytes or 0) / 1e9, 2)
        summary["confirmed"] = sum(1 for e in events if e.vlm_verdict)
    summary["total_seconds"] = round(time.perf_counter() - t0, 1)
    write_outputs(Path(args.out), events, summary)
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
