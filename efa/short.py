"""Kurz-Reel für events.frankfurt (Test ab 14.12.2026, Carl): kein Intro-Bild, das erste Event ist ab Sekunde 0 zu sehen.

Sprachzeilen: [„Heute in Frankfurt!“, Event 1, Event 2, Event 3, Outro]. Bilder:
  Szene 1 = Event 1 ab Sekunde 0 (gesprochen wird zuerst nur „Heute/Morgen in Frankfurt!“, kein Hook-Satz).
  Szene 2, 3 = Event 2, 3. Zum Schluss kurzes Outro mit „Link in Bio“.
„HEUTE IN FRANKFURT“ (Morgen, Diese Woche, Wochenende, Monatsname) steht die ganze Zeit oben im Bild.
"""
import asyncio, pathlib, re
from . import config as C
from .design import b64, uri, LOGO_W
from .reel import framed, a, words, dur, _frames, mux

RED, WHITE, CREAM, INK = C.RED, C.WHITE, C.CREAM, C.INK
N = 3            # Events je Kurz-Reel
TTS_TEMPO = 1.0   # Carl 14.12.2026: erst „zu langsam“ (1,15), dann „doch zu schnell“ → normales Sprechtempo
TTS_STYLE = "Sprich zügig, locker und gut gelaunt wie in einem Instagram-Reel, aber nicht gehetzt, mit einer kurzen Pause nach jedem Event:"
GAP = 0.35       # Pause nach jedem Satz (vorher 0,08 – zu schnell)
EVENT_MIN = 3.2  # jede Event-Zeile mindestens so lange im Bild
W, H = 1080, 1920


def head(fmt, start):
    """Großes Wort der Kopfzeile (darunter „in Frankfurt“)."""
    import datetime as dt
    start = dt.date.fromisoformat(str(start))
    if fmt in ("heute", "morgen", "silvester") and (start.month, start.day) == (12, 31):
        return "Silvester"                    # Silvester-Reel (Carl 18.12.2026) und Tages-Reels am 31.12.
    return {"heute": "Heute", "morgen": "Morgen", "woche": "Diese Woche", "wochenende": "Wochenende"}.get(fmt) or C.MONTHS[start.month - 1]


def spoken_head(fmt, start):
    """Einziger Einstiegssatz ohne „in Frankfurt“: „Heute“, „Dieses Wochenende“, „Im Dezember“ …"""
    w = head(fmt, start)
    return {"Wochenende": "Dieses Wochenende"}.get(w, w if fmt != "monat" else f"Im {w}")


def choose(items, n=N):
    """n Events mit echtem Foto: die mit der höchsten Punktzahl, mindestens ein Louco-Event (Quellen-Mix), dann nach Uhrzeit sortiert."""
    real = [x for x in items if x.get("photo_kind") != "stock"]     # keine Symbolbilder (sonst postet qa_check nicht)
    best = sorted(real if len(real) >= n else items, key=lambda x: -x["score"])
    pick = best[:n]
    if not any(not x["extern"] for x in pick):
        louco = [x for x in best if not x["extern"]]
        if louco:
            pick = pick[:n - 1] + louco[:1]
    order = {id(x): k for k, x in enumerate(items)}
    return sorted(pick, key=lambda x: (x.get("time") or "99", order[id(x)]))


