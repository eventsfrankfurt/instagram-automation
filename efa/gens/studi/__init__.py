"""069studentlife – Reel im Papercut-Stil aus plan.json (nur Louco-Events).

Hook: großes Polaroid (Foto ≥ 50 % der Fläche), Erpresserbrief-Titel, roter Streifen, Tage-Streifen.
Karten: Tag + Uhrzeit, Foto mit Klebeband, gelber Preis-Sticker, Titel, Sticker passend zur Kategorie.
"""
import datetime as dt, pathlib
from .. import common, hookfx
from . import engine as E
from ... import config as C, texte

WORD = {"woche": "WOCHE", "wochenende": "WOCHENENDE", "studipartys": "PARTYS", "heute": "HEUTE", "morgen": "MORGEN"}
STRIP = {"woche": "MIT STUDI-BUDGET", "wochenende": "MIT STUDI-BUDGET", "monat": "NUR STUDI-EVENTS", "studipartys": "DER WOCHE", "heute": "MIT STUDI-BUDGET", "morgen": "MIT STUDI-BUDGET"}
DAYS_LONG = ["MONTAG", "DIENSTAG", "MITTWOCH", "DONNERSTAG", "FREITAG", "SAMSTAG", "SONNTAG"]
DAYS = ["MO", "DI", "MI", "DO", "FR", "SA", "SO"]
MON = ["JAN", "FEB", "MÄR", "APR", "MAI", "JUN", "JUL", "AUG", "SEP", "OKT", "NOV", "DEZ"]

# Sticker je Kategorie/Stichwort (nur eigene Bögen, keine Marken)
STICKERS = [
    (("weihnachtsmarkt", "glühwein"), ["gluehwein", "lebkuchenherz"]),
    (("eishockey", "löwen", "puck"), ["puck", "schal"]),
    (("fußball", "fsv", "eintracht"), ["fussball", "schal"]),
    (("basketball", "skyliners"), ["pokal", "schal"]),
    (("lesung", "liest", "buch", "talk", "podcast", "slam"), ["books", "pen"]),
    (("comedy", "kabarett", "impro"), ["masken", "popcorn"]),
    (("theater", "musical", "ballett", "tanz"), ["vorhang", "masken"]),
    (("party", "dj", "club", "techno", "house", "hip-hop", "r&b", "electronic", "bash", "ballroom"), ["plattenspieler", "partyhut"]),
    (("konzert", "rock", "pop", "indie", "live", "band", "jazz", "percussion"), ["gitarre", "vinyl2"]),
    (("film", "kino"), ["klappe", "popcorn"]),
]


def stickers_for(it):
    text = f"{it['name']} {it.get('kind', '')} {it.get('tag', '')} {it.get('main', '')}".lower()
    for keys, st in STICKERS:
        if any(k in text for k in keys):
            return st
    return ["stern", "sunglasses"]


def spec(p):
    fmt, s, e = p["format"], dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    word = WORD.get(fmt) or C.MONTHS[s.month - 1].upper()
    if fmt == "monat":
        stamp, days = "UNI · CAMPUS · ASTA", []
    elif fmt in ("heute", "morgen"):
        stamp, days = f"{DAYS_LONG[s.weekday()]} · {s.day}. {MON[s.month - 1]} · FRANKFURT", [DAYS[s.weekday()]]
    elif fmt == "wochenende":
        stamp, days = f"{s.day}.–{e.day}. {MON[e.month - 1]} · FRANKFURT", ["FR", "SA", "SO"]
    else:
        stamp, days = f"KW {s.isocalendar()[1]} · {s.day}.–{e.day}. {MON[e.month - 1]}", DAYS
    events = []
    for it in p["events"]:
        d = dt.date.fromisoformat(it["date"])
        day = it["when"].upper() if it["multi"] else DAYS_LONG[d.weekday()]
        events.append(dict(day=day, time=("" if it["multi"] else ("ab " if it["time"] < "18:00" else "") + it["time"]) if it.get("time") else "",
                           title=it["title"], sub=(it["venue"] if it.get("kind") == "Event" else f"{it.get('kind') or it['tag']} · {it['venue']}"), price=texte.price_short(it.get("price")) or "Tickets",
                           photo=it["photo"], credit=it["credit"], stickers=stickers_for(it)))
    active = sorted({DAYS[dt.date.fromisoformat(it["date"]).weekday()] for it in p["events"] if not it["multi"]}, key=DAYS.index)
    hero = next((k for k, it in enumerate(p["events"]) if it["photo"] == p["thumb"]["photo"]), 0)
    hook = (p.get("hook") or {}).get("screen") or STRIP[fmt]
    return dict(word=word, word_size=120 if len(word) <= 6 else (100 if len(word) <= 8 else 80), strip=hook.upper(), strip_early=bool(p.get("hook")), stamp=stamp, stamp_x=300,
                days=days, active=active, cover_event=hero, events=events)


def build(p, scenes):
    sp = spec(p); g = E.Gen(7); H = E.H
    s0, d0 = scenes[0][1], scenes[0][2]
    fx = hookfx.scene("069studentlife", p, s0, d0, '<div class="scene" id="hook">',
                      E.daystrip(sp["days"], sp["active"], (E.W - len(sp["days"]) * 112) // 2 + 8, 120, s0 + .1, False) if sp["days"] else "")
    body = [fx or E.hook_scene(g, sp, s0, d0, False, H)]
    for i, ev in enumerate(sp["events"]):
        body.append(E.card_scene(g, sp, i, ev, scenes[i + 1][1], scenes[i + 1][2], False, H))
    body.append(E.outro_scene(g, sp, scenes[-1][1], scenes[-1][2], False, H))
    html = E.page("\n".join(body), H, scenes)
    hook_d = scenes[0][2]
    sfx = [(.9 + k * .12, "pop_2", .3) for k in range(4)]
    sfx += [(.05, "paper_1", .9), (.6, "paper_2", .8), (1.0, "pop_1", .6), (hook_d - .3, "whoosh_1", .35)]
    for i in range(len(sp["events"])):
        s, d = scenes[i + 1][1], scenes[i + 1][2]
        sfx += [(s, "paper_1" if i % 2 else "paper_2", .9), (s + .75, "pop_1", .55), (s + .55, "pop_2", .3), (s + .73, "pop_2", .3), (s + d - .3, "whoosh_1", .35)]
    s = scenes[-1][1]; sfx += [(s + .05, "paper_1", .9), (s + .5, "paper_2", .8), (s + 1.1, "whoosh_3", .4), (s + 1.6, "pop_1", .6)]
    return html, sorted(sfx)


def render(p, voice_files, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes, total = common.timeline(voice_files, hook_min=3.4, card_min=3.3, outro_min=3.6, outro_tail=1.6)
    html, sfx = build(p, scenes)
    (out / "work" / "reel.html").write_text(html, encoding="utf8")
    return common.finish(out / "work" / "reel.html", scenes, total, sfx, voice_files, out, thumb_at=scenes[0][2] - 0.4)


def thumb(p, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes = [["hook", 0, 3.4]] + [[f"e{i}", 3.4 + i * 3.3, 3.3] for i in range(len(p["events"]))]
    scenes.append(["outro", scenes[-1][1] + 3.3, 3.6])
    html, _ = build(p, scenes)
    (out / "work" / "thumb.html").write_text(html, encoding="utf8")
    common.shoot(out / "work" / "thumb.html", 0, None, 3.0, out / "thumb_reel.png")
