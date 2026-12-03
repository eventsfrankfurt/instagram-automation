"""Events aus der öffentlichen Louco-API holen."""
import hashlib, json, pathlib, urllib.parse, urllib.request
from . import config as C

UA = {"Accept": "application/json", "User-Agent": "events-frankfurt-bot/1.0"}

def _get(url, timeout=40):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout))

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
