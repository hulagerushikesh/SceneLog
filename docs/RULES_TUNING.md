# Track-rule tuning on dev clips

**Done on 2026-12-20, dev clips only.** The test clips are not downloaded.
The settings below are frozen, unchanged, in the week-2 protocol.

## Why tune at all

The rules alone are the baseline that the language-model check has to beat.
A weak baseline would make the check look better than it is, so the rules
were tuned for their **own** best F1 (the balance of precision and recall),
not for whatever helps the model.

## How

`scripts/tune_rules.py` re-runs the rules on the saved dev tracks (no new
detection) over two small grids fixed before running:

1. Vehicle stop/start settings, 144 combinations, scored on the two vehicle
   event types.
2. With the best of those, person get-in/get-out settings, 16 combinations,
   scored on the two person event types.

Matching to labels is the same as everywhere else: same type, time inside the
labelled span ±2 s, boxes overlapping.

## What changed

| Setting | Before | After |
|---|---|---|
| Speed that counts as moving (box sizes per second) | 0.20 | 0.15 |
| Speed window | 1.0 s | 0.6 s |
| Moving time needed before a stop | 2.0 s | 1.0 s |
| Standing time needed after a stop | 3.0 s | 0.4 s |
| Person settings | — | unchanged (defaults were best) |

The big change is the standing time. A spot check showed MEVA labels brief
stops (a car stopping for a moment and driving on) as "vehicle stops", which a
3-second rule could never catch.

## Result on dev (1 hour, 110 labelled events)

| Event | Labelled | Candidates | Matched | Precision | Recall |
|---|---|---|---|---|---|
| Vehicle stops | 38 | 16 | 5 | 0.31 | 0.13 |
| Vehicle starts | 37 | 19 | 9 | 0.47 | 0.24 |
| Person gets in | 16 | 21 | 4 | 0.19 | 0.25 |
| Person gets out | 19 | 17 | 1 | 0.06 | 0.05 |
| **All** | **110** | **73** | **19** | **0.26** | **0.17** |

Before tuning: 53 candidates, 10 matched (precision 0.19, recall 0.09).

## What this says

The rules alone find about **one labelled event in six**, and about three in
four of their alerts are false. Most misses trace back to detection, not to
the rules: the detector misses most labelled people (see
[MODEL_CHOICE_RESULT.md](MODEL_CHOICE_RESULT.md)), and vehicle tracks often
begin only after a stop has started. The language-model check can only remove
alerts, never add missed ones, so it can improve precision but not recall.
These are dev numbers, on clips that were used for tuning; they are not the
test result.
