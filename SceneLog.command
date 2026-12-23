#!/bin/sh
# Double-click to open SceneLog. Close this window to stop it; a video being read carries on next time.
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -I scripts/app.py --open
