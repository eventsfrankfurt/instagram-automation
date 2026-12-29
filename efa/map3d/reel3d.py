"""3D-Reel: Kamerafahrt durch Frankfurt von Venue zu Venue (Carl, 29.12.2026).

Gleiche Sprachzeilen und Zeiten wie das Kurz-Reel (efa/short.py): [„Heute in Frankfurt!“, Event 1 … n, Outro], das erste Event
ist ab Sekunde 0 zu sehen, die Kopfzeile steht die ganze Zeit oben. Je Event leuchtet die Venue im Stadtmodell rot, ein Strich
führt vom Dach nach oben zur gerahmten Karte mit Event-Bild, Zeit und Titel; am Gebäude steht der Name der Location.
"""
import asyncio, functools, http.server, json, os, pathlib, re, subprocess, threading, time
from .. import config as C
from ..design import b64, uri, LOGO_W
from ..reel import a, words, dur, mux
from . import flug

RED, WHITE, INK = C.RED, C.WHITE, C.INK
W, H, FPS = 1080, 1920, 30
GAP, EVENT_MIN = 0.35, 3.5
CARD_W, PHOTO_H, CARD_BOTTOM = 800, 450, 1092
WORKERS = int(os.environ.get("MAP3D_WORKERS", "2"))
CHROME_ARGS = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
POP = "cubic-bezier(.3,1.4,.5,1)"


