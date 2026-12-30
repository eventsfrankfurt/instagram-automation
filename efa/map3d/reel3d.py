"""3D-Reel: Kamerafahrt durch Frankfurt von Venue zu Venue (Carl, 29.12.2026).

Gleiche Sprachzeilen wie das Kurz-Reel (efa/short.py): [„Heute in Frankfurt!“, Event 1 … n, Outro].
Einstieg (Carl, 29.12.2026): Zur ersten Zeile sieht man die Stadt von oben, an jeder Venue schlägt nacheinander ein Lichtstrahl
mit Pin ein (im Takt der Musik, die erste Venue zuletzt), dann stürzt die Kamera zum ersten Event – genau dort fällt der Drop.
Je Event leuchtet die Venue im Stadtmodell rot, ein Strich führt vom Dach nach oben zur gerahmten Karte mit Event-Bild, Zeit und
Titel; am Gebäude steht der Name der Location. Die Strahlen der noch kommenden Venues bleiben als Wegweiser stehen.
Top-5-Listen (Carl, 30.12.2026) fliegen genauso von Spot zu Spot: Pins mit Platznummer, auf der Karte Platz, Name, Stadtteil und die
drei Punkte, die erscheinen, wenn die Stimme sie sagt (render(…, top=…), Aufruf aus efa/top5.py).
Am 31.12. (Kopfzeile „Silvester“) ist es Nacht, über der Stadt läuft ein Feuerwerk mit Ton und im Schlussbild steht das neue Jahr am Himmel (feuerwerk.py).
"""
import asyncio, functools, html as H_, http.server, json, math, os, pathlib, re, subprocess, threading, time
from .. import config as C
from ..design import b64, uri, LOGO_W
from ..reel import a, words, dur, mux
from . import feuerwerk, flug

RED, WHITE, INK = C.RED, C.WHITE, C.INK
W, H, FPS = 1080, 1920, 30
GAP, EVENT_MIN = 0.35, 3.5
FALL, FLY = 0.24, 1.7        # Sekunden, die ein Strahl fällt · Sturzflug vom Überblick zur ersten Venue (flug.flight)
CARD_W, PHOTO_H, SPOT_H, CARD_BOTTOM = 800, 450, 330, 1092
WORKERS = int(os.environ.get("MAP3D_WORKERS") or min(4, os.cpu_count() or 2))
# Bewusst ohne --use-gl/--use-angle=swiftshader: damit zeichnet Chrome ALLES per Software-Grafik statt nur die 3D-Szene (gemessen 30.12.2026: 2,5 statt 0,7 s je Bild)
CHROME_ARGS = ["--no-sandbox", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
# Mesa/llvmpipe statt SwiftShader: auf GitHub 2–2,5x schneller (gemessen 30.12.2026 auf 3 Rechnern), in Claude-Sitzungen langsamer
MESA_ARGS = ["--no-sandbox", "--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=gl-egl"]
MESA = os.environ.get("MAP3D_GL", "mesa" if os.environ.get("GITHUB_ACTIONS") else "") == "mesa"
STEP_S = 120      # Zeitlimit je Schritt; üblich sind 1–6 s je Bild und Browser
MAX_S = int(os.environ.get("MAP3D_MAX_S") or 2100)     # nach 35 min aufgeben → normales Kurz-Reel, bevor GitHub den ganzen Lauf abbricht und nichts gepostet wird
POP = "cubic-bezier(.3,1.4,.5,1)"


def card_photo(src, dst, w=CARD_W - 16, h=PHOTO_H):
    """Querformat füllt den Rahmen; Plakate, quadratische und sehr breite Bilder ganz zeigen (nichts abgeschnitten), dahinter dasselbe Bild unscharf."""
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(src).convert("RGB"); asp = im.width / im.height
    def cover(q):
        r = max(w / q.width, h / q.height); q = q.resize((round(q.width * r) + 1, round(q.height * r) + 1), Image.LANCZOS)
        l, t = (q.width - w) // 2, int((q.height - h) * .4); return q.crop((l, t, l + w, t + h))
    if 1.2 <= asp <= w / h * 1.04:
        out = cover(im)
    else:
        out = ImageEnhance.Brightness(cover(im).filter(ImageFilter.GaussianBlur(26))).enhance(.55)
        r = min(w / im.width, h / im.height); fg = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS); out.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    out.save(dst, quality=92); return uri(dst)


