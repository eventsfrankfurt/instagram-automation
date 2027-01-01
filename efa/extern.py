"""Events von anderen Anbietern (nicht in Louco), von Claude im Lauf recherchiert.

Ziel (Carl, 07.12.2026): etwa die Hälfte der gezeigten Events aus Louco, der Rest darf von anderen Anbietern kommen.
Ist ein Event in Louco UND woanders, gilt immer die Louco-Version (Dubletten werden hier verworfen).

Eingabe: out/<handle>/<format>/extern.json – Liste von Events, jedes Event:
  title      Pflicht  Titel wie beim Veranstalter
  date       Pflicht  YYYY-MM-DD (Beginn); end_date optional
  time       optional HH:MM
  venue      Pflicht  Location
  city       Pflicht  muss die Stadt des Accounts sein
  instagram  optional: Profil des Künstlers ("@name" oder Liste) + instagram_quelle (offizielle Seite, die genau dieses Profil verlinkt) – wird markiert
  address    für events.frankfurt immer angeben: Straße + Hausnummer (3D-Karte), z. B. "Kurt-Schumacher-Straße 45"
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
        "venue": {"name": x["venue"], "formatted_address": x.get("address")}, "address": {"city": x["city"]},
        "main_category": {"name": cat}, "categories": [{"name": cat, "is_main": True}],
        "description": x.get("description") or "", "share_url": x["url"],
        "is_free_event": "frei" in price.lower() or "gratis" in price.lower() or "kostenlos" in price.lower(),
        "price": price if "€" in price else None,
        "placement_media": {"hero": {"16:9": {"source": x["photo_url"]}}},
        "favorites": int(float(x.get("popularity") or 0) * 20), "clicked": 0, "views": 0,   # Beliebtere zuerst
        "extern": {"source": x["source"], "url": x["url"], "credit": x["credit"], "photo_url": x["photo_url"],
                   "popularity": x.get("popularity"), "popularity_reason": x.get("popularity_reason"), "spoken": x.get("spoken"),
                   "instagram": x.get("instagram"), "instagram_quelle": x.get("instagram_quelle")},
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


def funde(start, end):
    """Geprüfte Events anderer Anbieter aus den eigenen Wochen-/Wochenend-Reels, höchstens 3 Tage alt (Tickets noch aktuell), für die Tages-Reels
    (account.json → "funde_wiederverwenden", Carl 01.01.2027: am 25.12. fehlten sonst zwei schon gefundene Partys)."""
    import datetime as dt
    from . import config as C
    out = []
    for f in sorted([*(C.ACCOUNT_DIR / "posts").glob("woche/*/plan.json"), *(C.ACCOUNT_DIR / "posts").glob("wochenende/*/plan.json")]):
        p = json.loads(f.read_text(encoding="utf8"))
        for e in p.get("events", []):
            d = e.get("date") or ""
            if not (e.get("extern") and e.get("photo_url") and start <= d <= end) or e.get("multi"): continue
            if (dt.date.fromisoformat(d) - dt.date.fromisoformat(p["start"])).days > 3: continue
            out.append(dict(title=e["name"], date=d, time=e.get("time"), venue=e["venue"], city=C.CITY, address=e.get("address"), url=e["url"], source=e["source"], category=e.get("tag"),
                            photo_url=e["photo_url"], credit=e["credit"], price=e.get("price"), popularity=MIN_POPULARITY, tickets_available=True, spoken=e.get("spoken"),
                            popularity_reason=f"schon für das Reel „{p['format']}“ ab {p['start']} geprüft"))
    return out


def load(out, louco_events, mehr=()):
    """(raw-Events zum Auswählen, Bericht). Louco hat Vorrang: Dubletten fliegen raus."""
    f = pathlib.Path(out) / "extern.json"
    if not f.exists() and not mehr:
        return [], {"datei": None, "verwendbar": 0, "verworfen": []}
    data = json.loads(f.read_text(encoding="utf8")) if f.exists() else []
    data = [*(data.get("events", data) if isinstance(data, dict) else data), *mehr]
    keep, dropped, seen = [], [], set()
    for x in data:
        why = problems(x)
        if not why:
            dup = next((e for e in louco_events if is_same(e, x)), None)
            if dup:
                why = [f"in Louco vorhanden ({dup.get('id')}: {dup.get('name')}) – Louco hat Vorrang"]
        if not why and any(is_same(r, x) for r in keep):
            why = ["doppelt in extern.json"]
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


SOURCES = ["Eventbrite", "Luma", "Eventim", "Reservix", "rausgegangen.de", "Fever", "frankfurt-tipp.de (Veranstaltungskalender)",
           "Instagram „Frankfurt Lieblingsort“", "Instagram „Leben wie Gott in Frankfurt“", "Programme der großen Locations"]


def brief(account, fmt, date):
    """Recherche-Auftrag für einen Account/ein Format (Carl, 08.12.2026): Zielgruppe aus account.json → research,
    wie viele andere Events nötig sind (30–50 % Louco), Filterregeln und Pflichtquellen. Gibt Text zurück."""
    import math, datetime as dt
    from . import config as C, louco, select as sel
    cfg = C.load(account, need_assets=False)
    start, end = sel.period(fmt, date or dt.date.today().isoformat())
    r, res = sel.rules(fmt), cfg.get("research") or {}
    n = r.get("n") or C.FORMAT_N.get(fmt, 8)
    picks, cands = sel.pick(louco.search(start.isoformat(), end.isoformat()), fmt, start, end, n=n)
    lo = len(cands)
    use_lo = min(lo, math.floor(n * r.get("louco_share", 0.5)))
    need = n - use_lo
    rules = []
    if r.get("max_price") is not None: rules.append(f"Preis bekannt und höchstens {r['max_price']:g} €")
    if r.get("weekdays"): rules.append("nur " + ", ".join(r["weekdays"]))
    if r.get("require_keywords"): rules.append("muss eins davon im Titel/Text haben: " + ", ".join(r["require_keywords"][:14]) + " …")
    if r.get("allow_multi") is False: rules.append("nur eintägige Events")
    L = [f"RECHERCHE {account} · {fmt} · {start}–{end}",
         f"Zielgruppe: {res.get('audience', '–')}",
         f"Louco: {lo} passende Events → {use_lo} davon ins Reel (max. 50 %). Gesucht: mindestens {need} sehr beliebte andere Events (+1–2 Reserve), damit {n} voll werden.",
         "Wonach suchen (Zielgruppe zuerst, alle Genres erlaubt):"] + [f"  - {x}" for x in res.get("focus", [])]
    if res.get("avoid"): L += ["Nicht nehmen:"] + [f"  - {x}" for x in res["avoid"]]
    au = r.get("audience")
    if au:
        rules.append(f"Publikum: mindestens {au['min_share']} % {au['label']}, höchstens {au.get('max_ue60', 100)} % über 60"
                     + (f", mindestens {au['min_women']} % Frauen" if au.get("min_women") else "")
                     + f", Reiz für die Zielgruppe ≥ {au.get('min_appeal', 0)}/10 – wird automatisch geschätzt (efa/publikum.py), was nicht passt, fliegt raus."
                     " Frag dich bei jedem Event: Wer steht da wirklich im Raum? Gratis oder billig allein reicht nicht")
    if rules: L += ["Format-/Account-Regeln (gelten auch für andere Anbieter):"] + [f"  - {x}" for x in rules]
    L += ["Immer durchsehen und vergleichen: " + ", ".join(SOURCES + res.get("sources_extra", [])),
          f"Nur popularity ≥ {MIN_POPULARITY} mit Beleg (Beliebtheit BEI DIESER ZIELGRUPPE), tickets_available: true laut offizieller Seite,",
          "url = offizielle Event-/Ticketseite, address = Straße + Hausnummer (Pflicht für events.frankfurt: 3D-Karte), echtes Pressefoto (photo_url + credit), spoken für schwierige Namen,\n"
          "instagram = offizielles Profil des Künstlers + instagram_quelle (Seite, die genau dieses Profil verlinkt; sonst weglassen). Nichts erfinden.",
          f"Schreiben nach out/{account}/{fmt}/extern.json, prüfen: python3 -m efa.extern --account {account} --format {fmt} --date {date or start}"]
    return "\n".join(L)


if __name__ == "__main__":
    from . import config as C, louco, select as sel
    ap = argparse.ArgumentParser(); ap.add_argument("--account", required=True); ap.add_argument("--format", required=True)
    ap.add_argument("--date"); ap.add_argument("--out")
    ap.add_argument("--brief", action="store_true", help="Recherche-Auftrag für Zielgruppe und Format ausgeben")
    a = ap.parse_args()
    if a.brief:
        print(brief(a.account, a.format, a.date)); raise SystemExit
    C.load(a.account, need_assets=False)
    import datetime as dt
    start, end = sel.period(a.format, a.date or dt.date.today().isoformat())
    out = pathlib.Path(a.out or f"out/{a.account}/{a.format}")
    ev = louco.search(start.isoformat(), end.isoformat())
    keep, rep = load(out, ev)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sel.pick(ev + keep, a.format, start, end)          # Account-Filter gilt auch für andere Anbieter
    rej = {x["id"]: x["why"] for x in sel.pick.rejected}
    for r in keep:
        why = rej.get(r["id"])
        print("ok:" if not why else "Filter:", r["start_date"], r["name"], "·", r["venue"]["name"], "·", r["extern"]["source"], f"→ {why}" if why else "")
