# The second colour test: passed, 58 of 66 (88%)

**Written on 2026-12-28, before any of its video was downloaded.** The first
colour rule missed: 61 of 88 right, 69%, and 80% was needed
([vehicle names](VEHICLE_NAMES.md)). This page fixes how the new rule is tested.

## The new rule

The old rule compared the paint with the road beside it. On a dark road a dark
car then looks bright. The new one looks at how bright and how red or blue the
paint itself is, and was learned from 183 practice vehicles on six cameras,
named by eye by Claude. It knows six colours: white or silver, dark, grey, red,
blue and beige. No practice vehicle was yellow or bright green, so it cannot say
those. None was plainly grey either, so it will nearly always call a grey one
dark or white.

With each practice camera judged by a rule that never saw that camera:

| Camera | Right |
|---|---|
| G328 | 20 of 23 |
| G336 | 58 of 69 |
| G339 | 21 of 23 |
| G340 | 15 of 19 |
| G424 | 24 of 26 |
| G436 | 19 of 23 |
| **All** | **157 of 183, 86%** |

This number flatters the rule a little: several versions were tried on the same
pictures and the best simple one was kept. Only the test below counts.

## The test

- **Cameras nobody has looked at:** G300, G341, G505, G506 and G638. They are the
  unused outdoor colour cameras with at least 100 vehicle labels.
- **Clips:** for each camera, the clip with the most vehicle labels, then the one
  with the most from another day, never two clips that start in the same minute.
  Ten clips of 5 minutes, 1.59 GB, listed in `selection/colour_test.json`.
- **Which vehicles:** as in the first test. Followed for at least 2 seconds, at
  least 60 dots high; one that stands still is taken once for each camera and
  day. Up to 25 from each camera, drawn by chance (seed 20261229).
- **The right answers** are written down from the pictures by Claude before
  SceneLog names anything. More than one colour may be accepted when a person
  could say either. A vehicle that cannot be made out is left out and counted.
  Dark green counts as dark. A yellow or a green vehicle stays in and counts as wrong.
- **Run once.** The rule stays as it is in the commit that adds this page.

| Measure | Needed |
|---|---|
| Colour right, all vehicles counted | 80% |

Fewer than 60 vehicles in all is not enough evidence, and no pass.

The kind of vehicle is scored again on the same vehicles. It has already passed;
this second number is reported next to the first, whatever it is.

## Eight more clips, 28 December 2026

The ten clips held 50 vehicles that fit the rule above, and 60 are needed: G300
17, G341 12, G505 10, G506 9, G638 2. SceneLog has named none of them, and no
picture of them has been opened.

The bar and the 60 stay. Eight clips are added by the same rule instead: the
busiest clip of the next two days for each camera but G638, where hardly any
vehicle is large enough. 1.13 GB, listed in `selection/colour_test_more.json`.
Then the vehicles are drawn again from all 18 clips, with the same seed and up to
25 from each camera. If there are still fewer than 60, there is no result, and
colour stays out.

## Result, 28 December 2026: colour passed

68 vehicles were drawn and named by eye. Two were left out: an open farm buggy,
which is none of the four kinds, and a box around people on a bench. The test was
run once.

| Measure | Right | Needed | |
|---|---|---|---|
| Colour | 58 of 66, 88% | 80% | passed |
| Colour, only when at least half sure | 54 of 57, 95% | no bar | |
| Kind, scored again | 64 of 66, 97% | already passed | |

| Camera | Colour right |
|---|---|
| G300 | 20 of 22 |
| G341 | 18 of 19 |
| G505 | 9 of 13 |
| G506 | 9 of 10 |
| G638 | 2 of 2 |

- **The mistakes:** four dark or dark blue vehicles were called white or silver, three light
  ones in shade were called dark, and one grey one was called white or silver.
- **The weakest camera** is G505, which looks out from under a dark roof. Two of its
  mistakes are the same blue bus.
- **Not as wide a proof as 66 sounds:** the same vehicle often comes back in another
  clip or camera, for example a few red cars, one white bus and one blue bus.
- 17 of the 18 trucks and buses got the right kind.
- Claude named the vehicles, so this is not an independent count.

These five cameras are now practice video for colour too.

## What happens then

- **80% or more:** the diary says the colour too ("Red car went in") and can be
  narrowed by it. When the rule is less than half sure it leaves the colour
  out. The test still counts those, so leaving them out cannot lift the score.
- **Less than 80%:** colour stays out of the diary, and work moves on to stops
  and departures. No third try before SceneLog 0.1.

## Limits known now

- Claude names the vehicles, so this is not an independent count.
- All cameras are from one public set, filmed on a few days in March. G505 and
  G506 stand at the same place and may show the same vehicle.
- Night, rain and yellow street light are not tested.
