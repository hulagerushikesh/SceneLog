# The vehicle test: stops and departures on new video

**Written on 29 December 2026, before any of its video was downloaded.** Planned
for 8 January. It runs once.

## The question

> When a vehicle stops in a drawn area, or drives off, does the diary say so? And
> is what the diary says true?

The [test of 25 December](../docs/ARRIVAL_TEST_RESULT.md) missed: 57% found, 66%
right. Since then the rule was fixed, and a newer detector reads places where only
vehicles are looked for ([what changed](../docs/DETECTOR_FOR_STOPS.md)).

## The bars

| Measure | Needed |
|---|---|
| Marked stops and departures that are in the diary | **80%** |
| Stops and departures in the diary that are real | **90%** |
| Marked moments needed for a verdict | at least **40**, else "not enough evidence" |

Both shares must hold, over all cameras together. Each camera is reported too.

## The clips

13 clips of 5 minutes, 65 minutes in all, from seven cameras of the same free public
collection (MEVA). They are listed in `selection/vehicle_test.json`. Chosen by a rule, from the
labels only:

1. Outdoor cameras with at least 60 marked stops and departures in clips SceneLog
   has never seen. A clip that overlaps in time with a seen one is left out.
2. From each, the clip with the most marked moments, and the best one from another
   day. A tie goes to the earlier clip.
3. Clips with fewer than 8 marked moments are left out. This removes one clip of
   G339 and both of G638, a camera that looks at a courtyard.

| Camera | Clips | Marked, whole picture | Seen before in |
|---|---|---|---|
| G328 | 2 | 52 | practice for stops |
| G336 | 2 | 41 | practice for stops, gate log |
| G339 | 1 | 13 | practice for stops, gate log |
| G340 | 2 | 29 | practice for stops |
| G424 | 2 | 26 | practice and the last test |
| G436 | 2 | 38 | practice and the last test |
| **G506** | 2 | 25 | **colour only, never for stops** |

224 marks in all. Many will be pauses, or lie outside the areas. The three
clips kept closed for the alerts test stay closed.

**Counted on 29 December, no video opened: 72 moments are due, enough for a verdict.**
Another 56 are pauses, and 96 lie outside the areas. To pass, at least 58 of the 72 must
be found.

| Camera | Due | Pauses | Outside |
|---|---|---|---|
| G328 | 14 | 14 | 24 |
| G336 | 7 | 2 | 32 |
| G339 | 3 | 6 | 4 |
| G340 | 9 | 16 | 4 |
| G424 | 7 | 4 | 15 |
| G436 | 18 | 6 | 14 |
| G506 | 14 | 8 | 3 |

## The areas

- **G424 and G436:** exactly as in the last test.
- **The five others:** drawn on 29 December on old stills. They take in the road and the
  car park where an ordinary car is at least about 40 dots tall. What is farther
  away is left out, which makes the test easier than the whole picture would be.
  SceneLog is meant for a camera near enough to its place.

If a camera points elsewhere in a new clip, that is reported and the area is not redrawn.

## What counts

As in the [last test](ARRIVAL_TEST.md), unchanged:

- A stop followed by a start on the same spot within 5 seconds is a pause. It need
  not be in the diary. If it is, the line is real.
- A line is real when it matches a mark: same kind, within 2 seconds of the marked
  span, boxes overlapping. Each mark is used once.
- A real stop that MEVA did not mark counts against SceneLog. Such lines are looked
  at afterwards and reported beside the score, never added to it.

One thing is new. The app stops writing while the camera looks elsewhere, and says
so. Marked moments in that time are not asked for, and their time is reported.

## What runs

The app's own reading, for a place that looks only for vehicles: the newer detector,
5 pictures a second, and the diary's own rule. The last test tried the bare rule.
This one tests what the app writes down.

Work on SceneLog may go on until the test, on used video only. The commit that is
tested is written down before the first new video is read.

## What to expect

On used video, with these areas, the diary finds 62 of 92 (67%) and 72 of its 85
lines are right (85%). New video usually gives less. **So as things stand, the
likely result is a miss on both bars.** The bars stay where they are.

**Later the same day:** after [a fix](AT_REST.md), 69 of 92 (75%) found and 74 of 81 (91%)
right, on the same used video. Finding is still below its bar.

If it misses, SceneLog 0.1 still comes out on 9 January, marked "early", and says
what it finds and what it does not.

## How it is run

1. This page, the areas, the clips and the scoring are committed.
2. The box files and videos are downloaded, after the owner's yes.
3. The marked moments are counted without opening a video. Fewer than 40: stop.
4. On 8 January the 13 clips are read once, about 25 minutes, and scored once. Only a
   crash may be fixed, and the fix is written down.
5. The misses and the unmarked lines are looked at. The result is published, pass or
   miss.

`scripts/vehicle_test.py`: `pick`, `fetch`, `count`, `detect`, `score`. Tried on two
used clips, it gives the same score as before.

## What this cannot show

- Six of the seven cameras were used to build SceneLog. Only G506 is new to this job.
- All of it is one public collection, filmed on a few days in March, by day.
- Some of the new clips show minutes that another, used camera filmed from its own side.
- These are mostly cars, many of them driven by actors. Few are trucks at a bay.
- MEVA's marks were made by others. The look at the misses afterwards is by Claude,
  so that part is not independent.
