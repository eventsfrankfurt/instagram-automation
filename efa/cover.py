"""Reel-Titelbilder (Cover) für alle Accounts – Design vom 08.12.2026 (Carl):
farbiger Rahmen in der Account-Farbe, Foto großflächig, möglichst wenig Text mittig unten.

thumb_reel.png wird nach dem Rendern damit überschrieben; instagram.with_cover setzt es als erstes Einzelbild ins Video.
Text liegt im 3:4-Ausschnitt des Profilrasters (y 240–1680).
"""
import asyncio, base64, datetime as dt, html as H, math, os, pathlib

EFA = pathlib.Path(__file__).resolve().parent
FONTS, STUDI = EFA / "assets" / "fonts", EFA / "gens" / "studi" / "fonts"
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
WORD = {"heute": "Heute", "morgen": "Morgen", "woche": "Diese Woche", "wochenende": "Wochenende",
        "girlsnight": "Girls Night", "studipartys": "Studipartys", "feierabend": "Feierabend"}

# Rahmen, Schild, Schrift, Unterzeile je Account
STYLE = {
    "events.frankfurt": dict(frame="#E1251B", label="#E1251B", ink="#FFFFFF", font=("D", FONTS / "archivo-black-latin-400-normal.woff2", 400),
                             upper=True, size=118, track="-2px", sub_font=("S", FONTS / "space-grotesk-latin-700-normal.woff2", 700), rot=0, radius=26),
    "frankfurtforgirls": dict(frame="#F2C6CF", label="#F6EFE6", ink="#3B2A24", font=("D", FONTS / "fraunces-latin-600-italic.woff2", 600, "italic"),
                              upper=False, size=132, track="-1px", sub_font=("S", FONTS / "dm-sans-latin-700-normal.woff2", 700), rot=0, radius=999),
    "069studentlife": dict(frame="#D7261E", label="#F4E04D", ink="#1C1C1E", font=("D", STUDI / "unbounded-latin-900-normal.woff2", 900),
                           upper=True, size=104, track="-2px", sub_font=("S", STUDI / "manrope-latin-800-normal.woff2", 800), rot=-2.5, radius=6),
    "069millenials": dict(frame="#FF5A1F", label="#0B0B0B", ink="#EDEDE6", font=("D", FONTS / "anton-latin-400-normal.woff2", 400),
                          upper=True, size=150, track="1px", sub_font=("S", FONTS / "space-mono-latin-700-normal.woff2", 700), rot=0, radius=0),
}
FRAME = 44


def _b64(p): return base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def _face(f):
    name, path, weight = f[0], f[1], f[2]
    style = f[3] if len(f) > 3 else "normal"
    return f"@font-face{{font-family:{name};src:url(data:font/woff2;base64,{_b64(path)}) format('woff2');font-weight:{weight};font-style:{style}}}"


def texts(p):
    fmt, s, e = p["format"], dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    word = MONTHS[s.month - 1] if fmt == "monat" else WORD.get(fmt, fmt.title())
    if fmt in ("heute", "morgen"):
        sub = f"{s.day}. {MONTHS[s.month - 1]}"
    elif fmt == "monat":
        sub = f"{len(p['events'])} Tipps"
    else:
        sub = f"{s.day}.–{e.day}. {MONTHS[e.month - 1]}" if s.month == e.month else f"{s.day}.{s.month}.–{e.day}.{e.month}."
    return word, sub


def html(account, p):
    st = STYLE[account]; t = p["thumb"]
    word, sub = texts(p)
    if st["upper"]: word, sub = word.upper(), sub.upper()
    photo = pathlib.Path(t["photo"]); ext = photo.suffix.lstrip(".").lower().replace("jpg", "jpeg")
    src = f"data:image/{ext};base64,{_b64(photo)}"
    W, Hh = 1080 - 2 * FRAME, 1920 - 2 * FRAME
    a = t.get("photo_aspect")
    if not a or abs(math.log(a / (W / Hh))) < 0.35 or a > W / Hh:   # Querformat/fast passend: füllen
        img = f"<img src='{src}' style='width:100%;height:100%;object-fit:cover;display:block'>"
    else:                                                           # schmale Plakate: ganz zeigen auf unscharfer Kopie
        img = (f"<div style='position:absolute;inset:-40px;background:url({src}) center/cover;filter:blur(30px) brightness(.6)'></div>"
               f"<img src='{src}' style='position:relative;width:100%;height:100%;object-fit:contain;display:block'>")
    size = st["size"] if len(word) <= 10 else int(st["size"] * 10 / len(word) * 1.1)
    return f"""<html><head><meta charset='utf-8'><style>
{_face(st['font'])}{_face(st['sub_font'])}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1080px;height:1920px;overflow:hidden;background:{st['frame']}}}
.ph{{position:absolute;left:{FRAME}px;top:{FRAME}px;width:{W}px;height:{Hh}px;overflow:hidden;border-radius:28px;background:#222}}
.sh{{position:absolute;left:0;right:0;bottom:0;height:46%;background:linear-gradient(180deg,rgba(0,0,0,0),rgba(0,0,0,.45))}}
.cr{{position:absolute;right:26px;top:22px;font:700 20px S;color:#fff;opacity:.85;text-shadow:0 1px 4px rgba(0,0,0,.7)}}
.lb{{position:absolute;left:50%;top:1580px;transform:translate(-50%,-100%) rotate({st['rot']}deg);background:{st['label']};color:{st['ink']};
     border-radius:{st['radius']}px;padding:30px 64px 34px;text-align:center;white-space:nowrap;box-shadow:0 18px 50px rgba(0,0,0,.28)}}
.w{{font-family:D;font-size:{size}px;line-height:.95;letter-spacing:{st['track']};font-weight:{st['font'][2]};font-style:{st['font'][3] if len(st['font']) > 3 else 'normal'}}}
.s{{font-family:S;font-size:34px;letter-spacing:.14em;margin-top:14px;font-weight:{st['sub_font'][2]};text-transform:uppercase;opacity:.85}}
</style><script>function seek(){{}}</script></head><body>
<div class='ph'>{img}<div class='sh'></div><div class='cr'>{H.escape(t.get('credit', ''))}</div></div>
<div class='lb'><div class='w'>{H.escape(word)}</div><div class='s'>{H.escape(sub)}</div></div>
</body></html>"""


async def _shot(page_html, png):
    from playwright.async_api import async_playwright
    chrome = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.set_content(page_html); await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(400)
        await pg.screenshot(path=str(png)); await b.close()


def make(account, p, out):
    """Schreibt out/thumb_reel.png im neuen Cover-Design. Ohne Stil für den Account: nichts tun."""
    if account not in STYLE or not (p.get("thumb") or {}).get("photo"):
        return None
    png = pathlib.Path(out) / "thumb_reel.png"
    asyncio.run(_shot(html(account, p), png))
    return png
