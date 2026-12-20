# Model choice: result

**Status on 2026-12-20: set-up checked, choice not made yet.** The choice
needs the dev clips (download batch 2). This page records what was found while
setting up, before any dev video was seen. Rules:
[MODEL_CHOICE.md](MODEL_CHOICE.md) (frozen).

## Set-up checks (drawn test pictures, not MEVA video)

These are smoke tests only: they show each model runs. They say nothing about
accuracy.

| Model | Runs? | Seconds per answer | Memory (larger of two measures) | Follows the answer format? |
|---|---|---|---|---|
| Moondream 2 | One picture yes, **three pictures no** | 0.2 (one picture) | 1.9 GB (one picture) | n/a |
| SmolVLM2 2.2B | Yes | 0.1 | 2.65 GB | YES/NO only, no description line |
| Qwen3-VL 2B | Yes | 0.3–0.4 | 2.20 GB | Yes, YES/NO then a description |

| Detector | Frames per second (synthetic frame) |
|---|---|
| YOLOX-Nano | 117 |
| YOLOX-Tiny | 37 |
| YOLOX-S | 11 |

## Findings to know before the choice

1. **Moondream 2 cannot take the fixed input.** Each picture costs it 729
   tokens of its 2,048-token memory, so three frames plus the prompt come to
   2,268 tokens and the server refuses. The frozen rules say every model gets
   the same three frames, so Moondream's answers will be recorded as refusals,
   which count as wrong. A model that refuses every question cannot be chosen.
   The rules were **not** changed to rescue it.
2. **Moondream needs one compatibility switch.** Its file names its chat
   format "vicuna", which the server only understands with its older template
   engine (`--no-jinja`). Without it the prompt arrives empty. This changes no
   size or sampling setting.
3. **Moondream's published file has a tokenizer warning.** llama.cpp warns
   that the file lacks a tokenizer detail and quality may suffer. It is the
   official llama.cpp file; it was not regenerated.
4. **Memory is measured two ways.** llama.cpp maps model files into memory,
   and macOS's "footprint" figure leaves those pages out (Qwen3-VL: 1.17 GB
   footprint, 2.20 GB resident). The 3.0 GB gate is applied to the **larger**
   of the two, which is the stricter reading of the rule.
5. **The detector accuracy rule needs a confidence cut-off** that the rules
   did not state. A detection counts if its confidence is at least 0.3. This
   was set before any dev frame was seen.

## Still to do (needs batch 2)

- Detector: speed and found-share on 200 dev frames.
- Language model: 20 dev candidates (10 real, 10 false), score, speed and
  memory on real crops; then the pick.
