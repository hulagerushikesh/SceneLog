# Dataset terms: MEVA

**Checked on 2026-12-20** on mevadata.org, its download readme, its licence
file and the annotation repository's licence. Re-check before the repo goes
public.

## Licence

- **Video and labels:** Creative Commons Attribution 4.0 International
  (CC BY 4.0). The site says all MEVA data is available under CC BY 4.0, and the
  annotation repository's LICENSE file carries the same licence.
- **Commercial use and redistribution:** allowed by CC BY 4.0. No extra
  restriction is stated for the data SceneLog uses.
- **Required credit**, in the README and in any post, demo or paper:

  > "Multiview Extended Video with Activities" (MEVA) dataset by Kitware Inc.
  > and the Intelligence Advanced Research Projects Activity (IARPA), licensed
  > under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
  > Source: https://mevadata.org. Changes: frames cropped, resized and faces
  > blurred.

- **Paper citation:** K. Corona et al., "MEVA: A Large-Scale Multiview,
  Multimodal Video Dataset for Activity Detection", WACV 2021.
- **Funding acknowledgement** the readme asks for: IARPA contract number
  2017-16110300001.

## Limits to respect

- **Privacy is not covered by the licence.** CC BY 4.0 (section 2(b)(1)) does
  not license privacy or personality rights. People are visible in the video,
  so **faces are blurred in anything published**: demo video, screenshots,
  thumbnails on a public page, posts.
- **No raw video in git.** Only code, counts, scores and blurred stills are
  published.
- **`drop-4-hadcv22` is not used.** Its readme says it may not be used to train
  submissions to the NIST ActEV leaderboards. SceneLog uses only
  `drops-123-r13`, which has no such note.
- **Amazon's terms.** The video sits in Amazon's free public-data programme;
  downloading is subject to Amazon's terms of use. No account is needed.
- **As-is.** The data is provided without warranty.

## Download route

- **Video:** public Amazon S3 bucket `mevadata-public-01`, folder
  `drops-123-r13/<date>/<hour>/`. Each file is a five-minute `.avi` clip named
  `date.start.end.site.camera.r13.avi`, typically 70–230 MB. No sign-up.
  Individual files can be fetched over plain HTTPS from
  `https://mevadata-public-01.s3.amazonaws.com/<key>`.
- **Labels:** Kitware's GitLab, `gitlab.kitware.com/meva/meva-data-repo`,
  branch `master`, folder `annotation/DIVA-phase-2/MEVA/kitware/`. These are
  the evaluation-level labels: 769 clips, all 37 activity types labelled. Each
  clip has three text files: `.activities.yml` (what happened, when, and who
  was involved), `.types.yml` (what each object is) and `.geom.yml` (a box for
  every object in every frame; about 5 MB each).
- **Indoor or outdoor:** `metadata/meva-camera-daily-status.txt` in the same
  repository marks each camera as interior or exterior.

## VIRAT (another place, for measuring only)

Its terms were found on 2 January 2027, in the
[VIRAT Video Dataset Usage Agreement](https://data.kitware.com/api/v1/collection/56f56db28d777f753209ba9f):
lawful research and commercial use; no part may be passed on to anybody who has not accepted it,
except a few frames or short clips in scientific publications or lectures; personal information must
not be looked for; Kitware may end it at any time, and then every copy has to be deleted. Everybody
who uses it has to accept it. **Accepted by the owner on 2 January 2027, for measuring only**
([the plan](../planning/OTHER_PLACES.md)).
