# SceneLog: the tree plan (28 December to 6 February)

**Drafted on 2026-12-28, widened the same day after the owner said that use
cases are "branches of a tree" and the tree "should have a strong base". Not
approved yet.** Six weeks, 35 working days of 4 to 5 hours, Sundays and 26
January off, about 155 hours, ₹0. It replaces the days that were left in [the
two-week plan](TWO_WEEK_PLAN.md).

## The purpose, in one line

**Any camera that stays still becomes a short diary: what came, what went, how
long it stayed, and what deserves a look.** On your own computer, for anyone.

## The trunk: what every use case shares

| Part of the trunk | What it does | Today | Needed |
|---|---|---|---|
| **1. See** | Finds vehicles and people in the picture | Vehicles of a fair size: 96% found. Small people: 1 in 7 | People: 80%, when the camera is close enough |
| **2. Say what it is** | Car, van, bus, motorbike, and its colour | The diary only says "vehicle" | Kind 90% right, colour 80% |
| **3. Know the place** | You draw a line or an area; it notes who crosses, stops and leaves | Crossing a gate: 13 of 13. Stops and departures: 57% found, 66% right | 80% found, 90% right |
| **4. Tell the story** | Diary, search, daily report | New screens on localhost | The answer in ten seconds, for a non-technical person |
| **5. Warn rarely** | Alerts only on what matters | 53% of false alerts hidden, 94% of real ones kept | Keep it there on a new camera |
| **6. Keep it private** | Nothing leaves the computer, heads blurred, old video deleted | Built | A login again, near the end |
| **7. Work anywhere** | Recorded files, live cameras, evening, rain | 2 hours on a pretend camera; daylight only | One real camera, one whole day and evening |

"The best" has to be measured, not promised. Two or three free detectors are run
on the same video, and the one with the best score that still runs on a small
laptop is kept.

## The branches

A branch is a ready-made set-up on the same trunk: its own question, words,
place to draw, alerts and end-of-day summary.

### Ripe: the trunk can already carry these

| Branch | The question it answers | End of the day it says | How sure are we |
|---|---|---|---|
| **1. Gate**: society, factory, office, college | Who came in and went out, and when? | "42 in, 40 out, busiest at 9 am" | Best tested: 13 of 13, steady camera, daylight |
| **2. Loading bay**: warehouse, shop back door | When did the truck come, and how long did it stay? | "6 trucks, longest 1 h 20 min" | Works, but misses too many: 57% |
| **3. Blocked place**: in front of a gate, fire lane, ambulance way | Is something standing where it must not? | "Blocked 3 times, 25 minutes in all" | 1 of 1, far too little evidence |
| **4. Did it happen?**: insurance, disputes, society arguments | Was that car really here at 10:02? | A clip and a picture as proof | As good as the diary under it |
| **5. Fewer alerts**: shop or petrol pump at night | Did anything real happen after closing? | "2 things worth a look, not 60" | Met its bars on a small test |

### Next: vehicles again, plus counting and the kind of vehicle

| Branch | The question it answers | What must be added |
|---|---|---|
| **6. Parking**: mall, hospital, society visitors | How full is it, and when? | Counting how many are there now |
| **7. Service queue**: petrol pump, car wash, garage, drive-through | How long do customers wait? | Waiting time per place, and the average |
| **8. Building site** | How many truck trips came today? | Telling trucks from cars |
| **9. Bus and van times**: school, office, depot | Did the bus come, and was it on time? | Expected times to compare with |
| **10. Did they come today?**: garbage truck, water tanker, milk van | Did the tanker come this week? | An alert when something does **not** happen |

### Later: people, which SceneLog does not see well yet

| Branch | The question it answers | Why not now |
|---|---|---|
| **11. Shop door** | How many people came, and when? | Only 8 of 15 people counted in our test |
| **12. Queue at a counter** | When does the line get too long? | Same weakness |
| **13. School pickup** | Who got into which car, and when? | Tested twice; the last found 20%, and 47% was right |
| **14. Closed area** | Did anyone enter after hours? | Fine up close, poor far away |

### New eyes: each needs something SceneLog has never learned

| Branch | The question it answers | The honest difficulty |
|---|---|---|
| **15. Stock room**: the owner's example | Which boxes came in and went out today? | Boxes must be learned. A camera can count boxes at a door. "Sold most" needs the billing record as well: a camera cannot see a sale |
| **16. Farm** | Did cattle leave, did animals enter? | Never tested |
| **17. Smoke, fire, accident** | Is something bad happening? | Must never be missed, so it can only help beside a real alarm, never replace one |

Never on the tree: recognising faces, and following a person from camera to
camera.

## One app or many?

**One app.** When you add a camera, it asks "What does this camera watch?" and
you pick a branch. The words, alerts and summary then fit that place.

A branch gets **its own app** only when all three are true: it passed its test,
at least three places use it every week, and it needs screens that would only
confuse everyone else. The stock room is the most likely one. The trunk stays
the same underneath, so one improvement helps every branch.

## How a branch is allowed to grow

1. One real person says they need it.
2. Question, area, alerts and summary are written on one page.
3. It is set up without changing the trunk. If the trunk must change, all
   earlier tests are run again.
4. It is tested once on video not used to build it: **80% found, 90% right**,
   at least 10 real events.
