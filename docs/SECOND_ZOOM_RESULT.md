# The second zoom check: the result (R2, 2026-12-24)

The rule was fixed [before the run](../planning/SECOND_ZOOM_CHECK.md), and it
was run once.

**Verdict by that rule: not enough evidence.** Only 15 small people were
followed in the drawn places, and the rule asks for at least 20. **The closer
look stays off.** Two of its five conditions also failed, so more video alone
would probably not have saved it.

## The numbers

The parts of the 11 old tuning clips that the first check skipped: 15 pieces,
3 cameras. Each camera counts the same.

| Condition | Needed | Found | Holds? |
|---|---|---|---|
| 1. Small people in the place followed more often | 15 points more | 0% → 28% | yes |
| 2. Extra tracks that are real people | 80% | 52 of 55 (95%) | yes |
| 3. Same people, same seconds: in one piece | at most 5 points worse | 87% → 83% (4 worse) | yes, narrowly |
| 4. Tracks for each small person | at most 1.6 | **2.3** (35 for 15 people) | **no** |
| 5. One hour of video | 25 minutes or less | **about 28 minutes** (2.55 times today) | **no** |
| Small people followed | at least 20 | **15** | **too few** |

- There were only 55 extra tracks, so all were looked at instead of 60. The
  three counted as wrong show one small red object on a lawn, most likely a
  fire hydrant. Claude did the looking, so it is not an independent check.
- The time is an estimate, as the rule says: the ratio between both ways, on a
  very busy laptop, applied to 11 minutes measured on a quieter one.
- Memory was not the problem: 0.27 GB.

## What it means

The gain is real on both halves of the video: SceneLog today follows almost
nobody under 60 pixels tall, and an enlarged look finds many of them. But it
loses and finds the same person again, and a diary would write one small person
down two or three times. That was expected before the run, and it held.

**For now the answer for people stays: put the camera where a person is at
least 60 pixels tall.** Vehicles are not affected; they are found well already.

The newer detector planned for 28 December will be judged by the same five
conditions. This video has now been used up for that question.
