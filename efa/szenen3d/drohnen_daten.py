"""Daten für die Drohnen-Show: je Bild (Auftakt, Events) eine Wolke aus Lichtpunkten in Bildkoordinaten (1080 breit), dazu Kamerafahrt über dem Main."""
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .. import config as C
from ..map3d import flug

CAM, LOOK, DIST, SHIFT, HZ = (1120.0, -500.0, 72.0), (-360.0, -235.0), 880.0, .469, 1410     # über dem Main, Blick auf die Skyline; HZ: Horizont im Bild
WHITE, RED, WARM = (1.9, 1.85, 1.75), (2.6, .07, .0), (2.1, 1.15, .28)


def font(work, size):
    p = work / "ab.ttf"
    if not p.exists():
        from fontTools.ttLib import TTFont
        f = TTFont(C.ASSETS / "fonts" / "archivo-black-latin-400-normal.woff2"); f.flavor = None; f.save(p)
    return ImageFont.truetype(str(p), size)


def text(work, s, cx, top, maxw, cap, col, pitch=4.7):
    """Schrift als Punktraster, mittig um cx, Großbuchstaben-Höhe höchstens cap."""
    f = font(work, 400); w = f.getlength(s); size = min(cap / .69, maxw / w * 400); k = size / 400 / pitch * 400
    f = font(work, 400); im = Image.new("L", (int(w) + 40, 520)); ImageDraw.Draw(im).text((20, 400), s, font=f, fill=255, anchor="ls")
    g = size / 400 / pitch; im = im.resize((max(1, round(im.width * g)), max(1, round(im.height * g))), Image.LANCZOS); a = np.asarray(im) / 255.0
    y, x = np.nonzero(a > .42); x0 = cx - im.width * pitch / 2; yb = top + size * .69 - 400 * g * pitch
    return np.column_stack([x0 + x * pitch, yb + y * pitch, np.zeros(len(x)), np.tile(col, (len(x), 1)) * (.35 + .65 * a[y, x, None]), np.full(len(x), pitch)])


def picture(path, box, pitch=4.3, gain=1.3):
    """Foto als Lichtpunkte: dunkle Stellen bleiben aus, helle stehen etwas weiter vorn (Relief)."""
    im = Image.open(path).convert("RGB"); x0, y0, w, h = box; s = min(w / im.width, h / im.height); W, H = im.width * s, im.height * s; im = im.resize((round(W / pitch), round(H / pitch)), Image.LANCZOS)
    a = (np.asarray(im) / 255.0) ** 2.2; lo, hi = np.percentile(a.max(2), (4, 98.5)); a = np.clip((a - lo * .6) / max(hi - lo * .6, .05), 0, 1.25); l = a.max(2); y, x = np.nonzero(l > .016)
    c = a[y, x]; m = c.mean(1, keepdims=True); c = np.clip(m + (c - m) * 1.3, 0, 2) ** .74
    return np.column_stack([x0 + (w - W) / 2 + x * pitch, y0 + (h - H) / 2 + y * pitch, 10 * l[y, x] ** .5, c * gain, np.full(len(x), pitch)])


def logo(box, pitch=5.0):
    p = next((q for q in (C.ACCOUNT_ASSETS, C.ASSETS) for q in [*q.glob("logo_w*.png"), *q.glob("*logo*.png")]), None)
    if not p: return None
    im = Image.open(p).convert("RGBA"); im = im.crop(im.getchannel("A").getbbox()); x0, y0, w, h = box; s = min(w / im.width, h / im.height); W, H = im.width * s, im.height * s
    a = np.asarray(im.resize((round(W / pitch), round(H / pitch)), Image.LANCZOS).getchannel("A")) / 255.0; y, x = np.nonzero(a > .5)
    return np.column_stack([x0 + (w - W) / 2 + x * pitch, y0 + (h - H) / 2 + y * pitch, np.zeros(len(x)), np.tile((1.5, 1.46, 1.4), (len(x), 1)), np.full(len(x), pitch)])


