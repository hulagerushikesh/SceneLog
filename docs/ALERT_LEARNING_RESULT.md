# Alerts that learn from clicks: result

**Run once on 2026-12-26. Verdict: both bars are met, but not thanks to the
clicks.** The way, the limit and the rules were fixed and committed before any
of the 3 closed clips was opened ([plan](../planning/ALERT_LEARNING.md)).

| | Needed | After 20 clicks | Before any click |
|---|---|---|---|
| False alerts hidden | 50% | **53%** (of 41) | **61%** |
| Real alerts still shown | 90% | **94%** (16 of 17) | **94%** (16 of 17) |

| Camera | False hidden after clicks | Before | Real shown |
|---|---|---|---|
| G424, school car park, 1 clip | 62% (of 23) | 61% | 4 of 4 |
| G436, hospital road, 2 clips | 43% (of 18) | 61% | 12 of 13 |

The score after clicks is an average over 49 different runs of 20 clicks. On
the hospital road, 9 of 22 runs met both bars; on the car park, 24 of 27.

## What this really says

- **The clicks did not help.** What SceneLog knew beforehand, from labelled
  video of other cameras, hid more false alerts than after 20 clicks here. On
  the old clips the clicks added only 3 points (46% to 49%).
- **What works is knowing which alerts are often wrong.** Nearly all of what
  was hidden were "a person got in" and "a person got out" alerts: 20 of the
  32 false ones. Of the 9 false vehicle alerts it hid 2.
- **It is a small test:** 17 real and 41 false alerts. One more real alert
  lost would have made it 88%, a miss.
- MEVA's labels stood in for a person. Nobody has clicked yet.

## What goes into the app, and what does not

The plan said: pass, and the way goes into the app. **It does not go in now,
and that is a change from the plan**, for two reasons found with the result:

1. What it learned is about people getting in and out of cars. The app raises
   no such alerts, since school pickup was
   [parked](PICKUP_TEST_RESULT.md) the same day. The app's own alerts ("after
   closing time", "longer than 30 minutes") are other kinds, on which nothing
   has been learned or tested.
2. The clicks, the part a customer would notice, did not add anything.

The way is kept, tested, in `src/scenelog/learn.py`, for when the app has
alerts of this kind.

**What the app has instead: a hide button.** After marking an alert "Not
useful", a manager can hide every alert of that kind on that camera, and show
them again at any time. Hidden alerts are kept, counted ("8 hidden") and one
click away. Each hiding and showing is in the list of who did what. SceneLog
never hides an alert by itself.

This button is blunt: it hides the whole kind, real ones too. It was tried in
the app on old video, not measured.

The clicks people make are still kept. With real clicks on the app's own
alerts, learning can be tried again on what a customer really finds useless.