def _title(t):
    """„Der Nussknacker - Der Nussknacker“ → einmal."""
    p = [x.strip() for x in re.split(r"\s[-–|]\s", t)]
    return p[0] if len(p) == 2 and p[0].lower() == p[1].lower() else t


def intro(n, first=1.4, bpm=None):
    """Zeitplan des Einstiegs für n Einschläge → (Einschlag-Zeiten, Drop). Die Einschläge liegen auf den Achteln vor dem Drop
    (account.json → music.bpm), ab 6 auf den Sechzehnteln; der letzte kurz bevor die Kamera losfliegt."""
    bpm = float(bpm or ((C.ACCOUNT_CFG or {}).get("music") or {}).get("bpm") or 120); e8 = 30 / bpm; step = e8 if n <= 5 else e8 / 2
    hold = math.ceil((FLY * .70 + .30) / e8) * e8                       # letzter Einschlag → Drop (Flugbeginn = Drop − 0,7 · FLY): alle Pins stehen noch ≥ 0,3 s zusammen
    drop = max(.42 + hold + max(0, n - 1) * step, first + FLY * .2)     # frühestens, wenn „Heute in Frankfurt!“ gesprochen ist
    return [drop - hold - (n - 1 - k) * step for k in range(n)], drop


def timing(voice_files, n, beams, bpm=None):
    D = [dur(v) + GAP for v in voice_files]
    D = [max(d, EVENT_MIN) if 1 <= i <= n else d for i, d in enumerate(D)]
    hits, drop = intro(beams, D[0], bpm); D[0] = drop - FLY * .2             # Karte 1 klappt genau auf dem Drop auf
    S = [sum(D[:i]) for i in range(len(D))]
    return S, D, sum(D) + 0.9, hits, drop


def strike(dst):
    """Ton eines Einschlags (selbst erzeugt, keine Lizenz nötig): Zischen von oben, dann ein Schlag bei FALL Sekunden."""
    import numpy as np, wave
    sr = 44100; t = np.arange(int(sr * 1.1)) / sr; rng = np.random.default_rng(7); no = rng.standard_normal(len(t))
    hi = no - np.convolve(no, np.ones(9) / 9, "same"); lo = np.convolve(no, np.ones(60) / 60, "same"); q = t - FALL; on = q >= 0
    air = hi * np.where(on, .55 * np.exp(-np.maximum(q, 0) * 26), (np.clip(t / FALL, 0, 1)) ** 3 * .30)
    f = 48 + 95 * np.exp(-np.maximum(q, 0) * 16); boom = np.where(on, np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-np.maximum(q, 0) * 6.5), 0)
    g = 210 + 420 * np.exp(-np.maximum(q, 0) * 38); knock = np.where(on, np.sin(2 * np.pi * np.cumsum(g) / sr) * np.exp(-np.maximum(q, 0) * 21), 0)   # Mitten: auf Handy-Lautsprechern hörbar
    x = air + .75 * boom + .85 * knock + np.where(on, lo * 2.2 * np.exp(-np.maximum(q, 0) * 9), 0); x = np.tanh(x * 1.2); x *= .85 / np.abs(x).max()
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype("<i2").tobytes())
    return dst


