"""Reel-Titelbilder (Cover) für alle Accounts – Design vom 09.12.2026 (Carl):
wie das alte events.frankfurt-Titelbild, aber der Farbbereich liegt UNTEN und ist schmaler, die Schrift größer,
ohne @handle und ohne „Reel“-Schild. Farben wechseln je Format wie vorher (z. B. Heute rot, Morgen dunkel, Woche creme).
Nie dasselbe Bild zweimal: das Cover-Foto wird über alle bisherigen Posts (alle Accounts) per Inhalts-Hash geprüft.

Foto oben 1080 x 1240 randlos, Farbband 1240–1920; Text liegt im 3:4-Ausschnitt des Profilrasters (bis y 1680).
thumb_reel.png wird nach dem Rendern damit überschrieben; instagram.with_cover setzt es als erstes Einzelbild ins Video.
"""
import asyncio, base64, datetime as dt, hashlib, html as H, json, math, os, pathlib

EFA = pathlib.Path(__file__).resolve().parent
ROOT = EFA.parent
FONTS, STUDI = EFA / "assets" / "fonts", EFA / "gens" / "studi" / "fonts"
LOGOS = ROOT / "tools" / "linkpage_assets"
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
WD = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
WORD = {"heute": "Heute", "morgen": "Morgen", "woche": "Diese Woche", "wochenende": "Wochenende",
        "girlsnight": "Girls Night", "studipartys": "Studipartys", "feierabend": "Feierabend"}
PHOTO_H, SAFE = 1240, 1680

# je Account: Schriften + Farben je Format (Band, Schrift, Akzent) – wie die bisherigen Format-Farben
STYLE = {
    "events.frankfurt": dict(
        disp=(FONTS / "archivo-black-latin-400-normal.woff2", 400, "normal"), sub=(FONTS / "space-grotesk-latin-700-normal.woff2", 700),
        upper=True, track=-3, logo="logo_events.frankfurt.png",
        colors={"heute": ("#E1251B", "#FFFFFF", "#F4F1EA"), "monat": ("#E1251B", "#FFFFFF", "#F4F1EA"),
                "morgen": ("#1C1C1E", "#F4F1EA", "#E1251B"), "wochenende": ("#1C1C1E", "#F4F1EA", "#E1251B"),
                "woche": ("#F4F1EA", "#1C1C1E", "#E1251B")}),
    "frankfurtforgirls": dict(
        disp=(FONTS / "fraunces-latin-600-italic.woff2", 600, "italic"), sub=(FONTS / "dm-sans-latin-700-normal.woff2", 700),
        upper=False, track=-2,
        colors={"heute": ("#F2C6CF", "#3B2A24", "#7A2E3A"), "monat": ("#F2C6CF", "#3B2A24", "#7A2E3A"),
                "morgen": ("#3B2A24", "#F6EFE6", "#F2C6CF"), "girlsnight": ("#3B2A24", "#F6EFE6", "#F2C6CF"),
                "woche": ("#F6EFE6", "#3B2A24", "#7A2E3A"), "wochenende": ("#7A2E3A", "#F6EFE6", "#F2C6CF")}),
    "069studentlife": dict(
        disp=(STUDI / "unbounded-latin-900-normal.woff2", 900, "normal"), sub=(STUDI / "manrope-latin-800-normal.woff2", 800),
        upper=True, track=-4,
        colors={"heute": ("#D7261E", "#FFFFFF", "#F4E04D"), "monat": ("#D7261E", "#FFFFFF", "#F4E04D"),
                "morgen": ("#1C1C1E", "#F7F0E7", "#F4E04D"), "studipartys": ("#1C1C1E", "#F4E04D", "#D7261E"),
                "woche": ("#F7F0E7", "#1C1C1E", "#D7261E"), "wochenende": ("#F4E04D", "#1C1C1E", "#D7261E"), "top5": ("#F4E04D", "#1C1C1E", "#D7261E")}),
    "069millenials": dict(
        disp=(FONTS / "anton-latin-400-normal.woff2", 400, "normal"), sub=(FONTS / "space-mono-latin-700-normal.woff2", 700),
        upper=True, track=0,
        colors={"heute": ("#FF5A1F", "#0B0B0B", "#EDEDE6"), "monat": ("#FF5A1F", "#0B0B0B", "#EDEDE6"),
                "morgen": ("#0B0B0B", "#EDEDE6", "#FF5A1F"), "feierabend": ("#0B0B0B", "#EDEDE6", "#FF5A1F"),
                "woche": ("#EDEDE6", "#0B0B0B", "#FF5A1F"), "wochenende": ("#0B0B0B", "#FF5A1F", "#EDEDE6")}),
}


