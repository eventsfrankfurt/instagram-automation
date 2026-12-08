"""Hooks: der Aufhänger in den ersten 1–2 Sekunden eines Reels – gesprochen (Anfang von Zeile 1) und groß im Bild.

Regeln:
- Nur, was die Louco-Daten im Plan hergeben (günstigster Preis, Gratis-Events, Partys, Comedy, Tribute …).
  Keine erfundene Knappheit („fast ausverkauft“), keine Superlative ohne Beleg.
- Locker, kurz (Bildtext ≤ 28 Zeichen), passend zum Ton des Accounts (account.json → tone).
- Abwechslung: unter den passenden Hooks wird nach Kalenderwoche rotiert; datenbasierte Hooks haben Vorrang.
"""
import datetime as dt
from . import config as C


def facts(items, start):
    """Belegbare Fakten aus den Louco-Events des Plans."""
    prices = [it["price_eur"] for it in items if it.get("price_eur") not in (None, 0)]
    text = " ".join(f"{it['name']} {it.get('kind', '')} {it.get('tag', '')}".lower() for it in items)
    return dict(
        n=len(items),
        free=sum(1 for it in items if it.get("price") == "Eintritt frei"),
        cheapest=int(min(prices)) if prices and min(prices) == int(min(prices)) else (min(prices) if prices else None),
        party=any(k in text for k in ("party", "clubnacht", " dj", "rave", "bash", "ballroom", "aftershow")),
        comedy=any(k in text for k in ("comedy", "impro", "kabarett")),
        nostalgia=any(k in text for k in ("tribute", "90er", "2000er", "00er", "jahre ", "jubiläum", "revival")),
        sport=any(k in text for k in ("eishockey", "fußball", "basketball", " vs. ")),
        monat=C.MONTHS[start.month - 1],
    )


def _eur(v):
    return (f"{v:.2f}".replace(".", ",") if isinstance(v, float) and v != int(v) else str(int(v)))


