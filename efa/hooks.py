"""Hooks: der Aufhänger in den ersten 1–2 Sekunden eines Reels – gesprochen (Anfang von Zeile 1) und groß im Bild.

Regeln:
- Nur, was die Louco-Daten im Plan hergeben (günstigster Preis, Gratis-Events, Partys, Comedy, Tribute …).
  Keine erfundene Knappheit („fast ausverkauft“), keine Superlative ohne Beleg.
- Locker, kurz (Bildtext ≤ 28 Zeichen), passend zum Ton des Accounts (account.json → tone).
- Abwechslung: unter den passenden Hooks wird nach Kalenderwoche rotiert; datenbasierte Hooks haben Vorrang.
"""
import datetime as dt, random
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


def abends(items):
    """True, wenn alle Events abends sind (ab 17 Uhr, nicht ganztags/mehrtägig) – nur dann „Abend“ sagen, sonst „Tag“."""
    def late(it):
        try: return int(str(it.get("time", "")).split(":")[0]) >= 17
        except ValueError: return False
    return bool(items) and all(late(it) and it.get("when") != "ganztags" and not it.get("multi") for it in items)


def _ohne_abend(s):
    """„Abend“ raus, wenn nicht alle Events abends sind (Carl, 10.12.2026)."""
    for a, b in (("Heute Abend ", "Heute "), ("heute Abend", "heute"), ("Morgen Abend ", "Morgen "), ("morgen Abend", "morgen"),
                 ("für den Abend", "für den Tag"), ("euren Abend", "euren Tag"), ("deinen Abend", "deinen Tag")):
        s = s.replace(a, b)
    return s


# Kategorien für „X oder Y?“ – nur, was wirklich im Plan ist; Reihenfolge = Vorrang
KAT = [("Comedy", ("comedy", "kabarett", "impro")), ("Konzert", ("konzert",)), ("Party", ("party", "clubnacht", " dj", "rave")),
       ("Musical", ("musical",)), ("Theater", ("theater",)), ("Eishockey", ("eishockey",)), ("Fußball", ("fußball",)),
       ("Basketball", ("basketball",)), ("Weihnachtsmarkt", ("weihnachtsmarkt",)), ("Kino", ("kino", "film"))]


def _kats(items):
    text = " ".join(f" {it.get('name', '')} {it.get('kind', '')} {it.get('tag', '')} {it.get('main', '')}".lower() for it in items)
    return [k for k, keys in KAT if any(x in text for x in keys)]


