"""Beliebte Events anderer Anbieter für einen Tag recherchieren (Gemini mit Google-Suche, GEMINI_API_KEY).

Für die Tages-Reels von events.frankfurt, damit alles auf GitHub läuft. Ergebnis: extern/<handle>/<datum>.json
(Format wie efa/extern.py). Jedes Event wird danach hart geprüft: offizielle Seite erreichbar und nennt den Titel,
popularity ≥ 7 mit Begründung; Foto, Louco-Dubletten (Louco hat Vorrang) usw. prüft efa/extern.py beim Planen.
Schlägt etwas fehl, wird eine leere Liste geschrieben – das Reel läuft dann nur mit Louco.

Aufruf: python tools/extern_research.py events.frankfurt 2026-12-08
"""
import json, os, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite")
WD = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]

PROMPT = """Recherchiere mit der Google-Suche Events in Frankfurt am Main am {wd}, {day} (genau dieses Datum, {iso}).
Nur SEHR beliebte Events: bekannte Künstler/Acts, große Locations (Festhalle, Jahrhunderthalle, Batschkapp, Alte Oper,
Deutsche Bank Park, Zoom, Gibson …), ausverkauft oder fast ausverkauft, hohe Nachfrage, viel Presse oder Reichweite.
Nur Events, für die es laut offizieller Seite NOCH TICKETS gibt (nicht ausverkauft). Keine abgesagten Events, keine Kinder-/Familien-Events, keine Pakete/Gutscheine/Führungen, keine Dauerausstellungen.
Höchstens 4 Events. Erfinde nichts: jede Angabe muss auf einer gefundenen Seite stehen.

Antworte NUR mit einer JSON-Liste (ohne Text drumherum), jedes Element mit:
title, date ("{iso}"), time ("HH:MM"), venue, city ("Frankfurt am Main"), category (z. B. "Konzerte", "Comedy-Shows", "Party"),
price (z. B. "ab 39 €" oder ""), url (offizielle Event- oder Ticketseite, https), source (Anbieter, z. B. "Eventim"),
photo_url (https-Link zu einem Pressebild/Plakat des Events, z. B. das og:image der Ticketseite), credit ("Bild: <Quelle>"),
popularity (1–10), popularity_reason (Beleg, z. B. "hohe Nachfrage laut Eventim, Restkarten"), tickets_available (true nur,
wenn noch Tickets erhältlich), spoken (Titel so geschrieben, wie ihn eine deutsche Stimme richtig ausspricht, z. B. Künstlernamen
lautschriftlich: "Raff Kamora und Bounz Emm Zieh").
Gibt es nichts Passendes: []"""


def gemini(prompt, key):
    import time
    errs = []
    for model in MODELS * 2:
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                           "generationConfig": {"temperature": 0.2}}).encode()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                     data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=180).read())
            return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"]), model
        except Exception as e:
            errs.append(f"{model}: {e}"); time.sleep(20)       # 429 = Kontingent kurz erschöpft → kurz warten
    raise RuntimeError(" | ".join(errs))


def page_mentions(url, title):
    """Offizielle Seite erreichbar und nennt den Titel (mindestens ein markantes Wort)."""
    try:
        html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(800_000)
    except Exception:
        return False
    text = html.decode("utf8", "ignore").lower()
    words = [w for w in re.findall(r"[a-zäöüß0-9]{4,}", title.lower()) if w not in ("frankfurt", "live", "tour", "konzert")]
    return bool(words) and sum(w in text for w in words) >= max(1, len(words) // 2)


def main(handle, iso):
    import datetime as dt
    d = dt.date.fromisoformat(iso)
    out = ROOT / "extern" / handle / f"{iso}.json"
    if out.exists():
        print("Schon vorhanden (z. B. von Hand recherchiert):", out.relative_to(ROOT)); return 0
    key = os.environ.get("GEMINI_API_KEY", "")
    keep, report = [], []
    try:
        if not key:
            raise RuntimeError("GEMINI_API_KEY fehlt")
        text, model = gemini(PROMPT.format(wd=WD[d.weekday()], day=f"{d.day}.{d.month}.{d.year}", iso=iso), key)
        m = re.search(r"\[.*\]", text, re.S)
        items = json.loads(m.group(0)) if m else []
        for x in items[:4]:
            why = None
            if x.get("date") != iso: why = "falsches Datum"
            elif "frankfurt" not in str(x.get("city", "")).lower(): why = "nicht Frankfurt"
            elif float(x.get("popularity") or 0) < 7 or not x.get("popularity_reason"): why = "nicht beliebt genug / ohne Beleg"
            elif x.get("tickets_available") is not True: why = "keine Tickets mehr / nicht belegt"
            elif not str(x.get("url", "")).startswith("https://") or not page_mentions(x["url"], x.get("title", "")):
                why = "offizielle Seite nicht erreichbar oder nennt das Event nicht"
            (report.append({"title": x.get("title"), "why": why}) if why else keep.append(x))
        print(f"Gemini ({model}): {len(items)} gefunden, {len(keep)} geprüft ok")
    except Exception as e:
        print("Recherche fehlgeschlagen (keine Datei, Reel nur mit Louco):", str(e).replace(key, "***") if key else e)
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(keep, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    for r in report:
        print("verworfen:", r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
