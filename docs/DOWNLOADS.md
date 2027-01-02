# Downloads

Every download needs the owner's yes first. Sizes were read from each source
on 2026-12-20. Everything is free (₹0); the only cost is home internet data.
Files are fetched one at a time, each group into its own new, empty folder
under `../scenelog-data/` (a folder next to this repository), outside git.

## Batch 1: approved by the owner on 2026-12-20, with the Qwen3-VL swap (about 7.2 GB)

**Done on 2026-12-20.** What actually arrived:

- Labels: 918 files, 4.8 MB, none missing (checksums in
  `scenelog-data/meva-labels/manifest.tsv`).
- Software: llama.cpp 1.2.0 with ggml and openssl@4. Homebrew also refreshed
  its certificate bundle and, as its default tidy-up, deleted older unused
  copies of six packages it already had newer versions of. Python packages:
  the ten listed, plus six small helpers (flatbuffers, protobuf, packaging,
  pluggy, iniconfig, pygments); the environment takes 283 MB on disk.
- Detector files: 56 MB, plus YOLOX-Nano copied from VisionTrack.
- Language models: 7.06 GB, every file checked against the size and checksum
  Hugging Face publishes. Moondream's full-size text file was shrunk to 4-bit
  (2.84 GB to 0.92 GB) and the full-size file deleted. All model files now
  take 4.9 GB.

### A. MEVA labels (about 11 MB)

Source: Kitware's GitLab, `gitlab.kitware.com/meva/meva-data-repo`, branch
`master`. Licence CC BY 4.0. Folder: `scenelog-data/meva-labels/`.

| Files | Size |
|---|---|
| `<clip>.activities.yml` and `<clip>.types.yml` for the 456 outdoor colour-camera clips in `annotation/DIVA-phase-2/MEVA/kitware/` (912 small text files) | about 10 MB (8 sampled clips: 0–24 KB per file) |
| `metadata/meva-clip-camera-and-time-table.txt` | 0.5 MB |
| `documents/MEVA-Annotation-Definitions.pdf` | 0.2 MB |
| `documents/activity-names.txt` | 1 KB |

Already read while checking the terms, and not saved in the project: the
repository's README files, LICENSE, list of labelled clips, activity counts and
indoor/outdoor camera list (each under 35 KB).

### B. Software (about 120 MB)

| What | Source | Licence | Size |
|---|---|---|---|
| llama.cpp 1.2.0, plus its helpers `ggml` and `openssl@4` (runs the vision-language models) | Homebrew | MIT | about 30 MB (estimate; Homebrew does not list sizes) |
| visiontrack-mot 0.6.0 | PyPI | MIT | 0.2 MB |
| onnxruntime 1.32.0 | PyPI | MIT | 22.5 MB |
| numpy 2.5.5 | PyPI | BSD | 10.7 MB |
| opencv-python-headless 5.1.0.95 | PyPI | Apache-2.0 | 25.8 MB |
| imageio 2.38.2 | PyPI | BSD | 0.3 MB |
| imageio-ffmpeg 0.8.2 | PyPI | BSD | 22.6 MB |
| pillow 13.0.0 | PyPI | MIT-CMU | 4.9 MB |
| pyyaml 6.0.5 | PyPI | MIT | 0.2 MB |
| pytest 9.2.0, plus small helper packages | PyPI | MIT | about 2 MB |

The Python packages go into a new environment just for SceneLog
(`scenelog/.venv`, git-ignored, built from `$HOME/miniforge3/bin/python3`). The
main Python links VisionTrack straight to its working folder, so SceneLog would
otherwise use whatever is in that folder instead of the published 0.6.0.

### C. Detector weights (56 MB)

Source: GitHub, `Megvii-BaseDetection/YOLOX`, release `0.1.1rc0`. Licence
Apache-2.0. Folder: `scenelog-data/models/detector/`.

| File | Size |
|---|---|
| `yolox_tiny.onnx` | 20.2 MB |
| `yolox_s.onnx` | 35.9 MB |

`yolox_nano.onnx` (3.7 MB) is already on the laptop in the VisionTrack folder;
it is copied, not downloaded, and VisionTrack is not changed.

### D. Vision-language model weights (about 7.0 GB)

Source: Hugging Face. Licence Apache-2.0 for all three. Folder:
`scenelog-data/models/vlm/<model>/`.

| Model | Files | Size |
|---|---|---|
| Moondream 2 | `ggml-org/moondream2-20250414-GGUF`: `moondream2-text-model-f16_ct-vicuna.gguf`, `moondream2-mmproj-f16-20250414.gguf` | 2,840 MB + 910 MB |
| SmolVLM2 2.2B | `ggml-org/SmolVLM2-2.2B-Instruct-GGUF`: `SmolVLM2-2.2B-Instruct-Q4_K_M.gguf`, `mmproj-SmolVLM2-2.2B-Instruct-Q8_0.gguf` | 1,113 MB + 593 MB |
| Qwen3-VL 2B | `Qwen/Qwen3-VL-2B-Instruct-GGUF`: `Qwen3VL-2B-Instruct-Q4_K_M.gguf`, `mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf` | 1,107 MB + 445 MB |

