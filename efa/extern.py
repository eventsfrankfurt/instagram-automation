"""Events von anderen Anbietern (nicht in Louco), von Claude im Lauf recherchiert.

Ziel (Carl, 07.12.2026): etwa die Hälfte der gezeigten Events aus Louco, der Rest darf von anderen Anbietern kommen.
Ist ein Event in Louco UND woanders, gilt immer die Louco-Version (Dubletten werden hier verworfen).

Eingabe: out/<handle>/<format>/extern.json – Liste von Events, jedes Event:
  title      Pflicht  Titel wie beim Veranstalter
  date       Pflicht  YYYY-MM-DD (Beginn); end_date optional
  time       optional HH:MM
  venue      Pflicht  Location
  city       Pflicht  muss die Stadt des Accounts sein
  url        Pflicht  https-Link zur offiziellen Event-/Ticketseite (Veranstalter, Location, Ticketshop)
  source     Pflicht  Anbieter, z. B. "Eventim", "Reservix", "Batschkapp"
  photo_url  Pflicht  https-Link zu einem echten Foto (Pressebild, Plakat, Location) – keine Symbolbilder
  credit     Pflicht  Bildquelle, z. B. "Bild: Batschkapp"
  price      optional "ab 25 €" oder "Eintritt frei"
  category   optional z. B. "Konzerte", "Party", "Comedy-Shows" (wie die Louco-Kategorien)
  description optional kurzer Text (für Filter: Zielgruppe, Altersangaben)
  popularity Pflicht  1–10, wie beliebt das Event ist (nur ≥ 7 wird genommen): bekannte Künstler/Acts, große Locations,
                      (fast) ausverkauft, viel Social-Media-Reichweite, Presse – andere Anbieter nur mit sehr beliebten Events
  tickets_available Pflicht true, nur wenn es laut offizieller Seite noch Tickets gibt (ausverkaufte Events nie aufnehmen)
  spoken     optional Aussprache des Titels für die Stimme (z. B. "Raff Kamora und Bounz Emm Zieh")
  popularity_reason Pflicht kurze Begründung mit Beleg (z. B. „ausverkauft laut Eventim“, „1,2 Mio. Spotify-Hörer“)

Aufruf (prüfen ohne Plan): python3 -m efa.extern --account <handle> --format <format>
"""
import argparse, difflib, hashlib, json, pathlib, re, unicodedata

REQUIRED = ("title", "date", "venue", "city", "url", "source", "photo_url", "credit", "popularity", "popularity_reason")
SOLD_OUT = ("ausverkauft", "sold out", "soldout", "keine tickets", "abgesagt", "cancelled", "canceled")
MIN_POPULARITY = 7     # Carl, 07.12.2026: Events anderer Anbieter nur, wenn sie sehr beliebt sind (Engagement)


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(live|tour|20\d\d|in frankfurt|frankfurt am main|frankfurt|konzert|tickets?)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _venue(s):
    s = _norm(re.sub(r"\s*\(.*?\)", "", s or ""))
    return re.sub(r"\b(club|halle|saal|theater|frankfurt|das|die|der)\b", " ", s).split()


def problems(x):
    """Gründe, warum ein recherchiertes Event nicht verwendet werden darf (leer = ok)."""
    why = [f"{k} fehlt" for k in REQUIRED if not str(x.get(k) or "").strip()]
    for k in ("url", "photo_url"):
        if x.get(k) and not str(x[k]).startswith("https://"):
            why.append(f"{k} ist kein https-Link")
    if x.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x["date"])):
        why.append("date nicht im Format YYYY-MM-DD")
    if x.get("time") and not re.fullmatch(r"\d{1,2}:\d{2}", str(x["time"])):
        why.append("time nicht im Format HH:MM")
    try:
        if x.get("popularity") is not None and float(x["popularity"]) < MIN_POPULARITY:
            why.append(f"nicht beliebt genug ({x['popularity']} < {MIN_POPULARITY})")
    except (TypeError, ValueError):
        why.append("popularity ist keine Zahl")
    if x.get("tickets_available") is not True:
        why.append("keine verfügbaren Tickets belegt (tickets_available fehlt/false)")
    if any(w in str(x.get("title", "")).lower() for w in ("ausverkauft", "sold out", "abgesagt")):   # nur der Titel – die Begründung darf „ausverkaufte Tour“ erwähnen
        why.append("ausverkauft oder abgesagt")
    if "louco" in str(x.get("url", "")).lower() or "louco" in str(x.get("source", "")).lower():
        why.append("Louco-Events kommen aus Louco, nicht aus extern.json")
    return why


