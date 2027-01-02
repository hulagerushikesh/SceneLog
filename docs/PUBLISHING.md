# Before anything goes public

Nothing is public until every line below is done. The owner creates the
GitHub repository and posts; Claude only pushes after the owner's yes.

| Check | Status |
|---|---|
| People's heads blurred in the demo video and thumbnails | **Done.** Owner watched the demo and approved the blurring on 2026-12-21. |
| No video, labels, model files or private notes in git | **Done.** Checked across all 30 commits: nothing over 0.5 MB, data folders and career drafts are ignored. |
| No secrets, personal email or local paths in git history | **Done** (2026-12-21). Commits use the GitHub no-reply address. One local folder path in the downloads record was replaced in every commit; commit dates and order are unchanged, so the record that the protocol was frozen before the test still holds. A backup of the earlier history is kept outside git. |
| Code licence chosen | **Done.** MIT, chosen by the owner on 2026-12-21. |
| Empty GitHub repository created | **Done.** Created by the owner (public) on 2026-12-21. |
| Owner's yes to push and make public | **Done.** Owner gave the push commands on 2026-12-21; the main branch was pushed. |

## What gets published where

- **The repository:** code, tests and documents only.
- **The demo video** (15 MB) is not stored in git. It goes into the
  LinkedIn post directly, or as a file attached to a GitHub release.
- **The timeline page** is built locally from the data; it is not published
  in week 3.
- **MEVA credit** stays in the README and the demo's credits card, as
  CC BY 4.0 requires.

## Before the Mac download goes on GitHub Releases

**Localhost first.** Every change is tried in the browser on this Mac, by Claude
and then by the owner, before a new `SceneLog.dmg` is built. Double-clicking
`SceneLog.command` opens it; its diary is separate from the installed app's.

Two files go up together, always: `SceneLog.dmg` and the source of its video
program, `ffmpeg-9.0.2.tar.xz`. The licence of that program (LGPL) asks for the
source wherever the app is offered.

| Check | Status |
|---|---|
| No GPL program inside the app | **Done** (2026-12-27). SceneLog builds its own video program under the LGPL. It gave exactly the same pictures as the old one on 20 seconds from each of 16 videos of 9 kinds, and the saved test answers did not change |
| Every part's licence text inside the app | **Done.** `Contents/Resources/Licences`, with a READ ME. Read with care, but not by a lawyer |
| Works with nothing borrowed from the builder's Mac | **Done.** Video, drawing, reading, diary and clip, on an empty account folder |
| Opens after the macOS warning, as the guide says | **Done on one Mac** (2026-12-27). The owner downloaded it from the draft page with Chrome, went through **Open Anyway**, and it runs with the diary whole. Not tried: a second Mac, or someone new |
| No folder names of the builder's Mac inside | **Done.** The build stops if it finds any |
| Files on GitHub as a draft, seen only by the owner | **Done**, with the owner's yes (2026-12-27) |
| Owner's yes to make the page public | **Done** (2026-12-27) |
| **Next version:** no login, new screens, example video | **Done** (2026-12-27), with the owner's yes. Built and tried on practice copies on one Mac; it replaced the first file on the same page. The page's tag still marks the first version's code; this version's code is commit `50188be` |
| Example video may go public | **Done**, with the same yes. MEVA, CC BY 4.0, credited in the app and in its Licences folder. Heads are blurred in the file, checked by eye on 6 pictures only; people far away are tiny and some are not blurred |

## The second Mac download (public since 31 December 2026, now an older version)

Search, "Watch the day", white corners, joined alerts, and the second detector (RF-DETR small), which
names kinds of vehicles and reads places where only vehicles are looked for. In About SceneLog it says
**0.1 (2)**; the first one says 0.1 (0.1).

| Check | Status |
|---|---|
| Tried on localhost first | **Done** by Claude, with an empty diary and the example video. The owner tried the draft of the app itself, below |
| The built app gives the same diary as localhost | **Done.** Same lines, times, names and alert for the example |
| Update from the public version keeps the diary | **Done** on a copy of the owner's: the same 95 lines and 34 alerts |
| New screens work in the Mac window | **Done** in the engine that the window uses: Home, Alerts, Watch the day, the report |
| Licence of the second detector | **Done.** Apache 2.0, "Copyright 2025 Roboflow, Inc.", read on 31 December. Its text is in the app's Licences folder |
| The app stays unchanged by being used, and names no folder of this Mac | **Done** |
| Not tried | A second Mac, and a live camera in this build |
| Files on GitHub as a draft, seen only by the owner | **Done**, with the owner's yes (31 December) |
| The owner downloads the draft, updates and opens it | **Done** (31 December): it opened, and the diary was whole |
| Owner's yes to make it public | **Done** (31 December). It has its own page, `v0.1-early-2`, above the older version |

## The third Mac download (public since 2 January 2027)

Files of CCTV recorders and several at once, a time corrected by pointing at it, alerts that say when they went
off, "Save clip", and a notice on the Mac for a live camera's alert. In About SceneLog it says **0.1 (3)**. 286 MB.

| Check | Status |
|---|---|
| Tried on localhost first | **Done** by Claude on practice copies. The owner has not seen today's screens yet |
| Works with nothing borrowed from the builder's Mac | **Done** on an empty account folder: three recorder files added together gave one recording, six vehicles with one line each, five alerts shown as one, and a clip that plays |
| Update from the public version keeps the diary | **Done** on a copy of the owner's: the same 95 lines and 34 alerts, nothing in the file changed |
| The window opens | **Done** for a few seconds on a practice copy; the diary screen was looked at in the same engine |
| The app stays unchanged by being used, and names no folder of this Mac | **Done** |
| The file people download holds the same app | **Done** |
| Not tried | A file from a real recorder, choosing files and saving a clip by hand in this build, a real live camera, a second Mac |
| The owner updates and opens it | **Done** (the owner's answer came on 2 January): they said it worked, asked whether it opened with the diary whole. The app in their Applications folder is this build, file for file. It came from this Mac, not from GitHub |
| Owner's yes to make it public | **Done** (2 January). It has its own page, `v0.1-early-3`, above the two older versions |

## Size and times in the start guide

docs/START.md has the size and times of the second download: about 290 MB, about two minutes for the example (1 min 41 s here),
and about 20 minutes for an hour of video (21 were measured where only vehicles are looked for, 16 where people
are too).
