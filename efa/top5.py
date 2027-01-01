"""Top-5-Listen (Carl, 16.12.2026): „Top 5 Date-Spots“, „Italiener“, „Cafés“, „Gratis“ … – Uploads Dienstag und Freitag.

Eingabe: spots/<thema>.json (recherchiert, Vorteile mit Beleg, Fotos NUR von der eigenen Website/Presse des Spots):
  {"thema": "Date-Spots", "outro": "Speicher dir das für dein nächstes Date!", "hashtags": "#datefrankfurt …",
   "spots": [{"rang": 5, "name": "…", "art": "Restaurant", "stadtteil": "…", "adresse": "…", "website": "…",
              "instagram": "@…", "vorteile": [{"text": "🍝 Pasta hausgemacht", "quelle": "https://…"}],
              "fotos": [{"url": "https://…", "quelle_seite": "https://…"}]}]}

Je Spot genau 3 Punkte (Carl 17.12.2026, gilt für JEDES Thema), in dieser Reihenfolge, Stichpunkte etwa gleich lang (16–24 Zeichen):
  frage "was" (Was ist das?) · "warum" (Warum passt es zum Thema? – Date: Atmosphäre, Italiener: Küche, Freunde: Gruppe/Spaß,
  Gratis: was man umsonst bekommt, Café: Kaffee/Kuchen/Arbeiten …) · "kosten" (Was kostet das? konkreter Preis von der Karte oder „Gratis“);
  "text" = Pille im Bild, "sprechen" = kurzer gesprochener Satz, höchstens 9 Wörter (Carl: „Satz nicht zu lang“).

Reel im Stil des Kurz-Reels: kein Intro-Bild, gesprochen nur „Top 5 Date-Spots in Frankfurt!“, Countdown #5 → #1,
je Spot Foto randlos + Platz + Name + Stadtteil, die 3–4 Vorteile erscheinen als Chips, wenn die Stimme sie sagt.
Seit 30.12.2026 (Carl) als 3D-Kamerafahrt von Spot zu Spot (efa/map3d, account.json → map3d_formats "top5"); dieses Layout ist der Ersatz, falls 3D nicht klappt.
Kopfzeile „TOP 5 · <THEMA> · IN FRANKFURT“ immer sichtbar. Outro mit Speichern-Aufruf + Link in Bio. Musik-Drop auf Sekunde 0.

  python3 -m efa.top5 --account events.frankfurt --spots spots/date-spots.json --out DIR [--silent] [--date YYYY-MM-DD]
  python3 -m efa.top5 … --archive   → accounts/<handle>/posts/top5/<datum>/ (postet dann der Autopost-Workflow)
"""
import argparse, asyncio, datetime as dt, html as H, json, os, pathlib, re, shutil, urllib.request, zipfile
from . import config as C, tags

W, H_ = 1080, 1920
ZAHL = {1: "eins", 2: "zwei", 3: "drei", 4: "vier", 5: "fünf"}
GAP, SPOT_MIN = 0.3, 4.0
TTS_TEMPO = 1.1   # Top-5-Zeilen sind länger als Event-Zeilen → etwas zügiger (Ziel ≈ 35 s)


def _emojiless(t):
    return re.sub(r"^[^\wÄÖÜäöü0-9€]+", "", t).strip()


def fetch_photos(spots, img):
    """Lädt die Fotos (nur offizielle Quellen laut JSON) nach img/; gibt je Spot die Liste der lokalen Pfade zurück."""
    img.mkdir(parents=True, exist_ok=True)
    out, fehlt = [], []
    for s in spots:
        paths = []
        for k, f in enumerate(s.get("fotos", [])[:2]):
            dst = img / f"{s['rang']}_{k}.img"
            if not dst.exists():
                req = urllib.request.Request(f["url"], headers={"User-Agent": "Mozilla/5.0"})
                try: dst.write_bytes(urllib.request.urlopen(req, timeout=60).read())
                except OSError as e:
                    print(f"Foto nicht ladbar ({s['name']}): {e} – {f['url']}"); continue
            from PIL import Image
            try:
                with Image.open(dst) as im: im.convert("RGB").save(dst.with_suffix(".jpg"), quality=92)
                paths.append(dst.with_suffix(".jpg"))
            except Exception as e:
                print(f"Foto unbrauchbar ({s['name']}): {e}")
        if not paths:
            fehlt.append(s["name"])
        out.append(paths)
    if fehlt:
        raise SystemExit(f"Kein Foto für {', '.join(fehlt)} – Spot ersetzen oder Foto nachtragen.")
    return out