Moondream 2 is published only at full size. It is shrunk to 4-bit on the
laptop with llama.cpp's own tool (to about 0.9 GB), and the full-size file is
then deleted.

Qwen2.5-VL 3B is not downloaded: the owner approved swapping it for Qwen3-VL
2B.

## Batch 2: approved by the owner on 2026-12-20 (1.62 GB)

The 12 dev clips picked by [the selection rule](DATA_SELECTION.md), listed
with sizes in [selection/CLIPS.md](../selection/CLIPS.md):

- **12 video files**, 1.60 GB in total (100–175 MB each), from the public S3
  bucket `mevadata-public-01`, folder `drops-123-r13/<date>/<hour>/`, named
  `<clip>.r13.avi`. Licence CC BY 4.0. Folder:
  `scenelog-data/meva-video-dev/`.
- **12 box files** `<clip>.geom.yml`, 22.2 MB in total, from Kitware's GitLab,
  same folders as the batch-1 labels. Licence CC BY 4.0. Folder:
  `scenelog-data/meva-geom-dev/`.

The exact S3 keys and GitLab paths are in `selection/clips.json`
(`video_key`, `geom_path`).

## Batch 3: approved by the owner on 2026-12-21 (2.39 GB)

The 12 test clips and their box files, downloaded only after the
measurement protocol ([TEST_PROTOCOL.md](TEST_PROTOCOL.md)) is frozen.

- **12 video files**, 2.34 GB in total (153–260 MB each), from the public S3
  bucket `mevadata-public-01`, folder `drops-123-r13/<date>/<hour>/`, named
  `<clip>.r13.avi`. Licence CC BY 4.0. Folder:
  `scenelog-data/meva-video-test/`.
- **12 box files** `<clip>.geom.yml`, 46.4 MB in total, from Kitware's
  GitLab, same folders as the batch-1 labels. Licence CC BY 4.0. Folder:
  `scenelog-data/meva-geom-test/`.

Clip names are in [selection/CLIPS.md](../selection/CLIPS.md); exact keys,
paths and sizes (sizes looked up without downloading) are in
`selection/clips.json`. Disk after download: about 5.4 GB in the data folder.

