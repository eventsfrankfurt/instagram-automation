"""Festes Design: Thumbnails (Karussell/Reel) und Karussell-Slides als HTML.
Farben, Logo, Handle und Stadt kommen aus dem geladenen Account – erst nach config.load() importieren."""
import base64, calendar, pathlib
from . import config as C

if C.ACCOUNT is None:
    raise ImportError("efa.design erst nach config.load(<account>) importieren")

RED, WHITE, CREAM, INK = C.RED, C.WHITE, C.CREAM, C.INK
A = C.ASSETS

def b64(p): return base64.b64encode(pathlib.Path(p).read_bytes()).decode()
def uri(p):
    ext = pathlib.Path(p).suffix.lstrip(".").lower().replace("jpg", "jpeg")
    return f"data:image/{ext};base64,{b64(p)}"

LOGO_W = uri(C.ACCOUNT_ASSETS / "logo_white.png"); LOGO_D = uri(C.ACCOUNT_ASSETS / "logo_t.png")

def fill(path, aspect, w, h, bg=None):
    """Foto für eine Fläche w×h. Passt das Seitenverhältnis (±12 %), wird zugeschnitten; sonst wird das ganze Bild
    gezeigt (Plakate, Logos, Hochformate) – auf einer unscharfen, abgedunkelten Kopie seiner selbst."""
    import math
    src = uri(path)
    if not aspect or abs(math.log(aspect / (w / h))) < 0.12:
        return f"<img src='{src}'>"
    if isinstance(bg, dict):   # Füllfarbe der Seite, an der aufgefüllt wird
        bg = bg.get("lr") if aspect < w / h else bg.get("tb")
    back = (f"<div style='position:absolute;inset:0;background:{bg}'></div>" if bg else
            f"<div style='position:absolute;inset:-40px;background:url({src}) center/cover;filter:blur(28px) brightness(.62)'></div>")
    return (back +
            f"<img src='{src}' style='position:relative;width:100%;height:100%;object-fit:contain'>")

CSS = f"""
@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(A/'fonts/archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:500;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-500-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{overflow:hidden;font-family:'SG'}}
.c{{position:relative;width:1080px;overflow:hidden}}
.disp{{font-family:'AB';text-transform:uppercase;line-height:.9;letter-spacing:-2px}}
.pill{{display:inline-flex;align-items:center;gap:12px;padding:14px 30px;border-radius:999px;font-weight:700;font-size:34px;letter-spacing:1px;text-transform:uppercase}}
.handle{{font-size:32px;font-weight:700}}
.ph{{position:absolute;overflow:hidden;border-radius:30px}}
.ph img{{width:100%;height:100%;object-fit:cover;display:block}}
.cap{{position:absolute;left:18px;bottom:14px;font-size:22px;font-weight:700;color:#fff;text-shadow:0 1px 4px rgba(0,0,0,.7)}}
"""

def page(body):
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"

THEME = {"monat": (RED, WHITE, CREAM), "woche": (CREAM, INK, RED), "wochenende": (INK, CREAM, RED), "heute": (RED, WHITE, CREAM), "morgen": (INK, CREAM, RED)}
LABEL = {"monat": (WHITE, RED), "woche": (INK, CREAM), "wochenende": (RED, WHITE), "heute": (WHITE, RED), "morgen": (RED, WHITE)}

def cal_grid(year, mon, marks, size=22, cell=46):
    cal = calendar.Calendar(0).monthdayscalendar(year, mon)
    heads = "".join(f"<div style='font-weight:700;font-size:{size-4}px;color:{WHITE};opacity:.7;text-align:center'>{d}</div>" for d in "MDMDFSS")
    cells = ""
    for wk in cal:
        for d in wk:
            if d == 0: cells += "<div></div>"
            elif d in marks: cells += f"<div style='background:{WHITE};color:{RED};border-radius:50%;width:{cell}px;height:{cell}px;margin:auto;display:flex;align-items:center;justify-content:center;font-family:AB;font-size:{size}px'>{d}</div>"
            else: cells += f"<div style='color:{WHITE};font-size:{size}px;font-weight:500;text-align:center;line-height:{cell}px'>{d}</div>"
    return f"<div style='display:grid;grid-template-columns:repeat(7,1fr);row-gap:10px'>{heads}{cells}</div>"

