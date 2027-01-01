# Getting the warehouse job ready for the owner's phone video

**Started 2026-12-23 at the owner's go-ahead ("Yes, start it").** This is
the warehouse row of [REAL_WORLD.md](REAL_WORLD.md): *"When did the delivery
truck arrive and leave?"* The real test waits on the owner's hour of
car-park phone video. This step only gets ready for it, so the test can run the
same day the video arrives. It costs ₹0 and needs no downloads.

## 1. Times only when they were seen happening

The last bay test ([result](../docs/BAY_TEST_RESULT.md)) had 5 of 13 log lines
with a wrong time. One (a car joined onto a later car at the frame edge) was
already fixed on 2026-12-22. Three more came from vehicles the camera never saw
arriving or leaving: a parked car first detected 22 s in, a parked car half out
of the picture first detected 12 minutes in, and a parked pickup hidden by a
passing car in the last minute.

**Fix:** an arrival time is written only when the vehicle was seen moving in
(at least a fifth of its own height in its first 10 seconds). A departure time
is written only when it was seen moving away and then going out of the bay or
the picture, or driving at least its own height. Otherwise the log says
"arrival not seen" or "departure not seen" instead of making up a time.

This rule was designed while looking at the faults in the old test video, so
re-scoring that video is a check, not a clean test. The clean test is the
owner's video.

## 2. An hour-long phone file, in parts, with rests

A phone file is one long HEVC recording, maybe sideways, maybe changing frame
rate, maybe HDR, and it records when filming started. SceneLog now reads it in
5-minute parts and saves each part as soon as it is done. If the run stops, it
carries on from the next part. It works at most 35 minutes in a row, then
rests 5 minutes (the laptop rule is 40 and 5). When all parts are done, the
whole hour is followed in one go, so there are no seams between parts.

## 3. Ready on the day

A preparing step reads the file and says, in plain words, anything wrong (too
short, upright, 4K, HDR, no start time). It writes one picture with a number
grid for drawing the bay outline, the camera's home view (so the run pauses if
the phone is knocked), and contact sheets of small pictures every 30 seconds
with the clock on each, for counting visits by eye before anything runs.

## What was checked (2026-12-23)

- *Corrected 1 January 2027: 9 of 13 before and **11 of 13** after, not 8 and 12.* The silver car at the
  right edge did arrive at 11:27:01, so the old line was right and the new rule's "arrival not seen"
  is wrong. Nothing is tuned on this one case.
- **Old bay test video, re-scored with the new rule** (a check, not a clean
  test): log lines fully right went from 8 of 13 to **12 of 13** (checked by
  position in the picture). Both complete visits are still right to within
  2 s. The one left: a white sedan's departure logged 23 s late (limit 20 s).
  A grey sedan's departure at the left edge is still missing.
- **Tuning video:** the log is exactly the same as before the rule.
- **A phone-style copy of the 35-minute tuning video** was made on the laptop:
  HEVC, a .MOV with an iPhone start-time tag, frame rate changing (average 25.7
  instead of 30). SceneLog read it in 7 parts, was stopped on purpose after 2,
  and carried on from part 3. The log matched the one from the camera's own
  clips, on the right clock: the complete visit 15:53:40–16:23:58 (camera clips:
  15:53:41–16:23:58), the same parked and leaving cars, plus one car correctly
  marked "arrival not seen". The home-view check found no false pauses.
- **A sideways (portrait) copy** was turned the right way up, and the
  warnings said so.
- **Speed and memory:** about 3.7 minutes of work per 5 minutes of video, so
  an hour takes about 45 minutes plus one 5-minute rest, using about 0.17 GB.

Not checked: real phone video (camera shake, auto-exposure, HDR, night),
recordings that run past midnight, and how far away the cars will be.

## On the day the video arrives

1. Prepare: read the file, check the warnings.
2. Draw the bay outline on the grid picture and write the scene file.
3. Count every visit from the contact sheets **before** running (the
   reference). Fewer than 6 complete visits means "not enough evidence".
4. Run once, with the settings already fixed. Score and record.
