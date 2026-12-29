# The colour of half-hidden cars: done, 29 December 2026

*The change, the cars and the three conditions below were fixed before SceneLog's
colours were scored. The first two versions missed a condition; the third is kept.*

On a trial video the diary called a silver car red: a red pickup stood in front of
most of it. The colour is read from the car's box, and half of that box was pickup.

## The change, first version

- The part of the box that lies behind a vehicle nearer to the camera is not looked
  at, neither for the paint nor for the ground beside it. "Nearer" is the rule
  SceneLog already uses to find a car's clearest moment: the other box ends lower.
- A look counts only if at least a quarter of the paint shows. Without any such
  look, no colour is written.

The rule that turns paint into a name stays as it passed its test.

## The practice vehicles

Every vehicle on the used clips of G300, G339 and G424 and eight other cameras,
followed for 2 seconds and at least 60 dots high, whose paint is at least 30%
covered in its clearest moments; one that stands still is taken once a day. There
are 26, on three cameras. Claude named them by eye before SceneLog's colours for
them were looked at. One could not be made out and is left out.

## Kept only if

1. **Half hidden:** at most half as many wrong colours are written as today, and at
   most two fewer right ones.
2. **The second colour test:** still at least 58 of 66 right, and of the written ones
   at least 54 right and at most 3 wrong.
3. **The first colour test's vehicles:** not fewer right than today.

This is practice on used video, not a new test.

## Result

| | Today | First | Second | **Third** | Needed |
|---|---|---|---|---|---|
| Half hidden, wrong colours written | 4 | 2 | 2 | **2** | at most 2 |
| Half hidden, right colours written | 18 | 18 | 15 ✗ | **17** | at least 16 |
| Second test, right of 66 | 58 | 57 ✗ | 58 | **58** | 58 |
| Second test, written: right, wrong | 54, 3 | 52 ✗, 3 | 54, 3 | **54, 3** | 54, 3 |
| First test, right of 88 | 80 | 78 ✗ | 80 | **80** | 80 |

- **First:** only the part that shows is read, as planned. It lost right colours. Boxes
  are not the shape of a car, so they cover more than the car in front does, and
  sometimes one vehicle is found twice, the second box around the first.
- **Second:** the whole box is read as before, and the part that shows is read as a check.
  No colour is written if too little shows, or if that part is surely another colour.
  A box around at least 90% of the car is taken as the same car found twice.
- **Third:** as the second, and when both readings say the same, the surer one counts.

The silver car behind the red pickup no longer gets a colour. Neither does a dark car
behind an orange lift, which was called red. Two of the 25 are still wrong: a light blue
car called dark, and a dark blue-grey pickup called white or silver.

The price: some right colours go too. In the trial app a dark red car, half behind the
silver one, was called red and now has no colour.

## What this does not show

- **Three versions were tried on the same 25 cars,** so the numbers flatter the last one.
- 25 cars on three cameras is few, and 19 of them are from one car park.
- Claude named the cars by eye, so this is not an independent count.
- The second test's cars are used video now. Its 58 of 66 is a check that nothing broke.
- A car behind something SceneLog does not look for, such as a wall or a bush, is not helped.

Again: `scripts/hidden_colour.py draw`, then `score`.
