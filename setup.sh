#!/usr/bin/env bash
# Einmal pro Lauf: Abhängigkeiten installieren
set -e
pip install --break-system-packages -q playwright faster-whisper numpy pillow boto3
python3 -m playwright install --with-deps chromium >/dev/null 2>&1 || true
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
CHROME=$(command -v google-chrome || ls ~/.cache/ms-playwright/chromium-*/chrome-linux/chrome 2>/dev/null | head -1)
echo "CHROME=$CHROME"
python3 -m efa.bootstrap_assets
