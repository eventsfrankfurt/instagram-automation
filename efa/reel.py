"""Motion-Graphics-Reel (1080x1920) aus Event-Liste + Sprachzeilen. Optional Teaser-Modus mit Verpixelung."""
import asyncio, json, pathlib, re, subprocess
from PIL import Image
from . import config as C
from .design import b64, uri, LOGO_W

RED, WHITE, CREAM, INK = C.RED, C.WHITE, C.CREAM, C.INK
FPS, PAD = 30, 0.3

def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode())

def framed(src, W, H, aspect=None, bg=None):
    """Bild auf W×H bringen: zuschneiden, wenn das Format passt (±12 %), sonst ganz zeigen auf unscharfem Hintergrund."""
    import math
    from PIL import ImageFilter, ImageEnhance
    im = Image.open(src).convert("RGB")
    aspect = aspect or im.width / im.height
    def cover(img):
        r = max(W / img.width, H / img.height); img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
        l, t = (img.width - W) // 2, (img.height - H) // 2
        return img.crop((l, t, l + W, t + H))
    if abs(math.log(aspect / (W / H))) < 0.12:
        return cover(im)
    if isinstance(bg, dict):   # Füllfarbe der Seite, an der aufgefüllt wird
        bg = bg.get("lr") if aspect < W / H else bg.get("tb")
    bg = Image.new("RGB", (W, H), bg) if bg else ImageEnhance.Brightness(cover(im).filter(ImageFilter.GaussianBlur(28))).enhance(0.62)
    r = min(W / im.width, H / im.height); fg = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    return bg

