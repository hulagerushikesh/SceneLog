# First real job: the vehicle gate log

**Chosen by the owner on 2026-12-21. Status: plan approved by the owner on
2026-12-21; settings frozen after tuning on 2026-12-21
([tuning result](../docs/GATE_TUNING.md)); tested once on 2026-12-21:
4 of 5 bars met, 10 of 10 on steady cameras
([test result](../docs/GATE_TEST_RESULT.md)). After the camera-moved fix, a
fresh blind test on 6 new clips met every bar, 13 of 13
([fresh test](../docs/GATE_FRESH_TEST.md)).** The numbers below are fixed before
building, the same way as the research test.

## The job, in one line

For a camera watching a road or entrance, keep a log of **every vehicle that
crosses a line drawn across it** (the "gate"): the time, whether it went
**in or out**, and a small picture of the vehicle. The log can be searched
("when did the white van leave?") and exported as a spreadsheet.

Example of what the owner would see:

| Time | Direction | Vehicle | Picture |
|---|---|---|---|
| 10:02:14 | In | car | (thumbnail) |
| 10:05:40 | Out | pickup | (thumbnail) |
| Day total | 14 in, 12 out | | |

## Why this job first

- It is what gate guards and society offices write by hand today.
- It uses what already works well in SceneLog: finding and following
  vehicles. It does not depend on the parts that failed (far-away people,
  the small vision-language model).
- Crossing a line is a clear yes/no fact, so it is easy to check against
  a human count.

## Data: nothing new to download (₹0)

The 24 MEVA clips already on the laptop (6 cameras, 2 hours) are reused, and
so are their saved tracks, so no new detection run is needed to start.
MEVA's own labels do not list every vehicle (only those in labelled
activities), so a **human count** is the reference.

- **Build and tune on:** cameras G340, G328 and G436 (roads crossing the
  view).
- **Test on:** cameras G339 and G336 (roads leading into and out of parking
  areas), 4 clips, 20 minutes in total, chosen by a fixed rule before any
  counting: the two busiest clips of each camera by MEVA's vehicle labels.
- The gate line for each camera is drawn on one still picture before any
  counting or tuning: [selection/gates.json](../selection/gates.json).
- **Test clips, by the rule above:** G339 `2018-03-07.11-00-07.11-05-07`
  and `2018-03-11.16-10-01.16-15-01`; G336 `2018-03-15.15-10-00.15-15-00`
  and `2018-03-15.15-05-00.15-10-00`.

## Who counts

- **Test clips: the owner**, using a simple page I build. *(What happened:
  the page drew the line in the wrong place, so at the owner's request the
  builder counted instead; see the test result.)* It plays the clip
  with the gate line drawn on it, and the owner presses **In** or **Out**
  each time a vehicle crosses. About 30–40 minutes in total. This keeps the
  check independent of the person who built the system.
- **Tuning clips:** I count from still pictures of the gate area, one per
  second.

## What "useful" means (fixed now)

On the 4 test clips, compared with the owner's count:

| Measure | Must reach |
|---|---|
| Vehicles that crossed and are in the log | at least **90%** |
| Log entries that are real crossings | at least **90%** |
| Direction (in or out) right, for the ones found | at least **95%** |
| Time within 3 seconds of the owner's mark | at least **90%** |
| Laptop: full video to log | no slower than real time, under 4 GB memory |

**How a log entry is paired with a mark** (added 2026-12-21, before any
scoring): a log entry and one of the owner's marks are paired when they are
at most 5 s apart, closest pairs first, each used once; direction is not used
for pairing. "Found" is paired marks ÷ marks, "real" is paired entries ÷
entries, and direction and the 3-second time check are measured on the
paired ones.

If it reaches all five, the gate log counts as useful and becomes the new
demo and the LinkedIn post. If not, the result is written up the same way
and we fix the weakest part.

## Privacy

The log keeps only vehicle pictures. Any person inside a picture has their
head blurred, as before. No number-plate reading is attempted.

## Rough time

About 2–3 days of work on the laptop, plus the owner's counting session.

## Fix 1: pause when the camera moves, and a fresh test (2026-12-22)

**The fix.** Each camera has a saved "home view" (a tiny edge picture of the
still the gate line was drawn on, in `selection/gate_views/`). Twice a second
the view is compared with it; when the match drops below 0.3 the camera is
looking elsewhere, and the gate log pauses and writes "Not watched (camera
moved)" with the times. On all 16 steady-camera clips the match never went
below 0.40; on G339's two patrol-day clips it never went above 0.23.

On the already-used test clips (not a fair test any more) this removes the
2 false entries; the 3 steady clips stay at 10 of 10.

**Fresh test, fixed before download.** Clips not used before, by rule: for
G339, the 2 busiest clips (by MEVA vehicle labels) from 2018-03-07 (a day
it stayed still) and the 2 busiest from 2018-03-11 (a day it patrolled);
for G336, the 2 busiest. List and sizes: `selection/gate_fresh_test.json`
(6 clips, 1.16 GB).

**Order, so the count is blind:** the builder counts the crossings and marks
when the camera is off its home view **before** the gate log is run on these
clips. Then the frozen log runs once and is scored once.

**Bars:** the same five as before, measured on watched time, plus: on the
patrol-day clips, **no log entry while the camera is off its home view**,
and the time the log calls "not watched" must agree with the builder's
on/off marks for at least 90% of the clip time.