def _b64(p): return base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def _sha(p): return hashlib.sha1(pathlib.Path(p).read_bytes()).hexdigest()


def used_covers():
    """Inhalts-Hashes aller bisher als Cover genutzten Fotos (alle Accounts) → Starttag der letzten Nutzung."""
    used = {}
    for f in (ROOT / "accounts").glob("*/posts/*/*/plan.json"):
        try:
            d = json.loads(f.read_text()); c = d.get("cover") or {}
        except Exception:
            continue
        if c.get("photo_sha"): used[c["photo_sha"]] = max(used.get(c["photo_sha"], ""), d.get("start", ""))
    return used


def pick_photo(p, out):
    """Erstes echtes Foto (Titelbild-Wahl, dann Events der Reihe nach), das noch nie Cover war."""
    used, seen, cands, found = used_covers(), set(), [], []
    t = p.get("thumb") or {}
    if t.get("photo"): cands.append((t["photo"], t.get("photo_aspect"), t.get("credit", ""), None))
    for e in p.get("events", []):
        if e.get("photo") and e.get("real_photo", True):
            cands.append((e["photo"], e.get("photo_aspect"), e.get("credit") or e.get("venue") or "", e.get("id")))
    for path, a, cr, eid in cands:
        f = pathlib.Path(path)
        if not f.exists():
            f = pathlib.Path(out) / "img" / f.name
        if not f.exists():
            continue
        s = _sha(f)
        if s in seen: continue
        seen.add(s)
        if s not in used:
            return dict(path=f, aspect=a, credit=cr, sha=s, event=eid)
        found.append(dict(path=f, aspect=a, credit=cr, sha=s, event=eid, last=used[s]))
    # Alle Fotos waren schon Cover (passiert bei wenigen Events): nie auf das alte Titelbild zurückfallen (Carl 16.12.2026),
    # sondern das Foto nehmen, das am längsten nicht mehr Cover war.
    if found:
        ph = min(found, key=lambda x: x["last"]); ph["reused"] = True
        print(f"Cover: alle Fotos schon genutzt – nehme das am längsten nicht genutzte (zuletzt {ph.pop('last')})")
        return ph
    return None


def texts(p):
    if p["format"] == "top5":     # Top-5-Listen (Carl 16.12.2026): „TOP 5“ · Thema · in Frankfurt
        return "Top 5", p["thema"], f"in Frankfurt · {p.get('untertitel') or 'zum Speichern'}"
    fmt, s, e = p["format"], dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    n = len(p.get("events", []))
    word = MONTHS[s.month - 1] if fmt == "monat" else WORD.get(fmt, fmt.title())
    if fmt in ("heute", "morgen") and (s.month, s.day) == (12, 31):
        word = "Silvester"
    if fmt in ("heute", "morgen"):
        when = f"{WD[s.weekday()]}, {s.day}. {MONTHS[s.month - 1]}"
    elif fmt == "monat":
        when = f"{s.year}"
    else:
        when = f"{s.day}.–{e.day}. {MONTHS[e.month - 1]}" if s.month == e.month else f"{s.day}.{s.month}.–{e.day}.{e.month}."
    return word, "in Frankfurt", f"{when} · {n} Tipps"


