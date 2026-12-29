# A closer look at small vehicles (rule fixed 29 December 2026, before the run)

*Done the same day: [it did not pass its first step](#result-29-december-2026) and is not used.*

The diary finds 69 of 92 marked stops and departures on used video
([Standing means at rest](AT_REST.md)). Many of the 23 it misses are small or faint. The
detector sees each picture squeezed to 512 x 512, so a car 80 pixels wide is about 21
pixels wide to it. This tries a second, enlarged look at the far part of the watched
places. **Practice on used video.** The 13 clips of the [vehicle test](VEHICLE_TEST.md)
stay closed.

## What is tried

- The whole picture is looked at as now. On top of that, up to three squares side by side,
  704 pixels each, that start just above the farthest watched place. A car is then 2.7 times
  wider and 1.5 times taller to the detector than now.
- A vehicle cut by an inner edge of a square is left to the look at the whole picture.
  Where two looks see the same vehicle, the surer box is kept.
- Only for areas where vehicles stop. The gate log watches a line and stays as it is.
- Nothing else changes: same detector, same scores, same rule for standing.
- For time: a square where nothing moved since its last look may keep its old answer.

## First step, on the missed moments only

Around each of the 23 missed moments, how often is the marked vehicle seen surely (0.5 or
more, overlap at least half)? It goes on only if at least **5** of them go from under
70% of the pictures to 90% or more.

## The rule

The closer look is kept only if all hold:

1. **More found:** at least 72 of 92 in the areas of the vehicle test (now 69).
2. **Still right:** at least 90% of the lines there (now 91%).
3. **Other cameras no worse:** over the whole picture at least 30 of 47 found, and at least
   77% of lines right (now 30, and 82%).
4. **Time:** one hour of video in 30 minutes or less, under 4 GB. It is 21 now. The limit
   for choosing the detector was 25; one more look cannot be free, so this is a new limit.
5. **Past answers:** the gate log is exactly the same, and the loading-bay videos lose no
   visit.

No number here moves after the run.

## Said before the run

- Some misses are not about size: cars hidden behind others, and cars that hardly move.
- More seen can also mean more wrong lines. Following fainter vehicles did that.
- The videos are the ones the rules were settled on, so a gain here may be smaller on new
  video. Claude runs and reads this, so it is not independent.

## Result, 29 December 2026

**Not kept. 2 of the 23 moments passed the first step, and 5 were needed.** So the other
clips were not read, and points 1 to 5 above, time included, were not measured. The app is unchanged.
Two larger squares, 1056 pixels each, were tried beside the three and passed only 1.

| The 23 missed moments | How many |
|---|---|
| Already seen surely in over 70% of the pictures without a closer look | 8 |
| Seen much better with it: over 90%, was under 70% | 2 |
| Seen better, but still not well: 38% to 76%, was 0% to 8% | 4 |
| Not seen better | 9 |

- **The 2 that passed** are departures in the last two seconds of a video. The diary has
  almost no pictures after them, so they would probably still be missed.
- **Of the 9 not seen better**, looked at by eye, 3 are cars hidden behind others. The
  other 6 are large and seen well: 5 cars that halt for a moment while turning or passing
  through, and a bus that halts as it leaves the picture.
- **So size is not the main reason any more.** Even if all 4 half-seen moments were won, the
  diary would find 73 of 92, still short of 80%.

The shares are lower than what the detector can do where a car only stands there for part of
the time looked at. That does not change the result: it lowers all looks alike.

Claude ran this and judged the pictures, so it is not independent.
