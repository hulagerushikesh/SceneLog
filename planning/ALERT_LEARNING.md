# Alerts that learn from clicks (R4)

**Written 2026-12-26, before any of the three closed clips was opened. Run once
the same day: both bars met, but not thanks to the clicks, see
[the result](../docs/ALERT_LEARNING_RESULT.md).** This
is the "fewer, real alerts" row of the aim and done-measure 5 in
[TWO_WEEK_PLAN.md](TWO_WEEK_PLAN.md).

## The question

> After a person has marked 20 alerts "useful" or "not useful", can SceneLog
> hide most of the false ones that follow, and almost none of the real ones?

## The bars (set in the approved plan)

| Measure | Must reach |
|---|---|
| False alerts hidden after 20 clicks | **50%** |
| Real alerts still shown | **90%** |

## What stands in for alerts and clicks

- **Alerts:** the lines of the first, simple rules (a vehicle stops or drives
  off, a person gets in or out). About two in three are false, so there is
  something to learn. The app's own alerts, such as "longer than 30 minutes",
  are too few and too often right to learn from on these videos.
- **Clicks:** the MEVA project's labels. An alert that matches a label is
  "useful", any other is "not useful". A real person would click less evenly.

## The way (frozen in `selection/alert_learning.json`)

1. Six simple facts about each alert: what kind it is, how tall, how long it
   was followed, whether the vehicle really drove, whether the person came back
   after a break, and how fast they walked.
2. Starting weights come from labelled old video of the **other** cameras, as
   for a new customer.
3. 20 clicks on this camera pull the weights towards what was clicked.
4. An alert with less than a 24% chance of being useful is hidden.

Chosen on 32 old clips from 6 cameras (406 alerts, 148 real), against ways that
use only look-alike clicks, only the kind of alert, or more facts.

| On the old clips, each camera judged apart | False hidden | Real kept |
|---|---|---|
| This way, after 20 clicks | 49% | 89% |
| The same, before any click | 46% | 90% |
| When way and limit are chosen without the judged camera | 45% | 88% |

**Two warnings written down now.** It is about at the bars, not above them, so
the test can go either way. And most of the gain is there before the first
click: it comes from knowing beforehand which kinds are often wrong, not from
the clicks.

## The test, once

- **Clips:** the three kept closed: 2018-03-12 10:05 and 2018-03-07 17:05 on
  G436, 2018-03-11 16:35 on G424. New clips, but both views were seen before.
- **Clicks:** runs of 20 alerts in a row on the same camera's old clips, one
  run starting at every 4th alert. The score is the average over all runs, so
  it does not hang on one lucky or unlucky run.
- **Enough evidence:** at least 10 real and 10 false alerts in the three clips.
- **Pass:** both bars, over all three clips together. The score before any
  click is shown beside it, to see what the clicks themselves add.
- **Pass:** the way goes into the app. **Miss:** the app gets the simple mute
  instead, "hide alerts like this one", which a person switches on and off.
- Nothing is changed and run again on these clips.
