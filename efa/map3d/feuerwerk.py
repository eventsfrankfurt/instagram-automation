"""Silvester (Carl, 29.12.2026): Feuerwerk im 3D-Frankfurt.

plan() legt alle Raketen fest: große dort, wo die Kamera zur Zündung hinschaut (über und neben der Event-Karte, über der Skyline),
kleine überall in der Stadt, im Schlussbild steht die neue Jahreszahl aus Funken am Himmel. Gezeichnet wird in city.js
(Funken, Licht auf Dächern und Straßen, Spiegelung im Main). sound() erzeugt den Ton dazu selbst (keine Lizenz nötig).
"""
import math, random
import numpy as np
from . import flug

F = 960 / math.tan(math.radians(flug.FOV) / 2)                      # Brennweite in Pixeln
GOLD, RED, WHITE, GREEN, BLUE, PINK, VIOLET = (1, .62, .20), (1, .12, .07), (1, .92, .82), (.25, 1, .40), (.25, .55, 1), (1, .25, .60), (.62, .32, 1)
COLORS = [GOLD, GOLD, RED, RED, WHITE, GREEN, BLUE, PINK, VIOLET]
# Ziffern als Linienzüge in einem Feld von 1 x 1.6 (x nach rechts, y nach oben)
ARC = lambda cx, cy, rx, ry, a, b, n=14: [(cx + rx * math.cos(math.radians(a + (b - a) * i / n)), cy + ry * math.sin(math.radians(a + (b - a) * i / n))) for i in range(n + 1)]
DIGITS = {"0": [ARC(.5, .8, .46, .8, 90, 450, 40)], "1": [[(.2, 1.25), (.55, 1.6), (.55, 0)]], "2": [ARC(.5, 1.14, .44, .46, 165, -35) + [(.05, 0), (.97, 0)]],
          "3": [ARC(.47, 1.2, .42, .40, 150, -90) + ARC(.47, .4, .47, .40, 90, -150)], "4": [[(.75, 0), (.75, 1.6), (.02, .5), (1, .5)]],
          "5": [[(.9, 1.6), (.2, 1.6), (.12, .92)] + ARC(.46, .5, .48, .50, 125, -150)], "6": [[(.75, 1.6)] + ARC(.5, .48, .46, .48, 160, 520, 40)],
          "7": [[(.04, 1.6), (.96, 1.6), (.36, 0)]], "8": [ARC(.5, 1.2, .38, .40, -90, 270, 30), ARC(.5, .4, .46, .40, 90, 450, 30)], "9": [[(.25, 0)] + ARC(.5, 1.12, .46, .48, -20, 340, 40)]}


def view(P, t, fps=flug.FPS):
    """Kamera zur Zeit t: Ort, Blick, rechts, oben."""
    r = P[int(np.clip(round(t * fps), 0, len(P) - 1))]; c = r[:3]; f = r[3:] - c; f = f / np.linalg.norm(f)
    s = np.cross(f, [0, 0, 1.0]); s /= np.linalg.norm(s); return c, f, s, np.cross(s, f)


def at(cam, x, y, d):
    """Weltpunkt, der im Bild bei (x, y) in der Tiefe d liegt."""
    c, f, s, u = cam; return c + d * (f + s * (x - 540) / F + u * (960 + 960 * flug.SHIFT - y) / F)


def digits(cam, year, y=350, w=850, d=1500):
    """Jahreszahl als Funkenbild: je Ziffer (Mitte, Versätze der Funken in Metern)."""
    px = d / F; n = len(year); cw = w / (n + (n - 1) * .22); out = []
    for i, ch in enumerate(year):
        x0 = 540 - w / 2 + i * cw * 1.22; m = at(cam, x0 + cw / 2, y, d); pts = []
        for line in DIGITS[ch]:
            q = np.array(line); seg = np.hypot(*np.diff(q, axis=0).T); L = np.concatenate([[0], np.cumsum(seg)]); k = int(L[-1] / .030)
            for a in np.linspace(0, L[-1], k): pts.append((np.interp(a, L, q[:, 0]) - .5, np.interp(a, L, q[:, 1]) - .8))
        out.append((m, [[round(float(v), 1) for v in (cam[2] * a + cam[3] * b) * cw * px] for a, b in pts]))
    return out


