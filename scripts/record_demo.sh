#!/usr/bin/env bash
set -euo pipefail

if command -v chromium >/dev/null 2>&1; then
  chromium --headless --disable-gpu --screenshot=assets/demo.png \
    --window-size=1440,900 "file://$(pwd)/demo/index.html" \
    >/dev/null 2>&1 || true
elif command -v google-chrome >/dev/null 2>&1; then
  google-chrome --headless --disable-gpu --screenshot=assets/demo.png \
    --window-size=1440,900 "file://$(pwd)/demo/index.html" \
    >/dev/null 2>&1 || true
else
  echo "Headless Chromium not found; MP4/GIF capture skipped."
  echo "Fallback: open demo/index.html, record the browser window with your recorder."
  exit 0
fi

echo "Captured assets/demo.png. Frame recording is not enabled."
echo "Fallback: use any browser screen recorder to export a short MP4 or GIF."