def day_strip(days, hot, big=40, small=20):
    out = ""
    for k, d in enumerate(days):
        wd, num = d.split(); on = k in hot
        bg, fg = (RED, WHITE) if on else ("transparent", INK)
        out += (f"<div style='flex:1;border:3px solid {RED if on else INK};background:{bg};border-radius:22px;padding:14px 0;text-align:center'>"
                f"<div style='font-weight:700;font-size:{small}px;color:{fg};text-transform:uppercase'>{wd}</div>"
                f"<div style='font-family:AB;font-size:{big}px;color:{fg};margin-top:4px'>{num}</div></div>")
    return f"<div style='display:flex;gap:10px'>{out}</div>"

def headline(t, size=.95):
    fmt = t["fmt"]
    if fmt == "monat":
        name = t["month_name"]; fs = 158 if len(name) <= 8 else int(158 * 8 / len(name))
        return (f"<div class='disp' style='color:{WHITE};font-size:{int(fs*size)}px;white-space:nowrap'>{name}</div>"
                f"<div class='disp' style='color:{CREAM};font-size:{int(74*size)}px;letter-spacing:-1px;margin-top:14px;white-space:nowrap'>in {C.CITY} {t['year']}</div>")
    if fmt == "woche":
        return (f"<div class='disp' style='display:inline-block;background:{RED};color:{WHITE};font-size:{int(120*size)}px;padding:14px 28px 4px;border-radius:30px;letter-spacing:-3px'>KW {t['kw']}</div>"
                f"<div class='disp' style='color:{INK};font-size:{int(100*size)}px;margin-top:26px;white-space:nowrap'>Diese Woche<br><span style='color:{RED}'>in {C.CITY}</span></div>")
    if fmt in ("heute", "morgen"):
        fg = WHITE if fmt == "heute" else CREAM; acc = CREAM if fmt == "heute" else RED
        return (f"<div class='disp' style='color:{fg};font-size:{int(200*size)}px;letter-spacing:-6px'>{t['word']}</div>"
                f"<div class='disp' style='color:{acc};font-size:{int(84*size)}px;letter-spacing:-1px;margin-top:10px;white-space:nowrap'>in {C.CITY}</div>"
                f"<div style='color:{fg};font-size:{int(42*size)}px;font-weight:700;margin-top:18px'>{t['day']}</div>")
    return ("<div style='display:flex;gap:26px;align-items:flex-end'>"
            + "".join(f"<div class='disp' style='font-size:{int(190*size)}px;color:{c};letter-spacing:-5px'>{d}</div>" for d, c in [("Fr", CREAM), ("Sa", RED), ("So", CREAM)])
            + f"</div><div class='disp' style='color:{CREAM};font-size:{int(96*size)}px;margin-top:18px'>Was geht?</div>")

