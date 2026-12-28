# The newer detector: the result (R2, 2026-12-25)

*Since 28 December it is used [for vehicles only](DETECTOR_FOR_STOPS.md), by a new rule.
For people the verdict below still holds.*

The rule was fixed [before the download](../planning/NEW_DETECTOR.md), and the
detector was run once on the 11 old tuning clips, whole.

**Verdict by that rule: today's detector stays, and it is now frozen for the
tests that follow.** All six conditions had to hold. One failed, by the
smallest possible amount: 47 tracks for 29 small people, where 46 would have
passed. The bar was not moved after seeing the number.

**It was still the best result so far for small people**, so it goes on the
list as the first thing to try after SceneLog 0.1, on fresh video.

## The numbers

Three cameras; each counts the same.

| Condition | Needed | Found | Holds? |
|---|---|---|---|
| 1. Small people in the place followed more often | 15 points more, no camera over 2 worse | 0.8% → 17.4% (16.6 more), every camera better | yes, narrowly |
| 2. Extra tracks that are real people | 80% | 41 of 44 (93%) | yes |
| 3. Same people, same seconds: in one piece | at most 5 points worse | 80.6% → 80.8% | yes |
| 4. Tracks for each small person | at most 1.6 | **1.62** (47 for 29 people) | **no** |
| 5. One hour of video | 25 minutes or less, under 4 GB | **not settled** (below); 0.5 GB | not settled |
| 6. Vehicles 40 pixels and taller found | at most 1 point less | 96.1% → 98.9% | first half yes; past tests not rerun |
| Small people followed | at least 20 | 29 | enough |

- **Extra tracks:** there were only 44, so all were looked at instead of 60.
  Two are the same kind of red fire hydrant on a lawn; one box sits on the gap
  between two people. Claude did the looking, so it is not an independent
  check.
- **Time.** Another project was using most of the laptop's main processor all
  evening. In that state the newer detector needed 40 to 46 minutes for an
  hour of video, and 3 times as long as today's. In one short trial before
  that, on made-up pictures, it was more than twice as fast, which would mean
  roughly 17 minutes. So it was not "clearly" too slow, and the check went on.
  The time was not measured on a quiet laptop, because condition 4 had already
  decided the answer.
- **Past gate and bay tests** were not run with it, for the same reason. That
  would have taken about three more hours.
- **Settled first, on vehicles only:** colours evened out (84% agreement with
  today's detector on 20 pictures, against 82%), and the cut-off at 0.547,
  where both give the same 46,074 vehicle boxes on three clips.

## What it means

- **It sees far more than SceneLog manages to follow.** People 40 to 60 pixels
  tall were seen in 70% of the labelled moments, against 19% today. But most
  of those sightings were unsure ones, and the way SceneLog follows things was
  set up for today's detector. That is probably where the next gain is. It is
  a guess, not a finding.
- **For vehicles nothing is lost by waiting.** The lead job, arrival and
  leaving times, needs vehicles, and today's detector finds 96% of them at 40
  pixels and taller.
- **For people the advice stays:** put the camera where a person is at least
  60 pixels tall. School pickup suffers most from this, so its retest should
  not be expected to do much better than before.

## If it is tried again

It needs a new rule written beforehand, video that has not been used for this
question, a speed measurement on a quiet laptop, and every past test run
again. This video is used up for it.