def card_photo(src, dst, w=CARD_W - 16, h=PHOTO_H):
    """Querformat füllt den Rahmen; Plakate und quadratische Bilder ganz zeigen, dahinter dasselbe Bild unscharf."""
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(src).convert("RGB"); asp = im.width / im.height
    def cover(q):
        r = max(w / q.width, h / q.height); q = q.resize((round(q.width * r) + 1, round(q.height * r) + 1), Image.LANCZOS)
        l, t = (q.width - w) // 2, int((q.height - h) * .4); return q.crop((l, t, l + w, t + h))
    if asp >= 1.2:
        out = cover(im)
    else:
        out = ImageEnhance.Brightness(cover(im).filter(ImageFilter.GaussianBlur(26))).enhance(.55)
        r = h / im.height; fg = im.resize((round(im.width * r), h), Image.LANCZOS); out.paste(fg, ((w - fg.width) // 2, 0))
    out.save(dst, quality=92); return uri(dst)


def _title(t):
    """„Der Nussknacker - Der Nussknacker“ → einmal."""
    p = [x.strip() for x in re.split(r"\s[-–|]\s", t)]
    return p[0] if len(p) == 2 and p[0].lower() == p[1].lower() else t


def timing(voice_files, n):
    D = [dur(v) + GAP for v in voice_files]
    D = [max(d, EVENT_MIN) if 1 <= i <= n else d for i, d in enumerate(D)]
    S = [sum(D[:i]) for i in range(len(D))]
    return S, D, sum(D) + 0.9


def scene(events, bounds, total):
    city = flug.City(); vs, shots = [], []
    for e in events:
        geo = e.get("geo") or flug.geocode(e.get("venue") or "")
        if geo:
            v = city.venue(*geo); s = flug.shot(city, v)
        else:      # kein Ort bekannt: Skyline zeigen, ohne Markierung
            v = dict(x=flug.SKYLINE[0], y=flug.SKYLINE[1], h=2.0, r=18.0, parts=[], box=None, none=True)
            s = dict(x=v["x"], y=v["y"], z=80.0, d=1500.0, th=2.9, pitch=.35, vis=1.0)
        vs.append(v); shots.append(s)
        print(f"3D: {e.get('venue')}: {'Gebäude gefunden' if v['parts'] else ('nur Punkt' if geo else 'KEIN ORT')}, Höhe {v['h']:.0f} m, freie Sicht {s['vis']:.0%}")
    P = flug.path(city, shots, bounds, total, FPS)
    lead = [0.0] + [flug.flight(shots[i - 1], shots[i]) for i in range(1, len(shots))] + [1.6]
    return city, vs, P, lead


def build_html(events, vs, P, lamps, lead, S, bounds, total, fmt, day, px, start):
    from ..short import head
    n, word = len(events), head(fmt, start); html, E = [], []
    for i, (e, v) in enumerate(zip(events, vs)):
        s, end = bounds[i]
        arr = -.75 if i == 0 else s + lead[i] * .20            # Karte klappt auf, während die Kamera ankommt
        out = end - lead[i + 1] * .50                          # weg, bevor der nächste Flug losgeht
        v.update(t0=arr - .05, t1=out + .30, rise=.55)
        E.append(dict(a=round(arr, 3), o=round(out, 3), none=bool(v.get("none"))))
        k = e.get("kind") if e.get("kind") not in (None, "", "Event", "Events") else e.get("tag")
        tag = re.sub(r"\s*\(.*?\)", "", k or "").strip()
        meta = " · ".join(x for x in (tag, e.get("price")) if x).replace(" €", "&nbsp;€").replace("ab ", "ab&nbsp;")
        venue = re.sub(r"\s*\(.*?\)", "", e.get("venue") or "").strip()
        html.append(f"""<div class='card' id='c{i}'><div class='cin' style='{a('unfold', .5, arr + .16, POP)}'>
      <div class='ph'><img src='{px[i]}' style='{a('kb', end - arr, arr, 'linear')}'><span class='cr'>{e.get('credit') or ''}</span></div>
      <div class='tx'><div class='row'><span class='when' style='{a('pop', .4, arr + .28, POP)}'>{e['when']}</span><span class='meta' style='{a('fadeUp', .35, arr + .34)}'>{meta}</span></div>
      <div class='ti' style='{a('fadeUp', .4, arr + .30)}'>{_title(e['title'])}</div></div></div></div>
      <div class='pin' id='p{i}'><div style='{a('pop', .45, arr + .30, POP)}'><svg viewBox='0 0 24 24' width='34' height='34'><path fill='{WHITE}' d='M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.6A2.6 2.6 0 1 1 12 6.4a2.6 2.6 0 0 1 0 5.2z'/></svg><span>{venue}</span></div></div>""")
    segs = "".join(f"<div class='seg'><div style='{a('bar', bounds[k][1] - bounds[k][0], bounds[k][0], 'linear')}'></div></div>" for k in range(n))
    s = S[n + 1]; wsz = min(92, int(540 / (0.80 * len(word))))
    html.append(f"""<div id='bars' style='{a('out', .3, s)}'>{segs}</div>
      <div id='head' style='{a('out', .3, s)}'><div class='disp' style='background:{RED};color:{WHITE};font-size:{wsz}px;padding:16px 24px 8px;border-radius:14px;white-space:nowrap'>{word}</div>
      <div><div class='disp' style='color:{WHITE};font-size:44px;white-space:nowrap'>in {C.CITY}</div><div class='day'>{day}</div></div></div>
      <div id='outro' style='{a('in', .3, s + .1)}'><div style='line-height:.95'>{words("Mehr Events + Tickets", s + .25, 108, WHITE, .05)}</div>
      <div class='pill' style='background:{RED};color:{WHITE};font-size:56px;padding:22px 44px;margin-top:44px;{a('pop', .5, s + .6, POP)}'>Link in Bio</div><br>
      <div class='pill' style='background:{WHITE};color:{INK};font-size:40px;padding:18px 36px;margin-top:26px;{a('pop', .5, s + .85, POP)}'>@{C.HANDLE}</div></div>
      <img id='logo' src='{LOGO_W}' style='{a('pop', .6, s + .7, POP)}'><div id='osm' style='{a('in', .3, s + .3)}'>3D-Karte: © OpenStreetMap · Geobasis Hessen</div>""")
    cfg = dict(accent=RED, fov=flug.FOV, shift=flug.SHIFT, fps=FPS, path=[[round(float(x), 2) for x in r] for r in P], lamps=lamps,
               venues=[{k: v[k] for k in ("x", "y", "h", "r", "ax", "ay", "parts", "box", "t0", "t1", "rise") if k in v} if not v.get("none") else dict(x=v["x"], y=v["y"], h=2, r=18, parts=[], box=None, t0=-2, t1=-1, rise=1) for v in vs])
    F = C.ASSETS / "fonts"
    css = f"""@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(F/'archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:500;src:url(data:font/woff2;base64,{b64(F/'space-grotesk-latin-500-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(F/'space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:{W}px;height:{H}px;overflow:hidden;font-family:'SG';background:#0a1024;position:relative}}
#city,#ln{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;display:block}}
#sh{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(6,9,24,.62) 0%,rgba(6,9,24,.20) 22%,rgba(6,9,24,0) 34%,rgba(6,9,24,0) 80%,rgba(6,9,24,.5) 100%)}}
.disp{{font-family:'AB';text-transform:uppercase;line-height:.92;letter-spacing:-1px}} .pill{{display:inline-block;border-radius:999px;font-weight:700;letter-spacing:1px;text-transform:uppercase}}
#bars{{position:absolute;left:80px;right:80px;top:150px;display:flex;gap:10px}} .seg{{flex:1;height:8px;border-radius:4px;background:rgba(255,255,255,.28);overflow:hidden}} .seg div{{height:100%;background:#fff;transform-origin:left}}
#head{{position:absolute;left:80px;right:60px;top:186px;display:flex;align-items:center;gap:24px;text-shadow:0 3px 18px rgba(0,0,0,.45)}} .day{{color:#fff;font-size:26px;font-weight:700;margin-top:6px;letter-spacing:.5px;white-space:nowrap;text-transform:uppercase}}
.card{{position:absolute;left:{(W - CARD_W) // 2}px;width:{CARD_W}px;bottom:{H - CARD_BOTTOM}px;perspective:1600px;visibility:hidden}}
.cin{{background:{INK};border:8px solid #fff;border-radius:34px;overflow:hidden;transform-origin:50% 100%;box-shadow:0 0 0 3px {RED},0 0 70px rgba(225,37,27,.55),0 30px 80px rgba(0,0,0,.55)}}
.ph{{position:relative;height:{PHOTO_H}px;overflow:hidden}} .ph img{{width:100%;height:100%;object-fit:cover;display:block}} .cr{{position:absolute;right:12px;bottom:10px;font-size:19px;color:rgba(255,255,255,.85);background:rgba(0,0,0,.45);padding:2px 9px;border-radius:7px}}
.tx{{padding:24px 28px 28px}} .row{{display:flex;align-items:center;gap:20px;margin-bottom:18px}} .when{{font-family:'AB';background:{RED};color:#fff;font-size:42px;line-height:1;padding:13px 20px;border-radius:14px;white-space:nowrap}}
.meta{{color:rgba(255,255,255,.88);font-weight:700;font-size:31px;line-height:1.15}} .ti{{font-family:'AB';text-transform:uppercase;color:#fff;font-size:62px;line-height:.98;letter-spacing:-1px;overflow-wrap:break-word}}
.pin{{position:absolute;left:0;top:0;visibility:hidden}} .pin>div{{display:flex;align-items:center;gap:10px;background:{RED};color:#fff;font-weight:700;font-size:36px;padding:12px 26px 12px 18px;border-radius:999px;white-space:nowrap;max-width:900px;box-shadow:0 8px 30px rgba(0,0,0,.45);transform-origin:50% 0}}
#outro{{position:absolute;left:80px;top:300px;right:60px}} #logo{{position:absolute;right:70px;top:560px;height:330px}} #osm{{position:absolute;left:84px;top:790px;font-size:23px;color:rgba(255,255,255,.8)}}
@keyframes up{{from{{transform:translateY(110%)}}to{{transform:none}}}} @keyframes pop{{0%{{transform:scale(0)}}100%{{transform:scale(1)}}}} @keyframes unfold{{0%{{transform:scale(.05,.02);opacity:0}}30%{{opacity:1}}100%{{transform:none;opacity:1}}}}
@keyframes fadeUp{{from{{transform:translateY(30px);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}} @keyframes kb{{from{{transform:scale(1.01)}}to{{transform:scale(1.07)}}}}
@keyframes in{{from{{opacity:0}}to{{opacity:1}}}} @keyframes out{{from{{opacity:1}}to{{opacity:0}}}}"""
    js = f"""const E={json.dumps(E)},CB={CARD_BOTTOM},cl=(x,a,b)=>Math.min(b,Math.max(a,x)),$=q=>document.getElementById(q);
function fit(){{document.querySelectorAll('.ti').forEach(t=>{{let f=62;while(f>36&&(t.scrollHeight>f*.98*2+6||t.scrollWidth>t.clientWidth+1)){{f-=2;t.style.fontSize=f+'px';}}}});
 document.querySelectorAll('.pin>div').forEach(p=>{{let f=36;while(f>22&&p.offsetWidth>900){{f-=1;p.style.fontSize=f+'px';}}}});}}
window.seek=function(t){{
  for(const x of document.getAnimations()){{x.pause();x.currentTime=t*1000;}}
  const A=window.cityRender(t); let L='';
  E.forEach((e,i)=>{{const c=$('c'+i),p=$('p'+i),on=t>=e.a-.06&&t<e.o+.26; c.style.visibility=on?'visible':'hidden'; p.style.visibility=on&&!e.none?'visible':'hidden'; if(!on) return;
    const q=cl((t-e.o)/.24,0,1),z=q*q, [x,y]=A[i].top, fy=A[i].low, dx=cl((x-540)*.10,-60,60);
    c.style.transform=`translate(${{dx}}px,${{-z*60}}px) rotateY(${{cl((x-540)*.012,-7,7)}}deg) scale(${{1-z*.25}})`; c.style.opacity=1-z;
    if(e.none) return;
    const pw=p.firstChild.offsetWidth, py=cl(fy+14,1300,1440); p.style.transform=`translate(${{cl(x-pw/2,60,1080-60-pw)}}px,${{py}}px)`; p.style.opacity=1-z;
    const g=1-Math.pow(1-cl((t-e.a+.05)/.24,0,1),3), X=540+dx, Y=CB, ex=x+(X-x)*g, ey=y+(Y-y)*g, o=1-z;
    L+=`<g opacity="${{o}}"><path d="M${{x}} ${{y}}L${{ex}} ${{ey}}" stroke="{RED}" stroke-width="18" opacity=".55" filter="url(#b)"/><path d="M${{x}} ${{y}}L${{ex}} ${{ey}}" stroke="#fff" stroke-width="6" stroke-linecap="round"/>`+
       `<circle cx="${{x}}" cy="${{y}}" r="${{20+7*Math.sin((t-e.a)*6)}}" fill="none" stroke="{RED}" stroke-width="5"/><circle cx="${{x}}" cy="${{y}}" r="12" fill="#fff"/></g>`;
  }}); $('ls').innerHTML=L; }};
window.ready=(async()=>{{while(!window.cityReady) await new Promise(r=>setTimeout(r,30)); await window.cityReady; await document.fonts.ready; await Promise.all([...document.images].map(i=>i.decode().catch(()=>0))); fit(); window.seek(0); return true;}})();"""
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body><canvas id='city'></canvas><div id='sh'></div>"
            f"<svg id='ln' viewBox='0 0 {W} {H}'><defs><filter id='b' filterUnits='userSpaceOnUse' x='0' y='0' width='{W}' height='{H}'><feGaussianBlur stdDeviation='9'/></filter></defs><g id='ls'></g></svg>{''.join(html)}"
            f"<script>window.CITY={json.dumps(cfg)}</script><script type='module' src='/city.js'></script><script>{js}</script></body></html>")


class _Server:
    """Kleiner lokaler Webserver: Seite, Engine und Stadtdaten (Chrome darf Dateien nicht direkt per fetch laden)."""
    def __init__(self, page):
        roots = {"/reel.html": pathlib.Path(page), "/city.js": flug.HERE / "city.js", "/three.module.js": C.ASSETS / "three" / "three.module.js", "/three.core.js": C.ASSETS / "three" / "three.core.js"}
        class Q(http.server.SimpleHTTPRequestHandler):
            def translate_path(self, p):
                p = p.split("?")[0]; return str(roots.get(p) or flug.DATA / pathlib.Path(p).name)
            def log_message(self, *x): pass
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); self.url = f"http://127.0.0.1:{self.s.server_address[1]}/reel.html"
        threading.Thread(target=self.s.serve_forever, daemon=True).start()

    def close(self): self.s.shutdown()


