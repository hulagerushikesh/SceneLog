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
| The app today, visits of 5 seconds or more | 6 of 51 | 20 of 101 |
| The app today, visits of 60 seconds or more | 6 of 51 | 8 of 28 |

The app writes when a vehicle comes into the drawn area, not when it comes to
a stand. In wide areas like these the two are far apart. In a tight bay they
are closer, so this does not say how the app does on a single bay.

The new way is clearly better here, but it is **not in the app yet**.

## What this means

- SceneLog cannot yet promise a correct arrival and leaving log on a wide,
  busy car park or road.
- The most common wrong line, a parked car "moving" when another passes in
  front, looks fixable. These 8 clips are now used, so they can help fix it
  but cannot test the fix.
- Both cameras had been used before. This was no proof for an unseen camera
  even had it passed. The owner's own video, of one bay, is that test.
