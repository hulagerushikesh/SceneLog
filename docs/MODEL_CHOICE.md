# How the models are chosen

**Written 2026-12-20, before any model is downloaded or tried.** These rules
are fixed once the owner approves the downloads. Only dev clips are used. The
result goes in `docs/MODEL_CHOICE_RESULT.md`, with every number measured.

## Detector (finds people and vehicles)

**Candidates** (all YOLOX, Apache-2.0, trained on the common COCO classes):
YOLOX-Nano (already on the laptop), YOLOX-Tiny and YOLOX-S.

**Rule:**
1. **Speed gate:** at least **5 frames per second** on this laptop, so video
   sampled at 5 frames per second runs in real time or better.
2. **Accuracy:** on 200 frames drawn at random (seed `20261220`) from the dev
   clips, the share of labelled vehicles and people it finds (box overlap of at
   least 0.5, objects at least 20 pixels tall).
3. **Pick** the most accurate model that passes the speed gate. If two are
   within 2 points, pick the faster one.

## Vision-language model (looks at each candidate event)

**Candidates:**
- **Moondream 2** (2025-04-14 release), Apache-2.0.
- **SmolVLM2 2.2B Instruct**, Apache-2.0.
- **Qwen3-VL 2B Instruct**, Apache-2.0. *Proposed in place of Qwen2.5-VL 3B,
  waiting for the owner's yes.* Qwen2.5-VL 3B's own licence (the "Qwen
  Research" licence) does not allow commercial use, which would block the
  freelance and income goal. If the owner says no, Qwen2.5-VL 3B is the third
  candidate and the licence gate below is dropped.

**Same set-up for every candidate:**
- Runtime: llama.cpp's local server on the laptop's Apple GPU. Text part at
  4-bit (Q4_K_M), image part as published. Context 4,096 tokens,
  temperature 0, at most 60 output tokens.
- Input: three frames, **2 seconds apart**, centred on the candidate event's
  time, cropped around the vehicle with a margin of half its size on each side,
  and shrunk so the longest side is at most 448 pixels.
- Prompt, word for word:

  > These are 3 frames from a fixed outdoor camera, 2 seconds apart, in time
  > order. {question} Answer on the first line with only YES or NO. On the
  > second line, describe the vehicle (type and colour) and what happened, in
  > at most 15 words.

  where {question} is one of:
  - stops: "Does the vehicle in the middle of the picture come to a stop?"
  - starts: "Does the vehicle in the middle of the picture start moving from standstill?"
  - gets in: "Does a person get into the vehicle in the middle of the picture?"
  - gets out: "Does a person get out of the vehicle in the middle of the picture?"

**Gates (a model must pass all of them):**
1. **Licence** allows commercial use (Apache-2.0 or MIT).
2. **Memory:** peak physical memory of the model server, as macOS reports it,
   at most **3.0 GB** during the dev run.
3. **Speed:** median at most **8 seconds** per candidate event after one
   warm-up call, and no single call over 30 seconds.

**Accuracy test:** 20 dev candidates from the track rules alone: **10 that
match a labelled MEVA event and 10 that match none**, drawn at random with
seed `20261220`, spread across the four event types as evenly as the dev clips
allow. The score is the number of correct YES/NO answers out of 20. An answer
that does not start with YES or NO counts as wrong.

**Pick:** the highest score among models that pass every gate. If two are
within 1 point, pick the one with lower peak memory. If no model passes, record
that and ask the owner before going on.

**Housekeeping:** one model runs at a time, never alongside detection. The
server is stopped after each run. Models not chosen are deleted from the
laptop after the result is recorded.
