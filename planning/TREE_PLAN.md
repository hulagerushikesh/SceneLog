# SceneLog: the tree plan (28 December to 6 February)

**Drafted on 2026-12-28, changed twice the same day.** First the owner said
that use cases are "branches of a tree" and the tree "should have a strong
base". Then: "mostly focused on the vehicles... focus on alerts from any
camera... warehouses, inventory". **Not approved yet.** Six weeks, 35 working
days of 4 to 5 hours, Sundays and 26 January off, about 155 hours, ₹0. It
replaces the days that were left in [the two-week plan](TWO_WEEK_PLAN.md).

## The purpose, in one line

**Any camera that stays still tells you when something happens that you care
about, and keeps a short diary of the rest.** On your own computer, for anyone.

## What the check found (28 December)

1. **The owner was right.** Ten of the seventeen branches in the last draft were
   about vehicles.
2. **Why it happened.** The detector knows 80 everyday things. People, cars,
   bags and bottles are among them. Boxes, pallets, forklifts, shelves, doors
   and fire are not. So the plan followed what it could already name.
3. **There is a way round it.** A camera that stays still can notice that
   something **was left** or **was taken away** without knowing what it is. A
   first trial was made today on a car park, without telling it what a car is:

   | | Practice day (13 March 2018) | Second day (11 March), settings unchanged |
   |---|---|---|
   | Minutes watched | 40 | 40 |
   | Known arrivals and departures found | not counted | **9 of 9**, each within 30 seconds |
   | Alerts that were a real thing left or taken | 6 of 12 (5 were people standing still) | **11 of 11** |

   This is a first look, not a test: one camera, daylight, things as big as
   cars, and Claude did the counting. A small box on a shelf is harder.
4. **Free practice video of warehouses exists:** NVIDIA's
   [Physical AI Smart Spaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces),
   free to use with credit (CC BY 4.0), with people, forklifts and pallet trucks
   already marked. It is made by computer, so it can teach and check, but it
   cannot prove that SceneLog works in a real warehouse.
5. **No free, ready-made box counter was found.** Companies sell this, and none
   of the pages read gave an independent accuracy figure.

## The trunk: what every branch shares

| Part of the trunk | What it does | Today | Needed |
|---|---|---|---|
| **1. See people and vehicles** | Finds and follows them | Vehicles of a fair size: 96% found. People: 82% up close, 1 in 7 far away | People 80%, camera close enough |
| **2. Notice change** *(new)* | Something was left here, or taken away. Any object | Trial today: 9 of 9 | 80% found, 90% right, indoors, box-sized |
| **3. Know the place** | You draw a line or an area: who crosses, stops, stays | Gate 13 of 13. Stops and departures 57% found, 66% right | 80% found, 90% right |
| **4. Say what it is** | "White van", "person", later "box", "forklift" | Only "vehicle" or "person" | Kind 90%, colour 80% |
| **5. Warn rarely** | One alert for one thing, few false ones | 53% of false alerts hidden, 94% of real ones kept | At most 3 false alerts a day for each camera |
| **6. Tell the story** | Diary, search, end-of-day summary | New screens on localhost | The answer in ten seconds |
| **7. Keep it private** | Stays on the computer, heads blurred, old video deleted | Built | Login again near the end |

"The best" has to be measured, not promised. Two or three free detectors are run
on the same video, and the best one that still runs on a small laptop is kept.

## The alerts: the heart of the plan

You choose which ones a camera may send. All others stay silent in the diary.