# Hook-Pool (Carl, Canvas „Reel-Stile“, 10.12.2026): zufällig für heute/morgen/woche/wochenende, alle 4 Accounts ähnlich.
# Ganzer erster Satz inkl. Überleitung („Hier kommen {n} Ideen.“) – run.py/texte.py hängen dann nichts mehr an.
# Platzhalter: {n} Anzahl Events, {Wann}/{wann} heute/morgen/diese Woche/am Wochenende, {abend} " Abend" nur wenn alle
# Events abends sind (sonst leer), {fuer} für heute/…/fürs Wochenende, {euren}/{deinen} Abend|Tag|Woche|Wochenende,
# {k1}/{k2} zwei Kategorien, die wirklich im Plan sind.
# (id, Bedingung, gesprochen, Bildtext ≤ 28 Zeichen). id "lib" = bisheriger Hook aus LIB (+ Intro-Satz aus texte.py).
LIB_HOOK = ("lib", None, None, None)
POOL = {
    "events.frankfurt": [
        ("hook1", None, "{Wann}{abend} noch nichts vor? Hier sind {n} Ideen {fuer}.", "{Wann} noch nichts vor?"),
        ("hook2", None, "Was geht {wann} in Frankfurt? Hier sind {n} Ideen.", "Was geht {wann}?"),
        ("hook5", None, "Noch nichts vor? Hier kommen {n} Ideen {fuer}.", "Noch nichts vor?"),
        ("teaser1", lambda f: f["teaser"], "Das sind {n} Events in Frankfurt. Die letzten beiden solltest du auf keinen Fall verpassen.", "{n} Events in Frankfurt"),
        ("teaser3", None, "{Wann}{abend} nichts vor? Hier kommen {n} Ideen.", "{Wann} nichts vor?"),
        ("teaser4", None, "Ihr habt {fuer} noch keinen Plan? Hier kommen {n} Ideen.", "Noch keinen Plan?"),
        ("teaser5", lambda f: len(f["kats"]) >= 2, "{k1} oder {k2}? Hier kommen {n} Events {fuer} in Frankfurt.", "{k1} oder {k2}?"),
        ("hart1", None, "Stopp! {Wann}{abend} schon was vor? Hier sind {n} Ideen für {euren} in Frankfurt.", "Stopp! Schon was vor?"),
        ("hart2", None, "Och, in Frankfurt geht wirklich gar nichts. Falsch! Hier sind {n} Events {fuer}.", "Nichts los? Falsch!"),
        ("hart4", None, "Ihr sucht noch nach einem Plan {fuer}? Hier sind {n} Ideen für {euren} in Frankfurt.", "Noch keinen Plan?"),
        ("hart5", None, "Schick das an die Person, die {fuer} noch keinen Plan hat. {n} Ideen {fuer} in Frankfurt.", "Schick das weiter!"),
    ],
    "frankfurtforgirls": [
        LIB_HOOK,
        ("teaser1", None, "Das sind {n} Pläne {fuer} in Frankfurt. Einer davon ist bestimmt eurer.", "{n} Pläne für euch"),
        ("teaser3", None, "{Wann}{abend} noch nichts vor? Hier kommen {n} schöne Pläne für euch.", "{wann} noch nichts vor?"),
        ("teaser4", None, "Ihr habt {fuer} noch keinen Plan? Hier kommen {n} Ideen für euch.", "noch keinen Plan?"),
        ("teaser5", lambda f: len(f["kats"]) >= 2, "{k1} oder {k2}? Hier kommen {n} Pläne {fuer} in Frankfurt.", "{k1} oder {k2}?"),
        ("hart1", None, "Stopp! {Wann}{abend} schon was vor? Hier sind {n} Ideen für {euren} in Frankfurt.", "stopp. schon was vor?"),
        ("hart2", None, "Och, in Frankfurt ist nichts los? Falsch! Hier sind {n} Pläne {fuer}.", "nichts los? falsch."),
        ("hart4", None, "Ihr sucht noch nach einem Plan {fuer}? Hier sind {n} Ideen für {euren} in Frankfurt.", "noch auf der Suche?"),
        ("hart5", None, "Schick das an die Freundin, die {fuer} noch keinen Plan hat. {n} Ideen {fuer} in Frankfurt.", "schick das deiner Freundin"),
    ],
    "069studentlife": [
        LIB_HOOK,
        ("teaser1", None, "Das sind {n} Events {fuer} in Frankfurt. Eins passt bestimmt zu dir.", "{n} EVENTS FÜR DICH"),
        ("teaser3", None, "{Wann}{abend} nix vor? Hier kommen {n} Ideen.", "{Wann} nix vor?"),
        ("teaser4", None, "Du hast {fuer} noch keinen Plan? Hier kommen {n} Ideen.", "NOCH KEIN PLAN?"),
        ("teaser5", lambda f: len(f["kats"]) >= 2, "{k1} oder {k2}? Hier kommen {n} Events {fuer} in Frankfurt.", "{k1} oder {k2}?"),
        ("hart1", None, "Stopp! {Wann}{abend} schon was vor? Hier sind {n} Ideen für {deinen} in Frankfurt.", "STOPP! SCHON WAS VOR?"),
        ("hart2", None, "Och, in Frankfurt ist nix los? Falsch! Hier sind {n} Events {fuer}.", "NIX LOS? FALSCH!"),
        ("hart4", None, "Du suchst noch nach einem Plan {fuer}? Hier sind {n} Ideen für {deinen} in Frankfurt.", "NOCH AUF DER SUCHE?"),
        ("hart5", None, "Schick das an die Person aus deinem Kurs, die {fuer} noch keinen Plan hat. {n} Ideen {fuer} in Frankfurt.", "SCHICK DAS DEINEM KURS"),
    ],
    "069millenials": [
        LIB_HOOK,
        ("teaser1", None, "Das sind {n} Events {fuer} in Frankfurt. Eins davon ist deins.", "eins davon ist deins"),
        ("teaser3", None, "{Wann}{abend} nichts vor? Hier kommen {n} Ideen. Die Couch ist keine davon.", "{wann} nichts vor?"),
        ("teaser4", None, "Noch keinen Plan {fuer}? Hier kommen {n} Ideen.", "noch kein plan?"),
        ("teaser5", lambda f: len(f["kats"]) >= 2, "{k1} oder {k2}? Ehrlich gesagt: beides. Hier kommen {n} Ideen {fuer}.", "{k1} oder {k2}?"),
        ("hart1", None, "Stopp! {Wann}{abend} schon was vor? Hier sind {n} Ideen für {deinen} in Frankfurt.", "stopp. schon was vor?"),
        ("hart2", None, "In Frankfurt ist nichts los? Falsch. Hier sind {n} Events {fuer}.", "nichts los? falsch."),
        ("hart4", None, "Du suchst noch einen Plan {fuer}? Hier sind {n} Ideen. Die Couch ist nicht dabei.", "noch auf der suche?"),
        ("hart5", None, "Schick das an die Person, die {fuer} noch keinen Plan hat. {n} Ideen {fuer} in Frankfurt.", "schick das weiter"),
    ],
}
POOL_FORMATS = ("heute", "morgen", "woche", "wochenende")
EFA_POOL = POOL["events.frankfurt"]


