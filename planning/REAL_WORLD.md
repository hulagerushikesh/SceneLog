# SceneLog, phase 2: from research prototype to something useful

**Decided with the owner on 2026-12-21.** SceneLog moves from "does a small
model cut false alerts?" (answered: no, in that set-up) to "make it useful
for one real job". It is tried on the laptop first. **The LinkedIn post waits
until this works.**

## The real-world problem

Many places have CCTV: shops, schools, offices, apartment gates, warehouses,
petrol pumps, parking lots. Almost nobody watches it live.

- **Nobody looks until something goes wrong.** Then someone scrubs through
  hours of video to find one moment.
- **Smart cameras send too many false alerts** ("motion detected"), so
  people mute them and miss the real one. This is *alert fatigue*, the same
  problem as a fraud system in CIAM that flags too many good logins.

SceneLog's aim: turn camera video into a short, readable, searchable diary of
events, and alert only on what matters.

## Who would use it (use cases noted with the owner)

| Who | What they want |
|---|---|
| Warehouse or logistics yard | "When did the delivery truck arrive and leave?" without watching 8 hours |
| Apartment or society gate | A daily log of vehicles entering, stopping and leaving, without a guard writing it |
| School pickup zone | "Did a child get into an unknown car at 3:10?" |
| Shop or petrol-pump owner | Fewer pointless phone alerts; only the real events |
| Insurance or dispute check | "Did that car really stop there at 10:02?" answered by search |

## Why "on the laptop, no cloud" matters

Most smart-camera products upload video to the vendor's servers. That means
a monthly fee and privacy questions, especially under India's Digital
Personal Data Protection Act. SceneLog runs on a cheap local computer: the
video never leaves the building, and there is no running cost.

## Where SceneLog stands today (honest)

- A research prototype, not ready for real use.
- The track rules found about 1 in 5 of the labelled events (22% on test).
- The small vision-language check did not tell real alerts from false ones
  (53% real kept, 47% false removed).
- What works well: vehicle detection and tracking, running within the
  laptop's limits, and blurring people for privacy.

## What would make it useful

1. **One narrow job, done very well**, instead of understanding everything.
2. **Better detection of small, far-away people and vehicles.**
3. **Better alert filtering:** a stronger model, or learning from the
   owner's own "this alert was useless" clicks, the way a fraud rule is
   tuned from feedback.

## How each use case is approached (2026-12-22)

One job at a time, each built from the same parts: find and follow
vehicles and people, a line or zone drawn once per camera, a written log, and
the camera-moved pause. Every job gets the same treatment: write the numbers
for "useful" first, then test on video never used for tuning, on the laptop,
with faces blurred.

| Use case | What it needs | Status |
|---|---|---|
| Apartment or society gate | The gate log: each vehicle in or out, with time | **Works on test video** (fresh test 13 of 13) |
| Warehouse or logistics yard | Gate log plus pairing each In with its Out, giving "arrived 10:02, left 10:47, stayed 45 min" | Tried 2026-12-22, **does not work yet** ([result](../docs/STAY_TEST_RESULT.md)): telling the same car apart going in (front) and out (back) failed, and the test road was a loop, not a one-gate yard. Needs one-gate video and a better vehicle matcher. Second try 2026-12-22, camera on the bay instead of the gate ([result](../docs/BAY_TEST_RESULT.md)): **both complete visits right** (arrival, departure and time stayed to within 2 s), 13 of 13 logged vehicles real, but only 2 complete visits in the test video, so **not enough evidence**; 5 of 13 log lines had a wrong time for vehicles at the frame or video edge. **Ready for the owner's phone video 2026-12-23** ([plan](PHONE_READY.md)): times are written only when seen happening (12 of 13 lines right on a re-check of the old video, not a clean test), and an hour-long phone file runs in parts that resume after a stop |
| Shop or petrol-pump alerts | Alert only on a chosen rule built on the log (a vehicle after closing time, a vehicle staying too long), and learn from "this alert was useless" clicks | **Simple alerts built and tested 2026-12-22** ([result](../docs/GATE_ALERTS_RESULT.md)): 19 of 19 on the test half-hour, "Not useful" mutes alerts like it. **Live 2026-12-23** ([result](../docs/LIVE_ALERTS_RESULT.md)): video fed at its own speed, 19 of 19 alerts, most about 2 s after the moment, on a page a phone can open on the same Wi-Fi. Not yet on a real camera. **Learning from clicks tried 2026-12-26** ([result](../docs/ALERT_LEARNING_RESULT.md)): bars met on 3 new clips, but the clicks themselves added nothing. The app has a hide button instead |
| Insurance or dispute check | Search the log by time ("did a car pass at 10:02?") and jump to that moment in the video | **Search page built and tested 2026-12-22** ([result](../docs/GATE_SEARCH_RESULT.md)): 10 of 10 time questions right, click to watch the moment. Earlier note: the log already holds the answer; a search page is needed (the week-3 timeline page is a start) |
| School pickup zone | Telling that a person got into a particular car | Hardest; phase 1 found only about 1 in 5 such events. Tried 2026-12-23 on the close bay camera with MEVA's own labels as an independent reference ([result](../docs/PICKUP_TEST_RESULT.md)): **does not work yet**, 3 of 14 found, 3 of 5 logged real. Most moments were in the middle and back rows, where people are too small to detect. Retested once on 2026-12-26 on 8 more clips: **a miss again**, 16 of 81 found, 16 of 34 real. Half of the missed people were too small, the other half hidden by the car itself. Parked until a camera looks at the side where the doors open |

The order goes from what already works toward what is hardest, so each step
reuses the last one.

**From 24 December to 6 January** all five jobs move into one app; see
[the two-week product plan](TWO_WEEK_PLAN.md) (approved by the owner on
2026-12-23).

## Order of work

1. Pick the first job: **the vehicle gate log** (owner, 2026-12-21; see [GATE_LOG.md](GATE_LOG.md)).
2. Write down what "useful" means for that job, as numbers, before
   building (same honesty as the research test).
3. Build and try it on the laptop, on MEVA video first.
4. Only when it works: a new demo, then the LinkedIn post.
