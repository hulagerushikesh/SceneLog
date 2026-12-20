"""Fetch the approved model weights (download batch 1C and 1D), one at a time.

Detector files come from the YOLOX GitHub release; vision-language model
files from Hugging Face. Each Hugging Face file is checked against the size
and SHA-256 the hub publishes for it; a file that does not match is deleted.

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_weights.py MODELS_DIR

Writes into MODELS_DIR/detector/ and MODELS_DIR/vlm/<model>/, each created
new. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

UA = {"User-Agent": "scenelog-weights-fetch/0.1"}
YOLOX = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0"
DETECTOR = [("yolox_tiny.onnx", 20_200_000), ("yolox_s.onnx", 35_900_000)]
VLM = {
    "moondream2": ("ggml-org/moondream2-20250414-GGUF",
                   ["moondream2-mmproj-f16-20250414.gguf", "moondream2-text-model-f16_ct-vicuna.gguf"]),
    "smolvlm2-2.2b": ("ggml-org/SmolVLM2-2.2B-Instruct-GGUF",
                      ["SmolVLM2-2.2B-Instruct-Q4_K_M.gguf", "mmproj-SmolVLM2-2.2B-Instruct-Q8_0.gguf"]),
    "qwen3-vl-2b": ("Qwen/Qwen3-VL-2B-Instruct-GGUF",
                    ["Qwen3VL-2B-Instruct-Q4_K_M.gguf", "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf"]),
}


def download(url: str, dest: Path) -> tuple[int, str]:
    tmp = dest.with_suffix(dest.suffix + ".part")
    h = hashlib.sha256()
    n = 0
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as fh:
        while chunk := r.read(1 << 20):
            fh.write(chunk)
            h.update(chunk)
            n += len(chunk)
    tmp.rename(dest)
    return n, h.hexdigest()


def hub_files(repo: str) -> dict[str, dict]:
    req = urllib.request.Request(f"https://huggingface.co/api/models/{repo}?blobs=true", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        meta = json.load(r)
    return {s["rfilename"]: s for s in meta.get("siblings", [])}


def main(models_dir: str) -> int:
    root = Path(models_dir).expanduser().resolve()
    log = []

    det_dir = root / "detector"
    det_dir.mkdir(parents=True, exist_ok=False)
    for name, approx in DETECTOR:
        n, digest = download(f"{YOLOX}/{name}", det_dir / name)
        if abs(n - approx) > 0.02 * approx:
            print(f"size mismatch for {name}: {n}", file=sys.stderr)
            (det_dir / name).unlink()
            return 1
        log.append((f"detector/{name}", n, digest))
        print(f"ok {name} {n / 1e6:.1f} MB", flush=True)

    for folder, (repo, files) in VLM.items():
        info = hub_files(repo)
        out = root / "vlm" / folder
        out.mkdir(parents=True, exist_ok=False)
        for name in files:
            want = info[name]
            want_size = want.get("size") or want.get("lfs", {}).get("size")
            want_sha = (want.get("lfs") or {}).get("sha256")
            t0 = time.time()
            n, digest = download(f"https://huggingface.co/{repo}/resolve/main/{name}", out / name)
            if n != want_size or (want_sha and digest != want_sha):
                print(f"check failed for {name}: {n} bytes, sha {digest}", file=sys.stderr)
                (out / name).unlink()
                return 1
            log.append((f"vlm/{folder}/{name}", n, digest))
            print(f"ok {folder}/{name} {n / 1e6:.0f} MB in {time.time() - t0:.0f} s", flush=True)

    with open(root / "manifest.tsv", "w") as fh:
        fh.write("path\tbytes\tsha256\n")
        for rel, n, d in log:
            fh.write(f"{rel}\t{n}\t{d}\n")
    print(f"done: {len(log)} files, {sum(n for _, n, _ in log) / 1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
