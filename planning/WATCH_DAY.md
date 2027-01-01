# Watch the day

**Built on 31 December 2026, on localhost.** The plan called it "Today in 2 minutes". One
button, on Home and in the diary, plays the few moments of a day that matter, one clip after
another. It is a way into the diary, **not a summary of the day**, and its last card says so.

It is the first piece of work done by [the team of five](TEAM.md).

## How the moments are chosen

1. Every arrival and departure that was seen.
2. One moment for each alert, repeated ones joined ([see below](#fewer-repeated-alerts)). The
   kinds take turns, so one noisy kind cannot fill the film.
3. Stops of 30 seconds or more, the longest first.

Ordinary crossings of a gate are not shown. A vehicle that was there all along is never a
clip; the last card counts it. Moments within 4 seconds share one clip. Only the part of a
clip where something happens is played, 5 to 7 seconds. The film stops growing at 150 seconds
and plays in time order. If not all arrivals and departures fit, they are taken from all over
the day, not only the morning.

**Why alerts do not come first.** The first idea was "play the alerts". On the two loading bay
recordings 14 of the 15 alerts are vehicles nobody saw come or go, and 11 of the 12 vehicles
that were seen coming or going raised no alert. An alert says that a rule went off. A moment
matters when something changed.

## The four days in the diary

| Day | Video | Clips | Seconds | What the last card says |
|---|---|---|---|---|
| Main gate, 15 March | 60 min | 7 | 49 | 7 of the 49 vehicles; the alerts went off 10 more times |
| Drop-off plaza, 15 March | 30 min | 8 | 56 | 8 of the 20 stops |
| Loading bay, 13 March | 45 min | 6 | 39 | all 7 comings and goings; 7 there the whole time; 1 more alert |
| Loading bay, 11 March | 45 min | 8 | 46 | all 8 comings and goings; 7 not seen coming or going; 2 alerts |

The professor's first pass mark, fixed before the building, was: on both loading bay days the
film has every vehicle that was seen coming or going, none of the parked ones, and is under
3 minutes. **Passed.** Claude did the counting.

## What the reviewer found

Nine problems at the first look and one more at the second, all fixed before saving. The worst four made the last card say things that were
not true, such as counting a clip that could not be played as seen. One was older than this
work: clips from slow cameras (5 to 8 pictures a second) played too fast.

## What is not proven

- **That it helps a person.** Nobody but Claude has used it. The second pass mark, also fixed
  beforehand: five people who do not know SceneLog watch one film and are asked "Did any other
  vehicle come or leave?" **At least 4 of 5 must say that they cannot tell, or that there may
  be more.** If not, the last card is reworded and five new people are asked.
- **A whole day under 3 minutes.** The longest recording here is about an hour. A long day
  stays short only because of the 150-second limit, so a busy day leaves a lot out.
- **"90% of the real alerts kept".** Not tested yet. What counts as kept was fixed on
  31 December, before any test video was opened, in [the plan](TREE_PLAN.md#how-the-alerts-test-is-counted).
- **A slow camera whose video file was moved:** a clip made before today may still play too
  fast.
- A real live camera, another browser than Chrome, a real phone and a screen reader.

## Which vehicle

**Also built on 31 December 2026.** Every clip about a vehicle now shows which one: four white
corners around it, moving with it. They are part of the clip itself. When one clip shows two
vehicles, each has a number, and the same number stands before its line under the clip. When
SceneLog is not sure, it draws nothing. The page says so: "White corners show which vehicle.
Where there are none, SceneLog was not sure." People get no corners.

The researcher tried the rules on the clips of the diary first. Half were held back until the
rules were fixed.

| | Result |
|---|---|
| Held-back clips with the wrong vehicle marked | **0 of 66** |
| Held-back clips with the vehicle marked at the moment itself | 66 of 66 |
| Pictures in which the vehicle is visible and has corners | 99% |
| Clips of the first half that marked something that was not a vehicle | 1 of 75, a frozen smear from damaged video |

Claude did the counting, on two camera views, in daylight only.

The reviewer then looked at 92 more clips, outside the films: **none marked another vehicle**.

To look for the weak point, the corners were also started from 3,099 other moments, on 30 used videos:
many vehicles, most of them small and far away, often passing each other. Now and then the corners
slid over to the other vehicle, because two that pass each other are first found as one. Two rules
now stop that. A vehicle seen beside it in the last second is remembered, and when it goes into the box
nothing is drawn. When the box is suddenly much larger, with another vehicle there, the corners end.

| Started from 3,099 other moments | Before | After |
|---|---|---|
| Clear jumps to another vehicle, videos used to choose the rules (1,621 starts) | 3 | **0** |
| Clear jumps, the other videos (1,478 starts) | 5 | **0** |
| Less clear cases, both together | 10 | 2 |
| Diary clips with corners at the moment itself | 141 of 141 | 141 of 141 |
| Pictures of those clips that keep their corners | all | 99.4% |

These numbers are kinder than a real test. The other videos were not fully held back: their
cases had been seen before the rules were made, and an earlier version was tried on them. Only cases where our
own tracking disagrees were looked at, so a jump that fools both is not counted. Claude did the counting.

**Weakest point:** still vehicles passing each other. The corners may go away there, and may lie around
both for a moment. When the detector never tells the two apart, they can still end on the wrong one. The reviewer
started again from 2,977 other moments and found one such case: the first box held two cars at once.
It is not a line of the diary. In the clip of two arrivals at the loading bay, the first car also loses
its corners while it is still in the picture.

**Known and left as it is:** in a video of 25 or 30 pictures a second made with ordinary tools, the
corners run about 0.07 seconds ahead of the vehicle. On the real recordings used here they do not, so
one fixed shift would make those worse.

When the video itself has been deleted, a clip kept of that vehicle alone is still played. If its corners are not
the ones the page describes, the page leaves out the sentence and the numbers. A kept clip of two vehicles
is not used for one of them, because its corners could be on the other.

## Fewer repeated alerts

**Also built on 31 December 2026.** Alerts that repeat each other are shown as one, on every
screen. Every saved alert stays in the diary, with its own picture and time on the Alerts page.

- Alerts of the same rule are one when they come within 5 minutes of the **first** of them. Not
  of the one before: a car every 4 minutes would make one alert until morning, and a stranger
  would be "vehicle 14" in it.
- Vehicles that were already there when the video began are one alert of their own. That means:
  not seen arriving, and first seen within a minute of the beginning. A vehicle first seen later
  is never put with them, because its arrival may have been missed.
- When the drawing of a camera was changed during the day, alerts of the old and the new place stay
  apart, also when they follow each other closely.
- Useful or not useful is one answer for the whole alert. When another vehicle joins it later,
  it has no answer again.

| Day | Alerts before | Now |
|---|---|---|
| Main gate, 15 March | 18 | **7** |
| Drop-off plaza, 15 March | 1 | **1** |
| Loading bay, 13 March | 8 | **2** |
| Loading bay, 11 March | 7 | **2** |

**Cured on 1 January 2027:** each video that was added by itself had its own beginning, so twelve
five-minute videos with the same three parked cars could give twelve alerts. Files that follow on are now
[read as one](RECORDER_FILES.md).

**Joining makes the count smaller. It does not make any alert more right.** An alert that was
wrong before is still wrong, inside a joined one or not.

## When an alert went off, and for how long

**Built on 1 January 2027.** The pictures of a "parked over 30 minutes" alert showed when the vehicle was first
seen. Now they say "Went off 4:23 pm" and "There 3:53 to 4:23 pm", or "There since before the video began, at
least 45 min". The clip window says it too. Which alerts are raised, joined or hidden did not change.
It came out of a [practice count](../docs/ALERTS_PRACTICE.md).

## Correcting a time by pointing

**Built on 1 January 2027.** Press "Something wrong?", play or drag the clip to the right moment and press "It
crossed at this moment", or "It arrived" or "It left at this moment". The time fills itself in; Save keeps
it, and "Put back SceneLog's version" still undoes it. On three clips, at three places each, the time
shown was within about a tenth of a second of the picture. Typing still works, and is the only way when the
moment is outside the ten seconds of the clip. Not tried: a real live camera, and a person dragging by hand.

## A stop cut off by the end of the video

**Built on 1 January 2027.** It is told as "at least 2 min" in the diary, the day's sentence, the daily report and the
search, as a parked vehicle already was. "Longer than 10 minutes" finds it when it is already long
enough; "shorter than" leaves it out.

## Next

1. What the owner and friends find when they try it.
