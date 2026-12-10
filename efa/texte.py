"""Sprechtexte (lines.txt) und Captions je Account. events.frankfurt nutzt weiter die Texte aus run.py.

Ton (account.json → tone): locker, nur leichte Kommentare, nichts Zwanghaftes.
Alle Events kommen aus plan.json (= Louco). Hier werden nie Events ergänzt.
"""
import datetime as dt, re
from . import config as C

EMOJI = {"Konzerte & Festivals": "🎤", "Rock & Pop": "🎸", "Alternative & Indie Rock": "🎸", "Hip-Hop & R&B": "🎧", "House & Electronic": "🪩",
         "Comedy-Shows": "😂", "Kabarett": "😂", "Theater": "🎭", "Musicals": "🎭", "Ballett & Tanz": "🩰", "Kultur & Shows": "🎭",
         "Talks, Lesungen & Podcasts": "📚", "Sport": "🏟️", "Freizeitaktivitäten": "✨", "Party": "🪩", "Jazz & Blues": "🎷"}


def _d(s): return dt.date.fromisoformat(s)


KINDS = [  # (Stichwörter in Titel/Beschreibung/Kategorien, lesbare Art) – erste Übereinstimmung gilt
    (("weihnachtsmarkt",), "Weihnachtsmarkt"), (("eishockey", "löwen frankfurt", "puck"), "Eishockey"),
    (("fußball", "fsv frankfurt", "eintracht frankfurt -"), "Fußball"), (("basketball", "skyliners"), "Basketball"),
    (("poetry slam", "song slam", " slam"), "Slam"), (("lesung", " liest", "buchpremiere", "buchpräsentation"), "Lesung"),
    (("podcast",), "Podcast live"), (("impro",), "Impro"), (("stand-up", "comedy"), "Comedy"), (("kabarett",), "Kabarett"),
    (("musical",), "Musical"), (("ballett", "tanz"), "Tanz"), (("theater", "komödie", "schauspiel"), "Theater"),
    (("ladies night", "girls night", "mädelsabend"), "Ladies Night"),
    (("party", "clubnacht", " dj", "rave", "bash", "ballroom", "aftershow"), "Party"),
    (("karaoke",), "Karaoke"), (("tribute",), "Tribute-Konzert"), (("jazz",), "Jazz"),
    (("konzert", "tour", "live", "band", "rock", "pop", "hip-hop", "indie", "percussion"), "Konzert"),
]
GENERIC = {"Aktivitäten (Indoor & Outdoor)", "Freizeitaktivitäten", "Weitere Veranstaltungen", "Sonstiger Sport",
           "Sonstige Konzerte & Festivals", "Kultur & Shows", "Konzerte & Festivals", ""}


def kind(text, tag):
    """Lesbare Art des Events für Karten/Captions (aus Louco-Titel, -Beschreibung und -Kategorien)."""
    if tag not in GENERIC:
        return tag
    t = " " + (text or "").lower()
    for keys, k in KINDS:
        if any(w in t for w in keys):
            return k
    return "Event"


def price_short(price):
    """'ab 6 €' → '6 €' (Studi-Sticker), 'Eintritt frei' → 'gratis'."""
    if not price: return ""
    if price == "Eintritt frei": return "gratis"
    return price


def price_spoken(price):
    """'ab 17,50 €' → 'ab 17 Euro 50', 'ab 6 €' → 'ab 6 Euro'."""
    import re
    if not price: return ""
    if price == "Eintritt frei": return "Eintritt frei"
    m = re.search(r"(ab )?(\d+)(?:,(\d+))?", price)
    if not m: return ""
    return f"{m.group(1) or ''}{m.group(2)} Euro" + (f" {m.group(3)}" if m.group(3) else "")


def rng(start, end):
    s, e = _d(start), _d(end)
    if s.month == e.month: return f"{s.day}.–{e.day}. {C.MONTHS[e.month - 1]}"
    return f"{s.day}. {C.MONTHS[s.month - 1]} – {e.day}. {C.MONTHS[e.month - 1]}"


def card_line(it, extra=""):
    return f"{it['spoken_when']}: {it['spoken_t']}. {it['spoken_v']}.{(' ' + extra) if extra else ''}"