def thumb_carousel(t):
    fmt = t["fmt"]; bg, fg, acc = THEME[fmt]; lb, lf = LABEL[fmt]
    stack = CREAM if fmt == "monat" else WHITE
    extra = ""
    if fmt == "monat": extra = f"<div style='position:absolute;left:60px;top:560px;width:430px'>{cal_grid(t['year'], t['month'], t['marks'])}</div>"
    if fmt == "woche": extra = f"<div style='position:absolute;left:60px;right:60px;top:1100px'>{day_strip(t['days'], t['hot'])}</div>"
    if fmt == "wochenende": extra = (f"<div style='position:absolute;left:60px;top:560px;width:430px;color:{CREAM};font-size:44px;font-weight:500;line-height:1.25'>Party, Konzerte und Geheimtipps fürs Wochenende</div>"
                                     f"<img src='{LOGO_W}' style='position:absolute;left:50px;top:820px;height:330px'>")
    L, W, H = {"monat": (530, 470, 560), "woche": (560, 440, 520), "wochenende": (540, 460, 600), "heute": (540, 460, 600), "morgen": (540, 460, 600)}[fmt]; T = 520
    swipe_bg, swipe_fg = (WHITE, RED) if fmt == "monat" else (acc, WHITE)
    return page(f"""<div class='c' style='height:1350px;background:{bg}'>
      <div style='position:absolute;left:60px;right:60px;top:60px;display:flex;justify-content:space-between;align-items:center'>
        <div class='handle' style='color:{fg}'>{C.HANDLE}</div>
        <div class='pill' style='background:{lb};color:{lf}'><span style='display:inline-block;position:relative;width:30px;height:30px'><span style='position:absolute;left:8px;top:0;width:22px;height:22px;border:4px solid {lf};border-radius:5px'></span><span style='position:absolute;left:0;top:8px;width:22px;height:22px;border:4px solid {lf};border-radius:5px;background:{lb}'></span></span>Karussell</div></div>
      <div style='position:absolute;left:60px;top:170px'>{headline(t)}</div>
      {extra}
      <div class='ph' style='left:{L+26}px;top:{T-22}px;width:{W}px;height:{H}px;background:{stack};opacity:.35;transform:rotate(7deg)'></div>
      <div class='ph' style='left:{L+12}px;top:{T-10}px;width:{W}px;height:{H}px;background:{stack};opacity:.6;transform:rotate(3.5deg)'></div>
      <div class='ph' style='left:{L}px;top:{T}px;width:{W}px;height:{H}px;border:8px solid {stack}'>{fill(t['photo'], t.get('photo_aspect'), W - 16, H - 16, t.get('photo_bg'))}<div class='cap'>{t['credit']}</div></div>
      <div style='position:absolute;left:60px;bottom:70px;font-size:40px;font-weight:700;color:{fg}'>{t['sub']}</div>
      <div class='pill' style='position:absolute;right:60px;bottom:56px;background:{swipe_bg};color:{swipe_fg};font-size:34px'>Swipe &rarr;</div>
    </div>""")

def thumb_reel(t):
    """Reel-Titelbild. Das Foto nimmt mindestens die Hälfte der Fläche ein (1080 x 970 von 1080 x 1920)."""
    fmt = t["fmt"]; bg, fg, acc = THEME[fmt]; lb, lf = LABEL[fmt]
    pb, pf = (RED, WHITE) if fmt in ("wochenende", "morgen") else (WHITE, RED)
    PT, PH = 720, 970
    return page(f"""<div class='c' style='height:1920px;background:{bg}'>
      <div style='position:absolute;left:60px;right:60px;top:220px;display:flex;justify-content:space-between;align-items:center'>
        <div class='handle' style='color:{fg}'>{C.HANDLE}</div>
        <div class='pill' style='background:{lb};color:{lf}'><span style='display:inline-block;width:0;height:0;border-left:22px solid {lf};border-top:14px solid transparent;border-bottom:14px solid transparent'></span>Reel</div></div>
      <div style='position:absolute;left:60px;top:{310 if fmt == 'woche' else 330}px'>{headline(t, .9)}</div>
      <div class='ph' style='left:0;top:{PT}px;width:1080px;height:{PH}px;border-radius:0'>
        {fill(t['photo'], t.get('photo_aspect'), 1080, PH, t.get('photo_bg'))}
        <div style='position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.12) 0%,rgba(0,0,0,.08) 55%,rgba(0,0,0,.62) 100%)'></div>
        <div class='cap' style='top:22px;bottom:auto'>{t['credit']}</div>
        <div style='position:absolute;left:50%;top:42%;width:190px;height:190px;margin:-95px 0 0 -95px;border-radius:50%;background:{pb};display:flex;align-items:center;justify-content:center'>
          <div style='width:0;height:0;margin-left:14px;border-left:62px solid {pf};border-top:38px solid transparent;border-bottom:38px solid transparent'></div></div>
        <div style='position:absolute;left:60px;bottom:{PH - 790}px;font-size:46px;font-weight:700;color:#fff;text-shadow:0 2px 12px rgba(0,0,0,.5)'>{t['sub']}</div>
        <img src='{LOGO_W}' style='position:absolute;right:56px;bottom:{PH - 800}px;height:180px;width:auto;object-fit:contain'></div>
    </div>""")