**Done on 2026-12-21.** All 24 files arrived with the expected sizes (2.39 GB
in total; a checksum of each is in the folder's `manifest.tsv`). The data
folder is now 5.3 GB. Downloading took about an hour at roughly 1 MB/s.

## Batch 4: fresh gate-log test clips (approved 2026-12-22, 1.16 GB)

6 video files from the public S3 bucket `mevadata-public-01`
(`drops-123-r13/...`), licence CC BY 4.0, listed with sizes in
`selection/gate_fresh_test.json`: 4 from camera G339 (92–180 MB each) and
2 from G336 (251 and 297 MB). No box files are needed. Folder:
`scenelog-data/meva-video-gate-fresh/`. Approved by the owner on 2026-12-22.
All 6 files arrived with the expected sizes (1.16 GB, checksums in the
folder's `manifest.tsv`).

## Batch 8: new test clips and one detector (approved 2026-12-25, 1.91 GB)

(Batches 5 to 7 were the time-stayed and loading-bay clips; their lists are in
`selection/stay_blocks.json`, `bay_blocks.json` and `bay_blocks2.json`.)

**A. One detector file, 115 MB.** RF-DETR small, licence Apache-2.0. Source:
Hugging Face, `onnx-community/rfdetr_small-ONNX`, file `onnx/model.onnx`,
114,680,416 bytes, checksum `121cc147…81aeb7f1`. Roboflow made the detector;
this ready-to-run copy was converted by Hugging Face's ONNX community, not by
Roboflow. Folder: `scenelog-data/models/detector/`.

**B. 11 video files, 1.75 GB,** from the public S3 bucket
`mevadata-public-01`, folder `drops-123-r13/<date>/<hour>/`. Licence CC BY 4.0.
Folder: `scenelog-data/meva-video-fresh/`.

**C. 11 label box files, 46 MB,** `<clip>.geom.yml`, from Kitware's GitLab.
Licence CC BY 4.0. Folder: `scenelog-data/meva-geom-fresh/`.

| Video | Size | Its label boxes | Use |
|---|---|---|---|
| `2018-03-15.15-45-07.15-50-07.hospital.G436.r13.avi` | 243 MB | 11.2 MB | test |
| `2018-03-12.11-10-00.11-15-00.hospital.G436.r13.avi` | 149 MB | 1.4 MB | test |
| `2018-03-11.16-35-08.16-40-08.hospital.G436.r13.avi` | 175 MB | 4.6 MB | test |
| `2018-03-12.10-05-00.10-10-00.hospital.G436.r13.avi` | 137 MB | 0.8 MB | kept closed |
| `2018-03-07.17-25-01.17-30-01.hospital.G436.r13.avi` | 174 MB | 10.8 MB | test |
| `2018-03-07.17-05-01.17-10-01.hospital.G436.r13.avi` | 228 MB | 6.2 MB | kept closed |
| `2018-03-07.17-25-06.17-30-06.school.G424.r13.avi` | 118 MB | 5.3 MB | test |
| `2018-03-05.13-20-00.13-25-00.school.G424.r13.avi` | 185 MB | 1.4 MB | test |
| `2018-03-13.17-05-03.17-10-03.school.G424.r13.avi` | 114 MB | 2.3 MB | test |
| `2018-03-11.17-25-02.17-30-02.school.G424.r13.avi` | 109 MB | 0.6 MB | test |
| `2018-03-11.16-35-02.16-40-02.school.G424.r13.avi` | 115 MB | 1.1 MB | kept closed |

Sizes were read from each source on 2026-12-25 without downloading. Exact
addresses are in `selection/fresh_clips.json`. Approved by
the owner on 2026-12-25. All 23 files arrived the same day with the expected
sizes; the detector file also matched its checksum. The clips' checksums are in
the folder's `manifest.tsv`. None of the clips has been opened yet.

## Batch 9: the video program's source (approved 2026-12-27, 12 MB)

`ffmpeg-9.0.2.tar.xz`, 12,040,788 bytes, from `https://ffmpeg.org/releases/`,
with its signature (520 bytes) and FFmpeg's public key (1,709 bytes). Licence
LGPL 2.1 or later when built without its GPL parts, which is how
`scripts/make_video_tool.py` builds it. SHA-256
`8c3850283eb25fa026482078a04051e0be17347b09ef81a0849bec15a96e002e`; the
signature is good and is from the key printed on ffmpeg.org's download page.

## Batch 10: clips for the second colour test (approved 2026-12-28, 1.59 GB)

10 video files of 5 minutes from the public S3 bucket `mevadata-public-01`
(`drops-123-r13/...`), licence CC BY 4.0, listed with sizes in
`selection/colour_test.json`: two each from cameras G300, G341, G505, G506 and
G638, 121–188 MB a file, 1,587,538,414 bytes in all. Folder:
`scenelog-data/meva-video-colour/`. Sizes were read from the listing on
2026-12-28 without downloading. Approved by the owner the same day. Fetched with
`scripts/fetch_stay.py ../scenelog-data/meva-video-colour selection/colour_test.json`. All 10 files
arrived that day with the expected sizes; checksums are in the folder's `manifest.tsv`.

## Batch 11: eight more clips for the same test (approved 2026-12-28, 1.13 GB)

Same source, licence and rule, listed with sizes in
`selection/colour_test_more.json`: two each from cameras G300, G341, G505 and
G506, 107–181 MB a file, 1,134,356,598 bytes in all. Folder:
`scenelog-data/meva-video-colour-more/`. The first ten clips held too few
vehicles that are large enough (50, and 60 are needed). All 8 arrived that
day with the expected sizes.

## Batch 12: clips for the vehicle test (approved 2026-12-29, 2.03 GB)

13 video files of 5 minutes from the public S3 bucket `mevadata-public-01`
(`drops-123-r13/...`), 98–211 MB a file, 1,995,206,870 bytes in all, and their 13 box
files from Kitware's public MEVA repository on GitLab, 37,003,897 bytes in all.
Licence CC BY 4.0. Listed with sizes in `selection/vehicle_test.json`: two each from
cameras G328, G336, G340, G424, G436 and G506, one from G339. Folders:
`scenelog-data/meva-video-vehicles/` and `scenelog-data/meva-geom-vehicles/`. Sizes were
read from the listings on 2026-12-29 without downloading. For
[the test of 8 January](../planning/VEHICLE_TEST.md). Approved by the owner the same day.
Fetched with `scripts/vehicle_test.py fetch`. All 26 files arrived that day with the
expected sizes; checksums are in the video folder's `manifest.tsv`. No video has been opened.

## Batch 13: another place, VIRAT Ground 2.0 (approved 2027-01-02, 6.26 GB and the label files)

34 video files from Kitware's public store (data.kitware.com), 6,264,443,182 bytes in all, listed with
sizes in `selection/other_places.json`, and their 102 label files from Kitware's public VIRAT
repository on GitLab, 277,474,922 bytes in all. The size of the label files could not be read beforehand, and the
owner was told so. Under the VIRAT usage agreement ([terms](DATA_TERMS.md)), accepted by the owner the same
day: no clip or picture is passed on. Folders: `scenelog-data/virat-video/` and
`scenelog-data/virat-labels/`. For [the test in other places](../planning/OTHER_PLACES.md). Fetched with
`scripts/other_places.py`; all arrived that day with the expected sizes, checksums are in each folder's `manifest.tsv`.
