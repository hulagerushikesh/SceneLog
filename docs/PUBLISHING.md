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

Two files go up together, always: `SceneLog.dmg` and the source of its video
program, `ffmpeg-9.0.2.tar.xz`. The licence of that program (LGPL) asks for the
source wherever the app is offered.

| Check | Status |
|---|---|
| No GPL program inside the app | **Done** (2026-12-27). SceneLog builds its own video program under the LGPL. It gave exactly the same pictures as the old one on 20 seconds from each of 16 videos of 9 kinds, and the saved test answers did not change |
| Every part's licence text inside the app | **Done.** `Contents/Resources/Licences`, with a READ ME. Read with care, but not by a lawyer |
| Works with nothing borrowed from the builder's Mac | **Done.** Login, video, drawing, reading, diary and clip, on an empty account folder |
| macOS refuses it once, as the guide says | **Half done.** macOS marks it as refused; a person still has to go through **Open Anyway** on a real download |
| Owner's yes to put the files up | **not asked yet** |
