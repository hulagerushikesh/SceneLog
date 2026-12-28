# Which detector is best for stops and departures? (rule fixed 28 December 2026, before the run)

*Done: [the result](../docs/DETECTOR_FOR_STOPS.md) is that the newer one, A, is now used
where only vehicles are looked for.*

Small and faint vehicles are now the largest group of
[missed stops and departures](../docs/STOPS_MISSES.md). Today's detector hardly
sees them. This compares it with the newer one that is already on the Mac. It is
practice on used video. It only picks a detector; it is not a test.

## What is compared

| | Detector |
|---|---|
| Today | YOLOX-S |
| A | RF-DETR small, alone |
| B | Both together: where both see the same vehicle, the surer box is kept |

- **Same video:** the 30 labelled clips already used for the stops work. 16 are
  from the two cameras with a drawn area, 14 from four other cameras.
- **Same everything else:** whole picture, 5 pictures a second, the stops rule
  and the diary as they are now. Nothing is adjusted to the newer detector.
- **Its scores** are put on today's scale with the number settled on
  25 December (its 0.547 is today's 0.5). That number is not touched.

## The rule

A or B replaces today's detector for vehicles only if all five hold:

1. **More found.** On the two main cameras the diary finds at least 46 of the 68
   moments (today 42).
2. **Still right.** There, the share of right lines is at most 2 points lower
   than today's 84%.
3. **Other cameras no worse.** Found is not below today's 22 of 47, and the share
   of right lines is at most 5 points below today's 74%.
4. **Time.** One hour of video takes 25 minutes or less, with less than 4 GB of
   memory, measured on a quiet Mac.
5. **Nothing passed is lost.** The gate log, which met its bar with today's
   detector, still meets it.

If both pass, the one that finds more wins; if equal, the faster one. If 1, 2 or 3
fails, 4 and 5 are not run and today's detector stays. No bar moves after the run.

## Said before the run

- A saw 98.9% of the labelled vehicles of 40 pixels and taller on 25 December,
  against 96.1%. So it may help, but it looks at a smaller picture, and very small
  vehicles may not gain.
- B finds the most by design, but may also write more wrong lines, and costs the
  time of both.
- 11 of the 30 clips were already read by the newer detector on 25 December. Their
  stops were never scored with it.
- The labels are MEVA's own. Claude runs and reads the comparison, so it is not an
  independent check.