async def _frames(url, fr, frames, workers):
    from playwright.async_api import async_playwright
    chrome = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None)
    async with async_playwright() as p:
        async def work(part):
            b = await p.chromium.launch(executable_path=chrome, args=CHROME_ARGS)
            pg = await b.new_page(viewport={"width": W, "height": H}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:300]))
            pg.on("console", lambda m: err.append(m.text[:300]) if m.type == "error" and "404" not in m.text else None)
            await pg.goto(url)
            try:
                await pg.wait_for_function("window.ready", timeout=60000); await pg.evaluate("window.ready")
            except Exception as x:
                raise SystemExit(f"3D-Szene lädt nicht: {err or x}")
            for k in part:
                await pg.evaluate(f"seek({k / FPS})")
                await pg.screenshot(path=str(pathlib.Path(fr) / f"f{k:05d}.jpg"), type="jpeg", quality=92)
            await b.close()
        await asyncio.gather(*[work(frames[w::workers]) for w in range(min(workers, len(frames)))])


def render(events, voice_files, out_mp4, work, fmt, day, start, only=None):
    """only: Liste von Sekunden → nur diese Bilder (Vorschau), sonst das ganze Reel mit Ton."""
    work = pathlib.Path(work); fr = work / "frames"; fr.mkdir(parents=True, exist_ok=True)
    for f in fr.glob("*.jpg"): f.unlink()
    n = len(events); S, D, total = timing(voice_files, n)
    bounds = [(0.0, S[2])] + [(S[i + 1], S[i + 2]) for i in range(1, n)]
    city, vs, P, lead = scene(events, bounds, total)
    px = [card_photo(e["photo"], work / f"card{i}.jpg") for i, e in enumerate(events)]
    (work / "reel.html").write_text(build_html(events, vs, P, city.lamps(), lead, S, bounds, total, fmt, day, px, start), encoding="utf8")
    srv = _Server(work / "reel.html"); t0 = time.time()
    frames = [int(t * FPS) for t in only] if only else list(range(int(total * FPS)))
    asyncio.run(_frames(srv.url, fr, frames, WORKERS)); srv.close()
    print(f"3D: {len(frames)} Bilder in {time.time() - t0:.0f} s")
    if only: return dict(S=S, D=D, TOTAL=total)
    mux(voice_files, S, total, work, fr, out_mp4, cuts=range(2, len(S)))
    return dict(S=S, D=D, TOTAL=total, style="3d")
