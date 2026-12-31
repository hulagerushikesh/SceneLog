# Privacy and access in the app (D8, 2026-12-24)

Part of [the two-week plan](../planning/TWO_WEEK_PLAN.md). What the app does
to protect the people it films, and where that stops.

## Who can open it today (27 December 2026)

**There is no login for now.** The owner asked for the app to open straight away;
the login comes back near the end. Until then:

- **Whoever can use this Mac account can see the cameras in SceneLog.** Lock the
  screen when you leave, and do not share the account.
- **Other people on the network cannot open it,** nor can other accounts on the
  same Mac or a web page in your browser. SceneLog answers only this Mac, and
  only the page it opened itself, with a new secret key each time.
- **There is no list of who opened what,** because nobody signs in. A login and
  list made before stay in the diary file, unused.
- Blurred heads, auto-delete and the wall notice work as before. **Settings, Your
  cameras, Remove** deletes one camera with everything SceneLog kept of it.

Started with `--login`, the app still works as the table below says.

## What it does, with the login on

| | How it works |
|---|---|
| **Login** | Everyone has their own name and password. Nothing but the empty sign-in page opens without one. Signed out after 30 minutes unused, 12 hours at most, or when the app closes |
| **Two kinds of people** | A manager can do everything. Everyone else reads the diary, marks alerts and fixes lines. Only a manager can hide a kind of alert |
| **Who opened what** | Sign-ins, wrong passwords, diaries opened, clips played and saved, spreadsheets downloaded, lines changed and videos deleted are listed with name and time. Nobody can change the list in the app. Kept for a year |
| **Auto-delete** | A manager chooses how many days video is kept, and how many days the written diary is kept. **Nothing is deleted until a manager has chosen.** What would go at once is shown first and needs a yes |
| **Blurred heads** | Always on, in every picture and clip. There is no switch to turn it off |
| **Notice for the wall** | One page in English and Hindi, ready to print, that says how long video is kept |

Auto-delete only removes files in SceneLog's own folders. A video read from
anywhere else is never deleted; SceneLog forgets where it is and removes its
own pictures of it. A video that has not been read yet, or that lies in the
folder without being added, is not deleted.

A forgotten password is set again with `scripts/app.py --new-password`. The list
shows that this was done.

## A live camera

- **With the login on, only a manager** can add, start, stop or change one, and
  each of these is in the list of who did what.
- **It records.** Watching keeps the camera's video on the laptop, roughly
  40 to 55 GB for 24 hours, until auto-delete removes it. Choose the number of
  days before leaving it on. With less than 10 GB free it goes on writing the
  diary but keeps no more video.
- **Closing the laptop's lid stops the watching.** It goes on by itself when the
  lid is opened, and the report says what was missed.
- **The camera's address, with its name and password, is saved readable** in
  SceneLog's memory file on this laptop, because it is needed to connect
  again. It is never shown in the app, not even to a manager. "Forget its
  address" removes it.
- **The picture goes from the camera to this laptop only.** Most cameras send
  it unscrambled over the local network, so keep the camera on a network you
  trust.
- **Notices of alerts** (from the next Mac download on) are made by this Mac
  itself, and only after you turn them on. A notice says which alert, which
  camera and when: no picture and no address of the camera. macOS keeps past
  notices in its own list, also after the camera is removed from SceneLog, until
  you clear them there. macOS can show them on a locked screen; that is chosen in
  System Settings, Notifications.

## How often is a head really blurred?

Checked against MEVA's own labels on the 12 old tuning clips. Until today only
people SceneLog could follow were blurred. Now every sighting is, however
unsure, and the picture itself is searched again, enlarged.

| Height of the person in the picture | Before today | Now | People checked now |
|---|---|---|---|
| under 40 px | 0% | **16%** | 210 |
| 40–60 px | 3% | **73%** | 596 |
| 60–90 px | 26% | **75%** | 64 |
| 90–140 px | 86% | **90%** | 42 |
| 140 px and up | 89% | **97%** | 36 |

A head counts as blurred when at least 70% of it is covered. "Before today" was
counted on 2,956 labelled people; "now" on 30 moments per clip, so the last
three rows rest on few people. The head of a person under 40 px tall is only a
few pixels wide.

## Where it stops

- **Even with the login, only the app is protected, not the laptop.** Whoever can use this
  computer account can open the video files directly. Lock the screen, and turn
  on FileVault.
- **Some heads are missed,** as the table shows. Do not publish a picture
  without looking at it first.
- **The videos themselves are not blurred.** Only what the app shows is.
- **A clip you save has left SceneLog** (from the next Mac download on). "Save clip"
  makes a copy where you choose, heads blurred as in the app. SceneLog sends it to
  nobody and does not delete it later. Its file name says the camera's name, the date
  and the time. **Number plates are not blurred.** Watch the
  clip before you send it, and send it only to somebody who needs it.
- **Deleted here is not deleted everywhere.** Backups (such as Time Machine)
  and copies elsewhere are not touched.
- **Wrong passwords** make the next try wait, but closing and opening the app
  starts the count again.
- **Not legal advice.** India's rules may also ask for some records to be kept
  for a year. A lawyer has to check before a business relies on this.