def _has_people(path):
    """Gemini prüft, ob auf dem Foto Menschen zu sehen sind (für das Cover). None = unbekannt (kein Schlüssel/Fehler)."""
    import base64, os
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    body = json.dumps({"contents": [{"parts": [
        {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(pathlib.Path(path).read_bytes()).decode()}},
        {"text": "Sind auf diesem Foto Menschen deutlich zu sehen (Gesicht oder Person im Vordergrund, nicht nur winzig im Hintergrund)? Antworte nur mit ja oder nein."}]}]}).encode()
    err = None
    for model in ("gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-2.5-flash-lite"):   # gemini-2.5-flash: 404 (18.12.2026)
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            t = json.load(urllib.request.urlopen(req, timeout=60))["candidates"][0]["content"]["parts"][0]["text"]
            return t.strip().lower().startswith("ja")
        except Exception as e:
            err = f"{model}: {e}"
    print("Menschen-Prüfung übersprungen:", err)
    return None


def cover_photo(order, photos):
    """Cover-Foto (Carl 18.12.2026: „mit Menschen idealerweise“): 1. ein Foto mit "menschen": true im JSON,
    2. sonst ein Foto, auf dem Gemini Menschen erkennt (Platz 1 zuerst), 3. sonst das erste Foto von Platz 1."""
    by_rank = sorted(range(len(order)), key=lambda i: order[i]["rang"])
    for i in by_rank:
        for k, f in enumerate(order[i].get("fotos", [])[:len(photos[i])]):
            if f.get("menschen"):
                return photos[i][k]
    for i in by_rank:
        for ph in photos[i]:
            if _has_people(ph):
                print("Cover: Foto mit Menschen –", order[i]["name"])
                return ph
    print("Cover: kein Foto mit Menschen gefunden – nehme Platz 1")
    return photos[by_rank[0]][0]


def _say(t):
    """Vorteil-Chip → gesprochener Text."""
    from .run import spoken
    t = _emojiless(t).replace("Fr & Sa", "freitags und samstags").replace("Mo–Fr", "Montag bis Freitag")
    return spoken(t).replace(" €", " Euro").replace("€", " Euro").replace("°", " Grad").rstrip(".")


def lines_for(data):
    from .run import spoken
    lines = [data.get("intro_gesprochen") or f"Top 5 {data.get('thema_gesprochen') or data['thema']} in {C.CITY}!"]
    parts = []
    for s in sorted(data["spots"], key=lambda x: -x["rang"]):
        head = f"Platz {ZAHL[s['rang']]}: {spoken(s.get('name_gesprochen') or s['name'])}."   # Stadtteil nur im Bild (kürzer)
        # je Punkt ein ganzer gesprochener Satz („sprechen“), sonst der Stichpunkt (Carl 17.12.: Was? Warum Date? Was kostet's?)
        vs = [(spoken(v["sprechen"]).rstrip(".!") if v.get("sprechen") else _say(v["text"])) for v in s["vorteile"][:4]]
        sep = ". " if any(v.get("sprechen") for v in s["vorteile"]) else ", "
        lines.append(head + " " + sep.join(vs) + ".")
        parts.append((head, vs))
    lines.append(f"{data.get('outro') or 'Speicher dir das!'} Alle Spots findest du über den Link in der Bio.")
    return lines, parts