def prepare(cfg, work, credit):
    F = []; up = str.upper; lg = logo((340, 215, 400, 330))
    F.append(np.vstack([x for x in (lg, text(work, up(cfg["wort"]), 540, 600, 880, 190, RED), text(work, up(cfg["zeile"]), 540, 825, 880, 92, WHITE), text(work, up(cfg["tag"]), 540, 955, 700, 46, WARM, 3.9)) if x is not None]))
    for e in cfg["events"]:
        F.append(np.vstack([picture(work / e["photo"], (70, 268, 940, 545)), text(work, up(e["title"]), 540, 858, 900, 84, WHITE, 4.3), text(work, e["time"] + " UHR", 540, 968, 900, 58, RED, 3.9), text(work, up(e["venue"]), 540, 1052, 900, 42, WARM, 3.6)]))
    n = max(map(len, F)) + 500; R = np.random.default_rng(4); out = []
    for f in F:                      # übrige Drohnen schweben als loser Sternenkranz um das Bild
        k = n - len(f); a = R.uniform(0, 2 * np.pi, k); r = R.uniform(1.0, 1.5, k); idle = np.column_stack([540 + np.cos(a) * r * 470, 690 + np.sin(a) * r * 430, R.normal(0, 160, k), np.tile((.5, .62, 1.0), (k, 1)) * (R.random((k, 1)) < .07) * .8, np.full(k, 5.0)])
        q = np.vstack([f, idle]); out.append(q[np.argsort(q[:, 0] + R.normal(0, 110, n))])
    np.stack(out).astype("<f4").tofile(work / "drohnen.bin")
    city = flug.City(); d = np.array([LOOK[0] - CAM[0], LOOK[1] - CAM[1]]); d /= np.linalg.norm(d); r = np.array([d[1], -d[0]]); path = []; fps = 30
    for k in range(int(cfg["end"] * fps) + 3):
        a = 2 * math.pi * k / fps / cfg["end"]; side, fwd, z = 105 * math.sin(a - .5), 34 * math.cos(a), CAM[2] + 10 * math.cos(a + .6); c = np.array(CAM[:2]) + r * side + d * fwd; t = np.array(CAM[:2]) + d * DIST
        path.append([round(float(v), 2) for v in (c[0], c[1], z, t[0], t[1], z)])
    cfg["drohnen"] = dict(n=n, k=len(F), o=[*(np.array(CAM[:2]) + d * DIST), CAM[2]], f=[*d, 0], r=[*r, 0], s=DIST / (960 / math.tan(math.radians(flug.FOV) / 2)), hz=HZ, farben=[[min(1.0, float(v)) for v in f[:, 3:6].mean(0)] for f in F])
    city_cfg = dict(accent=C.RED, fov=flug.FOV, shift=SHIFT, fps=fps, fall=.24, ovEnd=99, beamH=3200, wave=100, path=path, lamps=city.lamps(), venues=[], night=.72, exposure=.86, blur=0)
    (work / "drohnen.json").write_text("{}"); print(f"Drohnen: {n} Lichter, je Bild {[len(f) for f in F]}")
    css = f"#c{{display:none}} #h{{position:absolute;left:80px;top:150px;display:flex;align-items:center;gap:22px;opacity:0;text-shadow:0 3px 18px rgba(0,0,0,.5)}} #h b{{font:400 62px/1 AB;text-transform:uppercase;background:{C.RED};color:#fff;padding:13px 20px 9px;border-radius:14px}} #h span{{font:400 34px/1 AB;text-transform:uppercase;color:#fff}} #h i{{display:block;font:700 25px/1 SG;margin-top:9px;letter-spacing:.3px}}"
    return dict(css=css, body=f"<canvas id='city'></canvas><div id='h'><b>{cfg['wort']}</b><span>{cfg['zeile']}<i>{cfg['tag']}</i></span></div><div id='q' style='color:rgba(255,255,255,.75)'>{credit + ' · ' if credit else ''}3D-Karte: © OpenStreetMap · Geobasis Hessen</div>",
                extra=f"<script>window.CITY={json.dumps(city_cfg)}</script>")