def _ctx(fmt, items, teaser):
    ab = fmt in ("heute", "morgen") and abends(items)
    wann = {"heute": "heute", "morgen": "morgen", "woche": "diese Woche", "wochenende": "am Wochenende"}[fmt]
    fuer = {"heute": "für heute", "morgen": "für morgen", "woche": "für diese Woche", "wochenende": "fürs Wochenende"}[fmt]
    euren = {"woche": "eure Woche", "wochenende": "euer Wochenende"}.get(fmt, "euren Abend" if ab else "euren Tag")
    deinen = {"woche": "deine Woche", "wochenende": "dein Wochenende"}.get(fmt, "deinen Abend" if ab else "deinen Tag")
    k = _kats(items) + ["", ""]
    return dict(n=len(items), wann=wann, Wann=wann[0].upper() + wann[1:], abend=" Abend" if ab else "", fuer=fuer, euren=euren, deinen=deinen,
                k1=k[0], k2=k[1], teaser=teaser, kats=_kats(items))


def pick(acc, fmt, items, start, teaser=False):
    """Gibt {"spoken", "screen", "id", "full"} zurück. full=True: spoken ist schon der ganze erste Satz (ohne Überleitung)."""
    start = dt.date.fromisoformat(start) if isinstance(start, str) else start
    if acc in POOL and fmt in POOL_FORMATS:
        f = _ctx(fmt, items, teaser)
        pool = [(i, s, b) for i, cond, s, b in POOL[acc] if cond is None or cond(f)]
        i, s, b = random.choice(pool)
        if i != "lib":
            b = b.format(**f)
            ctx = {x: f[x] for x in ("n", "wann", "fuer", "k1", "k2")}
            return {"spoken": s.format(**f), "screen": b if len(b) <= 28 else ("Noch nichts vor?" if b[:1].isupper() else "noch nichts vor?"),
                    "id": f"pool:{i}", "full": True, "ctx": ctx}
    h = _pick_lib(acc, fmt, items, start)
    if fmt in ("heute", "morgen") and not abends(items):
        h["spoken"], h["screen"] = _ohne_abend(h["spoken"]), _ohne_abend(h["screen"])
    return h


def _pick_lib(acc, fmt, items, start):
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