def build_html(data, spots, px, S, D, TOTAL, parts):
    from .design import b64, uri, LOGO_W
    from .reel import a, words
    RED, WHITE, INK = C.RED, C.WHITE, C.INK
    order = spots; n = len(order)       # Reihenfolge im Reel (normal Platz 5 → 1, Trial-Versionen anders)
    bounds = [(0.0, S[2])] + [(S[i + 1], S[i + 2]) for i in range(1, n)]
    html = []
    CREAM = C.CREAM
    for i, s in enumerate(order):
        t0, t1 = bounds[i]; d = t1 - t0
        line_s, line_d = S[i + 1], D[i + 1] - GAP
        head, vs = parts[i]
        rev = 0.2 if i == 0 else line_s + 0.05
        # Chip-Zeitpunkt = Anteil der Zeichen bis zu diesem Vorteil an der ganzen Zeile (Sprechtempo ≈ gleichmäßig)
        total = len(head) + sum(len(v) + 2 for v in vs); pos = len(head); chips = ""
        for k, v in enumerate(s["vorteile"][:4]):
            at = max(rev + .45, line_s + line_d * pos / total - .15); pos += len(vs[k]) + 2
            chips += (f"<div style='background:{CREAM};color:{INK};font-weight:700;font-size:36px;padding:14px 26px;border-radius:999px;"
                      f"box-shadow:0 6px 18px rgba(0,0,0,.25);{a('chip', .4, at, 'cubic-bezier(.3,1.4,.5,1)')}'>{H.escape(v['text'])}</div>")
        card = f"<img src='{px[i][0][1]}' style='position:absolute;inset:0;width:100%;height:100%;object-fit:cover'>"
        bg = f"<img src='{px[i][0][0]}' style='position:absolute;inset:0;width:{W}px;height:{H_}px;object-fit:cover'>"
        if len(px[i]) > 1:   # zweites Foto blendet zur Hälfte über (Karte und Hintergrund)
            card += f"<img src='{px[i][1][1]}' style='position:absolute;inset:0;width:100%;height:100%;object-fit:cover;{a('fadeIn', .6, t0 + d * .5)}'>"
            bg += f"<img src='{px[i][1][0]}' style='position:absolute;inset:0;width:{W}px;height:{H_}px;object-fit:cover;{a('fadeIn', .6, t0 + d * .5)}'>"
        nsz = 84 if len(s["name"]) <= 18 else (70 if len(s["name"]) <= 26 else 58)
        meta = " · ".join(x for x in [s.get("stadtteil"), s.get("art")] if x)
        html.append(f"""<div class='scene' data-s='{t0}' data-e='{t1}' style='background:{INK}'>
      {bg}<div style='position:absolute;inset:0;background:linear-gradient(180deg,rgba(20,16,14,.55),rgba(20,16,14,.78) 60%,rgba(20,16,14,.92))'></div>
      <div style='position:absolute;left:60px;top:330px;width:960px;height:800px;border-radius:44px;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.55);{a('cardIn', .55, t0 + (0 if i == 0 else .1))}'>
        <div style='position:absolute;inset:0;{a('kb', d, t0, 'linear')}'>{card}</div></div>
      <div class='disp' style='position:absolute;left:24px;top:280px;width:180px;height:180px;border-radius:50%;background:{RED};color:{WHITE};display:flex;align-items:center;justify-content:center;font-size:92px;letter-spacing:-3px;box-shadow:0 10px 30px rgba(0,0,0,.45);border:6px solid {CREAM};{a('pop', .45, t0 + .15, 'cubic-bezier(.3,1.6,.5,1)')}'>#{s['rang']}</div>
      <div style='position:absolute;left:70px;right:70px;top:1170px'>
        <div style='line-height:.95'>{words(s['name'], rev, nsz, WHITE, .05)}</div>
        <div style='font-size:34px;font-weight:700;color:rgba(255,255,255,.88);margin-top:14px;{a('fadeUp', .4, rev + .2)}'>📍 {H.escape(meta)}</div>
        <div style='display:flex;flex-wrap:wrap;gap:14px;margin-top:26px'>{chips}</div></div></div>""")
    s0 = S[n + 1]
    html.append(f"""<div class='scene' data-s='{s0}' data-e='{TOTAL}' style='background:{INK}'>
      <img src='{px[-1][0][0]}' style='position:absolute;inset:0;width:{W}px;height:{H_}px;object-fit:cover;opacity:.55'>
      <div style='position:absolute;left:80px;right:80px;top:680px;line-height:.95'>{words("Speicher dir die Liste", s0 + .05, 104, WHITE, .05)}</div>
      <div class='pill' style='position:absolute;left:80px;top:1000px;background:{RED};color:{WHITE};font-size:56px;padding:22px 44px;{a('pop', .5, s0 + .5, 'cubic-bezier(.3,1.5,.5,1)')}'>Alle Spots: Link in Bio</div>
      <div class='pill' style='position:absolute;left:80px;top:1140px;background:{WHITE};color:{INK};font-size:40px;padding:18px 36px;{a('pop', .5, s0 + .8, 'cubic-bezier(.3,1.5,.5,1)')}'>@{C.HANDLE}</div>
      <img src='{LOGO_W}' style='position:absolute;right:60px;top:1110px;height:380px;{a('pop', .6, s0 + .6, 'cubic-bezier(.3,1.5,.5,1)')}'></div>""")
    thema = data["thema"]; tsz = min(64, int(760 / (0.8 * len(thema))))
    html.append(f"""<div style='position:absolute;left:60px;right:60px;top:150px;z-index:20;display:flex;align-items:center;gap:22px'>
      <div class='disp' style='background:{RED};color:{WHITE};font-size:64px;padding:12px 22px 6px;border-radius:14px'>Top 5</div>
      <div><div class='disp' style='color:{WHITE};font-size:{tsz}px'>{H.escape(thema)}</div>
        <div style='color:rgba(255,255,255,.85);font-size:30px;font-weight:700;margin-top:4px;letter-spacing:1px;text-transform:uppercase'>in {C.CITY}</div></div></div>""")
    segs = "".join(f"<div style='flex:1;height:8px;border-radius:4px;background:rgba(255,255,255,.3);overflow:hidden'><div style='height:100%;background:{WHITE};transform-origin:left;{a('bar', bounds[k][1] - bounds[k][0], bounds[k][0], 'linear')}'></div></div>" for k in range(n))
    html.append(f"<div style='position:absolute;left:80px;right:80px;top:100px;display:flex;gap:10px;z-index:21'>{segs}</div>")
    html.append("".join(f"<div style='position:absolute;inset:0;background:{RED};z-index:10;{a('wipe', .4, t - .2, 'cubic-bezier(.7,0,.3,1)')}'></div>" for t in [b[0] for b in bounds[1:]] + [S[n + 1]]))
    A = C.ASSETS
    css = f"""@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(A/'fonts/archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:{W}px;height:{H_}px;overflow:hidden;font-family:'SG';background:{INK};position:relative}}
.scene{{position:absolute;inset:0;overflow:hidden;visibility:hidden}} .disp{{font-family:'AB';text-transform:uppercase;line-height:.92;letter-spacing:-1px}}
.pill{{display:inline-block;padding:12px 26px;border-radius:999px;font-weight:700;font-size:34px;letter-spacing:1px;text-transform:uppercase}}
@keyframes up{{from{{transform:translateY(110%)}}to{{transform:none}}}} @keyframes pop{{0%{{transform:scale(0)}}100%{{transform:scale(1)}}}}
@keyframes chip{{from{{transform:translateX(-40px) scale(.8);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes fadeIn{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes fadeUp{{from{{transform:translateY(30px);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@keyframes kb{{from{{transform:scale(1.0)}}to{{transform:scale(1.08)}}}} @keyframes cardIn{{from{{transform:translateY(60px) scale(.94);opacity:0}}to{{transform:none;opacity:1}}}}
@keyframes wipe{{0%{{transform:translateX(-100%)}}50%{{transform:translateX(0)}}100%{{transform:translateX(100%)}}}}"""
    return f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(html)}</body></html>"