def pixel_versions(src, dst_dir, key, W=900, H=640, aspect=None, bg=None):
    im = framed(src, W, H, aspect, bg)
    out = []
    for lvl, bw in [(0, 0), (1, 10), (2, 22), (3, 45)]:
        p = pathlib.Path(dst_dir) / f"{key}_{lvl}.jpg"
        (im if lvl == 0 else im.resize((W // bw, H // bw), Image.BILINEAR).resize((W, H), Image.NEAREST)).save(p, quality=88)
        out.append(uri(p))
    return out

def a(name, d, start, ease="cubic-bezier(.2,.9,.25,1)"):
    return f"animation:{name} {d}s {ease} {start:.3f}s both"

def words(text, start, size, color, step=0.07):
    return "".join(f"<span style='display:inline-block;overflow:hidden;vertical-align:top;font-size:{size}px;margin-right:.22em'>"
                   f"<span class='disp' style='display:inline-block;font-size:{size}px;color:{color};{a('up', .45, start + k*step)}'>{w}</span></span>"
                   for k, w in enumerate(text.split()))

def build_html(events, S, D, TOTAL, fmt, teaser, intro_title, intro_pill, px, hook=None):
    n = len(events)
    def pixel_stack(k, reveal):
        out = f"<img src='{px[k][0]}' style='position:absolute;inset:0;width:900px;height:640px;object-fit:cover'>"
        if not teaser: return out
        for m, lvl in enumerate([1, 2, 3]):
            out += f"<img src='{px[k][lvl]}' style='position:absolute;inset:0;width:900px;height:640px;object-fit:cover;{a('hide', .01, reveal + (2 - m) * .14, 'steps(1)')}'>"
        return out
    def progress(i, s, d, dark):
        base = "rgba(255,255,255,.28)" if dark else "rgba(28,28,30,.18)"; fill = WHITE if dark else RED; segs = ""
        for k in range(n):
            inner = (f"<div style='height:100%;background:{fill}'></div>" if k < i else
                     f"<div style='height:100%;background:{fill};transform-origin:left;{a('bar', d, s, 'linear')}'></div>" if k == i else "")
            segs += f"<div style='flex:1;height:8px;border-radius:4px;background:{base};overflow:hidden'>{inner}</div>"
        return f"<div style='position:absolute;left:70px;right:70px;top:110px;display:flex;gap:10px'>{segs}</div>"
    # Intro
    s, d = S[0], D[0]
    tiles = ""
    if teaser:
        normal = list(range(n - 2))[:6]
        slots = normal + [None] * (6 - len(normal)) + [n - 2, n - 1]
        for m, idx in enumerate(slots):
            r, c = divmod(m, 2); x, y = 80 + c * 470, 640 + r * 290; dl = s + 0.25 + m * 0.06
            if idx is None:
                tiles += f"<div style='position:absolute;left:{x}px;top:{y}px;width:450px;height:270px;border-radius:24px;background:{RED};display:flex;align-items:center;justify-content:center;{a('pop', .4, dl, 'cubic-bezier(.3,1.5,.5,1)')}'><div class='disp' style='color:{WHITE};font-size:150px'>?</div></div>"; continue
            top = idx >= n - 2
            tiles += (f"<div style='position:absolute;left:{x}px;top:{y}px;width:450px;height:270px;border-radius:24px;overflow:hidden;{'border:7px solid ' + RED + ';' if top else ''}{a('pop', .4, dl, 'cubic-bezier(.3,1.5,.5,1)')}'>"
                      f"<img src='{px[idx][3]}' style='width:100%;height:100%;object-fit:cover'>"
                      + (f"<div class='pill' style='position:absolute;left:16px;top:16px;background:{RED};color:{WHITE};font-size:24px;padding:8px 18px'>Must See</div>" if top else "") + "</div>")
    else:
        tiles = f"<img src='{LOGO_W}' style='position:absolute;right:70px;top:1150px;height:440px;{a('pop', .6, s + 1.0, 'cubic-bezier(.3,1.5,.5,1)')}'>"
    intro_bg = {"wochenende": INK, "morgen": INK, "monat": RED, "heute": RED}.get(fmt, CREAM)
    intro_fg = INK if intro_bg == CREAM else CREAM
    html = [f"""<div class='scene' data-s='{s}' data-e='{s+d}' style='background:{intro_bg}'>
      <div class='pill' style='position:absolute;left:80px;top:170px;background:{RED if intro_bg != RED else WHITE};color:{WHITE if intro_bg != RED else RED};{a('pop', .4, s+.05, 'cubic-bezier(.3,1.5,.5,1)')}'>{intro_pill}</div>
      <div style='position:absolute;left:80px;right:60px;top:270px;line-height:.95'>{words(intro_title, s+.05, 140 if len(intro_title) <= 18 else 110, intro_fg, .06)}</div>{tiles}</div>"""]
    # Hook mit eigener Mechanik (Pool-Hook, Carl 10.12.2026) ersetzt das Intro
    from .gens import hookfx
    fx = hookfx.scene("events.frankfurt", dict(hook=hook, events=events, account="events.frankfurt"), S[0], D[0],
                      f"<div class='scene' data-s='{S[0]}' data-e='{S[0] + D[0]}' style='background:{INK}'>",
                      f"<div class='pill' style='position:absolute;left:80px;top:150px;background:{RED};color:{WHITE};{a('pop', .4, S[0] + .05, 'cubic-bezier(.3,1.5,.5,1)')}'>{intro_pill}</div>",
                      voff=0.1, vdur=D[0] - 0.3, touri=uri)
    if fx:
        html = [fx]
    # Events
    for i, e in enumerate(events):
        s, d = S[i + 1], D[i + 1]
        top = teaser and i >= n - 2
        dark = (i % 2 == 1) and not top
        bg = RED if top else (INK if dark else CREAM); fg = WHITE if top else (CREAM if dark else INK)
        rev = s + (e.get("reveal_delay") or (0.9 if top else 0.55))
        num = f"#{n - i}" if top else f"{i+1:02d}"
        k = e.get("kind") if e.get("kind") not in (None, "", "Event", "Events") else e["tag"]
        tag = f"Must See #{n - i}" if top else re.sub(r"\s*\(.*?\)", "", k or "").strip()   # kurz, ohne Klammern
        flash = f"<div style='position:absolute;inset:0;background:#fff;opacity:0;animation:flash .5s ease-out {rev:.3f}s forwards'></div>" if top else ""
        tb, tf = (WHITE, RED) if top else (fg, bg)
        tsz = 86 if len(e["title"]) < 22 else 74
        html.append(f"""<div class='scene' data-s='{s}' data-e='{s+d}' style='background:{bg}'>{progress(i, s, d, dark or top)}
      <div style='position:absolute;left:80px;top:200px;overflow:hidden'><div class='disp' style='font-size:230px;color:{WHITE if top else RED};letter-spacing:-4px;{a('slideL', .45, s)}'>{num}</div></div>
      <div class='pill' style='position:absolute;right:80px;top:290px;max-width:520px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:block;background:{tb};color:{tf};transform-origin:right center;{a('pop', .45, s+.15, 'cubic-bezier(.3,1.5,.5,1)')}'>{tag}</div>
      <div style='position:absolute;left:90px;top:540px;width:900px;height:640px;border-radius:36px;overflow:hidden;{'border:8px solid #fff;' if top else ''}{a('cardIn', .6, s+.2)}'>
        <div style='position:absolute;inset:0;{a('kb', d, s, 'linear')}'>{pixel_stack(i, rev)}</div>{flash}
        <div style='position:absolute;right:16px;bottom:12px;font-size:22px;color:#fff;background:rgba(0,0,0,.5);padding:3px 10px;border-radius:8px'>{e['credit']}</div></div>
      <div style='position:absolute;left:90px;right:90px;top:1250px;display:flex;flex-direction:column;gap:36px'>
        <div style='line-height:.95'>{words(e['title'], rev+.1, tsz, fg)}</div>
        <div style='display:flex;align-items:center;gap:28px'>
          <div class='disp' style='background:{WHITE if top else RED};color:{RED if top else WHITE};font-size:58px;padding:20px 28px;border-radius:20px;line-height:1;white-space:nowrap;{a('pop', .45, rev+.3, 'cubic-bezier(.3,1.5,.5,1)')}'>{e['when']}</div>
          <div style='font-size:40px;font-weight:500;color:{fg};max-width:560px;line-height:1.2;{a('fadeUp', .45, rev+.45)}'>{e['info']}</div></div></div></div>""")
    # Outro
    s = S[-1]
    rows = "".join(f"<div style='overflow:hidden'><div class='disp' style='font-size:138px;color:{c};{a('up', .5, s+.1+k*.28)}'>{t}</div></div>" for k, (t, c) in enumerate([("Speichern.", WHITE), ("Teilen.", CREAM), ("Hingehen.", WHITE)]))
    html.append(f"""<div class='scene' data-s='{s}' data-e='{TOTAL}' style='background:{RED}'><div style='position:absolute;left:80px;top:360px'>{rows}</div>
      <div class='pill' style='position:absolute;left:80px;top:1060px;background:{WHITE};color:{RED};font-size:46px;padding:20px 40px;{a('pop', .5, s+1.0, 'cubic-bezier(.3,1.5,.5,1)')}'>@{C.HANDLE}</div>
      <div class='pill' style='position:absolute;left:80px;top:1190px;background:{INK};color:{WHITE};font-size:46px;padding:20px 40px;{a('pop', .5, s+1.3, 'cubic-bezier(.3,1.5,.5,1)')}'>Link in Bio</div>
      <img src='{LOGO_W}' style='position:absolute;right:60px;top:1130px;height:460px;{a('pop', .6, s+.6, 'cubic-bezier(.3,1.5,.5,1)')}'></div>""")
    html.append("".join(f"<div style='position:absolute;inset:0;background:{RED if k%2 else INK};z-index:50;{a('wipe', .45, S[k]-0.22, 'cubic-bezier(.7,0,.3,1)')}'></div>" for k in range(1, len(S))))
    A = C.ASSETS
    css = f"""@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(A/'fonts/archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:500;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-500-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(A/'fonts/space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1080px;height:1920px;overflow:hidden;font-family:'SG';background:{INK};position:relative}}
.scene{{position:absolute;inset:0;overflow:hidden;visibility:hidden}} .disp{{font-family:'AB';text-transform:uppercase;line-height:.92;letter-spacing:-1px}}
.pill{{display:inline-block;padding:14px 30px;border-radius:999px;font-weight:700;font-size:34px;letter-spacing:1px;text-transform:uppercase}}
@keyframes up{{from{{transform:translateY(110%)}}to{{transform:none}}}} @keyframes slideL{{from{{transform:translateX(-110%)}}to{{transform:none}}}}
@keyframes pop{{0%{{transform:scale(0)}}100%{{transform:scale(1)}}}} @keyframes cardIn{{from{{transform:translateY(180px) scale(.9);opacity:0}}to{{transform:none;opacity:1}}}}
@keyframes fadeUp{{from{{transform:translateY(40px);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@keyframes kb{{from{{transform:scale(1)}}to{{transform:scale(1.08)}}}} @keyframes hide{{from{{opacity:1}}to{{opacity:0}}}} @keyframes flash{{from{{opacity:.9}}to{{opacity:0}}}}
@keyframes wipe{{0%{{transform:translateX(-100%)}}50%{{transform:translateX(0)}}100%{{transform:translateX(100%)}}}}"""
    return f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(html)}</body></html>"

JS = """t => { document.querySelectorAll('.scene').forEach(s => { s.style.visibility = (t >= +s.dataset.s && t < +s.dataset.e) ? 'visible' : 'hidden'; });
  document.getAnimations().forEach(an => { an.pause(); an.currentTime = t * 1000; }); }"""

async def _frames(html_path, frames_dir, total, chrome):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        import os
        chrome = chrome or os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
        b = await p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        await pg.goto(pathlib.Path(html_path).as_uri()); await pg.wait_for_timeout(600)
        for k in range(int(total * FPS)):
            await pg.evaluate(JS, k / FPS)
            await pg.screenshot(path=str(pathlib.Path(frames_dir) / f"f{k:05d}.jpg"), type="jpeg", quality=90)
        await b.close()

def render(events, voice_files, out_mp4, work, fmt, teaser, intro_title, intro_pill, chrome=None, hook=None):
    work = pathlib.Path(work); (work / "px").mkdir(parents=True, exist_ok=True); fr = work / "frames"; fr.mkdir(exist_ok=True)
    for f in fr.glob("*.jpg"): f.unlink()
    pace = C.ACCOUNT_CFG.get("pace", {})   # Tempo je Account: Pause nach jeder Zeile, Mindestlänge je Event-Karte
    pad, card_min = float(pace.get("pad", PAD)), float(pace.get("card_min", 0))
    D = [dur(v) + pad for v in voice_files]
    D = [max(d, card_min) if 0 < i < len(D) - 1 else d for i, d in enumerate(D)]
    S = [sum(D[:i]) for i in range(len(D))]; TOTAL = sum(D) + 0.6
    px = [pixel_versions(e["photo"], work / "px", f"e{i}", aspect=e.get("photo_aspect"), bg=e.get("photo_bg")) for i, e in enumerate(events)]
    for i, e in enumerate(events):
        if teaser and i >= len(events) - 2:
            e["reveal_delay"] = min(2.6, max(0.9, D[i + 1] * 0.4)) if i == len(events) - 2 else 0.9
    (work / "reel.html").write_text(build_html(events, S, D, TOTAL, fmt, teaser, intro_title, intro_pill, px, hook))
    asyncio.run(_frames(work / "reel.html", fr, TOTAL, chrome))
    mux(voice_files, S, TOTAL, work, fr, out_mp4)
    return dict(S=S, D=D, TOTAL=TOTAL)

def mux(voice_files, S, TOTAL, work, fr, out_mp4, cuts=None, fx=(), bed=None):
    """Ton: Stimme + Whoosh bei jedem Szenenwechsel (cuts, Standard: jeder Satz), Effekte unter der Stimme leiser; dann Bilder + Ton → mp4.
    fx: Akzente [(Datei, Sekunde, Lautstärke)], die neben der Stimme hörbar bleiben (nicht abgesenkt).
    bed: (Datei, Lautstärke) durchgehende Geräusch-Spur (z. B. Feuerwerk), unter der Stimme leiser."""
    work = pathlib.Path(work)
    inputs, filt, k, vl, sl = [], [], 0, [], []
    for i, v in enumerate(voice_files):
        off = S[i] + (0.1 if i == 0 else 0.12)
        inputs += ["-i", str(v)]; filt.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={int(off*1000)}:all=1[v{k}]"); vl.append(f"[v{k}]"); k += 1
    for i in (cuts if cuts is not None else range(1, len(S))):
        inputs += ["-i", str(C.ASSETS / "whoosh.wav")]
        filt.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.5,adelay={int(max(S[i]-0.96,0)*1000)}:all=1[s{k}]"); sl.append(f"[s{k}]"); k += 1
    if bed:
        inputs += ["-i", str(bed[0])]; filt.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,volume={bed[1]}[s{k}]"); sl.append(f"[s{k}]"); k += 1
    xl = []
    for f, t, v in fx:
        inputs += ["-i", str(f)]
        filt.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=stereo,volume={v},adelay={int(max(t,0)*1000)}:all=1[x{k}]"); xl.append(f"[x{k}]"); k += 1
    filt += ["".join(vl) + f"amix=inputs={len(vl)}:normalize=0,apad=whole_dur={TOTAL:.2f}[voice]",
             "".join(sl) + f"amix=inputs={len(sl)}:normalize=0,apad=whole_dur={TOTAL:.2f}[fx]",
             "[voice]asplit[vm][vk]", "[fx][vk]sidechaincompress=threshold=0.03:ratio=6:attack=5:release=250[fxd]",
             f"[vm][fxd]{''.join(xl)}amix=inputs={2 + len(xl)}:normalize=0,atrim=0:{TOTAL:.2f},loudnorm=I=-14:TP=-1.5[out]"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]", "-ar", "44100", "-ac", "2", str(work / "mix.wav")], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", str(fr / "f%05d.jpg"), "-i", str(work / "mix.wav"), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4)], check=True)
