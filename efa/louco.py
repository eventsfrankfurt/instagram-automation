"""Events aus der öffentlichen Louco-API holen."""
import hashlib, json, pathlib, subprocess, urllib.parse, urllib.request
from . import config as C

UA = {"Accept": "application/json", "User-Agent": "louco-events-bot/1.0"}

def _get(url, timeout=40):
    """Bei 429/5xx (viele Läufe gleichzeitig) mit Pause bis zu 5× wiederholen."""
    import time, urllib.error
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout))
        except urllib.error.HTTPError as e:
            if i == 4 or not (e.code == 429 or e.code >= 500):
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 5 * (i + 1))

def search(start, end, max_pages=40):
    events, page = [], 1
    while True:
        q = urllib.parse.urlencode([("city_ids[]", C.CITY_ID), ("start_date", start), ("end_date", end),
                                    ("sort", "date_asc"), ("page", page), ("per_page", 50)])
        d = _get(f"{C.LOUCO_API}/search/events?{q}")["data"]["events"]
        events += d["data"]
        if page >= d["meta"]["last_page"] or page >= max_pages:
            return events
        page += 1

def details(event_id):
    d = _get(f"{C.LOUCO_API}/events/{event_id}")
    return d.get("data", d)

def download(url, path):
    data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()
    pathlib.Path(path).write_bytes(data)
    return path

def real_photo(event, folder):
    """Echtes Foto der Location (keine Künstlerfotos, keine Platzhalter). None, wenn keins da ist."""
    url = (event.get("venue") or {}).get("image_url")
    if not url or any(p in url for p in C.PLACEHOLDER_URL_PARTS):
        return None
    path = pathlib.Path(folder) / f"venue_{hashlib.md5(url.encode()).hexdigest()[:10]}.jpg"
    if not path.exists():
        try:
            download(url, path)
        except Exception:
            return None
    if hashlib.md5(path.read_bytes()).hexdigest() in C.PLACEHOLDER_MD5:
        return None
    return path

MIN_SIDE = 400   # kleinere Event-Bilder (z. B. Vereinslogos mit 280 px) werden übersprungen
SLOT_ORDER = ("hero", "card")

def _media(event):
    """Bilder/Videos des Events aus placement_media, beste Kandidaten zuerst."""
    pm = event.get("placement_media") or {}
    out, seen = [], set()
    for slot in list(SLOT_ORDER) + [k for k in pm if k not in SLOT_ORDER]:
        for ratio, m in (pm.get(slot) or {}).items():
            if isinstance(m, dict) and m.get("source") and m["source"] not in seen:
                seen.add(m["source"]); out.append(m)
    return out

def event_photo(event, folder):
    """Bild des Events aus Louco (Titelbild/Karte); bei Video ein Standbild. (Pfad, Seitenverhältnis) oder None."""
    from PIL import Image
    for m in _media(event):
        url = m["source"]
        if any(p in url for p in C.PLACEHOLDER_URL_PARTS):
            continue
        key = hashlib.md5(url.encode()).hexdigest()[:10]
        path = pathlib.Path(folder) / f"event_{key}.jpg"
        if not path.exists():
            raw = pathlib.Path(folder) / f"event_{key}.src"
            try:
                download(url, raw)
                try:
                    Image.open(raw).convert("RGB").save(path, quality=92)
                except Exception:   # kein Bild → als Video behandeln und Standbild ziehen
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", "2", "-i", str(raw), "-frames:v", "1", "-q:v", "2", str(path)],
                                   check=True, timeout=120)
            except Exception:
                continue
            finally:
                raw.unlink(missing_ok=True)
        try:
            im = Image.open(path)
        except Exception:
            continue
        if min(im.size) < MIN_SIDE or hashlib.md5(path.read_bytes()).hexdigest() in C.PLACEHOLDER_MD5:
            continue
        return path, im.width / im.height
    return None