def _prep(src, work, key):
    """(Hintergrund unscharf 1080x1920, Karte 960x800 randlos zugeschnitten) als data-URIs."""
    from PIL import Image, ImageFilter, ImageEnhance
    from .design import uri
    im = Image.open(src).convert("RGB")
    def cover(img, w, h):
        r = max(w / img.width, h / img.height); img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
        l, t = (img.width - w) // 2, (img.height - h) // 2
        return img.crop((l, t, l + w, t + h))
    bg = ImageEnhance.Brightness(cover(im, 540, 960).filter(ImageFilter.GaussianBlur(22))).enhance(.8).resize((W, H_), Image.LANCZOS)
    fb, fc = pathlib.Path(work) / f"bg{key}.jpg", pathlib.Path(work) / f"card{key}.jpg"
    bg.save(fb, quality=85); cover(im, 960, 800).save(fc, quality=92)
    return uri(fb), uri(fc)


def caption(data):
    tags = " ".join(dict.fromkeys((data.get("hashtags", "") + " " + C.ACCOUNT_CFG.get("hashtags", "")).split()))
    rows = []
    for s in sorted(data["spots"], key=lambda x: -x["rang"]):
        ig = f" {s['instagram']}" if s.get("instagram") else ""
        rows.append(f"#{s['rang']} {s['name']}{ig} – {s.get('stadtteil', '')}\n" + " · ".join(_emojiless(v["text"]) for v in s["vorteile"][:4])
                    + (f"\n📍 {s['adresse']}" if s.get("adresse") else "")
                    + (f"\n📷 {s['foto_credit']}" if s.get("foto_credit") else ""))   # nur wenn die Pressefreigabe eine Nennung verlangt
    hinweis = f"\n\n{data['hinweis']}" if data.get("hinweis") else ""
    return (f"Top 5 {data['thema']} in {C.CITY} 📍 {data.get('outro') or 'Speicher dir das!'}\n\n" + "\n\n".join(rows) + hinweis
            + "\n\nWelcher Spot fehlt? Schreib's in die Kommentare 👇\n\n" + tags)