def fullframe(src, cy=700):
    """Foto groß über die volle Breite: auf ein Seitenverhältnis zwischen 4:5 und 5:4 zugeschnitten (Querformat verliert
    höchstens etwa 30 % an den Seiten), mittig um y=cy; darum herum dasselbe Bild unscharf und abgedunkelt."""
    from PIL import Image, ImageFilter, ImageEnhance
    im = Image.open(src).convert("RGB")
    bg = ImageEnhance.Brightness(framed(src, W, H, 0.5625).filter(ImageFilter.GaussianBlur(36))).enhance(0.45)
    asp = min(1.25, max(0.8, im.width / im.height))
    fg = framed(src, W, round(W / asp), asp)
    bg.paste(fg, (0, max(0, cy - fg.height // 2)))
    return bg


def photos(events, work):
    out = []
    for i, e in enumerate(events):
        p = pathlib.Path(work) / f"full{i}.jpg"
        fullframe(e["photo"]).save(p, quality=90)
        out.append(uri(p))
    return out


def build_html(events, S, D, TOTAL, fmt, day, px, start):
    n = len(events)
    word = head(fmt, start)
    wsz = min(132, int(880 / (0.82 * len(word))))   # passt in die Breite (Archivo Black ≈ 0,82 em je Zeichen)
    # Szenengrenzen: Event 1 läuft vom Start bis zum Ende seines Satzes (Hook + Event-1-Zeile)
    bounds = [(0.0, S[2])] + [(S[i + 1], S[i + 2]) for i in range(1, n)]
    def progress(i, s, d):
        segs = ""
        for k in range(n):
            inner = (f"<div style='height:100%;background:{WHITE}'></div>" if k < i else
                     f"<div style='height:100%;background:{WHITE};transform-origin:left;{a('bar', d, s, 'linear')}'></div>" if k == i else "")
            segs += f"<div style='flex:1;height:8px;border-radius:4px;background:rgba(255,255,255,.3);overflow:hidden'>{inner}</div>"
        return f"<div style='position:absolute;left:80px;right:80px;top:150px;display:flex;gap:10px;z-index:5'>{segs}</div>"
    html = []
    for i, e in enumerate(events):
        s, e_end = bounds[i]; d = e_end - s
        rev = 0.25 if i == 0 else S[i + 1] + 0.05   # Event 1 sofort, die anderen, wenn ihre Zeile gesprochen wird
        k = e.get("kind") if e.get("kind") not in (None, "", "Event", "Events") else e["tag"]
        tag = re.sub(r"\s*\(.*?\)", "", k or "").strip()
        tsz = 96 if len(e["title"]) <= 20 else (80 if len(e["title"]) <= 34 else 66)
        html.append(f"""<div class='scene' data-s='{s}' data-e='{e_end}' style='background:{INK}'>
      <div style='position:absolute;inset:0;{a('kb', d, s, 'linear')}'><img src='{px[i]}' style='width:{W}px;height:{H}px;object-fit:cover'></div>
      <div style='position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.62) 0%,rgba(0,0,0,.12) 30%,rgba(0,0,0,0) 46%,rgba(0,0,0,.55) 64%,rgba(0,0,0,.88) 100%)'></div>
      {progress(i, s, d)}
      <div style='position:absolute;left:80px;right:80px;top:1030px;display:flex;flex-direction:column;gap:26px;align-items:flex-start'>
        {f"<div class='pill' style='background:{WHITE};color:{INK};font-size:30px;{a('pop', .4, rev, 'cubic-bezier(.3,1.5,.5,1)')}'>{tag}</div>" if tag else ""}
        <div style='line-height:.95'>{words(e['title'], rev + .08, tsz, WHITE)}</div>
        <div style='display:flex;align-items:center;gap:24px'>
          <div class='disp' style='background:{RED};color:{WHITE};font-size:54px;padding:18px 26px;border-radius:18px;line-height:1;white-space:nowrap;{a('pop', .45, rev + .3, 'cubic-bezier(.3,1.5,.5,1)')}'>{e['when']}</div>
          <div style='font-size:36px;font-weight:700;color:{WHITE};max-width:600px;line-height:1.2;text-shadow:0 2px 12px rgba(0,0,0,.5);{a('fadeUp', .45, rev + .45)}'>{" · ".join(x for x in [e.get("venue"), e.get("price")] if x).replace(" €", "&nbsp;€").replace("ab ", "ab&nbsp;")}</div></div></div>
      <div style='position:absolute;right:80px;top:1478px;font-size:22px;color:rgba(255,255,255,.75)'>{e['credit']}</div></div>""")
    # Outro: kurz, „Link in Bio“
    s = S[n + 1]
    html.append(f"""<div class='scene' data-s='{s}' data-e='{TOTAL}' style='background:{INK}'>
      <div style='position:absolute;left:80px;top:720px;line-height:.95'>{words("Mehr Events + Tickets", s + .05, 108, WHITE, .04)}</div>
      <div class='pill' style='position:absolute;left:80px;top:1010px;background:{RED};color:{WHITE};font-size:56px;padding:22px 44px;{a('pop', .5, s + .4, 'cubic-bezier(.3,1.5,.5,1)')}'>Link in Bio</div>
      <div class='pill' style='position:absolute;left:80px;top:1150px;background:{WHITE};color:{INK};font-size:40px;padding:18px 36px;{a('pop', .5, s + .7, 'cubic-bezier(.3,1.5,.5,1)')}'>@{C.HANDLE}</div>
      <img src='{LOGO_W}' style='position:absolute;right:60px;top:1110px;height:380px;{a('pop', .6, s + .5, 'cubic-bezier(.3,1.5,.5,1)')}'></div>""")
    # Kopfzeile, immer sichtbar (Carl: „Heute in Frankfurt“ muss immer dastehen)
    html.append(f"""<div style='position:absolute;left:80px;top:200px;z-index:20'>
      <div class='disp' style='display:inline-block;background:{RED};color:{WHITE};font-size:{wsz}px;padding:14px 26px 6px;border-radius:14px'>{word}</div>
      <div class='disp' style='color:{WHITE};font-size:66px;margin-top:14px;text-shadow:0 4px 20px rgba(0,0,0,.5)'>in {C.CITY}</div>
      <div style='color:{WHITE};font-size:30px;font-weight:700;margin-top:10px;letter-spacing:1px;text-transform:uppercase;text-shadow:0 2px 10px rgba(0,0,0,.6)'>{day}</div></div>""")
    # Schnitt-Blitz zwischen den Events
    html.append("".join(f"<div style='position:absolute;inset:0;background:{RED};z-index:10;{a('wipe', .4, bounds[i][0] - .2, 'cubic-bezier(.7,0,.3,1)')}'></div>" for i in range(1, n))
                + f"<div style='position:absolute;inset:0;background:{RED};z-index:10;{a('wipe', .4, S[n + 1] - .2, 'cubic-bezier(.7,0,.3,1)')}'></div>")
    A = C.ASSETS
    css = f"""@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(A/'fonts/archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:500;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-500-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:{W}px;height:{H}px;overflow:hidden;font-family:'SG';background:{INK};position:relative}}
.scene{{position:absolute;inset:0;overflow:hidden;visibility:hidden}} .disp{{font-family:'AB';text-transform:uppercase;line-height:.92;letter-spacing:-1px}}
.pill{{display:inline-block;padding:12px 26px;border-radius:999px;font-weight:700;font-size:34px;letter-spacing:1px;text-transform:uppercase}}
@keyframes up{{from{{transform:translateY(110%)}}to{{transform:none}}}} @keyframes pop{{0%{{transform:scale(0)}}100%{{transform:scale(1)}}}}
@keyframes fadeUp{{from{{transform:translateY(40px);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@keyframes kb{{from{{transform:scale(1.02)}}to{{transform:scale(1.12)}}}} 
@keyframes wipe{{0%{{transform:translateX(-100%)}}50%{{transform:translateX(0)}}100%{{transform:translateX(100%)}}}}"""
    return f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(html)}</body></html>"


def render(events, voice_files, out_mp4, work, fmt, day, start, chrome=None):
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True); fr = work / "frames"; fr.mkdir(exist_ok=True)
    for f in fr.glob("*.jpg"): f.unlink()
    D = [dur(v) + GAP for v in voice_files]
    D = [max(d, EVENT_MIN) if 1 <= i <= len(events) else d for i, d in enumerate(D)]
    S = [sum(D[:i]) for i in range(len(D))]; TOTAL = sum(D) + 0.5
    px = photos(events, work)
    (work / "reel.html").write_text(build_html(events, S, D, TOTAL, fmt, day, px, start))
    asyncio.run(_frames(work / "reel.html", fr, TOTAL, chrome))
    mux(voice_files, S, TOTAL, work, fr, out_mp4, cuts=range(2, len(S)))
    return dict(S=S, D=D, TOTAL=TOTAL, style="kurz")
