"""Content-Pipeline, ein Account pro Aufruf.

  python -m efa.run plan    --account HANDLE --format woche|wochenende|monat --date YYYY-MM-DD [--out DIR]
  python -m efa.run enrich  --account HANDLE [--format F | --out DIR]
  (plan.json / lines.txt / captions prüfen und bei Bedarf anpassen)
  python -m efa.run render  --account HANDLE [--format F | --out DIR] [--no-reel]
  python -m efa.run archive --account HANDLE [--format F | --out DIR] [--notes NOTES.md]
                                → accounts/HANDLE/posts/<format>/<start>/

Ohne --out wird out/<HANDLE>/<format> benutzt. Jeder Schritt prüft, dass plan.json zum Account gehört.
"""
import argparse, asyncio, datetime as dt, json, os, pathlib, shutil, zipfile
from . import config as C, louco, select as sel, texte, hooks, extern, tags

EMOJI = {"Konzerte & Festivals": "🎤", "Kultur & Shows": "🎭", "Sport": "🏟️", "Freizeitaktivitäten": "✨", "Party": "🪩", "Comedy": "😂",
         "Weihnachtsmarkt": "🎄", "Eishockey": "🏒", "Fußball": "⚽", "Basketball": "🏀"}

def edge_color(path):
    """Einfarbige Ränder (z. B. Logo/Plakat auf Weiß) je Richtung: {"lr": Farbe links/rechts, "tb": oben/unten}.
    Eine Richtung ist None, wenn der Rand dort nicht einfarbig ist."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((120, 120))).astype(float)
    def flat(px):
        return None if px.std(axis=0).max() > 14 else "#%02x%02x%02x" % tuple(int(v) for v in px.mean(axis=0))
    lr = flat(np.concatenate([a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)]))
    tb = flat(np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3)]))
    return {"lr": lr, "tb": tb} if (lr or tb) else None

def spoken(text):
    for k, v in C.PRONOUNCE.items(): text = text.replace(k, v)
    return text.replace("&", "und").replace(" x ", " mal ")

def _geo(raw):
    """[Breite, Länge] der Location aus Louco (für die 3D-Karte), sonst None → efa/map3d sucht den Ort selbst."""
    v = raw.get("venue") or {}
    return [v["latitude"], v["longitude"]] if v.get("latitude") and v.get("longitude") else None

def _address(raw):
    """Adresse der Location (für die 3D-Karte und die Regel „nie zweimal dieselbe Adresse hintereinander“)."""
    v = raw.get("venue") or {}
    return v.get("formatted_address") or v.get("street_number") or None

def plan(fmt, date, out, kurz=None):
    out = pathlib.Path(out); (out / "img").mkdir(parents=True, exist_ok=True)
    start, end = sel.period(fmt, date)
    events = louco.search(start.isoformat(), end.isoformat())
    mehr = extern.funde(start.isoformat(), end.isoformat()) if fmt in ("heute", "morgen") and C.ACCOUNT_CFG.get("funde_wiederverwenden") else ()
    ext, ext_report = extern.load(out, events, mehr)          # andere Anbieter (von Claude recherchiert), Louco hat Vorrang
    picks, cands = sel.pick(events + ext, fmt, start, end)
    if sel.pick.skipped:
        raise SystemExit(f"{C.ACCOUNT} {fmt} {start}–{end} fällt aus: {sel.pick.skipped}")
    gen = C.ACCOUNT_CFG.get("generator", "efa")
    # Kurz-Reel (Carl 14.12.2026, alle Formate von events.frankfurt): 3 Events, kein Intro – per --kurz oder account.json → short_formats
    if kurz is None:
        kurz = gen == "efa" and fmt in (C.ACCOUNT_CFG.get("short_formats") or [])
    kurz = bool(kurz) and gen == "efa"
    teaser = fmt == "wochenende" and gen == "efa" and not kurz
    if teaser and len(picks) >= 4:   # die zwei stärksten ans Ende = „Must See“
        top = sorted(picks, key=lambda x: -x["score"])[:2]
        picks = [p for p in picks if p not in top] + sorted(top, key=lambda x: x["score"])
    items = []
    for x in picks:
        # Bild: 1. Event-Bild aus Louco, 2. Location-Foto aus Louco, 3. Symbolbild
        ev = louco.event_photo(x["raw"], out / "img")
        if ev:
            photo, aspect = ev; credit, kind = (x["raw"]["extern"]["credit"] if x.get("extern") else "Bild: Veranstalter"), "event"
        else:
            photo = louco.real_photo(x["raw"], out / "img"); kind = "venue"
            if photo:
                credit = f"Location: {x['venue']}"
            else:
                photo = C.ASSETS / "stock" / C.STOCK.get(x["main"], C.STOCK["default"]); credit, kind = "Symbolbild: Unsplash", "stock"
            from PIL import Image
            with Image.open(photo) as im: aspect = im.width / im.height
        info = " · ".join(p for p in [(x["time"] + " Uhr") if x["time"] and not (x["multi"] or x.get("ongoing")) else "", x["venue"], x["price"]] if p)
        items.append(dict(id=x["id"], name=x["name"], title=x["title"], tag=x["tag"], when=sel.when_label(x, fmt), info=info,
                          venue=x["venue"], photo=str(photo), credit=credit, real_photo=kind != "stock", photo_kind=kind, photo_aspect=round(aspect, 3), photo_bg=edge_color(photo),
                          date=x["date"], multi=x["multi"] or bool(x.get("ongoing")), score=x["score"], share_url=x["share_url"],
                          main=x["main"], spoken=x["spoken"], spoken_when=sel.when_spoken(x, fmt),
                          price=x["price"], time=x["time"], spoken_t=spoken(x["spoken"]), spoken_v=spoken(x["venue"]),
                          kind=texte.kind(x.get("text"), x["tag"]), price_eur=x.get("price_eur"), publikum=x.get("publikum"),
                          source=x.get("source", "Louco"), extern=x.get("extern", False), url=x["share_url"],
                          photo_url=(x["raw"].get("extern") or {}).get("photo_url"), geo=_geo(x["raw"]), address=_address(x["raw"]),
                          instagram=tags.for_event(x["name"], x["raw"].get("extern"), out) if C.ACCOUNT_CFG.get("tag_kuenstler") else []))
    if kurz:      # nie zweimal hintereinander dieselbe Adresse (Carl, 30.12.2026)
        from .map3d import flug
        ids = flug.place_ids(flug.locate(items)); items = [items[i] for i in flug.spread(ids)]
    n = len(items)      # Kurz-Reel zeigt wieder alle ausgewählten Events (Carl 16.12.2026: nicht nur 3)
    # Titelbild-Daten
    real = ([it for it in items if it["real_photo"] and not it["photo_bg"]]
            or [it for it in items if it["real_photo"]] or items)
    hero = max(real, key=lambda it: it["score"])
    t = dict(fmt=fmt, photo=hero["photo"], photo_aspect=hero["photo_aspect"], photo_bg=hero["photo_bg"], credit=hero["venue"] or hero["title"])
    if fmt == "monat":
        t.update(month_name=C.MONTHS[start.month - 1], year=start.year, month=start.month,
                 marks=sorted({dt.date.fromisoformat(it["date"]).day for it in items if not it["multi"]}),
                 sub=f"{n} Highlights im {C.MONTHS[start.month - 1]}")
        intro_title, intro_pill = f"{C.MONTHS[start.month - 1]} in {C.CITY}", f"{n} Highlights"
        first = f"{C.MONTHS[start.month - 1]} in {C.CITY}! {n} Events, die du nicht verpassen darfst."
    elif fmt in ("heute", "morgen"):
        word = "Heute" if fmt == "heute" else "Morgen"
        t.update(day=f"{C.WEEKDAYS_LONG[start.weekday()]}, {start.day}. {C.MONTHS[start.month - 1]}", word=word,
                 sub=f"{C.WEEKDAYS[start.weekday()]} {start.day}. {C.MONTHS[start.month - 1]} · {n} Tipps")
        intro_title, intro_pill = f"Was geht {word.lower()}?", f"{C.WEEKDAYS_LONG[start.weekday()]}, {start.day}. {C.MONTHS[start.month - 1]}"
        first = f"Was geht {word.lower()} in {C.CITY}? Hier sind {n} Tipps für {word.lower()}!"
    elif fmt == "woche":
        days = [start + dt.timedelta(days=k) for k in range(7)]
        hot = sorted({(dt.date.fromisoformat(it["date"]) - start).days for it in items if not it["multi"]})
        t.update(kw=start.isocalendar()[1], days=[f"{C.WEEKDAYS[d.weekday()]} {d.day}" for d in days], hot=hot,
                 sub=f"{start.day}.{start.month}. – {end.day}.{end.month}. · {n} Tipps")
        intro_title, intro_pill = "Was geht diese Woche?", f"KW {t['kw']} · {start.day}.{start.month}. – {end.day}.{end.month}."
        first = f"Was geht diese Woche in {C.CITY}? Hier sind {n} Tipps für deinen Wochenplan!"
    else:
        t.update(sub=f"{start.day}. – {end.day}. {C.MONTHS[end.month - 1]} · {n} Tipps")
        intro_title, intro_pill = "Was geht dieses Wochenende?", f"Fr {start.day}. – So {end.day}. {C.MONTHS[end.month - 1]}"
        first = f"Was geht dieses Wochenende in {C.CITY}? Die letzten beiden solltest du auf keinen Fall verpassen!"
    hook = hooks.pick(C.ACCOUNT, fmt, items, start, teaser)
    if gen == "efa" and hook["spoken"]:      # events.frankfurt: Hook vorne, Bildtext im Intro
        tail = ("Die letzten beiden solltest du auf keinen Fall verpassen!" if teaser else
                f"Hier sind {n} Tipps für {'den ' + C.MONTHS[start.month - 1] if fmt == 'monat' else (fmt if fmt in ('heute', 'morgen') else 'deine Woche')}!")
        first = hook["spoken"] if hook.get("full") else f"{hook['spoken']} {tail}"
        intro_title = hook["screen"]
    if kurz:   # Carl 14.12.2026: kein Intro-Satz, nur „Heute in Frankfurt!“ usw., schnell
        from . import short
        first = f"{short.spoken_head(fmt, start)} in {C.CITY}!"
    lines = [first] if gen == "efa" else texte.lines(C.ACCOUNT, fmt, items, start.isoformat(), end.isoformat(), hook)
    for i, it in enumerate(items if gen == "efa" else []):
        pre = "Und jetzt die zwei, die du nicht verpassen darfst. " if teaser and i == n - 2 else ("Und " if teaser and i == n - 1 else "")
        sw = it["spoken_when"]; sw = sw[0].lower() + sw[1:] if pre.startswith("Und ") and pre == "Und " else sw
        ven = "" if kurz or (it["venue"] or "").lower() in it["spoken"].lower() else f" {spoken(it['venue'])}."   # Ort nicht doppelt; Kurz-Reel: Ort nur im Bild
        lines.append(f"{pre}{sw}: {spoken(it['spoken'])}.{ven}")
    if gen == "efa":
        lines.append("Mehr Events und Tickets: Link in der Bio!" if kurz else
                     f"Speicher dir das. Alle Infos und Tickets findest du über den Link in der Bio. Und folg {C.HANDLE_SPOKEN}!")
    p = dict(account=C.ACCOUNT, handle=C.HANDLE, generator=gen, style="kurz" if kurz else None, map3d=kurz and fmt in (C.ACCOUNT_CFG.get("map3d_formats") or []), hook=hook, format=fmt, start=start.isoformat(), end=end.isoformat(), teaser=teaser, thumb=t, intro_title=intro_title,
             intro_pill=intro_pill, events=items, mix=getattr(sel.pick, "mix", None), extern_report=ext_report, candidates=[dict(id=c["id"], name=c["name"], date=c["date"], venue=c["venue"], score=c["score"], source=c.get("source", "Louco")) for c in cands[:40]])
    (out / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf8")
    (out / "lines.txt").write_text("\n".join(lines), encoding="utf8")
    write_captions(p, out)
    if C.ACCOUNT_CFG.get("tag_kuenstler"):
        print("Künstler markiert:", " ".join(f"@{t['instagram']}" for t in tags.of_plan(p)) or "niemand",
              "| ohne Instagram-Profil (RUNBOOK 3b):", " · ".join(it["title"] for it in items if not it["instagram"]) or "keins")
    print(f"Plan: {C.ACCOUNT} {fmt} {start}–{end}, {n} Events ({sum(not it['extern'] for it in items)} Louco, {sum(it['extern'] for it in items)} andere), {sum(it['photo_kind'] == 'event' for it in items)} mit Event-Bild, {sum(it['photo_kind'] == 'venue' for it in items)} mit Location-Foto → {out}")
    return p

def write_captions(p, out):
    if p.get("generator", "efa") != "efa":      # Karussells pausiert: nur Reel-Caption
        (out / "caption_reel.txt").write_text(texte.caption(C.ACCOUNT, p), encoding="utf8"); return
    fmt, items = p["format"], p["events"]
    s, e = dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    head = {"monat": f"{C.MONTHS[s.month-1]} in {C.CITY} 🗓️ {len(items)} Events, die du nicht verpassen solltest 👇",
            "woche": f"Was geht diese Woche in {C.CITY}? 📅 {len(items)} Tipps für {s.day}.{s.month}. – {e.day}.{e.month}. 👇",
            "wochenende": f"Was geht am Wochenende in {C.CITY}? 🍷🎶 Unsere {len(items)} Tipps für Fr {s.day}. bis So {e.day}. {C.MONTHS[e.month-1]} 👇",
            "heute": f"Was geht heute in {C.CITY}? ⚡ {len(items)} Tipps für {C.WEEKDAYS_LONG[s.weekday()]}, {s.day}. {C.MONTHS[s.month-1]} 👇",
            "morgen": f"Was geht morgen in {C.CITY}? 🗓️ {len(items)} Tipps für {C.WEEKDAYS_LONG[s.weekday()]}, {s.day}. {C.MONTHS[s.month-1]} 👇"}[fmt]
    rows = []
    for i, it in enumerate(items):
        em = EMOJI.get(it["tag"], EMOJI.get(it["main"], "✨"))
        must = "MUST SEE · " if p["teaser"] and i >= len(items) - 2 else ""
        rows.append(f"{em} {must}{it['when']} · {it['title']}{tags.mention(it.get('instagram'))}, {it['venue']}")
    hashtags = f"{C.HASHTAGS} {C.HASHTAGS_FORMAT.get(fmt, '')}".strip()
    body = "\n".join(rows)
    karussell = f"{head}\n\n{body}\n\nTickets & Infos direkt bei den Veranstaltern und Locations.\n\nSpeichern & Crew markieren 💬\n\n{hashtags}"
    reel_head = head if not p["teaser"] else f"Was geht dieses Wochenende in {C.CITY}? 👀 Die letzten beiden solltest du auf keinen Fall verpassen 🔥"
    if p.get("hook", {}).get("spoken"): reel_head = f"{p['hook']['spoken']} {reel_head}"
    reel = f"{reel_head}\n\n{body}\n\nWelches ist deins? Schreib's in die Kommentare 👇\n\n{hashtags}"
    (out / "caption_karussell.txt").write_text(karussell, encoding="utf8")
    (out / "caption_reel.txt").write_text(reel, encoding="utf8")

def enrich(out):
    """Stufe 2: nur für bestätigte Events. Holt alle Louco-Details und legt eine Recherche-Liste für Bilder/Infos an."""
    out = pathlib.Path(out); p = read_plan(out)
    for it in p["events"]:
        if it.get("extern"):            # andere Anbieter: keine Louco-Details, Link und Quelle stehen schon im Plan
            it["louco"] = None
            it["research"] = dict(status="offen", check=["Datum/Uhrzeit", "Preis", "Ort", "nicht in Louco"], image_candidates=[], notes="")
            continue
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

def render(out, with_reel=True, reuse_voice=False, silent=False, map3d=None):
    out = pathlib.Path(out); p = read_plan(out)
    map3d = p.get("map3d") if map3d is None else map3d
    gen = p.get("generator", "efa")
    if gen != "efa":
        return render_gen(p, out, gen, with_reel, reuse_voice, silent)
    from . import design
    items, t, n = p["events"], p["thumb"], len(p["events"])
    if p.get("style") == "kurz":      # vor der Stimme prüfen: nie zweimal hintereinander dieselbe Adresse (Carl, 30.12.2026)
        from .map3d import flug
        if double := flug.doubles(flug.place_ids(flug.locate(items))):
            raise SystemExit(f"{items[double[0] - 1]['title']} und {items[double[0]]['title']} haben dieselbe Adresse und kommen direkt hintereinander – "
                             "in plan.json, lines.txt und Caption ein anderes Event dazwischen setzen, dann neu rendern")
        (out / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf8")      # gefundene Orte merken (auch für die Trial-Versionen)
    car = out / "karussell"; car.mkdir(exist_ok=True)
    pages = [(out / "thumb_karussell.png", design.thumb_carousel(t), 1350), (out / "thumb_reel.png", design.thumb_reel(t), 1920),
             (car / "01_cover.png", design.thumb_carousel(t), 1350)]
    for i, it in enumerate(items, 1):
        pages.append((car / f"{i+1:02d}_event.png", design.event_slide(i, n, it), 1350))
    pages.append((car / f"{n+2:02d}_outro.png", design.outro_slide(), 1350))
    asyncio.run(design.render_pages(pages))
    from . import cover
    cover.make(C.ACCOUNT, p, out)      # Reel-Cover neu (Carl, 08.12.2026): farbiger Rahmen, großes Foto, wenig Text mittig unten
    reel_info = None
    if with_reel:
        from . import voice, reel
        lines = (out / "lines.txt").read_text(encoding="utf8").splitlines()
        if silent:
            from .gens import common
            files, model = common.silent_voice(len(lines), out / "voice", (3.0, 2.6, 3.3)), "stumm (Test)"
        elif reuse_voice and (out / "voice" / "voice_full.wav").exists():
            files, model = voice.split(lines, out / "voice" / "voice_full.wav", out / "voice"), "wiederverwendet"
        else:
            if p.get("style") == "kurz":
                from . import short
                C.TTS_STYLE, C.TTS_TEMPO = short.TTS_STYLE, short.TTS_TEMPO
            files, model = voice.synthesize(lines, out / "voice")
        if p.get("style") == "kurz":
            from . import short
            args = (items, files, out / "reel.mp4", out / "work", p["format"], p["intro_pill"], p["start"])
            if map3d:      # Kamerafahrt durch das 3D-Frankfurt; klappt sie nicht, normales Kurz-Reel (Post fällt nie aus)
                try:
                    from .map3d import reel3d
                    reel_info = reel3d.render(*args)
                except (Exception, SystemExit) as e:
                    print(f"WARNUNG: 3D-Reel fehlgeschlagen ({e!r}) – normales Kurz-Reel")
                    if os.environ.get("GITHUB_ACTIONS"): print("::warning::3D-Reel fehlgeschlagen, normales Kurz-Reel gebaut (Grund im Log)")
            reel_info = reel_info or short.render(*args)
        else:
            reel_info = reel.render(items, files, out / "reel.mp4", out / "work", p["format"], p["teaser"], p["intro_title"], p["intro_pill"], hook=p.get("hook"))
        reel_info["voice_model"] = model
        from .gens.common import ig_export, add_music
        if not silent:
            add_music(out / "reel.mp4", reel_info.get("drop", 0.0 if p.get("style") == "kurz" else reel_info["S"][1]))      # Drop des Songs auf das erste Event
        ig_export(out / "reel.mp4", out / "reel.mp4")   # Instagram-taugliche Endkodierung (auch für events.frankfurt)
    with zipfile.ZipFile(out / zip_name(p), "w") as z:
        for f in sorted(car.glob("*.png")): z.write(f, f"karussell/{f.name}")
        for f in ["thumb_karussell.png", "thumb_reel.png", "reel.mp4", "caption_karussell.txt", "caption_reel.txt"]:
            if (out / f).exists(): z.write(out / f, f)
    print("Fertig:", out, json.dumps(reel_info or {}, default=str)[:200])

def render_gen(p, out, gen, with_reel, reuse_voice, silent):
    """Reel mit dem Generator des Accounts (efa/gens). Karussells pausiert. silent=True nur für Tests ohne Stimme."""
    from . import gens, voice
    from .gens import common
    lines = (out / "lines.txt").read_text(encoding="utf8").splitlines()
    if not with_reel:
        gens.thumb(gen, p, out)
        from . import cover
        cover.make(C.ACCOUNT, p, out); print("Titelbild:", out / "thumb_reel.png"); return
    if silent:
        files, model = common.silent_voice(len(lines), out / "voice", (3.0, 2.6, 3.3)), "stumm (Test)"
    elif reuse_voice and (out / "voice" / "voice_full.wav").exists():
        files, model = voice.split(lines, out / "voice" / "voice_full.wav", out / "voice"), "wiederverwendet"
    else:
        files, model = voice.synthesize(lines, out / "voice")
    info = gens.render(gen, p, files, out)
    info["voice_model"] = model
    from . import cover
    cover.make(C.ACCOUNT, p, out)      # Reel-Cover neu (Carl, 08.12.2026), ersetzt das Standbild aus dem Hook
    with zipfile.ZipFile(out / zip_name(p), "w") as z:
        for f in ["thumb_reel.png", "reel.mp4", "caption_reel.txt"]:
            if (out / f).exists(): z.write(out / f, f)
    print("Fertig:", out, json.dumps(info, default=str)[:200])

def read_plan(out):
    p = json.loads((pathlib.Path(out) / "plan.json").read_text(encoding="utf8"))
    C.check_plan(p)
    return p

def zip_name(p):
    return f"{p['account']}_{p['format']}_{p['start']}.zip"

def archive(out, notes=None):
    """Fertiges ZIP + Captions (+ NOTES.md) nach accounts/<account>/posts/<format>/<start>/ kopieren."""
    out = pathlib.Path(out); p = read_plan(out)
    z = out / zip_name(p)
    if not z.exists():
        raise SystemExit(f"{z} fehlt – zuerst render ausführen.")
    dst = C.posts_dir(p["format"], p["start"]); dst.mkdir(parents=True, exist_ok=True)
    files = [f for f in (z, out / "caption_karussell.txt", out / "caption_reel.txt", out / "plan.json") if f.exists()]   # Generator-Accounts haben kein Karussell
    notes = pathlib.Path(notes) if notes else out / "NOTES.md"
    if notes.exists(): files.append(notes)
    for f in files:
        shutil.copy2(f, dst / ("NOTES.md" if f == notes else f.name))
    from . import trial
    trial.pack(out, dst)      # für die Trial-Versionen mit anderer Reihenfolge (nur mit account.json → trials)
    print("Abgelegt:", dst.relative_to(C.ROOT))
    return dst

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["plan", "enrich", "render", "archive", "all"])
    ap.add_argument("--account", required=True, help="Ordnername unter accounts/, z. B. events.frankfurt")
    ap.add_argument("--format", choices=list(C.FORMAT_N)); ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--out", help="Arbeitsordner (Standard: out/<account>/<format>)"); ap.add_argument("--no-reel", action="store_true")
    ap.add_argument("--silent", action="store_true", help="Test ohne Stimme (stumme Schnipsel), nie posten")
    ap.add_argument("--reuse-voice", action="store_true", help="vorhandene Sprachaufnahme neu schneiden statt neu erzeugen")
    ap.add_argument("--notes", help="Notizdatei für archive (Standard: <out>/NOTES.md)")
    ap.add_argument("--map3d", action="store_true", default=None, help="3D-Kamerafahrt durch Frankfurt statt Foto-Vollbild (nur Kurz-Reel)")
    ap.add_argument("--kurz", action="store_true", default=None, help="Kurz-Reel (3 Events, ohne Intro-Bild)")
    a = ap.parse_args()
    C.load(a.account, need_assets=None)
    if not a.out:
        if not a.format: ap.error("--out oder --format angeben")
        a.out = str(C.ROOT / "out" / a.account / a.format)
    if a.cmd in ("plan", "all"):
        if not a.format: ap.error("plan braucht --format")
        plan(a.format, a.date, a.out, a.kurz)
    if a.cmd in ("enrich", "all"): enrich(a.out)
    if a.cmd in ("render", "all"): render(a.out, not a.no_reel, a.reuse_voice, a.silent, a.map3d)
    if a.cmd in ("archive", "all"): archive(a.out, a.notes)
