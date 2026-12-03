"""events.frankfurt – Content-Pipeline.

  python -m efa.run plan   --format woche|wochenende|monat --date YYYY-MM-DD --out DIR
  (plan.json / lines.txt / captions prüfen und bei Bedarf anpassen)
  python -m efa.run render --out DIR [--no-reel]
"""
import argparse, asyncio, datetime as dt, json, pathlib, shutil, zipfile
from . import config as C, louco, select as sel, design

EMOJI = {"Konzerte & Festivals": "🎤", "Kultur & Shows": "🎭", "Sport": "🏟️", "Freizeitaktivitäten": "✨", "Party": "🪩", "Comedy": "😂",
         "Weihnachtsmarkt": "🎄", "Eishockey": "🏒", "Fußball": "⚽", "Basketball": "🏀"}
PRONOUNCE = {"Jam El Mar": "Dschäm El Mar", "Fancy": "Fänsi", "HGich.T": "Hgich T", "Mousonturm": "Musonturm"}

def spoken(text):
    for k, v in PRONOUNCE.items(): text = text.replace(k, v)
    return text.replace("&", "und").replace(" x ", " mal ")

def plan(fmt, date, out):
    out = pathlib.Path(out); (out / "img").mkdir(parents=True, exist_ok=True)
    start, end = sel.period(fmt, date)
    events = louco.search(start.isoformat(), end.isoformat())
    picks, cands = sel.pick(events, fmt, start, end)
    teaser = fmt == "wochenende"
    if teaser and len(picks) >= 4:   # die zwei stärksten ans Ende = „Must See“
        top = sorted(picks, key=lambda x: -x["score"])[:2]
        picks = [p for p in picks if p not in top] + sorted(top, key=lambda x: x["score"])
    items = []
    for x in picks:
        photo = louco.real_photo(x["raw"], out / "img")
        if photo:
            credit = f"Location: {x['venue']}"
        else:
            photo = C.ASSETS / "stock" / C.STOCK.get(x["main"], C.STOCK["default"]); credit = "Symbolbild: Unsplash"
        info = " · ".join(p for p in [(x["time"] + " Uhr") if x["time"] and not (x["multi"] or x.get("ongoing")) else "", x["venue"], x["price"]] if p)
        items.append(dict(id=x["id"], name=x["name"], title=x["title"], tag=x["tag"], when=sel.when_label(x, fmt), info=info,
                          venue=x["venue"], photo=str(photo), credit=credit, real_photo=credit.startswith("Location"),
                          date=x["date"], multi=x["multi"] or bool(x.get("ongoing")), score=x["score"], share_url=x["share_url"],
                          main=x["main"], spoken=x["spoken"], spoken_when=sel.when_spoken(x, fmt)))
    n = len(items)
    # Titelbild-Daten
    real = [it for it in items if it["real_photo"]] or items
    hero = max(real, key=lambda it: it["score"])
    t = dict(fmt=fmt, photo=hero["photo"], credit=hero["venue"] or hero["title"])
    if fmt == "monat":
        t.update(month_name=C.MONTHS[start.month - 1], year=start.year, month=start.month,
                 marks=sorted({dt.date.fromisoformat(it["date"]).day for it in items if not it["multi"]}),
                 sub=f"{n} Highlights im {C.MONTHS[start.month - 1]}")
        intro_title, intro_pill = f"{C.MONTHS[start.month - 1]} in Frankfurt", f"{n} Highlights"
        first = f"{C.MONTHS[start.month - 1]} in Frankfurt! {n} Events, die du nicht verpassen darfst."
    elif fmt == "woche":
        days = [start + dt.timedelta(days=k) for k in range(7)]
        hot = sorted({(dt.date.fromisoformat(it["date"]) - start).days for it in items if not it["multi"]})
        t.update(kw=start.isocalendar()[1], days=[f"{C.WEEKDAYS[d.weekday()]} {d.day}" for d in days], hot=hot,
                 sub=f"{start.day}.{start.month}. – {end.day}.{end.month}. · {n} Tipps")
        intro_title, intro_pill = "Was geht diese Woche?", f"KW {t['kw']} · {start.day}.{start.month}. – {end.day}.{end.month}."
        first = f"Was geht diese Woche in Frankfurt? Hier sind {n} Tipps für deinen Wochenplan!"
    else:
        t.update(sub=f"{start.day}. – {end.day}. {C.MONTHS[end.month - 1]} · {n} Tipps")
        intro_title, intro_pill = "Was geht dieses Wochenende?", f"Fr {start.day}. – So {end.day}. {C.MONTHS[end.month - 1]}"
        first = "Was geht dieses Wochenende in Frankfurt? Die letzten beiden solltest du auf keinen Fall verpassen!"
    lines = [first]
    for i, it in enumerate(items):
        pre = "Und jetzt die zwei, die du nicht verpassen darfst. " if teaser and i == n - 2 else ("Und " if teaser and i == n - 1 else "")
        sw = it["spoken_when"]; sw = sw[0].lower() + sw[1:] if pre.startswith("Und ") and pre == "Und " else sw
        lines.append(f"{pre}{sw}: {spoken(it['spoken'])}. {spoken(it['venue'])}.")
    lines.append("Speicher dir das. Und folg events punkt frankfurt!")
    p = dict(format=fmt, start=start.isoformat(), end=end.isoformat(), teaser=teaser, thumb=t, intro_title=intro_title,
             intro_pill=intro_pill, events=items, candidates=[dict(id=c["id"], name=c["name"], date=c["date"], venue=c["venue"], score=c["score"]) for c in cands[:40]])
    (out / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf8")
    (out / "lines.txt").write_text("\n".join(lines), encoding="utf8")
    write_captions(p, out)
    print(f"Plan: {fmt} {start}–{end}, {n} Events, {sum(it['real_photo'] for it in items)} mit echtem Foto → {out}")
    return p

def write_captions(p, out):
    fmt, items = p["format"], p["events"]
    s, e = dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    head = {"monat": f"{C.MONTHS[s.month-1]} in Frankfurt 🗓️ {len(items)} Events, die du nicht verpassen solltest 👇",
            "woche": f"Was geht diese Woche in Frankfurt? 📅 {len(items)} Tipps für {s.day}.{s.month}. – {e.day}.{e.month}. 👇",
            "wochenende": f"Was geht am Wochenende in Frankfurt? 🍷🎶 Unsere {len(items)} Tipps für Fr {s.day}. bis So {e.day}. {C.MONTHS[e.month-1]} 👇"}[fmt]
    rows = []
    for i, it in enumerate(items):
        em = EMOJI.get(it["tag"], EMOJI.get(it["main"], "✨"))
        must = "MUST SEE · " if p["teaser"] and i >= len(items) - 2 else ""
        rows.append(f"{em} {must}{it['when']} · {it['title']}, {it['venue']}")
    tags = "#frankfurt #frankfurtammain #ffm #069 #eventsfrankfurt #ausgehenfrankfurt #frankfurtnightlife #mainhattan " + \
           {"monat": "#frankfurtevents", "woche": "#wochenplan", "wochenende": "#wochenendefrankfurt"}[fmt]
    body = "\n".join(rows)
    karussell = f"{head}\n\n{body}\n\nTickets & Infos direkt bei den Veranstaltern und Locations.\n\nSpeichern & Crew markieren 💬\n\n{tags}"
    reel_head = head if not p["teaser"] else "Was geht dieses Wochenende in Frankfurt? 👀 Die letzten beiden solltest du auf keinen Fall verpassen 🔥"
    reel = f"{reel_head}\n\n{body}\n\nWelches ist deins? Schreib's in die Kommentare 👇\n\n{tags}"
    (out / "caption_karussell.txt").write_text(karussell, encoding="utf8")
    (out / "caption_reel.txt").write_text(reel, encoding="utf8")

def enrich(out):
    """Stufe 2: nur für bestätigte Events. Holt alle Louco-Details und legt eine Recherche-Liste für Bilder/Infos an."""
    out = pathlib.Path(out); p = json.loads((out / "plan.json").read_text(encoding="utf8"))
    for it in p["events"]:
        d = louco.details(it["id"])
        media = []
        for slot, v in (d.get("placement_media") or {}).items():
            if isinstance(v, dict):
                for ratio, m in v.items():
                    if isinstance(m, dict) and m.get("source"): media.append(dict(slot=slot, ratio=ratio, url=m["source"]))
        it["louco"] = dict(
            share_url=d.get("share_url"), description=(d.get("description") or "")[:1500], information=(d.get("information") or "")[:800],
            line_up=d.get("line_up"), ticket_links=[t.get("url") for t in d.get("tickets", []) if t.get("url")] + [l.get("url") for l in (d.get("ticket_links") or []) if isinstance(l, dict) and l.get("url")],
            venue_website=(d.get("venue") or {}).get("website"), media=media,
            video_thumbnail=(d.get("video") or {}).get("thumbnail"))
        # Recherche-Aufgaben für den Lauf (Claude): Fakten prüfen, bessere Bilder suchen
        it["research"] = dict(status="offen", check=["Datum/Uhrzeit", "Preis", "Einlass/Ort"], image_candidates=[], notes="")
    p["stage"] = "angereichert"
    (out / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"Angereichert: {len(p['events'])} Events → {out / 'plan.json'}")

def render(out, with_reel=True, reuse_voice=False):
    out = pathlib.Path(out); p = json.loads((out / "plan.json").read_text(encoding="utf8"))
    items, t, n = p["events"], p["thumb"], len(p["events"])
    car = out / "karussell"; car.mkdir(exist_ok=True)
    pages = [(out / "thumb_karussell.png", design.thumb_carousel(t), 1350), (out / "thumb_reel.png", design.thumb_reel(t), 1920),
             (car / "01_cover.png", design.thumb_carousel(t), 1350)]
    for i, it in enumerate(items, 1):
        pages.append((car / f"{i+1:02d}_event.png", design.event_slide(i, n, it), 1350))
    pages.append((car / f"{n+2:02d}_outro.png", design.outro_slide(), 1350))
    asyncio.run(design.render_pages(pages))
    reel_info = None
    if with_reel:
        from . import voice, reel
        lines = (out / "lines.txt").read_text(encoding="utf8").splitlines()
        if reuse_voice and (out / "voice" / "voice_full.wav").exists():
            files, model = voice.split(lines, out / "voice" / "voice_full.wav", out / "voice"), "wiederverwendet"
        else:
            files, model = voice.synthesize(lines, out / "voice")
        reel_info = reel.render(items, files, out / "reel.mp4", out / "work", p["format"], p["teaser"], p["intro_title"], p["intro_pill"])
        reel_info["voice_model"] = model
    with zipfile.ZipFile(out / f"events-frankfurt_{p['format']}_{p['start']}.zip", "w") as z:
        for f in sorted(car.glob("*.png")): z.write(f, f"karussell/{f.name}")
        for f in ["thumb_karussell.png", "thumb_reel.png", "reel.mp4", "caption_karussell.txt", "caption_reel.txt"]:
            if (out / f).exists(): z.write(out / f, f)
    print("Fertig:", out, json.dumps(reel_info or {}, default=str)[:200])

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "enrich", "render", "all"])
    ap.add_argument("--format", choices=list(C.FORMATS)); ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--out", required=True); ap.add_argument("--no-reel", action="store_true")
    ap.add_argument("--reuse-voice", action="store_true", help="vorhandene Sprachaufnahme neu schneiden statt neu erzeugen")
    a = ap.parse_args()
    if a.cmd in ("plan", "all"): plan(a.format, a.date, a.out)
    if a.cmd in ("enrich", "all"): enrich(a.out)
    if a.cmd in ("render", "all"): render(a.out, not a.no_reel, a.reuse_voice)
