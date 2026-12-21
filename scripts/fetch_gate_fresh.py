"""Fetch the fresh gate-log test videos (batch 4) listed in selection/gate_fresh_test.json.

One file at a time from the public S3 bucket, each checked against the size
the listing gave, into a new or empty folder, with a checksum manifest.
Only run after the owner approves the batch.

Usage::

    $HOME/miniforge3/bin/python3 -I scripts/fetch_gate_fresh.py VIDEO_DIR
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fetch_clips import BUCKET, download, fresh  # noqa: E402


def main(video_dir: str) -> int:
    clips = json.loads((ROOT / "selection/gate_fresh_test.json").read_text())["clips"]
    out = fresh(video_dir)
    log = []
    for e in clips:
        dest = out / Path(e["video_key"]).name
        n, digest = download(f"{BUCKET}/{e['video_key']}", dest)
        if n != e["video_bytes"]:
            dest.unlink()
            raise SystemExit(f"size mismatch for {e['video_key']}: {n} != {e['video_bytes']}")
        log.append((dest.name, n, digest))
        print(f"ok {dest.name} {n / 1e6:.1f} MB", flush=True)
    with open(out / "manifest.tsv", "w") as fh:
        fh.write("file\tbytes\tsha256\n")
        fh.writelines(f"{p}\t{n}\t{d}\n" for p, n, d in log)
    print(f"done: {len(log)} files, {sum(n for _, n, _ in log) / 1e9:.2f} GB", flush=True)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