def place_ids(order):
    """Nummer der Adresse je Spot: nur gleiche Straße + Nummer, nicht „in der Nähe“."""
    from .map3d import flug
    return flug.place_ids([dict(address=s.get("adresse")) for s in order])


def map_events(order, photos, parts):
    """Spots für die 3D-Kamerafahrt: Karte mit Platz, Name, Stadtteil und drei Punkten; am Gebäude steht die Adresse."""
    out = []
    for s, ps, (head, vs) in zip(order, photos, parts):
        total, pos, chips = len(head) + sum(len(v) + 2 for v in vs), len(head), []
        for v, said in zip(s["vorteile"][:4], vs): chips.append((v["text"], pos / total)); pos += len(said) + 2      # Sprechtempo ≈ gleichmäßig
        out.append(dict(title=s["name"], venue=s["name"], address=s.get("adresse"), geo=s.get("geo"), rank=s["rang"], photos=[str(p) for p in ps], chips=chips,
                        label=(s.get("adresse") or s["name"]).split(",")[0], meta=" · ".join(x for x in (s.get("stadtteil"), s.get("art")) if x)))
    return out


def render(data, order, photos, parts, files, out, work, silent=False, chrome=None, cover=None):
    """Bilder, Ton und Musik → out/reel.mp4; order/photos/parts/files in der Reihenfolge des Reels. Gibt die Länge zurück."""
    if C.ACCOUNT_CFG.get("generator") == "studi":      # 069studentlife: eigener Stil, kein 3D, keine Musik (Ersatz-Reel, Carl 01.01.2027)
        from .gens.studi import top5 as studi
        return studi.render(data, order, photos, parts, files, out, cover)
    from .reel import dur, _frames, mux
    from .gens.common import ig_export, add_music
    music = (C.ACCOUNT_CFG or {}).get("music_top5") or {}
    if "top5" in (C.ACCOUNT_CFG.get("map3d_formats") or []):   # Kamerafahrt von Spot zu Spot (Carl, 30.12.2026); klappt sie nicht, bisheriges Layout
        try:
            from .map3d import reel3d
            info = reel3d.render(map_events(order, photos, parts), files, out / "reel.mp4", work, "top5", "", "2000-01-01", top=dict(thema=data["thema"], bpm=music.get("bpm")))
            for s, e in zip(order, info["events"]): s["geo"] = e.get("geo")
            if not silent: add_music(out / "reel.mp4", info["drop"], music=music or None)      # Drop auf den ersten Spot
            ig_export(out / "reel.mp4", out / "reel.mp4")
            return info["TOTAL"]
        except (Exception, SystemExit) as e:
            print(f"WARNUNG: 3D-Top-5 fehlgeschlagen ({e!r}) – bisheriges Layout")
            if os.environ.get("GITHUB_ACTIONS"): print("::warning::3D-Top-5 fehlgeschlagen, bisheriges Layout gebaut (Grund im Log)")
    D = [dur(v) + GAP for v in files]
    D = [max(d, SPOT_MIN) if 1 <= i <= 5 else d for i, d in enumerate(D)]
    S = [sum(D[:i]) for i in range(len(D))]; TOTAL = sum(D) + 0.5
    px = []
    for i, ps in enumerate(photos):
        row = []
        for k, p in enumerate(ps):
            row.append(_prep(p, work, f"{i}_{k}"))
        px.append(row)
    fr = work / "frames"; fr.mkdir(exist_ok=True)
    for f in fr.glob("*.jpg"): f.unlink()
    (work / "reel.html").write_text(build_html(data, order, px, S, D, TOTAL, parts))
    asyncio.run(_frames(work / "reel.html", fr, TOTAL, chrome))
    mux(files, S, TOTAL, work, fr, out / "reel.mp4", cuts=range(2, len(S)))
    if not silent:
        add_music(out / "reel.mp4", 0.0, music=(C.ACCOUNT_CFG or {}).get("music_top5"))   # Carl 17.12.: eigener Song, Drop (2:09) auf Sekunde 0
    ig_export(out / "reel.mp4", out / "reel.mp4")
    return TOTAL


