# Warehouse job, second try: the loading-bay log

**Started 2026-12-22 at the owner's go-ahead ("Start loading-bay job"). Status:
tested once, 2026-12-22: not enough evidence (2 complete visits, both right);
a second, busier-looking video held no complete visits, so it was not run.
See the [result](../docs/BAY_TEST_RESULT.md).** The download was approved the
same day; 16 clips were fetched (2.39 GB, ₹0), two were already on the laptop.
This is the warehouse row of the aim in [REAL_WORLD.md](REAL_WORLD.md):
*"When did the delivery truck arrive and leave?" without watching 8 hours of
video.* The first try (pairing In and Out at a gate,
[result](../docs/STAY_TEST_RESULT.md)) failed because it had to recognise the
same vehicle from the front and the back.

## The idea, in one line

Point the camera at the **bay** (the parking spaces), not at the gate. A
vehicle that pulls in, stays and pulls out is in view the whole time, so
SceneLog can follow it without recognising it again. The log reads:

| Vehicle | Arrived | Left | Stayed |
|---|---|---|---|
| dark pickup (picture) | 11:22:10 | 11:41:05 | 18 min 55 s |
| white van (picture) | (already parked when the video starts) | 11:33:40 | |
| red SUV (picture) | 11:47:30 | (still parked when the video ends) | |

There are also alerts, for example "parked over 30 minutes", with the
"Not useful" button. These are the same parts that already work: the area
stay, the stop alert, and the search and alerts pages.

## Data (₹0, needs the owner's download approval)

Camera **G424** looks down on a school parking lot from close by, so vehicles
are large. MEVA's own labels for these times list many vehicles stopping and
starting, and people getting in and out.

- **Tune:** 2018-03-13, 15:50–16:35 (9 clips, one already on the laptop).
- **Test:** 2018-03-11, 11:15–12:00 (9 clips), run once with settings frozen.
- **Download:** 17 clips, **2.49 GB**, public MEVA bucket, CC BY 4.0, ₹0. The
  laptop has 79 GB free.
- The bay area (the spaces near the camera) is drawn on one still of the
  tuning video before any counting.

## Who makes the reference

The builder (Claude), at the owner's request, **before** SceneLog runs on the
test video. From stills, the builder lists every vehicle that parks in the
bay: when it arrived, when it left, or that it was already there or still
there. It is not independent of the builder, and the result will say so.

## What "useful" means (fixed now)

A **visit** is a vehicle that stays in the bay at least 1 minute. A
**complete visit** is one where the video shows it both arriving and leaving.

| Measure | Must reach |
|---|---|
| Complete visits in the reference that SceneLog logs, with arrival and departure each within 20 s | at least **80%** |
| Visits SceneLog logs that are real (no made-up or doubled visits) | at least **90%** |
| Time stayed within 30 s, for the complete visits it got right | at least **90%** |
| Vehicles already parked at the start or still parked at the end are shown that way, not given a made-up time | yes |
| Laptop: not slower than the gate log, under 4 GB memory | yes |

**Too little evidence rule:** if the 45 minutes of test video hold fewer than **6
complete visits**, the result is "not enough evidence", not a pass.

## Second test video (2026-12-22): stopped before running

Chosen because MEVA's labels showed 45 vehicle stops in 20 labelled minutes
of school pickup on 2018-03-15 (14:55–15:20 and 15:30–16:00, 55 minutes, 11
clips, 1.24 GB, approved and fetched). Before running anything, the builder
checked every clip on stills taken every 20 seconds, helped by a simple
"did the parked scene change here?" pointer (it found the known departures
on the first test video). Result: **no complete visits** in the bay.
The labelled "stops" were cars pausing on the road and short staged scenes;
the bay held the same all-day cars, a few of which left near the end and
two arrived in the last two minutes. As promised, SceneLog was **not run**.

The same-spot fix (a car that drove off the frame is no longer joined onto a
later car) was made on the tuning video, which it leaves unchanged, and
frozen with this video's list before any look at it.

Across all G424 video on the laptop (2 h 20 min) there are 3 complete
visits. This camera cannot reach the 6 needed in 45 minutes; the bay log
needs video with real comings and goings.

## Steps

1. Write this plan and the numbers (done).
2. The owner approves the download.
3. Draw the bay and make the test reference before running.
4. Tune on 2018-03-13, freeze, run the test once, score and record.
