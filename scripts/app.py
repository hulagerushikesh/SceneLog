"""Start the SceneLog app on this laptop.

Usage::

    .venv/bin/python -I scripts/app.py --store outputs/scenelog.db
"""
from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.app import make_server  # noqa: E402

DETECTOR = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=str(ROOT / "outputs/scenelog.db"))
    ap.add_argument("--port", type=int, default=8780)
    args = ap.parse_args()
    server = make_server(Path(args.store), args.port, str(DETECTOR), ROOT / "scripts/phone_run.py")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # closing the app also stops the reading, safely
    print(f"SceneLog is at http://localhost:{args.port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
