"""Start the SceneLog app on this laptop.

Usage::

    .venv/bin/python -I scripts/app.py --store outputs/scenelog.db
"""
from __future__ import annotations

import argparse
import signal
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog.app import make_server  # noqa: E402

DETECTOR = ROOT.parent / "scenelog-data/models/detector/yolox_s.onnx"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=str(ROOT / "outputs/scenelog.db"))
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--open", action="store_true", help="open the page in the browser")
    args = ap.parse_args()
    page = f"http://localhost:{args.port}/"
    try:
        server = make_server(Path(args.store), args.port, str(DETECTOR), ROOT / "scripts/phone_run.py")
    except OSError:
        print(f"SceneLog seems to be open already at {page}")
        if args.open:
            webbrowser.open(page)
        return 1
    for s in (signal.SIGTERM, signal.SIGHUP):  # closing the window also stops the reading, safely
        signal.signal(s, lambda *_: sys.exit(0))
    print(f"SceneLog is open at {page}\nKeep this window open while you use it. To stop, press Control and C.", flush=True)
    if args.open:
        webbrowser.open(page)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