| Alert | Where it helps | Trunk part | How ready |
|---|---|---|---|
| **1. Something was taken from here** | Stock room, shelf, parcel at the door | Notice change | Trial worked on large things |
| **2. Something was left here** | Bag, parcel, goods on the floor | Notice change | Trial worked on large things |
| **3. Exit or aisle is blocked** | Warehouse, society stairs, fire exit | Notice change + time | One step from 2 |
| **4. Someone is here after hours** | Shop, godown, office, school | People | Alert is built; tested on vehicles, not on people |
| **5. Someone is in a closed area** | Cash room, machine, roof, pool | People + place | Built; not tested for this |
| **6. Shutter or gate left open** | Shop, godown | Notice change | To be tried |
| **7. Nobody at the counter** | Shop, reception, guard's cabin | People, the other way round | To be built, simple |
| **8. Too many people waiting** | Counter, clinic, ticket window | People, counted | Weak today: 8 of 15 people counted |
| **9. Person close to a forklift** | Warehouse | Must learn forklifts | Free practice video found |
| **10. It did not come** | Tanker, milk van, bus, cleaner | Place + expected time | To be built, simple |
| **11. Smoke, fire, a fall, an accident** | Everywhere | Must be learned | Last. Only beside a real alarm, never instead of one |

## The branches

A branch is a ready-made set-up on the same trunk: its own words, place to draw,
alerts and end-of-day summary.

| Branch | What the owner of the place gets | Alerts | End of the day it says |
|---|---|---|---|
| **A. Stock room and inventory** | Who went in, what was left, what was taken, with pictures | 1, 2, 4, 5 | "Door used 34 times. 12 things came in, 9 went out." |
| **B. Warehouse** | Loading bay times, clear aisles, safe floor | 2, 3, 4, 9 | "6 trucks, longest 1 h 20 min. Aisle blocked 18 min." |
| **C. Shop** | Quiet nights, an attended counter, shelves that are not empty | 1, 4, 6, 7, 8 | "Counter empty twice. Busiest at 6 pm." |
| **D. Society, office, home** | Gate log, parcels, stairs kept clear | 1, 2, 3, 4, 10 | "42 vehicles in, 40 out. 1 parcel waiting." |
| **E. Did it happen?** | A clip and a time that settle an argument | none, search only | the proof itself |
| **F. Vehicles** | Parking, fuel pump queue, building site trips, bus times | 3, 8, 10 | "17 truck trips. Longest wait 12 min." |
| **G. School pickup, farm** | Later: the school test missed twice, the farm is untried | | |

**About inventory, honestly.** It grows in three steps:

1. **Something came in or went out,** with time and picture. Weeks 1 to 4.
2. **How many boxes.** Needs a detector taught to see boxes. Tried in week 4.
3. **Which product, what sold most.** A camera cannot see a sale. This needs the
   billing or stock list too. After these six weeks.

Never on the tree: recognising faces, and following a person from camera to
camera. Alerts are about places and things, not about watching staff.

## One app or many?

**One app.** When you add a camera it asks "What does this camera watch?" and
you pick a branch. A branch gets **its own app** only when it passed its test, at
least three places use it every week, and it needs screens that would confuse
everyone else. The stock room is the most likely one. The trunk stays the same
underneath, so one improvement helps all.

## How a branch or alert is allowed in

1. One real person says they need it.
2. It is tested once on video not used to build it: **80% found, 90% right**, at
   least 10 real events.
3. Passed: it goes in the app. Missed: it is marked "early", or stays out.
4. If the trunk was changed for it, all earlier tests are run again.

## Week by week

| Week | Goal | Done means |
|---|---|---|
| **1. 28 Dec to 2 Jan** | Trunk: notice what was left or taken | On localhost, on any camera. People standing still no longer count |
| **2. 4 to 9 Jan** | Trunk: a diary you can trust | Two tests: left or taken, and stops and departures. 80% found, 90% right. **SceneLog 0.1** |
| **3. 11 to 16 Jan** | Show it, with alerts 1 to 5 | LinkedIn post. "What does this camera watch?" |
| **4. 18 to 23 Jan** | Stock room and warehouse | Forklifts and boxes tried; a clear yes or no for each |
| **5. 25 to 30 Jan** | A real place, best a stock room or shop | One real camera, a whole day and an evening |
| **6. 1 to 6 Feb** | Shop alerts, people counted at a door | Alerts 6, 7, 8 and 10 tested. **SceneLog 0.2** |

## Day by day

Each day is about 2 hours of building, 2 of testing, and half an hour to write
down and show. Everything is tried on localhost first. A new Mac download is
built only after the owner's yes.

