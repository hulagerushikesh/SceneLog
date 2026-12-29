# Arrival and leaving test: result

**Run once on 2026-12-25. Verdict: a miss on both bars.**

The rules, areas and scoring were fixed in
[ARRIVAL_TEST.md](../planning/ARRIVAL_TEST.md) and committed before any of the
8 new clips was opened. Nothing was changed after that.

| | Needed | Reached |
|---|---|---|
| Labelled stops and departures found | 80% | **57%** (29 of 51) |
| Logged stops and departures that are real | 90% | **66%** (33 of 50) |

| Camera | Found | Real |
|---|---|---|
| G436, hospital road | 22 of 36 (61%) | 26 of 33 (79%) |
| G424, school car park | 7 of 15 (47%) | 7 of 17 (41%) |

A further 44 labelled moments were pauses under 5 seconds, not asked for. The
old clips gave 65% and 81%, so a miss was expected and written down
beforehand. The new clips came out lower still.

The 40 minutes of video took 10 minutes to read, using 0.33 GB of memory.

## What went wrong

Looked at by eye afterwards, by the same assistant that built SceneLog, so not
an independent opinion. The score above does not change.

**The 17 logged lines with no matching label**

| What the pictures show | Lines |
|---|---|
| A parked car that never moved, logged when another car drove past in front | 7 |
| A bus logged as stopped while turning | 1 |
| A damaged stretch of video that froze a moving car | 1 |
| A real stop or departure, with the time 4 to 7 seconds late | 2 |
| Slow manoeuvres at the hospital entrance, hard to call | 3 |
| A real stop or departure that MEVA did not label at that moment | 3 |

Counting the last 3 as real would give 72%, still a miss.

**The 22 moments not found**

| Why | Moments |
|---|---|
| The vehicle was not followed, or was mixed up with one beside it | 7 |
| Followed while it stood, but its driving up or off was lost | 6 |
| It only shuffled a short way | 3 |
| In the last two seconds of a clip | 2 |
| Logged, but 4 to 7 seconds late | 2 |
| Second move of a departure logged at its first move | 2 |

Ten of the 22 are at the hospital entrance, where vehicles are small and stand
behind pillars and each other.

## Compared with what the app does today

Run after the test, on the same clips with the same matching. It is a
comparison, not a second test.

| | Found | Real |
|---|---|---|
| The new way, tested here | 29 of 51 | 33 of 50 |
| The app on the day of the test, visits of 5 seconds or more | 6 of 51 | 20 of 101 |
| The app on the day of the test, visits of 60 seconds or more | 6 of 51 | 8 of 28 |

The app writes when a vehicle comes into the drawn area, not when it comes to
a stand. In wide areas like these the two are far apart. In a tight bay they
are closer, so this does not say how the app does on a single bay.

The new way is clearly better here. It went into the app later the same day,
with a fix ([below](#after-the-test-the-fix-and-the-app)).

## What this means

- SceneLog cannot yet promise a correct arrival and leaving log on a wide,
  busy car park or road.
- The most common wrong line, a parked car "moving" when another passes in
  front, looks fixable. These 8 clips are now used, so they can help fix it
  but cannot test the fix.
- Both cameras had been used before. This was no proof for an unseen camera
  even had it passed. The owner's own video, of one bay, is that test.

## After the test: the fix and the app

Done later on 2026-12-25. **The verdict above stays a miss.** The 8 clips had
been looked at by then, so the numbers here show that the fix works on what it
was made for. They do not show how it does on new video.

**The fix.** When a car drives past in front, SceneLog can lose track of which
is which: the parked car seems to drive off, and another seems to pull in on
the same spot within a second or two. Real cars do not swap places that fast,
so within 3 seconds it now counts as one car that stayed.

| Same 8 clips, now used | Found | Real |
|---|---|---|
| At the test | 29 of 51 (57%) | 33 of 50 (66%) |
| With the fix | 30 of 51 (59%) | 34 of 45 (76%) |
| The app's diary, with the fix | 26 of 51 (51%) | 29 of 40 (73%) |
| The app before, for comparison | 6 of 51 (12%) | 8 of 28 (29%) |

The diary finds fewer than the bare rule on purpose: a vehicle that moves up
and stands again within 30 seconds is one visit, not two. (Since 29 December it is
[10 seconds](../planning/AT_REST.md).)

**What the app does now, for vehicles in a drawn area**

- Arrived is when the vehicle comes to a stand, left is when it drives off.
  Driving through is not a visit.
- Stops from 5 seconds are written down; before, only visits of a minute or
  more.
- A vehicle seen neither coming nor going needs a full minute, as before.
- At the edge of the picture a smaller move counts as coming or going, because
  only part of the vehicle is seen.
- People in an area, and lines, work as before. Days already in a diary keep
  the lines they have.

**Checks on older videos**, all used before:

| Video | Before | Now |
|---|---|---|
| Loading bay, 45 minutes | both complete visits | both complete visits, plus one real departure that was missing |
| Second loading-bay video, 45 minutes | 13 vehicles | the same 13, with times a few seconds different |
| Drop-off plaza, 30 minutes | 1 visit | the same visit, plus 7 short stops, each real when looked at |

All other recorded answers (gate log, alerts, footpath, school pickup) are
exactly the same as before. A live camera gives the same bay visits as a
recorded video.

**28 December:** every miss sorted by its cause, and a second fix:
[STOPS_MISSES.md](STOPS_MISSES.md).

Still wrong most often: vehicles that are small, or standing behind others.
The owner's own video is the first fair test of all this.
