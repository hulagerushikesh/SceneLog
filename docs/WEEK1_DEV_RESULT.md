# Week 1: video in, event list out, on dev clips

**2026-12-20.** All 12 dev clips (1 hour of MEVA video, 3 outdoor cameras,
110 labelled events) went through the whole pipeline on the MacBook Air:
YOLOX-S + VisionTrack, the dev-tuned track rules, then Qwen3-VL 2B checking
each candidate. These are **dev** numbers, on clips that were also used to
tune the rules. They are not the test result.

## What came out

Each clip has an `events.json` and a readable `events.md`, for example:

> 10:29:03, a person got into a vehicle: A white SUV is parked in the middle of
> the picture. A person gets into the vehicle in the middle of the picture.
> (confirmed)

## Rules alone against rules plus the model check

| | Alerts | Real (match a label) | False | Precision | Recall |
|---|---|---|---|---|---|
| Track rules alone | 73 | 19 | 54 | 0.26 | 0.17 |
| Rules + Qwen3-VL 2B | 11 | 6 | 5 | 0.55 | 0.05 |

- The check **removed 49 of 54 false alerts (91%)**.
- It also **dropped 13 of the 19 real events the rules had found (68%)**.
- By event type, the kept alerts were: vehicle stops 2 (both real), vehicle
  starts 1 (real), gets in 3 (2 real), gets out 5 (1 real).

## Laptop cost

| Stage | Time for 1 hour of video | Peak memory |
|---|---|---|
| Detection + tracking (5 frames/s) | 54 min over two runs, with a 5-minute rest | 0.41 GB |
| Track rules | seconds | — |
| Model check (73 candidates) | 2.8 min | 2.10 GB |

Detection ran a little slower than real time once the laptop warmed up
(about 5 minutes per 5-minute clip after the first).

## What this means for week 2

- On dev, the model check is a strong false-alert filter but loses too many
  real events. If the week-2 pass line is "lose no more than a small share of
  real events", this set-up would fail it on dev.
- Its replies sometimes contradict themselves: "NO" on the first line, then a
  description saying the person did get into the vehicle. Asking for the
  description before the verdict, or showing more frames, are the obvious
  things to try on dev **before** the week-2 protocol is frozen.
- The bigger limit is upstream: the rules find only 17% of labelled events,
  mainly because the detector misses most far-away people and vehicle tracks
  often start late.
