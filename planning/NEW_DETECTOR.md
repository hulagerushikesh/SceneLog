# Is the newer detector better? (R2, rule fixed 2026-12-25, before the download)

*Done: [the result](../docs/NEW_DETECTOR_RESULT.md) is that today's detector stays.
The rule was written before the download. The section "Settled on vehicles
only" was added on 25 December, before anything about people was looked at.*

SceneLog finds vehicles well, but follows almost nobody under 60 pixels tall.
Enlarging part of the picture [did not pass](../docs/SECOND_ZOOM_RESULT.md).
The last try is a newer free detector, RF-DETR small. **It is run once. If it
fails, today's detector stays**, and after this the detector is frozen for all
later tests.

## What is compared

**Today's detector** (YOLOX-S) against **RF-DETR small**, both on the whole
picture, 5 pictures a second, with the same way of following things. Nothing is
enlarged. The video is the 11 old tuning clips, whole, with MEVA's own labels.
None of the new clips is opened for this.

**Three things are settled first, without looking at people:**

- *How to feed it the picture.* The published settings contradict themselves
  about one step (evening out the colours). Both ways are tried on 20 pictures,
  and the one that agrees better with today's detector on vehicles is kept.
- *How sure it must be.* The two detectors use different scales. One cut-off is
  chosen so that both give the same number of vehicle boxes on the first clip
  of each camera. It is not changed afterwards.
- *Speed.* If one hour of video would clearly take more than 25 minutes, the
  check stops there and today's detector stays.

## The rule

It replaces today's detector only if all six hold. The first five are the ones
[used before](SECOND_ZOOM_CHECK.md); the sixth is new, because this would
change vehicles too, not only people.

1. **More people.** People under 60 pixels tall in the drawn place are followed
   at least 15 points more often, and no camera is more than 2 points worse.
2. **Real people.** At least 80% of 60 extra tracks, picked at random and
   looked at by eye, are real people.
3. **No harm.** Over the seconds in which both follow the same person, "in one
   piece" is not more than 5 points worse.
4. **Not written down again and again.** At most 1.6 tracks for each small
   person followed in the drawn place.
5. **Time.** One hour of video in 25 minutes or less, under 4 GB of memory.
6. **Vehicles stay as good.** Labelled vehicles 40 pixels and taller are found
   at most 1 point less often, and no past gate or bay test that met its bar
   falls below it.

If fewer than 20 small people are followed in the drawn places, the answer is
"not enough evidence", and today's detector stays.

## Settled on vehicles only

- **Feeding the picture:** with the colours evened out, it agreed with today's
  detector on 84% of the sure vehicles in 20 pictures; without, on 82%. So the
  colours are evened out.
- **The cut-off:** both detectors must give the same number of vehicle boxes at
  the follower's own line between a sure and an unsure detection (0.5). All of
  the newer detector's scores are then multiplied by one number, so that its
  cut-off lands on that line. The way of following things is not touched.
- **Doubles** (two boxes on one thing) are dropped as they are today.

## Said before the run

- This detector looks at a smaller picture (512 points wide, against 640
  today), so small people may not gain much.
- It is a different kind of model. The graphics chip may run it slowly or not
  at all.
- If it wins, every recorded answer must be made again before the new tests.

## What it cannot show

The clips are old and have been used for tuning. This only picks a detector.
Whether SceneLog is right on video it has never seen is the next test's job.