def html(account, p, ph):
    st = STYLE[account]
    bg, fg, acc = st["colors"].get(p["format"]) or next(iter(st["colors"].values()))
    word, l2, l3 = texts(p)
    if st["upper"]: word, l2 = word.upper(), l2.upper()
    ext = ph["path"].suffix.lstrip(".").lower().replace("jpg", "jpeg")
    src = f"data:image/{ext};base64,{_b64(ph['path'])}"
    a = ph.get("aspect")
    if a and a < 0.8:   # schmales Plakat: ganz zeigen auf unscharfer Kopie
        img = (f"<div style='position:absolute;inset:-40px;background:url({src}) center/cover;filter:blur(30px) brightness(.6)'></div>"
               f"<img src='{src}' style='position:relative;width:100%;height:100%;object-fit:contain;display:block'>")
    else:
        img = f"<img src='{src}' style='width:100%;height:100%;object-fit:cover;display:block'>"
    k = 0.62 if st["upper"] else 0.5                      # grobe Zeichenbreite je Schrift
    size = int(min(250, 952 / max(1, len(word)) / k))
    d, s = st["disp"], st["sub"]
    logo = ""
    if st.get("logo") and (LOGOS / st["logo"]).exists():
        logo = f"<img src='data:image/png;base64,{_b64(LOGOS / st['logo'])}' style='position:absolute;right:40px;top:{PHOTO_H - 170}px;width:130px;filter:drop-shadow(0 2px 8px rgba(0,0,0,.5))'>"
    return f"""<html><head><meta charset='utf-8'><style>
@font-face{{font-family:D;src:url(data:font/woff2;base64,{_b64(d[0])}) format('woff2');font-weight:{d[1]};font-style:{d[2]}}}
@font-face{{font-family:S;src:url(data:font/woff2;base64,{_b64(s[0])}) format('woff2');font-weight:{s[1]}}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1080px;height:1920px;overflow:hidden;background:{bg};position:relative}}
.ph{{position:absolute;left:0;top:0;width:1080px;height:{PHOTO_H}px;overflow:hidden;background:#222}}
.cr{{position:absolute;left:40px;top:250px;font:700 22px S;color:#fff;opacity:.9;text-shadow:0 1px 5px rgba(0,0,0,.8)}}
.tx{{position:absolute;left:64px;right:64px;top:{PHOTO_H}px;height:{SAFE - PHOTO_H}px;display:flex;flex-direction:column;justify-content:center;color:{fg}}}
.w{{font-family:D;font-weight:{d[1]};font-style:{d[2]};font-size:{size}px;line-height:.9;letter-spacing:{st['track']}px;white-space:nowrap;width:100%;overflow:hidden}}
.l2{{font-family:D;font-weight:{d[1]};font-style:{d[2]};font-size:70px;line-height:1;color:{acc};margin-top:10px}}
.l3{{font-family:S;font-weight:{s[1]};font-size:38px;margin-top:20px;opacity:.9}}
</style><script>function seek(){{}}</script></head><body>
<div class='ph'>{img}<div class='cr'>{H.escape(ph.get('credit') or '')}</div></div>{logo}
<div class='tx'><div class='w'>{H.escape(word)}</div><div class='l2'>{H.escape(l2)}</div><div class='l3'>{H.escape(l3)}</div></div>
</body></html>"""


