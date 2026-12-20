# Model choice: result

**Status on 2026-12-20: both chosen — YOLOX-S and Qwen3-VL 2B.** Rules:
[MODEL_CHOICE.md](MODEL_CHOICE.md) (frozen). Full numbers are in
`runs/detector_choice.json` and `runs/model_choice.json` on the laptop (not
in git, because they quote frame-level detail).

## Detector: YOLOX-S

On 200 dev frames drawn at random (seed 20261220), holding 957 labelled
objects at least 20 pixels tall:

| Detector | Frames per second | Found (all) | People found | Vehicles found | Speed gate (5/s) |
|---|---|---|---|---|---|
| YOLOX-Nano | 87.8 | 6.0% | 26 of 830 | 31 of 127 | pass |
| YOLOX-Tiny | 29.5 | 10.0% | 42 of 830 | 54 of 127 | pass |
| **YOLOX-S** | **8.2** | **13.8%** | **61 of 830** | **71 of 127** | **pass** |

**Chosen: YOLOX-S**, the most accurate that passes the speed gate, ahead by
more than 2 points. The run took 67 seconds and peaked at 0.66 GB.

**Weak point, recorded honestly:** all three miss most labelled **people**.
In these wide views most labelled people are 35–60 pixels tall in the
1920×1080 video, which shrinks to 12–20 pixels at the detector's 640-pixel
input. A spot check of one frame showed vehicles boxed well and far-away
people missed. This will lower recall for the "gets in" and "gets out"
events, which need a person track. Fixing it (for example by cutting each
frame into tiles) would cost speed and is not part of the frozen rules; it is
a candidate for later work.

## Language model: Qwen3-VL 2B

On 20 dev candidates from the tuned track rules (10 that match a labelled
event, 10 that match none; seed 20261220), same frames and prompt for all:

| Model | Correct of 20 | Real events it said YES to | False alerts it said NO to | Median s | Slowest s | Peak memory | Gates |
|---|---|---|---|---|---|---|---|
| Moondream 2 | 0 | 0 of 10 | 0 of 10 | — | — | 2.66 GB | fail: refused all 20 |
| SmolVLM2 2.2B | 11 | 1 of 10 | 10 of 10 | 6.48 | 8.44 | 2.63 GB | pass |
| **Qwen3-VL 2B** | **13** | **4 of 10** | **9 of 10** | **1.28** | **2.29** | **2.17 GB** | **pass** |

**Chosen: Qwen3-VL 2B**, the highest score among models that pass, two points
ahead (the tie margin is one). SmolVLM2's 11 comes almost entirely from
saying NO to everything.

**One set-up change, made after the first choice run and reported here.**
llama.cpp's server keeps a prompt cache in RAM (up to 8 GB by default). Every
question here has new pictures, so the cache never helps and only grows
memory. In the first run, with the cache on, SmolVLM2 peaked at 3.77 GB and
failed the memory gate. The cache was then switched off for every model
(`--cache-ram 0`) and the choice re-run: **all 60 answers were identical**,
SmolVLM2 then passed the gates, and Qwen3-VL 2B was still chosen. The cache
stays off.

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

## Done

Both choices are made by the frozen rules, on dev clips only. The full
pipeline result on dev is in [WEEK1_DEV_RESULT.md](WEEK1_DEV_RESULT.md).
As the rules say, the two models not chosen (Moondream 2 and SmolVLM2) were
deleted from the laptop afterwards; SceneLog's data folder now takes 3.0 GB.