# (Bedingung, gesprochen, Bildtext) – {n}, {p}, {monat} werden gefüllt. Reihenfolge = Vorrang innerhalb der Datenhooks.
LIB = {
    "events.frankfurt": {
        "data": [
            (lambda f: f["free"] >= 2, "Ein paar davon kosten sogar nichts.", "Einiges sogar gratis"),
            (lambda f: f["party"], "Und ja, es wird getanzt.", "Es wird getanzt"),
        ],
        "woche": [("Diese Woche noch nichts vor?", "Noch nichts vor?"), ("Was geht diese Woche in Frankfurt?", "Was geht diese Woche?")],
        "wochenende": [("Noch keine Pläne fürs Wochenende?", "Noch keine Pläne?"), ("Was geht dieses Wochenende in Frankfurt?", "Was geht am Wochenende?")],
        "monat": [("Kalender auf, der {monat} wird gut.", "Kalender auf!"), ("Das ist los im {monat}.", "Das ist los im {monat}")],
        "heute": [("Heute Abend noch nichts vor?", "Heute noch nichts vor?"), ("Was geht heute in Frankfurt?", "Was geht heute?")],
        "morgen": [("Morgen schon was vor?", "Morgen schon was vor?"), ("Was geht morgen in Frankfurt?", "Was geht morgen?")],
    },
    "069studentlife": {
        "data": [
            (lambda f: f["free"] >= 1, "Gratis rausgehen? Geht.", "GRATIS? GEHT."),
            (lambda f: f["cheapest"] is not None and f["cheapest"] <= 8, "Ein Abend ab {p} Euro? Geht.", "AB {p} €? GEHT."),
        ],
        "woche": [("Konto leer, aber Bock auf raus?", "KONTO LEER?"), ("Die Woche wird besser als die Vorlesung.", "BESSER ALS DIE VORLESUNG")],
        "wochenende": [("Wochenende, aber das Konto ist leer?", "KONTO LEER?"), ("Wochenende ohne Pleite?", "OHNE PLEITE")],
        "monat": [("Mehr als nur Vorlesungen.", "MEHR ALS VORLESUNGEN"), ("Campus kann auch Spaß.", "CAMPUS KANN SPASS")],
        "studipartys": [("Lernen kann warten.", "LERNEN KANN WARTEN"), ("Die Bib hat zu, die Clubs nicht.", "BIB ZU, CLUBS OFFEN")],
        "heute": [("Heute noch nichts vor? Und das Konto ist leer?", "HEUTE NOCH NIX VOR?"), ("Heute raus, morgen Vorlesung.", "HEUTE RAUS")],
        "morgen": [("Morgen schon was vor?", "MORGEN SCHON WAS VOR?"), ("Plan für morgen, ohne Pleite.", "PLAN FÜR MORGEN")],
    },
    "frankfurtforgirls": {
        "data": [
            (lambda f: f["party"], "Lust zu tanzen?", "Lust zu tanzen?"),
            (lambda f: f["comedy"], "Lust auf einen Abend, an dem ihr nur lacht?", "Ein Abend voller Lachen"),
            (lambda f: f["free"] >= 1, "Schöne Pläne, einer davon sogar gratis.", "einer sogar gratis"),
        ],
        "wochenende": [("Noch keine Pläne fürs Wochenende?", "noch keine Pläne?"), ("Wochenende, und ihr wisst noch nicht wohin?", "noch nicht wohin?")],
        "monat": [("Kalender auf, das wird ein schöner {monat}.", "Kalender auf."), ("Noch nichts im Kalender?", "noch nichts geplant?")],
        "girlsnight": [("Mädelsabend, aber kein Plan?", "kein Plan?"), ("Diese Woche ist Girls Night.", "Girls Night?")],
        "woche": [("Diese Woche schon was mit den Mädels geplant?", "schon was geplant?"), ("Eure Woche in Frankfurt.", "eure Woche")],
        "heute": [("Heute Abend noch nichts vor?", "heute noch nichts vor?"), ("Was machen wir heute?", "was machen wir heute?")],
        "morgen": [("Morgen schon was vor?", "morgen schon was vor?"), ("Was machen wir morgen?", "was machen wir morgen?")],
    },
    "069millenials": {
        "data": [
            (lambda f: f["nostalgia"], "Die Hits von damals, live.", "die hits von damals, live"),
            (lambda f: f["comedy"], "Lachen statt Couch.", "lachen statt couch"),
        ],
        "woche": [("Montag ist trotzdem Montag. Aber die Woche wird gut.", "montag ist trotzdem montag"), ("Die Couch kann warten.", "die couch kann warten")],
        "wochenende": [("Freitag ist schon verplant.", "freitag ist schon verplant"), ("Couch oder raus? Raus.", "couch oder raus?")],
        "monat": [("Der {monat} kann was.", "der {monat} kann was"), ("Noch nichts im Kalender?", "noch nichts im kalender?")],
        "feierabend": [("Nach der Arbeit noch raus?", "nach der arbeit noch raus?"), ("Feierabend heißt nicht Sofa.", "feierabend ≠ sofa")],
        "heute": [("Heute nach der Arbeit noch raus?", "heute noch raus?"), ("Heute nicht auf die Couch.", "heute nicht couch")],
        "morgen": [("Morgen schon was vor?", "morgen schon was vor?"), ("Für morgen schon mal planen.", "morgen schon verplant")],
    },
}


def pick(acc, fmt, items, start):
    """Gibt {"spoken", "screen", "id"} zurück."""
    start = dt.date.fromisoformat(start) if isinstance(start, str) else start
    lib = LIB.get(acc, {}); f = facts(items, start)
    ctx = dict(n=f["n"], p=_eur(f["cheapest"]) if f["cheapest"] is not None else "", monat=f["monat"])
    data = [(s, b) for cond, s, b in lib.get("data", []) if cond(f)]
    base = lib.get(fmt, [])
    week = start.isocalendar()[1]
    # Datenhook in jeder zweiten Woche (wenn vorhanden), sonst Rotation der Format-Hooks
    if not base and not data:
        return {"spoken": "", "screen": "", "id": "none"}
    fs, fb = base[week % len(base)] if base else ("", "")
    if data and (week % 2 == 0 or not base):
        ds, db = data[(week // 2) % len(data)]
        # events.frankfurt: Datenhook ergänzt die Frage („Noch nichts vor? Einiges sogar gratis.“)
        s, b, kind = ((f"{fs} {ds}".strip(), db, "data") if acc == "events.frankfurt" else (ds, db, "data"))
    else:
        s, b, kind = fs, fb, "format"
    return {"spoken": s.format(**ctx), "screen": b.format(**ctx), "id": f"{kind}:{b}"}
