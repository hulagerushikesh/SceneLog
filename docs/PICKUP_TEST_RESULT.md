# School-pickup test: people getting into and out of cars

**Run once on 2026-12-23 with settings frozen on the tuning video
([plan](../planning/SCHOOL_PICKUP.md)). Verdict: does not work yet.** The
reference is MEVA's own labels, so unlike the gate and bay tests this result
is **independent of the builder**.

## Numbers

| Measure | Bar | Tuning (G424, 11 and 13 March) | Test (G424, 15 March) |
|---|---|---|---|
| Labelled moments found (right kind, within 5 s) | 70% | 13 of 26 (50%) | **3 of 14 (21%)** |
| Logged moments that match a label | 70% | 13 of 21 (62%) | **3 of 5 (60%)** |
| Enough evidence (10 or more labelled) | — | — | yes, 14 |
| Memory | under 4 GB | — | 0.27 GB |
| Faster than real time | yes | — | **no**: 7 to 13 minutes per 5-minute clip on this run |

No setting reached both bars even on tuning: the loosest found 73% but only
32% of what it logged was real; the strictest was 69% real but found 42%. The
most balanced one was frozen. For comparison only (not the verdict), the
unchanged phase-1 rules found 4 of 14 on the test video.

## Why it failed

- **The people are too small.** On 15 March most get-ins and get-outs
  happened in the middle and back rows of the lot. People there are about 50
  pixels tall or less, and the detector mostly misses them, so there is no
  track to end at a car door. On the tuning days more of these moments were
  in the front row, close to the camera.
- **Walking past a car looks like getting in.** Someone who disappears
  behind a car and appears again on the other side gives a track that ends
  and a new one that starts next to the car. The new filters drop many of
  these, but also drop some real ones.
- **Two of the five logged moments were wrong:** a "got out" at the very
  start of a clip, when a person's track simply began there.

## What was added

Two filters on the phase-1 rules, both off unless switched on: a track that
breaks and picks up again close by (or across the same car) is not a get-in
or get-out, and a person still walking briskly when the track ends is not
getting in. These settings live with the test; the phase-1 behaviour is
unchanged.

## What this shows and does not show

It shows, with an independent reference, that SceneLog cannot yet log people
getting into cars on this camera. The cause is the same as in phase 1:
**small, far-away people are not detected.** It does not show that the rules
are useless close to the camera (the front-row moments on tuning were mostly
found). The slow speed on this run may be partly the laptop being warm; the
same detector ran faster than real time earlier this week.