| Day | Claude | Owner |
|---|---|---|
| **Mon 28 Dec** | New screens (done, on localhost). First trial of left or taken. This plan | Read it, say yes or change it |
| **Tue 29** | Left or taken, built properly; people and reflections ignored | |
| **Wed 30** | It joins the diary, with before and after pictures | Share the app with 2 or 3 friends |
| **Thu 31** | Try it on box-sized things | If easy: 15 minutes of video of your own room, putting boxes down and taking them away. No strangers in it |
| **Fri 1 Jan** | Choose the first customer from the talks | Three 15-minute talks: warehouse or godown, shop, society. Show them the alert list and ask which three they would pay attention to |
| **Sat 2** | Say what each vehicle is, and its colour | Try it on localhost, 20 minutes |
| **Mon 4** | Sort every miss of the last test by cause | Yes or no to new free test clips |
| **Tue 5** | Use "left or taken" to find missed stops and departures | |
| **Wed 6** | Compare detectors for small and far people | Second try, 20 minutes |
| **Thu 7** | The owner's own video: count by hand, then run once | |
| **Fri 8** | The two tests, once, with everything frozen | |
| **Sat 9** | **SceneLog 0.1** | Yes to publishing |
| **Mon 11** | One-minute demo, heads blurred | |
| **Tue 12** | Draft the post: the tree and the alerts are the story | Change the words |
| **Wed 13** | "What does this camera watch?" | **Post on LinkedIn** (any day this week) |
| **Thu 14** | Blocked exit; someone after hours; closed area | |
| **Fri 15** | End-of-day summary for each branch | Try it, 20 minutes |
| **Sat 16** | Sort what people wrote, fix the most common | Ask one stock room, shop or warehouse to lend a camera for a day |
| **Mon 18** | Warehouse practice video: people | Yes or no to the download |
| **Tue 19** | Forklifts: teach and check | |
| **Wed 20** | Person close to a forklift | |
| **Thu 21** | Boxes: can they be counted at a door? | |
| **Fri 22** | Test both, once | |
| **Sat 23** | Yes or no for forklifts, yes or no for boxes | Try it, 20 minutes |
| **Mon 25** | Read files the way shop recorders save them | |
| **Tue 26** | Republic Day, off | |
| **Wed 27** | Real camera: connect, a night without crashing | |
| **Thu 28** | Evening and lamp light: measure, fix the worst | |
| **Fri 29** | One whole real day, read and checked | See the diary of that day |
| **Sat 30** | What works there and what does not | |
| **Mon 1 Feb** | Nobody at the counter; shutter left open | |
| **Tue 2** | People counted at a door, and waiting | |
| **Wed 3** | It did not come | |
| **Thu 4** | Test these four, once | |
| **Fri 5** | Bring the login back, simpler | Try it, 20 minutes |
| **Sat 6** | **SceneLog 0.2**, and what grows next | Yes to publishing, choose |

## Four points where the plan may turn

1. **1 January, the talks.** The three alerts that people choose move to the
   front.
2. **8 January, the tests.** A miss is written down as a miss. No bar moves after
   a test is opened. If the trunk misses, week 6 goes to the trunk.
3. **22 January, forklifts and boxes.** Each gets a yes or a no.
4. **30 January, the real place.** If nobody there opens the diary a second time,
   the next step is asking why, not adding branches.

## Not in these six weeks

Smoke, fire and accidents, product names, billing, number plates, phone app,
Windows, internet accounts, school pickup, farm.

## Risks

- **Box-sized things may be too small or too hidden.** People stand in front of
  shelves, and boxes look alike. Today's trial used cars.
- **Indoor test video is rare.** The warehouse video is made by computer. Real
  proof needs a real place. Every download is asked for first.
- **From 57% to 80% is a big step** for stops and departures, and may miss. Then
  0.1 goes out as an early version, as today.
- **Eleven alerts is a map, not a promise.** Six to eight working by 6 February
  would be a good result.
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
