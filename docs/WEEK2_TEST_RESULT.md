# Week-2 test result: **fail**

**2026-12-21.** The test followed the [frozen protocol](TEST_PROTOCOL.md) and
ran once on the 12 test clips: cameras G336, G436 and G339, 1 hour of video,
144 labelled events. Nothing was changed after the first test video was
opened, and nothing crashed.

## The answer

> Does a small on-device vision-language check cut false event alerts,
> compared with track rules alone, without losing more than a small, fixed
> share of real events?

**No, not with this set-up.** The model check failed both conditions of the
pass line:

| Condition | Needed | Test result | 95% range |
|---|---|---|---|
| Real alerts kept | at least 80% | **17 of 32 (53%)** | 36–69% |
| False alerts removed | at least 50% | **27 of 57 (47%)** | 35–60% |

On the test clips the check kept about half of the real alerts and removed
about half of the false ones. A coin flip would do much the same, so here it
did not tell real events from false ones. Precision stayed at 0.36 with or
without the check.

## Rules alone against rules plus the model check

| | Alerts | Real (match a label) | Precision | Recall (of 144) |
|---|---|---|---|---|
| Track rules alone | 89 | 32 | 0.36 | 0.22 |
| Rules + Qwen3-VL 2B | 47 | 17 | 0.36 | 0.12 |

By event type (real kept / false removed):

| Event | Real kept | False removed |
|---|---|---|
| Vehicle stops | 5 of 13 | 11 of 18 |
| Vehicle starts | 8 of 13 | 10 of 16 |
| Person gets in | 4 of 6 | 3 of 12 |
| Person gets out | 0 of 0 | 3 of 11 |

By camera:

| Camera | Labelled | Real kept | False removed |
|---|---|---|---|
| G336 | 59 | 5 of 11 | 21 of 30 |
| G436 | 51 | 6 of 8 | 0 of 3 |
| G339 | 34 | 6 of 13 | 6 of 24 |

On G339 (the camera with no camera set, a risk recorded before the test),
the check removed only a quarter of the false alerts. Whether that camera
moves was not checked; it stayed in, as the protocol says.

## How it compares with dev

| | Dev (chosen on these clips) | Test |
|---|---|---|
| Real kept | 11 of 19 (58%) | 17 of 32 (53%) |
| False removed | 28 of 54 (52%) | 27 of 57 (47%) |

The test came out close to what dev predicted, a little worse on both
counts.

## Laptop cost

| Stage | Time for 1 hour of video | Peak memory |
|---|---|---|
| Detection + tracking (5 frames/s) | 47 min over two runs (33 + 15), with a 5-minute rest | 0.37 GB |
| Track rules | seconds | — |
| Model check (89 alerts) | 5.1 min, median 2.4 s per alert, slowest 6.6 s | 2.19 GB |

macOS recorded no heat or slow-down warnings during the run.

## Other notes

- 9 of the 89 replies had no clear YES or NO because the description ran
  past the reply limit. Under the frozen rule they kept their alert.
- The track rules found 22% of labelled events (dev: 17%). The detector
  still misses far-away people, which the model check cannot fix.
- The owner's description check on 30 kept alerts is still to do:
  [the sheet](DESCRIPTION_CHECK.md).

## What this means

On these clips, a 2-billion-parameter vision model checking three-to-five
cropped frames is not a reliable second opinion on track-rule alerts. Changing
how it was asked moved the balance between the two kinds of mistake, but did
not make it better at telling real from false. Better detection of small,
far-away people, and a larger or video-trained model, are the likely next
levers. Neither was tested here.
