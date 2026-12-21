#!/usr/bin/env bash
# Einmal pro Lauf: Abhängigkeiten installieren
set -e

# Lizenzierte Medien (Musik, Studi-Sticker) liegen seit 21.12.2026 im privaten Repo eventsfrankfurt/instagram-assets
# (nicht im öffentlichen Hauptrepo). Fehlen sie, hierher holen: in GitHub Actions mit Secret ASSETS_TOKEN,
# in Claude-Sitzungen über den Git-Proxy (Repo muss der Sitzung hinzugefügt sein).
if [ ! -d assets_music ] || [ ! -d efa/gens/studi/st ] || [ ! -d efa/gens/studi/lib ]; then
  url="https://github.com/eventsfrankfurt/instagram-assets"
  [ -n "${ASSETS_TOKEN:-}" ] && url="https://x-access-token:${ASSETS_TOKEN}@github.com/eventsfrankfurt/instagram-assets"
  tmp=$(mktemp -d)
  if git clone -q --depth 1 "$url" "$tmp/a" 2>/dev/null; then
    mkdir -p assets_music efa/gens/studi
    cp -a "$tmp/a/assets_music/." assets_music/
    cp -a "$tmp/a/efa/gens/studi/st" "$tmp/a/efa/gens/studi/lib" efa/gens/studi/
    echo "Medien aus instagram-assets geholt"
  else
    echo "WARNUNG: Medien (Musik/Sticker) fehlen und instagram-assets ist nicht erreichbar (ASSETS_TOKEN bzw. Repo-Zugriff prüfen)" >&2
  fi
  rm -rf "$tmp"
fi
pip install --break-system-packages -q playwright faster-whisper numpy pillow boto3
python3 -m playwright install --with-deps chromium >/dev/null 2>&1 || true
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
CHROME=$(command -v google-chrome || ls ~/.cache/ms-playwright/chromium-*/chrome-linux/chrome 2>/dev/null | head -1)
echo "CHROME=$CHROME"
python3 -m efa.bootstrap_assets
