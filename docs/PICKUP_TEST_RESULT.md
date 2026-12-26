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

## Follow-up: looking at enlarged sections (tuning video only, 2026-12-23)

To see small people, the detector was run again on two enlarged strips
of the car park (both lot rows, left and right halves), on top of the
whole picture. This was checked on the tuning video only, re-detecting people
in the 40 seconds around each labelled moment. The test video was not
touched.

| | Found | Logged that match a label |
|---|---|---|
| Frozen settings, whole picture | 13 of 26 (50%) | 13 of 21 (62%) |
| Frozen settings, with sections | **16 of 26 (62%)** | 16 of 28 (57%) |
| Phase-1 rules, whole picture | 19 of 26 (73%) | 19 of 60 (32%) |
| Phase-1 rules, with sections | 23 of 26 (88%) | 23 of 80 (29%) |

**Not tried on the test, by the rule set beforehand ("only if clearly
better").** It finds a few more moments but also logs more false ones, so
neither bar is reached even on tuning. The numbers are also flattering,
because the extra false moments outside those 40-second windows were never
counted. Detection became about **5 times slower than real time** (about
1.5 seconds per frame against 0.2 needed), so it fails the laptop speed bar
outright. The option stays in the code, off by default.

## What this shows and does not show

It shows, with an independent reference, that SceneLog cannot yet log people
getting into cars on this camera. The cause is the same as in phase 1:
**small, far-away people are not detected.** It does not show that the rules
are useless close to the camera (the front-row moments on tuning were mostly
found). The slow speed on this run may be partly the laptop being warm; the
same detector ran faster than real time earlier this week.

## The retest on 8 more clips (2026-12-26): a miss again

Rules fixed and committed beforehand
([the plan](../planning/SCHOOL_PICKUP.md#the-retest-r3-of-the-two-week-plan)),
settings unchanged since 23 December, run once.

| | Needed | All 8 clips | G424, car park | G436, hospital road |
|---|---|---|---|---|
| Labelled moments found | 70% | **16 of 81 (20%)** | 10 of 38 | 6 of 43 |
| Logged moments that are real | 70% | **16 of 34 (47%)** | 10 of 16 | 6 of 18 |
| Found, and at the right car | none set | 8 of 81 (10%) | 4 of 38 | 4 of 43 |
| Real, and at the right car | none set | 8 of 34 (24%) | 4 of 16 | 4 of 18 |

The last two rows are the stricter count. Half of the matches were at the
right time but not at the labelled car, so the first two rows flatter it.

**The 65 missed moments**

- **31: the person is under 60 pixels tall**, too small for the detector.
- **34: the person is big enough but mostly hidden.** In the pictures they are
  behind the car, behind an open door or between two cars. 13 of these are at
  the door of one bus. In 32 of the 34, SceneLog was following nobody at the
  labelled spot.

**The 18 wrong lines**, looked at by the same assistant that built SceneLog:

| What the pictures show | Lines |
|---|---|
| Road workers standing behind a parked pickup truck | 6 |
| People walking past a parked car | 7 |
| Cyclists passing a parked car | 2 |
| Damaged or jumping video | 2 |
| A real get-out that did not match a free label in time | 1 |

**What is new here.** The first test blamed small, far-away people. That is
only half of it. Even close to the camera, the car itself hides the moment of
getting in. A closer camera is not enough: it must also **look at the side
where the doors open**.

**Decision, by the rule set beforehand:** school pickup stays out of version
0.1 and is parked. Nothing is tuned and run again on these clips. The app does
log a car that stops at a drop-off point and drives off again, which needs no
person to be seen ([details](ARRIVAL_TEST_RESULT.md#after-the-test-the-fix-and-the-app)).