def html_top5(account, p, ph):
    """Top-5-Cover (Carl 18.12.2026): eigener Look statt Event-Cover – Themenfoto randlos über die ganze Fläche,
    großes Logo oben, „TOP 5“ (5 im roten Kreis), Thema groß, rote Pille „in Frankfurt“. Alles im 3:4-Profilraster (y 240–1680)."""
    st = STYLE[account]
    red, cream = "#E1251B", "#F4F1EA"
    ext = ph["path"].suffix.lstrip(".").lower().replace("jpg", "jpeg")
    src = f"data:image/{ext};base64,{_b64(ph['path'])}"
    d, s = st["disp"], st["sub"]
    thema = (p.get("thema") or "").upper()
    logo = ""
    if st.get("logo") and (LOGOS / st["logo"]).exists():
        logo = (f"<img src='data:image/png;base64,{_b64(LOGOS / st['logo'])}' style='position:absolute;left:50%;top:300px;"
                f"transform:translateX(-50%);width:230px;border-radius:28px;box-shadow:0 10px 40px rgba(0,0,0,.55)'>")
    return f"""<html><head><meta charset='utf-8'><style>
@font-face{{font-family:D;src:url(data:font/woff2;base64,{_b64(d[0])}) format('woff2');font-weight:{d[1]};font-style:{d[2]}}}
@font-face{{font-family:S;src:url(data:font/woff2;base64,{_b64(s[0])}) format('woff2');font-weight:{s[1]}}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1080px;height:1920px;overflow:hidden;background:#111;position:relative}}
.ph{{position:absolute;inset:0}} .ph img{{width:100%;height:100%;object-fit:cover;display:block}}
.sh{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.55) 0%,rgba(0,0,0,.05) 32%,rgba(0,0,0,.15) 48%,rgba(0,0,0,.82) 70%,rgba(0,0,0,.92) 100%)}}
.tx{{position:absolute;left:70px;right:70px;top:980px;height:{SAFE - 980}px;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;text-align:center}}
.top{{display:flex;align-items:center;gap:28px;font-family:D;font-weight:{d[1]};font-size:270px;line-height:.85;letter-spacing:-6px}}
.five{{width:290px;height:290px;border-radius:50%;background:{red};display:flex;align-items:center;justify-content:center;font-size:230px;letter-spacing:0;padding-top:12px;box-shadow:0 10px 40px rgba(0,0,0,.45)}}
.w{{font-family:D;font-weight:{d[1]};font-size:150px;line-height:.95;letter-spacing:-3px;white-space:nowrap;width:100%;overflow:hidden;margin-top:34px;color:{cream}}}
.pill{{margin-top:34px;background:{red};color:#fff;font-family:S;font-weight:{s[1]};font-size:46px;letter-spacing:3px;padding:16px 42px;border-radius:999px;text-transform:uppercase}}
</style><script>function seek(){{}}</script></head><body>
<div class='ph'><img src='{src}'></div><div class='sh'></div>{logo}
<div class='tx'><div class='top'><span>TOP</span><span class='five'>5</span></div>
<div class='w'>{H.escape(thema)}</div><div class='pill'>in Frankfurt</div></div>
</body></html>"""


async def _shot(page_html, png):
    from playwright.async_api import async_playwright
    chrome = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.set_content(page_html); await pg.evaluate("document.fonts.ready")
        await pg.evaluate("""() => { const w = document.querySelector('.w'); if (!w) return;
            let s = parseFloat(getComputedStyle(w).fontSize);
            while (w.scrollWidth > w.clientWidth + 1 && s > 60) { s -= 3; w.style.fontSize = s + 'px'; } }""")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=str(png)); await b.close()


def make(account, p, out):
    """Schreibt out/thumb_reel.png und vermerkt das Foto in plan.json → cover (gegen Wiederholung)."""
    out = pathlib.Path(out)
    if account not in STYLE:
        return None
    ph = pick_photo(p, out)
    if not ph:
        return None
    png = out / "thumb_reel.png"
    page = html_top5(account, p, ph) if p.get("format") == "top5" and account == "events.frankfurt" else html(account, p, ph)
    asyncio.run(_shot(page, png))
    p["cover"] = dict(photo_sha=ph["sha"], event=ph["event"], **({"reused": True} if ph.get("reused") else {}))
    pf = out / "plan.json"
    if pf.exists():
        d = json.loads(pf.read_text()); d["cover"] = p["cover"]; pf.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    return png