def places(events):
    """Venues, Überblick + beste Kameras, Reihenfolge der Einschläge: Event 2 … n, Event 1 zuletzt (je Ort einer, nur was im Bild ist)."""
    city = flug.City(); vs, shots = [], []; flug.locate(events)
    for e in events:
        geo = e.get("geo")
        vs.append(city.venue(*geo) if geo else dict(x=flug.SKYLINE[0], y=flug.SKYLINE[1], h=2.0, r=18.0, parts=[], box=None, none=True))
    ov = flug.overview(vs); print(f"3D: Überblick zeigt {len(ov['seen'])} von {sum(not v.get('none') for v in vs)} Orten, Abstand {ov['d']:.0f} m")
    for e, v in zip(events, vs):
        geo = not v.get("none")
        if geo:
            s = flug.shot(city, v, flug.cam_pos(ov) if not shots else None)
        else:      # kein Ort bekannt: Skyline zeigen, ohne Markierung
            s = dict(x=v["x"], y=v["y"], z=80.0, d=1500.0, th=2.9, pitch=.35, vis=1.0)
        shots.append(s)
        print(f"3D: {e.get('venue')}: {'Gebäude gefunden' if v['parts'] else ('nur Punkt' if geo else 'KEIN ORT')}, Höhe {v['h']:.0f} m, freie Sicht {s['vis']:.0%}")
    own = [i for i in ov["seen"] for v in [vs[i]] if all(u.get("none") or math.hypot(u["x"] - v["x"], u["y"] - v["y"]) > 40 for u in vs[:i])]
    return city, vs, [ov] + shots, sorted(own, key=lambda i: (i == 0, i))


def fly(city, shots, bounds, total):
    """Kamerafahrt je Bild und Flugdauer vor jeder Venue (vor dem Schlussbild 1,6 s)."""
    P = flug.path(city, shots, [(0.0, bounds[0][0])] + bounds, total, FPS)
    return P, [flug.flight(shots[i - 1], shots[i]) for i in range(1, len(shots))] + [1.6]


def event_card(e, px, arr, end):
    k = e.get("kind") if e.get("kind") not in (None, "", "Event", "Events") else e.get("tag")
    tag = re.sub(r"\s*\(.*?\)", "", k or "").strip()
    meta = " · ".join(x for x in (tag, e.get("price")) if x).replace(" €", "&nbsp;€").replace("ab ", "ab&nbsp;")
    return f"""<div class='cin' style='{a('unfold', .5, arr + .16, POP)}'>
      <div class='ph'><img src='{px[0]}' style='{a('kb', end - arr, arr, 'linear')}'><span class='cr'>{e.get('credit') or ''}</span></div>
      <div class='tx'><div class='row'><span class='when' style='{a('pop', .4, arr + .28, POP)}'>{e['when']}</span><span class='meta' style='{a('fadeUp', .35, arr + .34)}'>{meta}</span></div>
      <div class='ti' style='{a('fadeUp', .4, arr + .30)}'>{_title(e['title'])}</div></div></div>"""


def spot_card(e, px, arr, end):
    """Top-5-Karte: Platz im roten Kreis, Foto (das zweite blendet zur Hälfte über), Name, Stadtteil, drei Punkte (e["chips"]: Text, Sekunde)."""
    img = f"<img src='{px[0]}' style='{a('kb', end - arr, arr, 'linear')}'>"
    if len(px) > 1: img += f"<div style='position:absolute;inset:0;{a('in', .6, (arr + end) / 2)}'><img src='{px[1]}' style='{a('kb', end - arr, arr, 'linear')}'></div>"
    chips = "".join(f"<div class='chip' style='{a('chip', .4, max(at, arr + .55), POP)}'>{H_.escape(t)}</div>" for t, at in e["chips"])
    return f"""<div class='cin' style='{a('unfold', .5, arr + .16, POP)}'><div class='ph' style='height:{SPOT_H}px'>{img}</div>
      <div class='tx' style='padding-top:20px'><div class='ti' style='{a('fadeUp', .4, arr + .30)}'>{H_.escape(e['title'])}</div>
      <div class='meta' style='margin-top:10px;{a('fadeUp', .35, arr + .38)}'>{H_.escape(e['meta'])}</div><div class='chips'>{chips}</div></div></div>
      <div class='rank' style='{a('pop', .45, arr + .30, POP)}'>{e['rank']}</div>"""


