# Downloads

Every download needs the owner's yes first. Sizes were read from each source
on 2026-12-20. Everything is free (₹0); the only cost is home internet data.
Files are fetched one at a time, each group into its own new, empty folder
under `../scenelog-data/ (a folder next to this repository)`, outside git.

## Batch 1: waiting for approval (about 7.2 GB)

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
| Qwen3-VL 2B (proposed swap) | `Qwen/Qwen3-VL-2B-Instruct-GGUF`: `Qwen3VL-2B-Instruct-Q4_K_M.gguf`, `mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf` | 1,107 MB + 445 MB |

Moondream 2 is published only at full size. It is shrunk to 4-bit on the
laptop with llama.cpp's own tool (to about 0.9 GB), and the full-size file is
then deleted.

If the owner keeps Qwen2.5-VL 3B instead of the swap, the third row becomes
`ggml-org/Qwen2.5-VL-3B-Instruct-GGUF`: `Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf`
and `mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf`, 1,930 MB + 845 MB (batch total
about 8.4 GB).

## Batch 2: later, separate approval (about 1.8 GB)

The 12 dev video clips picked by [the selection rule](DATA_SELECTION.md), from
the public S3 bucket `mevadata-public-01`, folder `drops-123-r13`, and their 12
`.geom.yml` box files from Kitware's GitLab. Exact file names and sizes will be
listed once the rule has run on the batch 1 labels.

## Batch 3: week 2, separate approval (about 1.8 GB)

The 12 test clips and their box files, downloaded only after the measurement
protocol is frozen.