def plan(P, vs, hits, drop, bounds, start, total, year, fps=flug.FPS):
    """→ Raketen: dict(t Zündung, p Ort, r Radius, k Art, c/c2 Farbe, n Funken, s Startzahl, up Steigzeit, v Lautstärke[, g Versätze])."""
    R = random.Random(2027); out = []
    def add(t, p, r, k=None, c=None, n=None, up=.75, v=.6, **kw):
        c = c or R.choice(COLORS); k = k or R.choice(["peony", "peony", "chrys", "chrys", "willow", "ring", "crackle"])
        if k == "willow": c = GOLD
        out.append(dict(t=round(t, 3), p=[round(float(q), 1) for q in p], r=round(float(r), 1), k=k, c=c, c2=R.choice(COLORS), n=n or {"willow": 130, "ring": 70, "chrys": 190}.get(k, 160), s=R.randrange(1, 99999), up=up, v=v, **kw))
    def see(t, x, y, d, px, look=.35, **kw):                          # so, dass sie `look` Sekunden nach der Zündung bei (x, y) steht
        p = at(view(P, t + look, fps), x, y, d); r = px * d / F
        if p[2] < 90: p[2] = 90 + R.random() * 60
        add(t, p, r, **kw)
    s1, end = bounds[0][0], start
    # Einstieg: schon im ersten Bild offen, dann zu jedem Strahl eine über der Location, dazwischen über der Skyline
    for t, x, y, px, k, c in ((-.42, 270, 800, 190, "chrys", GOLD), (-.22, 830, 730, 230, "peony", RED), (-.05, 560, 890, 130, "peony", WHITE)): see(t, x, y, 2600, px, .45, k=k, c=c, v=.8)
    for i, v in enumerate(vs):
        if v.get("tb") is not None: add(v["tb"] + .05, (v["x"], v["y"], v["h"] + R.uniform(210, 330)), 120, v=1.0, up=.5)
    t = .3
    while t < s1 - .3: see(t, R.uniform(60, 1020), R.uniform(680, 980), R.uniform(2100, 3600), R.uniform(110, 210), v=.5); t += .17
    # Drop: Salve über dem ersten Event
    for x, y, px in ((170, 330, 210), (900, 300, 230), (540, 250, 190)): see(drop - .06, x, y, 900, px, .45, k="chrys", v=1.0)
    # Events: abwechselnd über der Karte, links und rechts daneben; im Flug mitten ins Bild
    t, i = s1 + .5, 0
    while t < end - .3:
        fly = min([abs(t - b[1]) for b in bounds]) < .55; z = i % 4; i += 1
        if fly: x, y = R.uniform(120, 960), R.uniform(330, 900)
        elif z in (0, 2): x, y = R.uniform(120, 960), R.uniform(300, 420)
        else: x, y = (R.uniform(-10, 110) if z == 1 else R.uniform(970, 1090)), R.uniform(520, 1120)
        see(t, x, y, R.uniform(1300, 4200) if fly else R.uniform(750, 1700), R.uniform(170, 270) if y < 460 or fly else R.uniform(140, 200), v=.45); t += .13 if fly else .30
    # Schlussbild: Finale über der Skyline und die neue Jahreszahl
    t = end + .15
    while t < total - .3: see(t, R.uniform(40, 1040), R.uniform(1000, 1240), R.uniform(1700, 3000), R.uniform(90, 200), v=.55); t += .13
    for i, (m, pts) in enumerate(digits(view(P, end + 2.2, fps), str(year))):
        add(end + .62 + i * .14, m, 1.0, k="digit", c=GOLD, n=len(pts), up=.6, v=1.0, g=pts, l=round((total - end) * 1.7, 2))   # l: brennt bis zum letzten Bild
    # überall in der Stadt: viele kleine
    t = -1.0
    while t < total:
        c = vs[R.randrange(len(vs))] if R.random() < .5 else dict(x=flug.SKYLINE[0], y=flug.SKYLINE[1]); a, q = R.uniform(0, 6.283), abs(R.gauss(0, 1500)) + 250
        add(t, (c["x"] + q * math.cos(a), c["y"] + q * math.sin(a), R.uniform(70, 170)), R.uniform(28, 62), k=R.choice(["peony", "peony", "ring", "crackle"]), n=34, up=.5, v=0.0); t += R.uniform(.03, .10)
    return out


def sound(rockets, P, total, dst, sr=44100, fps=flug.FPS):
    """Knall, Prasseln und Pfeifen passend zu den sichtbaren Raketen, links/rechts nach ihrer Lage im Bild."""
    import wave
    g = np.random.default_rng(31); mix = np.zeros((int(total * sr), 2)); t = np.arange(int(sr * 1.6)) / sr; no = g.standard_normal((6, len(t)))
    low = np.stack([np.convolve(x, np.ones(48) / 48, "same") for x in no]); hi = no - np.stack([np.convolve(x, np.ones(7) / 7, "same") for x in no])
    boom = [np.tanh(2.2 * (np.sin(2 * np.pi * np.cumsum(55 + 150 * np.exp(-t * 22)) / sr) * np.exp(-t * 7) + 2.6 * low[i] * np.exp(-t * 6.5) + .30 * hi[i] * np.exp(-t * 40))) for i in range(6)]
    pops = [np.where(g.random(len(t)) < .0011, g.uniform(.4, 1, len(t)), 0) for _ in range(6)]; ker = hi[0][:260] * np.exp(-np.arange(260) / 45)
    crack = [np.convolve(p, ker, "same") * np.clip((t - .18) * 8, 0, 1) * np.exp(-t * 1.9) for p in pops]
    tw = np.arange(int(sr * .55)) / sr; whis = np.sin(2 * np.pi * np.cumsum(1900 + 1500 * tw / .55 + 60 * np.sin(tw * 95)) / sr) * np.sin(np.pi * tw / .55) ** 1.5
    def put(x, at_, vol, pan):
        i = int(at_ * sr); j = max(0, -i); x = x[j:]; i = max(i, 0); x = x[:max(0, len(mix) - i)]
        mix[i:i + len(x), 0] += x * vol * math.cos((pan + 1) * math.pi / 4); mix[i:i + len(x), 1] += x * vol * math.sin((pan + 1) * math.pi / 4)
    for k, r in enumerate(q for q in rockets if q["v"] > 0):
        c, f, s, _ = view(P, max(0, r["t"]), fps); d = np.array(r["p"]) - c; z = max(float(d @ f), 200.0); pan = float(np.clip((d @ s) / z * F / 600, -.8, .8)); vol = r["v"] * float(np.clip(900 / z, .45, 1.1))
        put(boom[k % 6], r["t"], vol * .55, pan)
        if r["k"] in ("crackle", "willow", "chrys", "digit"): put(crack[k % 6], r["t"], vol * .55, -pan)
        if k % 5 == 0 or r["k"] == "digit": put(whis, r["t"] - .55, vol * .05, pan)
    mix = np.tanh(mix * .8); mix *= .8 / max(np.abs(mix).max(), 1e-6)
    with wave.open(str(dst), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((mix * 32767).astype("<i2").tobytes())
    return dst
