#!/bin/sh
# Double-click to set a new password for someone who forgot theirs.
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -I scripts/app.py --new-password
