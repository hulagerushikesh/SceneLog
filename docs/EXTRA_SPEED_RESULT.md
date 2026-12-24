# What should the extra speed buy? The result (R2, 2026-12-24)

The rule was fixed [before any run](../planning/EXTRA_SPEED.md).

**Verdict by that rule: none of the three ways passes, so today's way stays.**
Nothing changes in how SceneLog reads video. A [second check](SECOND_ZOOM_RESULT.md)
with a fairer rule, on other minutes of these clips, did not change that.

## The numbers

11 old tuning clips, 3 cameras, the busiest 2.5 minutes of each. Each camera
counts the same.

| | Today | Two halves | Closer look | More pictures |
|---|---|---|---|---|
| People under 60 px in the drawn place, followed | 1% | 37% | **49%** | 4% |
| Weakest camera (G328) | 0% | 16% | 24% | 0% |
| Extra tracks that are real people, looked at by eye | – | 59 of 60 | 58 of 60 | not looked at |
| In one piece | 84% | 60% | 60% | 85% |
| Looking time for one hour of video, on a busy laptop | about 15 min | about 44 min | about 30 min | about 31 min |
| Memory (all four ways in one run) | 0.65 GB | 0.65 GB | 0.65 GB | 0.65 GB |

| Condition | Two halves | Closer look | More pictures |
|---|---|---|---|
| 1. 15 points more people followed | yes | yes | **no** (3 points) |
| 2. 80% of the extra tracks are real | yes | yes | – |
| 3. In one piece, at most 5 points worse | **no** (23 worse) | **no** (23 worse) | yes |
| 4. One hour in 25 minutes | **no** | **no** | **no** |

The three wrong tracks were all fire hydrants. Claude did the looking, so it is
not an independent check.

## Two things to know before reading this as "it does not work"

**1. Condition 3 did not compare like with like.** "Today" follows almost
nobody small, so its 84% comes mostly from large, easy people. On the same
people at the same seconds that today's way follows, the two are level:

| | In one piece |
|---|---|
| Today | 313 of 398 seconds (79%) |
| Closer look, same people and seconds | 309 of 395 seconds (78%) |

The extra breaks are on people that today's way does not see at all. That was
found after the fact, so **it does not change the verdict.** A rule that is
moved after seeing the numbers proves nothing.

The breaks are still real, though. A small person who is lost and found again
would be written down twice. Nine other settings for following people were tried
on the first six clips, and the best gained only about 5 points.

**2. The time was measured while another project was using the laptop.** On a
quiet laptop it should be shorter. How much shorter was not measured.

## What happens next

- The closer look is built into the reader but **switched off**, and the app
  has no way to turn it on. With it off, every sighting on a 12-second check
  was identical to before; with it on, the vehicles were still identical.
- **Proposed second check, with its rule written first:** condition 3 compares
  the same people at the same seconds; a new condition limits how often one
  person is written down twice; time is measured on a quiet laptop. It would
  use the other half of these clips, which this comparison did not touch.
- The newer detector planned for 28 December should be judged by that corrected
  rule too. A way that finds many more small people would probably fail the old
  condition 3.

## Limits

- Old tuning video from three cameras. One of them (G424) holds 71% of the
  small people in the drawn places.
- Several clips have only a handful of labelled people, or none in the place.
- This says nothing about trucks at a bay: vehicles are found well already.
