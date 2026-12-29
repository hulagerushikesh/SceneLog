# A better detector for stops and departures: the result

**28 December 2026. Practice on used video, not a test.** The rule was written
[before the run](../planning/DETECTOR_FOR_STOPS.md) and no bar was moved.

**The newer detector, RF-DETR small, replaces today's (YOLOX-S) in places where
only vehicles are looked for.** It met all five conditions. Using both together
missed the first one.

| Condition | Needed | Today | **Newer** | Both |
|---|---|---|---|---|
| 1. Found by the diary, two main cameras | 46 of 68 | 42 (62%) | **47 (69%)** | 45 (66%) ✗ |
| 2. Lines that are right, there | at most 2 points lower | 84% | **85%** | 83% |
| 3. Other cameras: found | not below 22 of 47 | 22 | **25** | 24 |
| 3. Other cameras: right | at most 5 points lower | 74% | **70%** | 60% ✗ |
| 4. One hour of video | 25 minutes, under 4 GB | about 7 | **21 minutes, 0.5 GB** | not run |
| 5. Gate log, two past tests | still meets its bars | 23 of 23 | **23 of 23**, none made up | not run |

All six moments gained on the main cameras are vehicles 33 to 49 pixels tall, the
small ones this was about. One moment was lost.

## What is not better

- **It takes three times as long.** The first reading, without the two savings
  below, took about 27 minutes for an hour of video, over the bar. The timed hour
  used them, and its boxes were checked to be the same: the next picture is made
  ready while the chip works, and boxes too faint to count are skipped. Each video
  also needs about half a minute at the start, to load the detector.
- **More wrong lines on the four other cameras:** 14 of 46, against 9 of 34.
- **The old loading-bay test looks worse in its own score**: complete visits 1 of 2
  (was 2 of 2) and real lines 14 of 17 (was 14 of 15). This was not one of the five
  conditions; it was looked at afterwards. Looked at by eye:
  - The visit that no longer counts is written as ending at 11:51:51. That is when
    the white car starts to back out. The old reference holds the moment it left the
    whole car park, 11:52:17, and allows 20 seconds.
  - One white car, half out of the picture, is split in two when a person stands in
    front of it. The diary then says it came and left within 7 seconds. **That is a
    real mistake, and it is new.** *Fixed the same day, see below.*

## The parked car that was split in two: fixed, 28 December

A car cut by the edge of the picture counts as coming or going after a small move,
because it cannot be seen moving further. A person standing in front of it hides its
lower part, and that looked like such a move. Now such a car

- did not go, if a vehicle that nobody saw come stands on the same spot within a minute;
- did not come, if it was already there when the video began.

The car is one line now: there from the start, left at 11:15:43, as the pictures show.
The loading-bay score is 14 of 16 real lines (was 14 of 17). One of the two others is
this same car: it is real, but the old reference has no leaving time for it. The numbers
in the table stayed the same for today's detector and the newer one, and so did all past
answers. Both together would now have 85% right lines on the main cameras (was 83%), but
still miss conditions 1 and 3.

The rule can be wrong when a car at the edge leaves and shows another one parked
behind it, on nearly the same spot. Then the leaving is missed. No stop or departure was
lost this way on the practice videos.

Seen in the same trial: a silver car half hidden behind a red pickup was called red,
because the pickup fills much of its box. [Fixed on 29 December](../planning/HIDDEN_COLOUR.md):
the diary now leaves its colour out.

## Where it is used

- **Reading a video, places that look only for vehicles:** the newer detector.
- **Places that also look for people:** today's detector, as before. The newer one
  did not pass for people [on 25 December](NEW_DETECTOR_RESULT.md), and running both
  would take over 25 minutes.
- **A live camera:** today's detector, as before. Running the slower one all day on
  a laptop without a fan has not been tried.
- **The Mac download:** unchanged. It does not hold the newer detector's file
  (115 MB) and uses today's detector when the file is missing.
- A video already read stays as it is until it is read again.

**Blurred heads.** The newer detector misses some people that today's sees, and
sees others that today's misses. So a clip now gets a fresh, enlarged search for
people five times a second instead of twice. The ten hardest cases of 125 were
looked at: every head was covered.

## What this does not show

- Both numbers are still below the bars of the next test, 80% found and 90% right.
- The video was used before, and the newer detector was picked on it. New video
  usually gives lower numbers. The test is planned for 8 January.
- Claude ran this and judged the pictures, so it is not an independent check.

Again: `scripts/detector_stops.py detect`, then `score`, `time`, `gate` and `bay`.
