# SceneLog: the four-week plan (28 December to 23 January)

**Drafted on 2026-12-28 at the owner's request for a big plan at 4 to 5 hours a
day. Not approved yet.** 24 working days, Sundays off, about 105 hours, ₹0. It
replaces the days that were left in [the two-week plan](TWO_WEEK_PLAN.md). The
aim is the same: a camera's day as a short diary you can search, for the
warehouse, the society gate, school pickup, the shop with fewer alerts, and
settling an argument.

## The one question behind every week

**Would someone who is not technical open this tomorrow morning, and get their
answer in ten seconds?** Today the honest answer is "not yet", for three
reasons:

1. **It does not say which vehicle.** Every line reads "Vehicle went in". People
   ask about the white van or the school bus.
2. **It misses too much.** On the last independent test it found 57% of the
   stops and departures, and 66% of what it wrote was right.
3. **It has never seen a real place.** All video so far is daylight, from one
   American site.

Each of the first, second and fourth weeks takes on one of these. The third
shows the work to the world.

## Week by week

| Week | Goal | Done means |
|---|---|---|
| **1. 28 Dec to 2 Jan** | A diary worth reading | Each line says what came: "White van", "Bus". Kind right in 90% and colour in 80% of lines on video not used to build it |
| **2. 4 to 9 Jan** | A diary you can trust | One new independent test of stops and departures: 80% found, 90% right. **SceneLog 0.1** goes online at the end of the week |
| **3. 11 to 16 Jan** | Show it | The LinkedIn post, a one-minute demo, and the ten most common problems from friends fixed |
| **4. 18 to 23 Jan** | A real place | One real camera, one whole day, at least one evening. A plain list of what works there and what does not |

## Day by day

About 2 hours of building, 2 of testing or research, and half an hour to write
down and show. One heavy job at a time, with rests. Everything is tried on
localhost first; a new Mac download is built only after the owner's yes.

| Day | Claude | Owner |
|---|---|---|
| **Mon 28 Dec** | New-person test. New Diary and Alerts screens (done, on localhost) | Look at them, say yes or no to this plan |
| **Tue 29** | Say what each vehicle is: car, van or truck, bus, motorbike. The detector already tells these apart; the diary throws it away | |
| **Wed 30** | Add the colour. Pick the clearest moment for each picture, not the first one | Share the download with 2 or 3 friends |
| **Thu 31** | Test kind and colour once. Search box: "white van after 3" | Try it on localhost, 20 minutes |
| **Fri 1 Jan** | Write down who the first customer is | Three 15-minute talks done: warehouse, society, shop |
| **Sat 2** | Fix what the owner and friends found | Yes or no to a new download |
| **Mon 4** | Sort every miss and false line of the last test by cause | Yes or no to new test clips, if free ones are found |
| **Tue 5** | Fix the biggest cause | |
| **Wed 6** | Fix the second. Try the newer detector for small and far things | Second try, 20 minutes |
| **Thu 7** | The owner's own video: count by hand first, then run once | An hour of their own car coming and going, if ready |
| **Fri 8** | The independent test, once, with everything frozen | |
| **Sat 9** | **SceneLog 0.1**: build, check, put online | Yes to publishing |
| **Mon 11** | One-minute demo from public video, heads blurred | |
| **Tue 12** | Draft post and project page | Read and change the words |
| **Wed 13** | Spare for the post | **Post on LinkedIn** (any day this week) |
| **Thu 14 to Sat 16** | Sort what people say, fix the most common problems | Pass on what friends and strangers write |
| **Mon 18** | Read files as shop and society recorders save them | Ask one place whether it would lend a camera for a day |
| **Tue 19** | Real camera: connect, reconnect, a night without crashing | |
| **Wed 20** | Evening, rain and headlights: measure, then decide | |
| **Thu 21** | Bring the login back, simpler | |
| **Fri 22** | One whole real day, read and checked | See the diary of that day |
| **Sat 23** | What works, what does not, and what 0.2 should be | Decide the next month |

## What decides the next step

1. **1 January, first customer.** If the warehouse has no trouble with truck
   times and the shop has switched off its alerts, the shop goes first.
2. **8 January, the test.** A miss is written down as a miss, and 0.1 says so on
   its page. No bar moves after the test is opened.
3. **23 January, the real place.** If nobody there opens the diary a second
   time, more features are not the answer, and the next month starts with asking
   why.

## Not in these four weeks

Number plates (one day only, if the owner's video shows a readable one), phone
app, Windows, internet accounts, face recognition (never), counting stock.
School pickup stays parked until a camera looks at the side where the doors
open.

## Risks

- **Week 2 may miss its bar.** From 57% to 80% is a big step, and the cause may
  be the detector itself. Then 0.1 goes out as an early version, as today.
- **New test clips may not exist.** Without them, only the owner's video is
  independent, and one hour of one car is thin evidence.
- **The first colour check was easy by design:** five broad colours, one camera,
  one afternoon, 27 of 27. Expect less elsewhere.
- **Week 4 needs a real camera** and the consent of whoever runs it. If there is
  none, the pretend camera and public evening video stand in, and we say so.
- **The first opening on a new Mac is still hard,** because Apple has not
  checked the app. Apple's paid programme (about 99 US dollars a year) is the
  only real cure. Not needed now; to be decided after friends have tried.

## What the diary looked like, and why it changed (28 December)

The owner said: "it's like a lot of frames... I'm not sure how that is
meaningful". It was not. On the main gate, 49 pictures of the same road all said
"Vehicle went in" or "Vehicle went out", on a page almost eleven screens long.

| Before | Now, on localhost |
|---|---|
| "49 events" | "23 vehicles went in and 26 went out." |
| 49 large pictures of the road | A close-up of each vehicle, in on the left and out on the right, by ten minutes |
| Everything equally important | "Worth a look" first: each kind of alert and the longest stay |
| Every passing stop listed | Stops under 30 seconds are counted, and shown with one press |
| 18 alerts to answer one by one | Two kinds of alert, one answer each |
| Almost eleven screens of scrolling | Under three |
