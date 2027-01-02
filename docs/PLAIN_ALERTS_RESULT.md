# SceneLog beside the alerts a camera already gives: first result

**2 January 2027. Practice on used video, not a test.** The [rules](../planning/PLAIN_ALERTS.md) were
saved before anything was scored. One rival was added afterwards and is marked. SceneLog was not
changed, and no video of the 8 January test was opened. The run that counts comes after that test.

30 clips of 5 minutes, 6 cameras, 92 marked stops and departures.

## The short answer

- **Against movement alerts, SceneLog saves most of the watching.** To show as many of the moments,
  a movement alert needs 20.6 minutes of watching for each hour of video; SceneLog needs 5.0.
- **What saves the time is not that it follows each vehicle.** It is that it looks at the empty spot
  before it says "left". A much simpler method with that one check needs 5.6 minutes.
- **Following makes the lines truer:** 7 lines without a mark, against 19.

## Watching time

| Alert | Cheapest setting that shows as many as SceneLog (74 of 92) | Minutes for each hour | Times SceneLog's |
|---|---|---|---|
| **SceneLog's diary** | – | **5.0** | 1 |
| A. Movement | 1% of the area, learned background | 20.6 | **4.1** (at least 2.9) |
| B. Vehicles counted | none shows as many (most: 73, for 31.0) | – | – |
| D. Vehicle standing still | 5 seconds, quiet for 10 | 11.7 | **2.3** (at least 1.5) |
| F. The same, **and the spot is checked** *(added afterwards)* | 5 seconds | 5.6 | **1.1** (at least 1.0) |
| E. The clock, same seconds as SceneLog | shows 8 of 92 | 5.0 | – |

"At least" is the lower end when whole clips are drawn again at random. There is no safe upper end:
in 1 of 5 draws no movement setting shows as many at all. Without G436, the busiest camera: 4.9 for
A, 3.5 for D, and F shows 30 where SceneLog shows 32.

By the rules as first written the main number is 2.3, which would read "saves real watching time".
With F it is 1.1, "no useful advantage". Both are true: SceneLog beats the plain alerts, and most of
its advantage can be had without following anything.

## Are the lines true?

Counted as in the vehicle test: the right vehicle, the right moment, the right kind.

| | Found | Lines that have a mark |
|---|---|---|
| **SceneLog** | 69 of 92 (75%) | 74 of 81 (**91%**) |
| F. Standing still, spot checked | 65 of 92 (71%) | 71 of 90 (79%) |
| D. Standing still, no check | 69 of 92 (75%) | 76 of 285 (**27%**) |

F finds 5 moments that SceneLog misses. That is a lead for after 8 January, not a change for now.

## Something others can use

A detector's picture of a parked car flickers: now sure, now hardly sure. A method that trusts
only the sure sightings says "left" and "stopped" again and again. **Ask the unsure sightings whether
the spot is really empty, 2 to 8 seconds before and after,** and the lines drop from 285 to 90
while 65 moments are found instead of 69. It needs no training, no second model and no following, and
works with any detector that also gives its unsure sightings. That it helps elsewhere is not shown yet.

## What was wrong the first time

The first run gave 2.3 and would have been reported as a win. The reviewer then built F and
took most of it away. F uses SceneLog's own check, with its 2 to 8 seconds, and was made on these same
clips, so it has the same home advantage as SceneLog.

## What this does not show

- Few alerts on an ordinary day. The clips are short, in daylight, from one site, with no quiet nights.
- That it beats a certain make of camera. A, B and D are plain versions made here.
- "Without a mark" is not "wrong": the marks are not complete.
- Claude wrote, ran and reviewed this. It is not independent.

`scripts/plain_alerts.py motion`, then `score`, gives all of it again (about 6 minutes).
