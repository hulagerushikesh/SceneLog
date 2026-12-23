# School pickup: a log of people getting into and out of cars

**Started 2026-12-23 at the owner's "go next". Status: tested once,
2026-12-23: does not work yet (3 of 14 found). See the
[result](../docs/PICKUP_TEST_RESULT.md).** This is the school-pickup row of the aim in [REAL_WORLD.md](REAL_WORLD.md):
*"Did a child get into an unknown car at 3:10?"*

## What this step answers, and what it does not

The log reads:

| Time | What happened | Picture |
|---|---|---|
| 15:12:04 | a person got into the dark SUV | (still of the moment) |
| 15:16:40 | a person got out of the white sedan | (still of the moment) |

With the search page that already works, "did anyone get into a car around
3:10?" becomes a search that shows the moment. This step does **not** tell a
child from an adult, and does **not** know whether a car is "unknown" (that
needs recognising cars or number plates, a later step). It is the first part
the row needs: if SceneLog cannot see people getting into cars, nothing else
in this row can work.

## Why now, and why this camera

Phase 1 found only about 1 in 5 of these moments, mainly because the cameras
were far away and the detector missed small people. Camera **G424** (the bay
camera from the warehouse job) is close to the cars, so people are large.
A first look on its tuning video, with the phase-1 rules unchanged: **19 of
26 labelled moments found (73%)**, but only **19 of 60 logged moments real
(32%)**. So finding is close; the job is to cut the false ones.

## Data (₹0, no download)

All video is already on the laptop. The reference is **MEVA's own labels**
(people getting into and out of vehicles), made by MEVA's annotators, so this
test is **independent of the builder**, unlike the gate and bay tests.

- **Tune:** G424 on 2018-03-11 (11:15–12:00) and 2018-03-13 (15:55–16:25):
  26 labelled moments.
- **Test:** G424 on 2018-03-15 (15:10–15:20 and 15:55–16:00), clips that
  carry labels: **14 labelled moments** (9 getting in, 5 getting out). Run
  once, settings frozen.
- Not used: the 2018-03-07 and 2018-03-12 G424 clips were phase-1 tuning
  clips.

MEVA's labels can miss moments (some busy clips carry none). A logged moment
with no label is counted as **false** in the main score. The builder also
checks each such moment on stills and reports a second number, marked as not
independent.

## What "useful" means (fixed now)

| Measure | Must reach |
|---|---|
| Labelled moments SceneLog logs, right kind (in or out), within 5 s | at least **70%** |
| Logged moments that match a label | at least **70%** |
| Each logged moment has a picture showing the person and the car | yes |
| Laptop: faster than real time, under 4 GB memory | yes |

**Too little evidence rule:** fewer than **10 labelled moments** in the test
video means "not enough evidence", not a pass. (The test has 14.)

## Steps

1. Write this plan and the numbers (done).
2. Tune the get-in and get-out rules on the tuning video only, freeze (done).
3. Run the test once, score, record (done). Faces blurred in anything published.