def event_slide(i, n, x):
    """Karussell-Slide für ein Event. x: dict mit title, tag, when, info, photo, credit."""
    title = x["title"]; ts = 72 if len(title) < 24 else 62
    return page(f"""<div class='c' style='height:1350px;background:{CREAM};padding:60px'>
      <div style='display:flex;justify-content:space-between;align-items:center'>
        <div class='disp' style='color:{RED};font-size:44px;letter-spacing:0'>{i:02d}<span style='color:{INK};opacity:.35'>/{n:02d}</span></div>
        <div class='pill' style='background:{INK};color:{CREAM};font-size:26px;padding:10px 22px'>{x['tag']}</div></div>
      <div class='ph' style='position:relative;margin-top:30px;width:960px;height:740px;border-radius:28px;background:{INK}'>
        {fill(x['photo'], x.get('photo_aspect'), 960, 740, x.get('photo_bg'))}<div style='position:absolute;right:14px;bottom:12px;font-size:20px;color:#fff;background:rgba(0,0,0,.5);padding:3px 10px;border-radius:8px'>{x['credit']}</div></div>
      <div class='disp' style='color:{INK};font-size:{ts}px;margin-top:34px;line-height:.95'>{title}</div>
      <div style='display:flex;gap:30px;align-items:center;margin-top:26px'>
        <div class='disp' style='background:{RED};color:{WHITE};font-size:46px;padding:20px 24px;border-radius:18px;white-space:nowrap;line-height:1;letter-spacing:-1px'>{x['when']}</div>
        <div style='font-size:34px;font-weight:500;color:{INK};line-height:1.3'>{x['info']}</div></div>
      <div class='handle' style='position:absolute;left:60px;bottom:40px;color:{INK};opacity:.55;font-size:26px'>{C.HANDLE}</div>
    </div>""")

def outro_slide():
    return page(f"""<div class='c' style='height:1350px;background:{RED};padding:60px'>
      <div class='handle' style='color:{WHITE}'>{C.HANDLE}</div>
      <div class='disp' style='color:{WHITE};font-size:150px;margin-top:130px'>Speichern.</div>
      <div class='disp' style='color:{CREAM};font-size:150px;margin-top:10px'>Teilen.</div>
      <div class='disp' style='color:{WHITE};font-size:150px;margin-top:10px'>Hingehen.</div>
      <div style='color:{WHITE};font-size:40px;font-weight:500;margin-top:50px;line-height:1.3;max-width:620px'>Jede Woche neue Tipps für {C.CITY}. Folg uns, damit du nichts verpasst.</div>
      <img src='{LOGO_W}' style='position:absolute;right:56px;bottom:56px;height:360px'>
      <div class='pill' style='position:absolute;left:60px;bottom:70px;background:{WHITE};color:{RED};font-size:32px;padding:16px 30px'>@{C.HANDLE}</div>
    </div>""")

async def render_pages(pages, chrome=None):
    """pages: Liste (pfad, html, höhe)"""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        import os
        chrome = chrome or os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
        b = await p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        for path, html, h in pages:
            pg = await b.new_page(viewport={"width": 1080, "height": h})
            await pg.set_content(html); await pg.wait_for_timeout(250)
            await pg.screenshot(path=str(path)); await pg.close()
        await b.close()
