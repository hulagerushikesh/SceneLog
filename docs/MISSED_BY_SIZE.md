# What the detector misses, by size (2026-12-23)

First step of R2 in [the two-week plan](../planning/TWO_WEEK_PLAN.md): before
choosing what to spend the extra speed on, see where things are missed.

**How:** the 12 phase-1 tuning clips (1 hour, 3 cameras), whose people and
vehicles were labelled by the MEVA project, not by us. Once a second, each
labelled person or vehicle counts as found when a detection of the same kind
covers it (overlap 30% or more). Heights are in the full 1080-line picture.
Nothing was tuned on this.

| Height in the picture | People found | Vehicles found |
|---|---|---|
| under 25 px | 0 of 11 | 9 of 34 (26%) |
| 25–40 px | 1 of 1,304 (0%) | 101 of 126 (80%) |
| 40–60 px | 711 of 3,682 (19%) | 262 of 283 (93%) |
| 60–90 px | 177 of 396 (45%) | 84 of 85 (99%) |
| 90–140 px | 207 of 288 (72%) | 149 of 149 (100%) |
| 140 px and up | 192 of 235 (82%) | 48 of 48 (100%) |

## What it says

- **Vehicles are found.** From 40 pixels tall, 543 of 565 (96%). The gate and
  the loading bay do not need a better detector.
- **Small people are the gap.** Under 60 pixels tall, 712 of 4,997 labelled
  people were found, about 1 in 7, and most labelled people are that small.
  This fits school pickup failing its test.

So the extra speed should first go to enlarged sections, which make small
people bigger for the detector, judged on these same rows. It matters for
school pickup and footpaths, not for the lead job (trucks at a bay).

## A mistake caught on the way

The first count said only 56% of vehicles 90–140 pixels tall were found. The
detector was fine: MEVA often labels the same vehicle twice, once per
activity, and one detection could match only one of the two labels. Labels of
one kind overlapping 70% or more are now counted as one thing.

## Limits

- MEVA's labels cover activities and the things in them, not everything in
  view. So this says what is missed, not how often SceneLog is wrong.
- The same person is counted once a second for as long as they stay, so a few
  people who stand still for long weigh a lot.
- Two people close together can still be one label here, or two labels for one
  person. A looser 50% rule moves the people rows by at most 8 points and the
  vehicle rows not at all.
- Daylight, one place, tuning video only.
