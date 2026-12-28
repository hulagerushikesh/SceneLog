# Stops and departures: why they were missed, and the second fix

**28 December 2026. Practice, not a test.** Every video here had been used
before. The verdict of the [test of 25 December](ARRIVAL_TEST_RESULT.md) stays a
miss. The next real test is planned for 8 January, on new video.

## Why moments were missed

All 16 labelled clips of the two cameras were traced again: the 8 of the test
and the 8 older ones. Of 68 labelled stops and departures, the bare rule missed 27.

| Why | Moments | Now found |
|---|---|---|
| Followed, but lost before it had moved one vehicle length | 7 | 4 |
| Too faint or too small to be followed | 8 | 1 |
| Hardly moved, under half its own length | 5 | 0 |
| Stood only 2 to 6 seconds | 4 | 2 |
| Written down, but too late, or two labels for one moment | 2 | 0 |
| Mixed up with the vehicle beside it | 1 | 1 |

The first two are 15 of the 27, so those were fixed. Two moments that were found
before are missed now, so the gain is 6: from 41 to 47.

The causes were sorted by the same assistant that built SceneLog, so this is not
an independent opinion.

## The fix

1. **Look at the empty spot.** Before, a vehicle had to be followed for a whole
   vehicle length before SceneLog said it left. Now a quarter is enough, if its
   spot is empty 2 to 8 seconds later. The same for coming, 2 to 8 seconds
   before.
2. **Nothing leaves a spot that is still taken.** If a vehicle still stands
   there afterwards, another one only passed in front, and no line is written.
3. **Follow fainter vehicles.** The follower now also starts on vehicles the
   detector is less sure of. Only for stops in a drawn area. The gate log and the
   people rules are exactly as before.

## How much it helps

| Same clips, all used before | Found | Right |
|---|---|---|
| The diary, before | 36 of 68 (53%) | 40 of 54 (74%) |
| **The diary, now** | **42 of 68 (62%)** | **46 of 55 (84%)** |
| The bare rule, before | 41 of 68 (60%) | 47 of 61 (77%) |
| The bare rule, now | 47 of 68 (69%) | 53 of 63 (84%) |
| Needed in the test | 80% | 90% |

Four other cameras, where nothing was tuned one by one, move the same way: the
diary goes from 15 to 22 of 47 found, and from 19 of 27 to 25 of 34 right. There
the whole picture counts, far roads too, so the numbers are lower.

`scripts/arrival_test.py practice` gives the "now" numbers again.

**Other recorded answers.** The gate log, alerts, footpath, plaza and school
pickup are exactly the same as before. Two loading-bay videos changed:

- One real departure that was missing is now there: a silver car behind a pickup
  truck, 11:18. Checked by eye.
- A parked lift machine that was not seen before is now in the list, but as two
  lines instead of one. No coming or going is claimed for it.
- Three times moved, by up to 22 seconds. All three are vehicles that stood
  there from the start, or a move of a fifth of a second.

It costs about 2 seconds more for each 5 minutes of video.

## What is still missed

- **Small or faint vehicles.** This is now the largest group. The detector itself
  hardly sees them. [The comparison](DETECTOR_FOR_STOPS.md) was done the same day:
  a newer detector finds 47 of the 68.
- **Vehicles that move less than half their length.** For a diary these hardly
  matter: the vehicle is still there.
- **Both bars are still not reached, even on practice video.** On new video the
  numbers are usually lower. If nothing else improves, the test of 8 January will
  most likely be a miss again.
