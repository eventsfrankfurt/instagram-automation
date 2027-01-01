"""Daten für das Pop-up-Buch: je Event die echten Gebäude rund um die Location (LoD2), dazu die Karte als gedruckte Seite, dazu Buchstaben-Umrisse."""
import json, math
import numpy as np
from PIL import Image, ImageDraw
from .. import config as C
from ..map3d import flug

PAGE_W, PAGE_D = 10.0, 11.5               # Seite in Szenen-Einheiten (Breite, Tiefe)
CREAM, PARK, WATER, ROAD, LINE = (244, 236, 220), (206, 214, 178), (168, 200, 214), (255, 252, 245), (222, 208, 184)


def glyphs(text, font):
    """Umrisse der gebrauchten Buchstaben (für 3D-Lettern)."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.ttLib import TTFont
    f = TTFont(font); gs, cm = f.getGlyphSet(), f.getBestCmap(); out = {}
    for ch in sorted(set(text)):
        n = cm.get(ord(ch))
        if not n: continue
        pen = DecomposingRecordingPen(gs); gs[n].draw(pen); out[ch] = dict(w=gs[n].width, c=[[op, [list(p) for p in a if p]] for op, a in pen.value])
    return dict(upm=f["head"].unitsPerEm, cap=getattr(f["OS/2"], "sCapHeight", 700), g=out)


def ground():
    g = json.loads((flug.DATA / "ground.json").read_text()); raw = np.memmap(flug.DATA / "ground.bin", dtype=np.uint8, mode="r"); out = {}
    for k in ("green", "water", "roads"):
        q = g[k]; a = np.frombuffer(raw, "<f4", q["n"] * q["c"], q["o"]).reshape(-1, q["c"]); out[k] = (a, q["tiles"])
    return out


def site(city, gr, x, y, half, hero=None, hz=1.0, minh=0, cap=None, front=None):
    """Ausschnitt ± half Meter um (x, y): Dreiecke der Gebäude in Seiten-Einheiten (Location getrennt) und das Kartenbild.
    cap: höchste Höhe der Nachbarhäuser (sie sollen Foto und Location nicht verdecken); front: ab dieser Tiefe keine Nachbarhäuser (Platz für den Titel)."""
    s = PAGE_W / 2 / half; dy = half * PAGE_D / PAGE_W; b = city.b; X, Y = x * 10, y * 10
    idx = np.nonzero((b[:, 3] > X - half * 10) & (b[:, 5] < X + half * 10) & (b[:, 4] > Y - dy * 10) & (b[:, 6] < Y + dy * 10) & (b[:, 7] >= minh * 10))[0]; near, star = [], []; hy = (np.mean([city.b[k, 4] + city.b[k, 6] for k in hero]) / 20 - y) * s - .2 if hero else 0
    for i in idx:
        t = city.tris(int(i)).reshape(-1, 3) - [x, y, 0]; t = t * [s, s, s * hz]
        if hero is not None and int(i) in hero: star.append(t)
        else:
            if front is not None and PAGE_D / 2 - t[:, 1].min() > front: continue
            lim = cap and (cap if t[:, 1].mean() > hy else .42)                # vor der Location flacher, damit sie frei steht
            if cap and t[:, 2].max() > lim: t = t * [1, 1, lim / t[:, 2].max()]
            near.append(t)
    px = 1400; im = Image.new("RGB", (px, round(px * PAGE_D / PAGE_W)), CREAM); d = ImageDraw.Draw(im); q = px / (2 * half)
    for name, col in (("green", PARK), ("water", WATER), ("roads", ROAD)):
        a, tiles = gr[name]
        for o, n, x0, y0, x1, y1 in tiles:
            if x1 < x - half or x0 > x + half or y1 < y - dy or y0 > y + dy: continue
            T = a[o:o + n, :2].reshape(-1, 3, 2); m = (T[:, :, 0].max(1) > x - half) & (T[:, :, 0].min(1) < x + half) & (T[:, :, 1].max(1) > y - dy) & (T[:, :, 1].min(1) < y + dy)
            for t in T[m]: d.polygon([((u - x + half) * q, (y + dy - v) * q) for u, v in t], fill=col, outline=col if name != "roads" else None)
    pack = lambda L: [round(float(v), 3) for v in np.concatenate(L).ravel()] if L else []
    return pack(near), pack(star), im


def prepare(cfg, work, credit):
    city, gr = flug.City(), ground(); flug.unpack(); pages = []
    near, star, im = site(city, gr, -430, -60, 470, hz=1.55, minh=12); im.save(work / "karte0.jpg", quality=92); pages.append(dict(near=near, star=star))      # Auftakt: Bankenviertel
    for i, e in enumerate(cfg["events"]):
        K = e.get("haus") or [city.building(*flug.local(*e["geo"][:2]))]      # haus: Gebäude-Nummern, wenn die Location aus mehreren Teilen besteht
        B = city.b[K]; x0, y0, x1, y1 = B[:, 3].min(), B[:, 4].min(), B[:, 5].max(), B[:, 6].max(); cx, cy = (x0 + x1) / 20, (y0 + y1) / 20; r = math.hypot(x1 - x0, y1 - y0) / 20; half = float(np.clip(r * 2.35, 62, 260)); h = B[:, 7].max() / 10; cy -= .95 * half / (PAGE_W / 2)      # Location steht etwas hinter der Seitenmitte
        hz = float(np.clip(2.5 / (h * PAGE_W / 2 / half), 1.0, 2.4)); near, star, im = site(city, gr, cx, cy, half, set(K), hz, cap=2.0, front=7.5); im.save(work / f"karte{i + 1}.jpg", quality=92)
        pages.append(dict(near=near, star=star, h=max(star[2::3]) if star else 0)); print(f"Buch: {e['venue']}: Haus {h:.0f} m hoch, Ausschnitt ±{half:.0f} m, {len(near) // 9} + {len(star) // 9} Dreiecke")
    txt = "".join([cfg["wort"].upper(), cfg["zeile"].upper(), *(e["title"].upper() + e["time"] for e in cfg["events"])]) + " 0123456789:?!"
    (work / "buch.json").write_text(json.dumps(dict(pages=pages, font=glyphs(txt, C.ASSETS / "fonts" / "archivo-black-latin-400-normal.woff2")))); cfg["page"] = [PAGE_W, PAGE_D]
    return dict(body=f"<div id='q' style='color:rgba(255,255,255,.75)'>{credit + ' · ' if credit else ''}Karte: © OpenStreetMap · Geobasis Hessen</div>")
