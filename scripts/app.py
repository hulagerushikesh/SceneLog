"""Start the SceneLog app on this laptop.

Usage::

    .venv/bin/python -I scripts/app.py --store outputs/scenelog.db
    .venv/bin/python -I scripts/app.py --login             # everyone signs in first
    .venv/bin/python -I scripts/app.py --new-password      # when someone forgot theirs

Without ``--login`` the page opens straight away, but only from the address
printed here, which holds a new key each time.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import signal
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scenelog import access  # noqa: E402
from scenelog.app import make_server  # noqa: E402
from scenelog.files import CLOSER, detector_file  # noqa: E402
from scenelog.store import Store  # noqa: E402

DETECTOR = detector_file(ROOT)


def new_password(store_path: Path) -> int:
    """Whoever can use this computer account may set a new password; the list of who did what shows it."""
    if not store_path.exists():
        print("SceneLog has not been used here yet.")
        return 1
    store = Store(store_path)
    try:
        names = [p["name"] for p in access.people(store)]
        if not names:
            print("There is no login yet. Open SceneLog to make one.")
            return 1
        print("People with a login: " + ", ".join(names))
        name = input("Whose password should change? ").strip()
        new = getpass.getpass("New password (nothing shows while you type): ")
        if new != getpass.getpass("The same again: "):
            print("The two were different. Nothing was changed.")
            return 1
        access.set_password(store, name, new)
        access.note(store, access.person(store, name)["name"], "Got a new password on this Mac", again=True)
        print("Done. You can sign in with it now.")
        return 0
    except access.AccessProblem as e:
        print(f"{e}. Nothing was changed.")
        return 1
    finally:
        store.close()


def stop_with_the_window() -> None:
    """The Mac app holds the other end of our input. When it is gone, in whatever way, we stop too."""
    while sys.stdin.buffer.read(1):
        pass
    os.kill(os.getpid(), signal.SIGTERM)


def tell_the_window(notice: dict) -> None:
    """One line for the Mac app, which makes a notice of it."""
    try:
        print(json.dumps({"notice": notice}), flush=True)
    except OSError:  # the window is gone; the alert is in the diary
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=str(ROOT / "outputs/scenelog.db"))
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--open", action="store_true", help="open the page in the browser")
    ap.add_argument("--new-password", action="store_true", help="set a new password for someone who forgot theirs")
    ap.add_argument("--login", action="store_true", help="everyone signs in with a name and password first")
    ap.add_argument("--window", action="store_true", help="started by the Mac app: stop when it closes")
    args = ap.parse_args()
    if args.new_password:
        return new_password(Path(args.store))
    try:
        server = make_server(Path(args.store), args.port, str(DETECTOR), ROOT / "scripts/phone_run.py",
                             ROOT / "scripts/live_camera.py", login=args.login, example=ROOT / "example", closer=detector_file(ROOT, CLOSER),
                             tell=tell_the_window if args.window else None)
    except OSError:
        lock = Path(args.store).with_suffix(".lock")
        page = (lock.read_text() if lock.exists() else "") or f"http://localhost:{args.port}/"
        print(f"SceneLog seems to be open already at {page}", flush=True)
        if args.open:
            webbrowser.open(page)
        return 1
    for s in (signal.SIGTERM, signal.SIGHUP):  # closing the window also stops the reading, safely
        signal.signal(s, lambda *_: sys.exit(0))
    page = server.page  # port 0 asks the Mac for a free one
    if args.window:
        threading.Thread(target=stop_with_the_window, daemon=True).start()
    try:
        print(f"SceneLog is open at {page}\nKeep this window open while you use it. To stop, press Control and C.", flush=True)
        if args.open:
            webbrowser.open(page)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
