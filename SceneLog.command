#!/bin/sh
# Double-click to open SceneLog. Close this window to stop it; a video being read carries on next time.
# The first time, it says what it needs and asks before fetching it.
cd "$(dirname "$0")" || exit 1
installed=/Library/Frameworks/Python.framework/Versions
other=$(command -v python3)
[ "$other" = /usr/bin/python3 ] && other=  # the Mac's own is too old, and asking it can open a pop-up
# 3.12 first: it is the one SceneLog is tested with
for py in .venv/bin/python \
    python3.12 $installed/3.12/bin/python3 /opt/homebrew/bin/python3.12 \
    python3.13 $installed/3.13/bin/python3 /opt/homebrew/bin/python3.13 \
    python3.14 $installed/3.14/bin/python3 /opt/homebrew/bin/python3.14 "$other"; do
    [ -n "$py" ] || continue
    if "$py" -I -c 'import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))' 2>/dev/null; then
        exec "$py" -I scripts/start.py "$@"
    fi
done
page=https://www.python.org/downloads/release/python-31210/
cat <<END

SceneLog needs Python 3.12 first. It is free, and needed only once.

  1. On the page that opens, scroll to "Files" and choose the macOS installer.
  2. Open the downloaded file and click through its steps.
  3. Double-click SceneLog again.

The page: $page
END
printf '\nPress Return to open the page. '
read -r _ && open "$page"