def build_html(events, vs, ov, P, lamps, lead, S, bounds, total, txt, px, fire=None):
    """txt: Kopfzeile (rotes Wort, Zeile daneben, kleine Zeile, Schlussbild-Titel, Schlussbild-Knopf)."""
    word, line, sub, end_title, end_pill = txt
    n, html, E = len(events), [], []
    for i, (e, v) in enumerate(zip(events, vs)):
        s, end = bounds[i]
        arr = s + lead[i] * .20                                # Karte klappt auf, während die Kamera ankommt
        out = end - lead[i + 1] * .50                          # weg, bevor der nächste Flug losgeht
        v.update(t0=arr - .05, t1=out + .30, rise=.55)
        E.append(dict(a=round(arr, 3), o=round(out, 3), none=bool(v.get("none")), tb=v.get("tb")))
        venue = re.sub(r"\s*\(.*?\)", "", e.get("label") or e.get("venue") or "").strip()
        html.append(f"""<div class='card' id='c{i}'>{(spot_card if e.get("rank") else event_card)(e, px[i], arr, end)}</div>
      <div class='pin' id='p{i}'><div style='{a('pop', .45, arr + .30, POP)}'><svg viewBox='0 0 24 24' width='34' height='34'><path fill='{WHITE}' d='M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.6A2.6 2.6 0 1 1 12 6.4a2.6 2.6 0 0 1 0 5.2z'/></svg><span>{venue}</span></div></div>""")
    segs = "".join(f"<div class='seg'><div style='{a('bar', bounds[k][1] - bounds[k][0], bounds[k][0], 'linear')}'></div></div>" for k in range(n))
    s = S[n + 1]; wsz = min(92, int(540 / (0.80 * len(word))))
    # Einstieg: Titel groß; beim Losfliegen schrumpft das rote Wort genau an seinen Platz in der Kopfzeile
    fs = bounds[0][0] - lead[0] * .5; big = min(2.3, 900 / (wsz * .80 * len(word) + 48)); csz = min(118, int(900 / (.72 * len(line)))); lsz = min(44, int((900 - wsz * .80 * len(word) - 48) / (.72 * len(line))))
    dot = lambda e: f"<circle cx='12' cy='9' r='5.2' fill='{WHITE}'/><text x='12' y='12.1' text-anchor='middle' font-family='AB' font-size='8.6' fill='{RED}'>{e['rank']}</text>" if e.get("rank") else f"<circle cx='12' cy='9' r='2.7' fill='{WHITE}'/>"
    pin = lambda e: f"<svg viewBox='0 0 24 24'><path fill='{RED}' stroke='{WHITE}' stroke-width='1.5' d='M12 1.6a7.4 7.4 0 0 0-7.4 7.4c0 5.3 7.4 13.6 7.4 13.6s7.4-8.3 7.4-13.6A7.4 7.4 0 0 0 12 1.6z'/>{dot(e)}</svg>"
    html.append(f"""{"".join(f"<div class='mk' id='m{i}'>{f"<i style='top:{90 - v['up']}px;height:{v['up'] + 2}px'></i>" if v.get('up') else ''}<div style='transform:translateY({-v.get('up', 0)}px)'>{pin(events[i])}</div></div>" for i, v in enumerate(vs) if v.get('tb') is not None)}
      <div id='t2' style='top:{int(186 + 74 + (wsz * .92 + 24) * big + 26)}px;{a('up2', .35, fs + .05, 'ease-in')}'><div class='disp' style='color:{WHITE};font-size:{csz}px;white-space:nowrap'>{line}</div><div class='day' style='font-size:{40 if line.startswith('in ') else 60}px;margin-top:18px'>{sub}</div></div>
      <div id='bars' style='{a('in', .3, fs + .6)}'><div style='display:flex;gap:10px;flex:1;{a('out', .3, s)}'>{segs}</div></div>
      <div id='head' style='{a('out', .3, s)}'><div class='disp' id='word' style='--k:{big:.3f};{a('shrink', .6, fs + .05, 'cubic-bezier(.6,0,.2,1)')};background:{RED};color:{WHITE};font-size:{wsz}px;padding:16px 24px 8px;border-radius:14px;white-space:nowrap'>{word}</div>
      <div style='{a('fadeUp', .35, fs + .5)}'><div class='disp' style='color:{WHITE};font-size:{lsz}px;white-space:nowrap'>{line}</div><div class='day'>{sub}</div></div></div>
      <div id='outro' style='{a('in', .3, s + .1)}'><div style='line-height:.95'>{words(end_title, s + .25, 108 if len(end_title) < 22 else 90, WHITE, .05)}</div>
      <div class='pill' style='background:{RED};color:{WHITE};font-size:56px;padding:22px 44px;margin-top:44px;{a('pop', .5, s + .6, POP)}'>{end_pill}</div><br>
      <div class='pill' style='background:{WHITE};color:{INK};font-size:40px;padding:18px 36px;margin-top:26px;{a('pop', .5, s + .85, POP)}'>@{C.HANDLE}</div></div>
      <img id='logo' src='{LOGO_W}' style='{'margin-top:80px;' if len(end_pill) > 12 else ''}{a('pop', .6, s + .7, POP)}'><div id='osm' style='{a('in', .3, s + .3)}'>3D-Karte: © OpenStreetMap · Geobasis Hessen</div>""")
    cfg = dict(accent=RED, fov=flug.FOV, shift=flug.SHIFT, fps=FPS, fall=FALL, ovEnd=round(fs + .3, 3), beamH=3200, wave=round(ov["d"] * .034), path=[[round(float(x), 2) for x in r] for r in P], lamps=lamps,
               venues=[{k: v[k] for k in ("x", "y", "h", "r", "ax", "ay", "parts", "box", "t0", "t1", "rise", "tb") if k in v} if not v.get("none") else dict(x=v["x"], y=v["y"], h=2, r=18, parts=[], box=None, t0=-2, t1=-1, rise=1) for v in vs])
    if fire: cfg.update(night=1, fire=fire)
    F = C.ASSETS / "fonts"
    dy = 250 if fire else 0                                    # Silvester: oben steht die Jahreszahl aus Funken
    css = f"""@font-face{{font-family:'AB';src:url(data:font/woff2;base64,{b64(F/'archivo-black-latin-400-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:500;src:url(data:font/woff2;base64,{b64(F/'space-grotesk-latin-500-normal.woff2')}) format('woff2');}}
@font-face{{font-family:'SG';font-weight:700;src:url(data:font/woff2;base64,{b64(F/'space-grotesk-latin-700-normal.woff2')}) format('woff2');}}
*{{margin:0;padding:0;box-sizing:border-box;animation-play-state:paused!important}} body{{width:{W}px;height:{H}px;overflow:hidden;font-family:'SG';background:#0a1024;position:relative}}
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
.chips{{display:flex;flex-direction:column;align-items:flex-start;gap:10px;margin-top:18px}} .chip{{background:{C.CREAM};color:{INK};font-weight:700;font-size:33px;line-height:1;padding:13px 24px;border-radius:999px;white-space:nowrap}}
.rank{{position:absolute;left:28px;top:28px;width:136px;height:136px;border-radius:50%;background:{RED};color:#fff;border:6px solid #fff;font-family:'AB';font-size:76px;display:flex;align-items:center;justify-content:center;box-shadow:0 10px 30px rgba(0,0,0,.5)}}
#word{{transform-origin:0 0}} #t2{{position:absolute;left:80px;text-shadow:0 4px 26px rgba(0,0,0,.6)}} .mk{{position:absolute;left:-48px;top:-92px;width:96px;height:96px;visibility:hidden;transform-origin:50% 96%}} .mk i{{position:absolute;left:45px;width:6px;border-radius:3px;background:{WHITE};box-shadow:0 0 0 2px {RED},0 0 14px rgba(225,37,27,.9)}} .mk>div{{position:relative}} .mk svg{{display:block;width:96px;height:96px;filter:drop-shadow(0 0 16px rgba(225,37,27,.9)) drop-shadow(0 8px 14px rgba(0,0,0,.5))}}
.pin{{position:absolute;left:0;top:0;visibility:hidden}} .pin>div{{display:flex;align-items:center;gap:10px;background:{RED};color:#fff;font-weight:700;font-size:36px;padding:12px 26px 12px 18px;border-radius:999px;white-space:nowrap;max-width:900px;box-shadow:0 8px 30px rgba(0,0,0,.45);transform-origin:50% 0}}
#outro{{position:absolute;left:80px;top:{300 + dy}px;right:60px}} #logo{{position:absolute;right:70px;top:{560 + dy}px;height:330px}} #osm{{position:absolute;left:84px;top:{790 + dy}px;font-size:23px;color:rgba(255,255,255,.8){';background:rgba(6,9,24,.72);padding:7px 14px;border-radius:9px;margin:4px 0 0 -4px' if fire else ''}}}
@keyframes up{{from{{transform:translateY(110%)}}to{{transform:none}}}} @keyframes pop{{0%{{transform:scale(0)}}100%{{transform:scale(1)}}}} @keyframes unfold{{0%{{transform:scale(.05,.02);opacity:0}}30%{{opacity:1}}100%{{transform:none;opacity:1}}}}
@keyframes fadeUp{{from{{transform:translateY(30px);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes bar{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}} @keyframes kb{{from{{transform:scale(1.01)}}to{{transform:scale(1.07)}}}}
@keyframes shrink{{from{{transform:translateY(74px) scale(var(--k))}}to{{transform:none}}}} @keyframes up2{{from{{transform:none;opacity:1}}to{{transform:translateY(-70px);opacity:0}}}}
@keyframes chip{{from{{transform:translateX(-40px) scale(.8);opacity:0}}to{{transform:none;opacity:1}}}} @keyframes in{{from{{opacity:0}}to{{opacity:1}}}} @keyframes out{{from{{opacity:1}}to{{opacity:0}}}}"""
    js = f"""const E={json.dumps(E)},CB={CARD_BOTTOM},cl=(x,a,b)=>Math.min(b,Math.max(a,x)),$=q=>document.getElementById(q);
function fit(){{document.querySelectorAll('.ti').forEach(t=>{{let f=62;while(f>36&&(t.scrollHeight>f*.98*2+6||t.scrollWidth>t.clientWidth+1)){{f-=2;t.style.fontSize=f+'px';}}}});
 document.querySelectorAll('.pin>div').forEach(p=>{{let f=36;while(f>22&&p.offsetWidth>900){{f-=1;p.style.fontSize=f+'px';}}}});}}
window.seek=function(t){{
  for(const x of document.getAnimations()){{x.pause();x.currentTime=t*1000;}}
  const A=window.cityRender(t); let L='';
  E.forEach((e,i)=>{{const m=$('m'+i); if(!m) return; const q=(t-e.tb)/{FALL}, o=1-cl((t-{fs + .35:.3f})/.3,0,1), [x,y,b]=A[i].top; m.style.visibility=q>-1&&o>0&&!b?'visible':'hidden'; if(q<=-1||o<=0) return;
    const s=t-e.tb, f=q<0?q*q*900:0, k=s>0?Math.exp(-s*9)*Math.cos(s*24)*.30:-.12; m.style.opacity=o*cl((q+1)*4,0,1); m.style.zIndex=1+Math.round(y); m.style.transform=`translate(${{x}}px,${{y-f}}px) scale(${{(1+k)*o}},${{(1-k)*o}})`; }});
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


def _browsers():
    """Reihenfolge der Browser: auf GitHub Chrome mit Mesa, dann installiertes Chrome (auf GitHub erprobt), danach Playwrights Chromium.
    30.12.2026: Playwrights Chromium blieb auf GitHub beim ersten Bild hängen, Chrome lief dort durch.
    MAP3D_BROWSER=chromium nimmt nur Playwrights Chromium (zum Vergleichen)."""
    chrome = os.environ.get("CHROME_PATH") or "/usr/bin/google-chrome"
    own = [] if os.environ.get("MAP3D_BROWSER") == "chromium" or not os.path.exists(chrome) else [("Chrome", chrome, CHROME_ARGS)]
    fast = [("Chrome mit Mesa", chrome, MESA_ARGS)] if own and MESA else []
    return fast + own + [("Playwright-Chromium", None, CHROME_ARGS)]


async def _shoot(name, path, args, url, fr, frames, workers, left):
    """Bilder aufnehmen, jede Wartezeit begrenzt (ein hängender Browser darf den Lauf nicht blockieren)."""
    from playwright.async_api import async_playwright
    took, version = [], []
    async with async_playwright() as p:
        async def work(part):
            b = await p.chromium.launch(executable_path=path, args=args)
            version.append(b.version)
            pg = await b.new_page(viewport={"width": W, "height": H}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:300]))
            pg.on("console", lambda m: err.append(m.text[:300]) if m.type == "error" and "404" not in m.text else None)
            await pg.goto(url)
            try:
                await pg.wait_for_function("window.ready", timeout=60000); await asyncio.wait_for(pg.evaluate("window.ready"), STEP_S)
            except Exception as x:
                raise RuntimeError(f"3D-Szene lädt nicht: {err or repr(x)}")
            await asyncio.wait_for(pg.evaluate(f"seek({part[0] / FPS});new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"), STEP_S)   # erstes Bild sicher aufbauen
            for k in part:
                t0 = time.time()
                await asyncio.wait_for(pg.evaluate(f"seek({k / FPS})"), STEP_S)
                await pg.screenshot(path=str(fr / f"f{k:05d}.jpg"), type="jpeg", quality=92, timeout=STEP_S * 1000)
                took.append(time.time() - t0)
            await b.close()
        jobs = [asyncio.create_task(work(frames[w::workers])) for w in range(min(workers, len(frames)))]
        try:
            await asyncio.wait_for(asyncio.gather(*jobs), left)
        except asyncio.TimeoutError:
            raise RuntimeError(f"Zeitlimit, {len(took)} von {len(frames)} Bildern fertig")
        finally:
            for j in jobs: j.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)
    print(f"3D: {name} {version[0]}, {len(took)} Bilder, je Bild Ø {sum(took) / len(took):.1f} s, längstes {max(took):.1f} s, {workers} parallel", flush=True)


def _frames(url, fr, frames, workers):
    """Alle Bilder; scheitert ein Browser, macht der nächste mit den fehlenden Bildern weiter."""
    fr = pathlib.Path(fr); browsers = _browsers(); end = time.time() + MAX_S
    for i, (name, path, args) in enumerate(browsers):
        todo = [k for k in frames if not (fr / f"f{k:05d}.jpg").exists()]
        if not todo: return
        try:
            return asyncio.run(_shoot(name, path, args, url, fr, todo, workers, max(1, end - time.time())))
        except Exception as e:
            print(f"3D: {name} abgebrochen ({str(e).splitlines()[0] if str(e) else repr(e)})", flush=True)
            if i == len(browsers) - 1 or end - time.time() < 60: raise


def render(events, voice_files, out_mp4, work, fmt, day, start, only=None, top=None):
    """only: Liste von Sekunden → nur diese Bilder (Vorschau), sonst das ganze Reel mit Ton.
    top: Top-5-Liste {thema, bpm}; events haben dann rank, meta, photos und chips [(Text, Anteil der gesprochenen Zeile)]."""
    from ..short import head
    work = pathlib.Path(work); fr = work / "frames"; fr.mkdir(parents=True, exist_ok=True)
    for f in fr.glob("*.jpg"): f.unlink()
    n = len(events); city, vs, shots, order = places(events)
    S, D, total, hits, drop = timing(voice_files, n, len(order), (top or {}).get("bpm"))
    for i, tb in zip(order, hits): vs[i]["tb"] = round(tb, 3)
    bounds = [(S[i + 1], S[i + 2]) for i in range(n)]
    P, lead = fly(city, shots, bounds, total)
    for i, u in flug.pin_lifts(P, vs, order, hits[0] - FALL if hits else 0, bounds[0][0] - lead[0] * .5).items(): vs[i]["up"] = u      # Pins senkrecht, nie übereinander
    pins = flug.pins_shown(P, vs, order, 0, bounds[0][0]); alone = flug.pins_shown(P, vs, order, hits[-1] if hits else 0, bounds[0][0]); known = [v for v in vs if not v.get("none")]
    print(f"3D: {len(order)} Pins für {len(known)} Events mit bekanntem Ort (gleicher Ort = ein Pin), {pins:.1f} s alle im Bild, davon {alone:.1f} s nach dem letzten Einschlag")
    if len(shots[0]["seen"]) < len(known): print("WARNUNG: 3D: nicht alle Pins im Einstieg im Bild")
    fire = None
    if not top and head(fmt, start) == "Silvester":
        fire = feuerwerk.plan(P, vs, hits, drop, bounds, S[n + 1], total, int(str(start)[:4]) + 1); print(f"3D: Silvester, {len(fire)} Raketen")
    if top:
        events = [dict(e, chips=[(t, S[i + 1] + dur(voice_files[i + 1]) * q - .15) for t, q in e["chips"]]) for i, e in enumerate(events)]
        txt = ("Top 5", H_.escape(top["thema"]), f"in {C.CITY}", "Speicher dir die Liste", "Alle Spots: Link in Bio")
    else:
        txt = (head(fmt, start), f"in {C.CITY}", day, "Mehr Events + Tickets", "Link in Bio")
    px = [[card_photo(f, work / f"card{i}_{k}.jpg", h=SPOT_H if top else PHOTO_H) for k, f in enumerate(e.get("photos") or [e["photo"]])] for i, e in enumerate(events)]
    (work / "reel.html").write_text(build_html(events, vs, shots[0], P, city.lamps(), lead, S, bounds, total, txt, px, fire), encoding="utf8")
    srv = _Server(work / "reel.html"); t0 = time.time()
    frames = [int(t * FPS) for t in only] if only else list(range(int(total * FPS)))
    try:
        _frames(srv.url, fr, frames, WORKERS)
    finally:
        srv.close()
    print(f"3D: {len(frames)} Bilder in {time.time() - t0:.0f} s")
    info = dict(S=S, D=D, TOTAL=total, style="3d", events=events, drop=round(drop, 3), hits=[round(h, 3) for h in hits])
    if only: return info
    snd = strike(work / "strike.wav")
    mux(voice_files, S, total, work, fr, out_mp4, cuts=range(1, len(S)), fx=[(snd, h - FALL, .62 if k == len(hits) - 1 else .42) for k, h in enumerate(hits)],
        bed=(feuerwerk.sound(fire, P, total, work / "feuerwerk.wav"), .55) if fire else None)
    return info