def build(spots_file, out, date, silent=False, chrome=None):
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True); work = out / "work"; work.mkdir(exist_ok=True)
    data = json.loads(pathlib.Path(spots_file).read_text(encoding="utf8"))
    spots = data["spots"]; assert sorted(s["rang"] for s in spots) == [1, 2, 3, 4, 5], "genau Platz 1–5 nötig"
    for s in spots:
        assert 3 <= len(s["vorteile"]) <= 4, f"{s['name']}: 3–4 Vorteile nötig"
        fr = [v.get("frage") for v in s["vorteile"]]
        if any(fr): assert fr[:3] == ["was", "warum", "kosten"], f"{s['name']}: Reihenfolge Was / Warum / Kosten"
        for v in s["vorteile"]:
            if len(v.get("sprechen", "").split()) > 9:
                raise SystemExit(f"{s['name']}: Satz zu lang (max. 9 Wörter): {v['sprechen']}")
    order = sorted(spots, key=lambda x: -x["rang"])
    if any(not s.get("adresse") for s in spots): raise SystemExit("Jeder Spot braucht eine adresse (Straße + Hausnummer) für die 3D-Karte")
    from .map3d import flug
    if double := flug.doubles(place_ids(order)):      # Carl, 30.12.2026: nie zweimal dieselbe Adresse hintereinander
        raise SystemExit(f"{order[double[0] - 1]['name']} und {order[double[0]]['name']} haben dieselbe Adresse – Plätze tauschen, dass ein anderer Spot dazwischen liegt")
    photos = fetch_photos(order, out / "img")
    lines, parts = lines_for(data)
    (out / "lines.txt").write_text("\n".join(lines), encoding="utf8")
    if silent:
        from .gens import common
        files, model = common.silent_voice(len(lines), out / "voice", (2.0, 5.0, 3.0)), "stumm (Test)"
    else:
        from . import voice
        if C.ACCOUNT_CFG.get("generator", "efa") == "efa":      # andere Accounts behalten ihre Stimme (und haben kein Logo für efa.short)
            from . import short
            C.TTS_STYLE, C.TTS_TEMPO = short.TTS_STYLE, TTS_TEMPO
        vd, used = out / "voice", out / "voice" / "lines_used.txt"
        old = sorted(vd.glob("l*.wav"), key=lambda f: int(f.stem[1:])) if vd.exists() else []
        if used.exists() and used.read_text(encoding="utf8") == "\n".join(lines) and len(old) == len(lines):
            files, model = old, (vd / "model.txt").read_text().strip()      # gleiche Sätze → Stimme wiederverwenden
        else:
            files, model = voice.synthesize(lines, vd)
            used.write_text("\n".join(lines), encoding="utf8"); (vd / "model.txt").write_text(model)
    titelfoto = cover_photo(order, photos)
    TOTAL = render(data, order, photos, parts, files, out, work, silent, chrome, titelfoto)
    # Plan (für Cover, Autopost, Link-Seite) + Caption
    p = dict(account=C.ACCOUNT, handle=C.HANDLE, generator="top5", format="top5", style="top5", thema=data["thema"],
             start=date, end=date, spots_file=str(spots_file), voice_model=model,
             events=[dict(id=f"spot{s['rang']}", title=s["name"], venue=s.get("stadtteil"), photo=str(photos[i][0]), real_photo=True,
                          photo_kind="event", credit=" ", date=date, multi=True, url=s.get("website"), address=s.get("adresse"), geo=s.get("geo"),
                          instagram=[dict(instagram=h, name=s["name"])] if C.ACCOUNT_CFG.get("tag_kuenstler") and (h := tags.clean(s.get("instagram"))) else [])
                     for i, s in enumerate(order)])
    # Cover-Foto: am liebsten mit Menschen, sonst #1 zuerst
    p["events"].sort(key=lambda e: e["id"] != "spot1")
    p["thumb"] = dict(photo=str(titelfoto))
    (out / "plan.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf8")
    (out / "caption_reel.txt").write_text(caption(data), encoding="utf8")
    from . import cover
    cover.make(C.ACCOUNT, p, out)
    z = out / f"{C.ACCOUNT}_top5_{date}.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in ["thumb_reel.png", "reel.mp4", "caption_reel.txt"]:
            if (out / f).exists(): zf.write(out / f, f)
    print("Fertig:", out, dict(TOTAL=round(TOTAL, 1), voice=model))
    return p


def archive(out):
    out = pathlib.Path(out).resolve(); p = json.loads((out / "plan.json").read_text())
    if "stumm" in p.get("voice_model", ""):
        raise SystemExit("Stummer Test – wird nicht abgelegt.")
    dst = C.posts_dir("top5", p["start"]); dst.mkdir(parents=True, exist_ok=True)
    for f in [out / f"{C.ACCOUNT}_top5_{p['start']}.zip", out / "caption_reel.txt", out / "plan.json"]:
        shutil.copy2(f, dst / f.name)
    shutil.copy2(p["spots_file"], dst / "spots.json")
    from . import trial
    trial.pack(out, dst)      # für die Trial-Versionen mit anderer Reihenfolge
    print("Abgelegt:", dst.relative_to(C.ROOT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", default="events.frankfurt"); ap.add_argument("--spots", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--date", default=dt.date.today().isoformat()); ap.add_argument("--silent", action="store_true")
    ap.add_argument("--archive", action="store_true")
    a = ap.parse_args()
    C.load(a.account, need_assets=None)
    if a.archive:
        archive(a.out)
    else:
        build(a.spots, a.out, a.date, a.silent)