5. Passed: it goes in the app. Missed: it is marked "early", or stays out.

## Week by week

| Week | Goal | Done means |
|---|---|---|
| **1. 28 Dec to 2 Jan** | Trunk: a diary worth reading | "White van went in". Kind 90%, colour 80% right on unused video |
| **2. 4 to 9 Jan** | Trunk: a diary you can trust | A new test of stops and departures: 80% found, 90% right. **SceneLog 0.1** online |
| **3. 11 to 16 Jan** | Show it, and the first five branches | LinkedIn post. "What does this camera watch?" with branches 1 to 5 |
| **4. 18 to 23 Jan** | Trunk: a real place | One real camera, a whole day and an evening |
| **5. 25 to 30 Jan** | Two or three new branches from 6 to 10 | Each has passed its own test |
| **6. 1 to 6 Feb** | People, and one try at boxes | People counted at a door, tested. A clear yes or no on the stock room. **SceneLog 0.2** |

## Day by day

Each day is about 2 hours of building, 2 of testing, and half an hour to write
down and show. Everything is tried on localhost first. A new Mac download is
built only after the owner's yes.

| Day | Claude | Owner |
|---|---|---|
| **Mon 28 Dec** | New screens (done, on localhost). This plan | Read it, say yes or change it |
| **Tue 29** | Say what each vehicle is | |
| **Wed 30** | Add the colour; choose the clearest picture | Share the app with 2 or 3 friends |
| **Thu 31** | Test kind and colour once. Search: "white van after 3" | Try it on localhost, 20 minutes |
| **Fri 1 Jan** | Choose the first customer from the talks | Three 15-minute talks: warehouse, society, shop. Read them the branch list |
| **Sat 2** | Fix what the owner and friends found | Yes or no to a new download |
| **Mon 4** | Sort every miss of the last test by cause | Yes or no to new free test clips |
| **Tue 5** | Fix the biggest cause | |
| **Wed 6** | Fix the second; compare detectors | Second try, 20 minutes |
| **Thu 7** | The owner's own video: count by hand, then run once | A video of their own car, if ready |
| **Fri 8** | The test, once, with everything frozen | |
| **Sat 9** | **SceneLog 0.1** | Yes to publishing |
| **Mon 11** | One-minute demo, heads blurred | |
| **Tue 12** | Draft the post: the tree is the story | Change the words |
| **Wed 13** | "What does this camera watch?": gate and loading bay | **Post on LinkedIn** (any day this week) |
| **Thu 14** | Blocked place, did it happen, fewer alerts | |
| **Fri 15** | End-of-day summary for each branch | Try it, 20 minutes |
| **Sat 16** | Sort what people wrote, fix the most common | Pass on what they wrote |
| **Mon 18** | Read files the way shop recorders save them | Ask one place to lend a camera for a day |
| **Tue 19** | Real camera: connect, a night without crashing | |
| **Wed 20** | Evening, rain and headlights: measure | |
| **Thu 21** | Fix the worst of it | |
| **Fri 22** | One whole real day, read and checked | See the diary of that day |
| **Sat 23** | What works there and what does not | Pick two or three branches from 6 to 10 |
| **Mon 25** | "How many are there now", for parking and queues | |
| **Tue 26** | Republic Day, off | |
| **Wed 27** | Waiting times and expected times | |
| **Thu 28** | Set up the chosen branches | Yes or no to test clips |
| **Fri 29** | Test them, once each | |
| **Sat 30** | Put in what passed, write down what missed | Try them, 20 minutes |
| **Mon 1 Feb** | People: compare detectors on small and far people | |
| **Tue 2** | Counting people at a door | |
| **Wed 3** | Test it once | |
| **Thu 4** | One day only: boxes in and out of a door | |
| **Fri 5** | Bring the login back, simpler | Try it, 20 minutes |
| **Sat 6** | **SceneLog 0.2**, and the plan for the next branches | Yes to publishing, choose what grows next |

## Four points where the plan may turn

1. **1 January, the talks.** If people care about another branch more, it moves
   up.
2. **8 January, the test.** A miss is written down as a miss. No bar moves after
   the test is opened. If the trunk misses its bar, week 5 goes to the trunk,
   not to new branches.
3. **23 January, the real place.** If nobody there opens the diary a second
   time, the next step is asking why, not adding branches.
4. **4 February, boxes.** One day, then yes or no. A yes gets a plan of its own.

## Not in these six weeks

Number plates (one day only, if the owner's video shows a readable one), phone
app, Windows, internet accounts, branches 12, 13, 16 and 17.

## Risks

- **From 57% to 80% is a big step.** It may miss. Then 0.1 goes out as an early
  version, as today.
- **New test video may not exist,** above all for branches 6 to 10. Without it a
  branch is marked "early". Every download is asked for first.
- **Seventeen branches is a map, not a promise.** By 6 February, seven to nine
  in the app would be a good result.
- **Week 4 needs a real camera** and the consent of whoever runs it. If there is
  none, public evening video stands in, and we say so.
- **Claude does the counting for many tests,** so those are not independent.
- **The first opening on a new Mac is still hard.** Apple's paid programme
  (about 99 US dollars a year) is the only real cure. To be decided after
  friends have tried.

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
