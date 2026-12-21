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

## Order of work

1. Pick the first job: **the vehicle gate log** (owner, 2026-12-21; see [GATE_LOG.md](GATE_LOG.md)).
2. Write down what "useful" means for that job, as numbers, before
   building (same honesty as the research test).
3. Build and try it on the laptop, on MEVA video first.
4. Only when it works: a new demo, then the LinkedIn post.