INTRO = {
    "069studentlife": {
        "woche": "Deine Woche mit Studi-Budget. Alles für unter zwanzig Euro.",
        "wochenende": "Dein Wochenende mit Studi-Budget.",
        "monat": "Studi-Events im {monat}.",
        "studipartys": "Die Studipartys der Woche.",
        "heute": "Heute mit Studi-Budget. {n} Ideen für {tag}.",
        "morgen": "Morgen mit Studi-Budget. {n} Ideen für {tag}.",
    },
    "frankfurtforgirls": {
        "wochenende": "Dein Wochenende in Frankfurt. {n} Pläne, die sich lohnen.",
        "monat": "Die schönsten Abende im {monat}.",
        "girlsnight": "Hier sind {n} Ideen für diese Woche.",
        "woche": "Deine Woche in Frankfurt. {n} schöne Pläne.",
        "heute": "Heute in Frankfurt. {n} Ideen für {tag}.",
        "morgen": "Morgen in Frankfurt. {n} Ideen für {tag}.",
    },
    "069millenials": {
        "woche": "Die Woche in Frankfurt: {n} Abende.",
        "wochenende": "Das Wochenende in Frankfurt.",
        "monat": "Der {monat} in Frankfurt, in {n} Nächten.",
        "feierabend": "{n} Ideen für nach der Arbeit.",
        "heute": "Heute in Frankfurt: {n} Ideen für {tag}.",
        "morgen": "Morgen in Frankfurt: {n} Ideen für {tag}.",
    },
}
OUTRO = {
    "069studentlife": "Welches nimmst du mit? Schreib's in die Kommentare. Tickets gibt's über den Link in der Bio.",
    "frankfurtforgirls": "Mit wem gehst du hin? Markier deine Mädels. Tickets findet ihr über den Link in der Bio.",
    "069millenials": "Wer kommt mit? Markier deine Freunde. Tickets über den Link in der Bio.",
}
HEAD = {
    "069studentlife": {
        "woche": "Deine Woche mit Studi-Budget 🎓💸\n{rng} in Frankfurt, alles unter 20 €:",
        "wochenende": "Wochenende mit Studi-Budget 🎓💸\n{rng} in Frankfurt:",
        "monat": "Studi-Events im {monat} 🎓\nCampus, Uni und alles drumherum:",
        "studipartys": "Die Studipartys der Woche 🪩\n{rng}:",
        "heute": "Heute mit Studi-Budget 🎓\n{tag}, {datum} in Frankfurt:",
        "morgen": "Morgen mit Studi-Budget 🎓\n{tag}, {datum} in Frankfurt:",
    },
    "frankfurtforgirls": {
        "wochenende": "Dein Wochenende in Frankfurt ✨\n{rng} · {n} Pläne:",
        "monat": "Die schönsten Abende im {monat} 🤍",
        "girlsnight": "Girls Night diese Woche 💌\n{rng}:",
        "woche": "Deine Woche in Frankfurt ✨\n{rng} · {n} Pläne:",
        "heute": "Heute in Frankfurt ✨\n{tag}, {datum} · {n} Ideen:",
        "morgen": "Morgen in Frankfurt ✨\n{tag}, {datum} · {n} Ideen:",
    },
    "069millenials": {
        "woche": "Die Woche in Frankfurt 📸\n{rng} · {n} Abende, null Ausreden:",
        "wochenende": "Wochenende in Frankfurt 📸\n{rng} – Freitag ist schon verplant:",
        "monat": "Der {monat} in Frankfurt 📸 {n} Nächte:",
        "feierabend": "Feierabend, und dann? 📸\nIdeen für nach der Arbeit, {rng}:",
        "heute": "Heute in Frankfurt 📸\n{tag}, {datum} · {n} Ideen:",
        "morgen": "Morgen in Frankfurt 📸\n{tag}, {datum} · {n} Ideen:",
    },
}
FOOT = {
    "069studentlife": "Welches nimmst du mit? Schreib's in die Kommentare 👇",
    "frankfurtforgirls": "Mit wem gehst du hin? Markier deine Mädels 💌",
    "069millenials": "Wer kommt mit? Markier deine Freunde 👇",
}


def lines(acc, fmt, items, start, end, hook=None):
    ctx = dict(n=len(items), monat=C.MONTHS[_d(start).month - 1], tag=C.WEEKDAYS_LONG[_d(start).weekday()], datum=f"{_d(start).day}. {C.MONTHS[_d(start).month - 1]}")
    hook = hook or {}
    out = [hook["spoken"] if hook.get("full") else (hook.get("spoken", "") + " " + INTRO[acc][fmt].format(**ctx)).strip()]
    for it in items:
        extra = price_spoken(it.get("price")) + "." if acc == "069studentlife" and it.get("price") else ""
        out.append(card_line(it, extra))
    out.append(OUTRO[acc])
    return out


def caption(acc, p):
    items, fmt = p["events"], p["format"]
    ctx = dict(n=len(items), monat=C.MONTHS[_d(p["start"]).month - 1], rng=rng(p["start"], p["end"]), tag=C.WEEKDAYS_LONG[_d(p["start"]).weekday()], datum=f"{_d(p["start"]).day}. {C.MONTHS[_d(p["start"]).month - 1]}")
    rows = []
    for it in items:
        em = EMOJI.get(it["tag"], EMOJI.get(it["main"], "✨"))
        pr = f" · {price_short(it.get('price'))}" if acc == "069studentlife" and it.get("price") else ""
        rows.append(f"{em} {it['when']}{(' ' + it['time']) if it.get('time') and not it['multi'] else ''} · {it['title']} · {it['venue']}{pr}")
    tags = f"{C.HASHTAGS} {C.HASHTAGS_FORMAT.get(fmt, '')}".strip()
    first = (p.get("hook") or {}).get("spoken")
    if first and (p.get("hook") or {}).get("full"):      # Pool-Hook: nur der erste Satz als Caption-Aufhänger
        first = first[:first.index("?") + 1] if "?" in first else re.split(r"(?<=[!.])\s", first)[0]
    return (f"{first}\n" if first else "") + f"{HEAD[acc][fmt].format(**ctx)}\n\n" + "\n".join(rows) + f"\n\n{FOOT[acc]}\n\n{tags}\n"
