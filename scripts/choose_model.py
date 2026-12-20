"""Apply the vision-language model rule in docs/MODEL_CHOICE.md on dev clips.

Takes the track-rule candidates already written by ``run_clip.py`` (rules
only) for each dev clip, matches them to MEVA labels, draws 10 matched and 10
unmatched candidates (seed 20261220, spread across the four event types), and
asks each model about the same 20. Records the YES/NO score, the time per
call, and the server's peak memory, then applies the gates and the pick rule.

One model server runs at a time and is stopped after its 20 questions.

Usage (isolated, it reads downloaded data)::

    .venv/bin/python -I scripts/choose_model.py --runs runs/dev_rules --videos DIR \
        --labels DIR --models DIR --out runs/model_choice.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import EVENT_TYPES  # noqa: E402
from scenelog.crops import event_stills  # noqa: E402
from scenelog.events import Candidate  # noqa: E402
from scenelog.matching import from_meva, match  # noqa: E402
from scenelog.tracking import probe  # noqa: E402
from scenelog.vlm import ModelSpec, Server  # noqa: E402

SEED = 20261220
N_MATCHED = N_UNMATCHED = 10
MAX_PEAK_GB = 3.0
MAX_MEDIAN_S = 8.0
MAX_CALL_S = 30.0
TIE_POINTS = 1
KITWARE = "annotation/DIVA-phase-2/MEVA/kitware"
MODELS = {  # folder under --models -> (text model file, image encoder file, compatibility switches)
    "moondream2": ("moondream2-text-model-Q4_K_M.gguf", "moondream2-mmproj-f16-20250414.gguf",
                   ("--no-jinja",)),
    "smolvlm2-2.2b": ("SmolVLM2-2.2B-Instruct-Q4_K_M.gguf", "mmproj-SmolVLM2-2.2B-Instruct-Q8_0.gguf", ()),
    "qwen3-vl-2b": ("Qwen3VL-2B-Instruct-Q4_K_M.gguf", "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf", ()),
}


def spread_sample(items: list, n: int, rng: random.Random) -> list:
    """Draw n items, taking event types in turn so they are spread evenly."""
    by_kind = {k: [x for x in items if x[1].kind == k] for k in EVENT_TYPES}
    for k in by_kind:
        rng.shuffle(by_kind[k])
    out = []
    while len(out) < n and any(by_kind.values()):
        for k in EVENT_TYPES:
            if by_kind[k] and len(out) < n:
                out.append(by_kind[k].pop())
    return out


def label_file(roots: list[Path], clip: str, ext: str) -> Path:
    """Find a clip's label file in any of the label folders (labels, boxes)."""
    for root in roots:
        hits = list((root / KITWARE).glob(f"*/*/{clip}.{ext}.yml"))
        if hits:
            return hits[0]
    raise FileNotFoundError(f"{clip}.{ext}.yml")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--videos", required=True)
    ap.add_argument("--labels", required=True, nargs="+", help="label folder(s): labels and boxes")
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    labels = [Path(p) for p in args.labels]
    sel = json.loads((ROOT / "selection/clips.json").read_text())

    matched, unmatched = [], []
    for entry in sel["dev"]:
        clip = entry["clip"]
        video = next(Path(args.videos).glob(f"{clip}*.avi"))
        info = probe(str(video))
        events = json.loads((Path(args.runs) / clip / "events.json").read_text())["events"]
        cands = [Candidate(e["kind"], e["time_s"], e["vehicle_track_id"], e["person_track_id"],
                           tuple(e["vehicle_box"]), tuple(e["person_box"]) if e["person_box"] else None)
                 for e in events]
        labs = from_meva(label_file(labels, clip, "activities"), label_file(labels, clip, "types"),
                         label_file(labels, clip, "geom"), info.fps, set(EVENT_TYPES))
        pairs = match(cands, labs)
        for i, c in enumerate(cands):
            (matched if i in pairs else unmatched).append((str(video), c, info))

    rng = random.Random(SEED)
    chosen = ([(v, c, i, True) for v, c, i in spread_sample(matched, N_MATCHED, rng)]
              + [(v, c, i, False) for v, c, i in spread_sample(unmatched, N_UNMATCHED, rng)])
    print(f"{len(matched)} matched and {len(unmatched)} unmatched dev candidates; using {len(chosen)}")
    stills = [event_stills(v, c.time_s, (i.width, i.height), c.vehicle_box, c.person_box)
              for v, c, i, _ in chosen]

    results = []
    for folder, (text_file, proj_file, extra) in MODELS.items():
        spec = ModelSpec(folder, Path(args.models) / folder / text_file,
                         Path(args.models) / folder / proj_file, extra)
        rows = []
        log = Path(args.out).with_name(f"{folder}-server.log")
        with Server(spec, log_path=log) as server:
            try:
                server.ask(stills[0], chosen[0][1].kind)  # warm-up, not counted
            except RuntimeError:
                pass
            for (v, c, i, truth), im in zip(chosen, stills, strict=True):
                try:
                    ans = server.ask(im, c.kind)
                    verdict, secs, raw = ans.verdict, ans.seconds, ans.raw
                except RuntimeError as exc:  # e.g. the three frames do not fit its context
                    verdict, secs, raw = None, 0.0, f"refused: {exc}"
                rows.append({"clip": Path(v).name, "kind": c.kind, "time_s": c.time_s, "truth": truth,
                             "verdict": verdict, "correct": verdict is truth,
                             "seconds": round(secs, 2), "reply": raw})
        times = [r["seconds"] for r in rows]
        peak_gb = (server.peak_bytes or 0) / 1e9
        res = {
            "model": folder,
            "refused": sum(r["reply"].startswith("refused:") for r in rows),
            "score": sum(r["correct"] for r in rows),
            "out_of": len(rows),
            "median_s": round(statistics.median(times), 2),
            "max_s": round(max(times), 2),
            "peak_memory_gb": round(peak_gb, 2),
            "licence_ok": True,  # all three are Apache-2.0 (docs/DOWNLOADS.md)
        }
        # A model that cannot take the fixed input at all cannot be chosen.
        res["passes_gates"] = (res["licence_ok"] and res["refused"] < len(rows) and 0 < peak_gb <= MAX_PEAK_GB
                               and res["median_s"] <= MAX_MEDIAN_S and res["max_s"] <= MAX_CALL_S)
        res["answers"] = rows
        results.append(res)
        print({k: v for k, v in res.items() if k != "answers"})
        time.sleep(5)

    passing = [r for r in results if r["passes_gates"]]
    pick = None
    if passing:
        top = max(r["score"] for r in passing)
        close = [r for r in passing if top - r["score"] <= TIE_POINTS]
        pick = min(close, key=lambda r: r["peak_memory_gb"])["model"]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(
        {"rule": "docs/MODEL_CHOICE.md", "seed": SEED, "results": results, "chosen": pick}, indent=2) + "\n")
    print("chosen:", pick)
    return 0


if __name__ == "__main__":
    sys.exit(main())
