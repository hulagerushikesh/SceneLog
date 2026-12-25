# Arrival and leaving test (R3)

**Written 2026-12-25, before any of the new clips was opened. Run once the same
day: a miss, see [the result](../docs/ARRIVAL_TEST_RESULT.md).** Nothing below was changed.

## The question

> In an area drawn on a fixed camera's picture, does SceneLog write down when
> vehicles stop there and when they leave, as people who did not build it
> labelled them?

This is the warehouse row of the aim: "when did the delivery truck arrive and
leave?" It is done-measure 3 in [TWO_WEEK_PLAN.md](TWO_WEEK_PLAN.md).

## The bars (set in the approved plan)

| Measure | Must reach |
|---|---|
| Labelled stops and departures in the areas that SceneLog logs | **80%** |
| Logged stops and departures that are real | **90%** |
| Labelled moments needed for a verdict | at least **20**, else "not enough evidence" |

Both shares must hold. They are taken over both cameras together.

## The clips

The 8 clips under `test` in `selection/fresh_clips.json`: four from G436
(hospital road) and four from G424 (school car park), 40 minutes in all. The
3 clips under `closed` stay unopened for the alerts work.

## The areas

Drawn on old stills, before any new clip was opened:

- **G436** (`selection/scenes/arrival_g436.json`): the near road with its side
  loop, and the hospital entrance.
- **G424** (`selection/scenes/arrival_g424.json`): the near lot, exactly as
  drawn on 2026-12-22, and the far row of spaces.

The far roads are left out. The areas were drawn knowing where vehicles had
stopped in the old clips. If a camera points elsewhere in a new clip, that is
reported and the area is not redrawn.

## What counts

- **A labelled moment**: MEVA's `vehicle_stops` (when the vehicle has come to
  a stand) or `vehicle_starts` (when it begins to move), with the middle of
  the bottom edge of the labelled box inside an area.
- **Pauses are not due.** Many labels are cars halting at the stop line and
  driving straight on. A labelled stop followed by a labelled start on the
  same spot within 5 seconds is a pause: SceneLog is not asked to log it. If
  it does log it, that line is real, since the car did stop.
- **A logged line is real** when it matches a labelled stop or start (pauses
  and those just outside the area included): same kind, within 2 seconds of
  the labelled span, boxes overlapping. Each label is used once.
- A real stop that MEVA did not label counts against SceneLog. Such lines are
  looked at afterwards and reported beside the score, never added to it.

The pause rule was chosen now, after seeing the old clips. It makes the test
easier than counting every label, and closer to the job: nobody wants a
half-second halt in a delivery log. The result also gives the number of pauses.

## What runs

- Today's frozen detector (YOLOX-S, 5 pictures a second) and the usual
  follower.
- **A new way of telling arrivals**, `src/scenelog/stands.py`. The app takes
  the moment a vehicle comes into the area as its arrival. On these old clips
  with these wide areas that found only 2 of the labelled moments, because
  vehicles drive around or pass through. The new way logs the moment a vehicle
  comes to a stand for 5 seconds or more, and the moment it drives off.
- Times are written only when the coming or going was seen, as before.

It is **not in the app yet**. The result decides whether it goes in.

## How it did on the old clips

Settled on the 8 old labelled clips of these two cameras that have boxes (17
moments due). The first settings were picked on old clips of all six cameras.

| | Found | Real |
|---|---|---|
| G436 | 8 of 13 | 10 of 10 |
| G424 | 3 of 4 | 3 of 6 |
| Both | **11 of 17 (65%)** | **13 of 16 (81%)** |

**So a miss on both bars is the likely result.** Five of the 6 not found are
at the hospital entrance, where vehicles are about 50 dots wide and stand
behind pillars. The bars stay where the plan put them.

## How it is run

1. This file, the areas, the rule and the scoring are committed.
2. The labelled moments are counted, without opening a video. Fewer than 20:
   stop, and the clips stay unopened.
3. The detector runs once on the 8 clips, one at a time.
4. One scoring run. Only a crash may be fixed, and the fix is written down.
5. The misses and the unlabelled lines are looked at, and the result goes to
   `docs/ARRIVAL_TEST_RESULT.md`, pass or miss.

## What this cannot show

- Both cameras were used in earlier work, so only the clips are new. It is no
  proof for a camera SceneLog has never seen. The owner's own video is that.
- These are cars on a road and in a car park, mostly staged, not trucks at a
  bay.
