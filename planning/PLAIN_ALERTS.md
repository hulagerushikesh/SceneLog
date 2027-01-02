# Is SceneLog better than the alerts a camera already gives?

**Rules written on 2 January 2027, before anything was scored.** The first question an outsider
will ask, and never measured until now. The professor changed the first idea: without the rules
below the other alerts would have lost by definition.

## The question

> For the same marked stops and departures shown, how many seconds of video must a person watch
> with SceneLog, and how many with plainer alerts?

## What is compared

All of them look only at the drawn areas of the [vehicle test](VEHICLE_TEST.md).

| | What sets it off | Also shown at |
|---|---|---|
| **A. Movement,** as a recorder gives | 2% of the area changes for 1 second | 1%, 5% |
| **B. Vehicle counted,** as a smart camera gives | The number of vehicles in the area changes for 1 second | detector a little less and a little more sure |
| **D. Vehicle standing still,** no following | A vehicle is on the same spot for 5 seconds, or is gone from it again | 10, 30 seconds |
| **E. The clock** | Clips at equal distances, as many seconds as SceneLog | – |
| **SceneLog** | Each stop or departure in the diary, as it is | – |

- A is measured in two ways: against the picture before, and against a learned background.
- B and D use the same detector as SceneLog. A clip of D starts where the vehicle came to rest,
  not where the alarm would sound, which is kinder to D than a real camera is. Vehicles there
  from the first second do not count as stopping.
- After an alarm, the same area is quiet for **30 seconds**; also shown at 0, 10 and 60.

## How it is counted

1. **A clip** is 5 seconds before and after for SceneLog. For the others, from 5 seconds before
   the alarm to 5 seconds after it ends, at most **30 seconds**; also shown at 10 and 60. Seconds
   that overlap count once.
2. **Shown:** the middle of the marked moment lies in a clip. The same rule for all. Nobody
   has to know which vehicle it was or what it did, so SceneLog's own "found" (69 of 92) is
   stricter and is printed beside it.
3. **Pauses** are not asked for, as in the vehicle test.
4. A clip without a marked moment is called just that, never "false": the marks are not complete.

**Main number:** the seconds of the cheapest plainer alert, among all settings tried, that shows at
least as many moments as SceneLog, divided by SceneLog's seconds. The range comes from drawing
whole video clips again at random. It is repeated without G436, which holds half the moments.

| Main number | Meaning |
|---|---|
| 2 or more, the range above 1, and still 2 without G436 | SceneLog saves real watching time |
| 1 to 2 | No useful advantage shown |
| Below 1 | SceneLog loses |
| D within 20% of SceneLog | Following vehicles earns nothing here |
| No plainer alert shows as many | No number; the whole table is shown, and it is not called a win |
| SceneLog shows less than twice what the clock shows | The measure is too easy, and is thrown away |

## Two runs

1. **Now, on the 30 clips already used.** Only practice. SceneLog's settings were chosen on these
   clips and the others' were not, so a loss says a lot and a win says little.
2. **After the vehicle test of 8 January has been scored and written down,** once, on its 13 clips,
   with this script unchanged. That one counts.

## Added on 2 January, after the first run and before the 8 January test

The [first run](../docs/PLAIN_ALERTS_RESULT.md) gave 2.3. The reviewer then found a stronger rival:

- **F. Standing still, spot checked.** D, but a line counts only if the spot was empty in at least half the
  pictures 2 to 8 seconds before a stop, or after a departure, by every sighting of the detector, also
  the unsure ones. Shown at the same settings as D.

On 8 January the main number is given twice, without F (is SceneLog better than plain alerts?) and with
F (does following vehicles save watching time?). Beside it: how many moments SceneLog, D and F
find and how many of their lines have a mark, counted as in the vehicle test. Nothing else
changes. The script first needs to be told where those 13 clips are; its rules stay as they are.

## What it can never show

That SceneLog gives few alerts on an ordinary day, that it beats a certain make of camera, that it
works at your place, or that people find it useful. The clips are 5 minutes long, in daylight, from
one site, and have no quiet nights in them.
