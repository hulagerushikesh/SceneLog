# Say which vehicle: kind and colour

**Written on 2026-12-28, before any test picture was opened.** Step 1 of
[the plan](TREE_PLAN.md). Today every line says "Vehicle went in". It should say
"Red car went in" or "White or silver truck went in", and you should be able to
search for it.

## What it will say

| Kind | Means |
|---|---|
| Car | Car, SUV, jeep, minivan |
| Truck | Pickup, lorry, tanker, goods carrier |
| Bus | Bus of any size |
| Motorbike | Motorbike, scooter |

A closed delivery van has no name of its own: the free detectors were taught
only the four kinds above. It counts as right when called a car or a truck.

| Colour | Means |
|---|---|
| White or silver | The two cannot be told apart in sunlight and shade |
| Dark | Black, dark blue, dark green, dark grey |
| Grey, red, blue, beige, yellow, green | As they look |

## How

1. From the moment in the diary, the vehicle is followed for up to 6 seconds
   before and after.
2. The clearest moments are picked: large, whole, nothing in front.
3. The kind comes from a second, closer look at the two clearest moments with
   the newer detector (RF-DETR small, Apache-2.0, approved and downloaded on 25
   December). It looks once for each vehicle, not at the whole video.
4. The colour is measured against the ground around the vehicle, so shade and
   a blue sky matter less.
5. The clearest moment also becomes the close-up in the diary.

## Practice

95 diary lines from cameras G336 (gate, plaza) and G424 (bay). On these, today's
detector took 7 of 8 pickups for cars. A closer look with the newer one got 93 of 95
kinds right. The colour limits were set on the same 95 lines, so their score
there proves nothing.

## The test

- **Cameras never used for kinds or colours:** G328, G339, G340 and G436, from
  the clips already on the laptop. No download.
- **Which vehicles:** every followed vehicle at least 60 dots high for at least 2
  seconds. One that stands in the same spot is taken once for each camera and
  day. From each camera up to 25 are drawn by chance (seed 20261228).
- **The right answers** are written down from the pictures by Claude before
  SceneLog names anything. More than one colour may be accepted when a person
  could say either (a silver-blue car). Vehicles that cannot be made out are
  marked so and left out, and their number is reported.
- **Run once.** Nothing is changed afterwards on these vehicles.

| Measure | Needed |
|---|---|
| Kind right | 90% |
| Colour right | 80% |

If fewer than 10 vehicles other than cars turn up, the kind score mostly says
that cars are called cars, and the result will say so.

## Result, 28 December 2026: kind passed, colour missed

94 vehicles were drawn and named by eye. Six were left out: three boxes held
several vehicles, one held an open door and a person, one mostly road, and one
was a lifting machine, which is none of the four kinds. The test was run once.

| Measure | Right | Needed | |
|---|---|---|---|
| Kind | 81 of 88, 92% | 90% | passed |
| Colour | 61 of 88, 69% | 80% | **missed** |

- **Kind:** every vehicle was right on three of the four cameras. All 7 mistakes
  are on G328, which looks down at the fronts: 5 cars called trucks (big SUVs) and
  2 pickups called cars. Of the 11 trucks and buses, 9 were right. That is few,
  so the score mostly says that cars are called cars.
- **Colour:** most of the mistakes are dark or dark red vehicles called white or
  silver (15 of 27), because sunlight on the bonnet and a dark road make them
  look bright. Five white vehicles behind a tree or cut by the picture's edge
  also went wrong.
- Claude named the vehicles, so this is not an independent count. The same
  vehicle can be drawn more than once, on another day or camera.

These four cameras are now practice video for colour. A better colour rule
needs cameras that nobody has looked at yet.