def to_raw(x):
    """Recherchiertes Event in die Form eines Louco-Events bringen, damit Auswahl und Bilder gleich laufen."""
    key = f"{_norm(x['title'])}|{x['date']}|{_norm(x['venue'])}"
    cat = x.get("category") or "Event"
    price = str(x.get("price") or "")
    return {
        "id": "ext_" + hashlib.sha1(key.encode()).hexdigest()[:10],
        "name": x["title"], "start_date": x["date"], "end_date": x.get("end_date") or x["date"],
        "start_time": (x.get("time") or "") + (":00" if x.get("time") else ""),
        "venue": {"name": x["venue"]}, "address": {"city": x["city"]},
        "main_category": {"name": cat}, "categories": [{"name": cat, "is_main": True}],
        "description": x.get("description") or "", "share_url": x["url"],
        "is_free_event": "frei" in price.lower() or "gratis" in price.lower() or "kostenlos" in price.lower(),
        "price": price if "€" in price else None,
        "placement_media": {"hero": {"16:9": {"source": x["photo_url"]}}},
        "favorites": int(float(x.get("popularity") or 0) * 20), "clicked": 0, "views": 0,   # Beliebtere zuerst
        "extern": {"source": x["source"], "url": x["url"], "credit": x["credit"], "photo_url": x["photo_url"],
                   "popularity": x.get("popularity"), "popularity_reason": x.get("popularity_reason"), "spoken": x.get("spoken")},
    }


def is_same(louco_ev, x):
    """Gleiches Event? Gleicher Tag und (ähnlicher Titel oder gleiche Location + Uhrzeit)."""
    ld, le = louco_ev.get("start_date", "")[:10], (louco_ev.get("end_date") or louco_ev.get("start_date", ""))[:10]
    if not (ld <= x["date"] <= le or ld == x["date"]):
        return False
    a, b = _norm(louco_ev.get("name")), _norm(x["title"])
    if a and b and (difflib.SequenceMatcher(None, a, b).ratio() >= 0.6 or (min(len(a), len(b)) >= 6 and (a in b or b in a))):
        return True
    va, vb = set(_venue((louco_ev.get("venue") or {}).get("name"))), set(_venue(x["venue"]))
    same_venue = bool(va & vb)
    ta, tb = (louco_ev.get("start_time") or "")[:5], (x.get("time") or "")[:5].zfill(5)
    return same_venue and ta and tb and ta == tb


def load(out, louco_events):
    """(raw-Events zum Auswählen, Bericht). Louco hat Vorrang: Dubletten fliegen raus."""
    f = pathlib.Path(out) / "extern.json"
    if not f.exists():
        return [], {"datei": None, "verwendbar": 0, "verworfen": []}
    data = json.loads(f.read_text(encoding="utf8"))
    data = data.get("events", data) if isinstance(data, dict) else data
    keep, dropped, seen = [], [], set()
    for x in data:
        why = problems(x)
        if not why:
            dup = next((e for e in louco_events if is_same(e, x)), None)
            if dup:
                why = [f"in Louco vorhanden ({dup.get('id')}: {dup.get('name')}) – Louco hat Vorrang"]
        raw = None if why else to_raw(x)
        if raw and raw["id"] in seen:
            why = ["doppelt in extern.json"]
        if raw and not why:                      # echtes Foto Pflicht – kein Symbolbild für andere Anbieter
            from . import louco
            img = pathlib.Path(out) / "img"; img.mkdir(parents=True, exist_ok=True)
            try:
                ok = louco.event_photo(raw, img)
            except Exception:
                ok = None
            if not ok:
                why = ["Foto nicht ladbar (photo_url prüfen)"]
        if why:
            dropped.append({"title": x.get("title"), "date": x.get("date"), "why": why}); continue
        seen.add(raw["id"]); keep.append(raw)
    return keep, {"datei": str(f.name), "verwendbar": len(keep), "verworfen": dropped}


if __name__ == "__main__":
    from . import config as C, louco, select as sel
    ap = argparse.ArgumentParser(); ap.add_argument("--account", required=True); ap.add_argument("--format", required=True)
    ap.add_argument("--date"); ap.add_argument("--out")
    a = ap.parse_args()
    C.load(a.account, need_assets=False)
    import datetime as dt
    start, end = sel.period(a.format, a.date or dt.date.today().isoformat())
    out = pathlib.Path(a.out or f"out/{a.account}/{a.format}")
    ev = louco.search(start.isoformat(), end.isoformat())
    keep, rep = load(out, ev)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    for r in keep:
        print("ok:", r["start_date"], r["name"], "·", r["venue"]["name"], "·", r["extern"]["source"])
