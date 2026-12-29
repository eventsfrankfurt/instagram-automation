"""Der Adler stellt die Events eines Plans selbst vor (Test-Reel, 1080x1920): Sprecher-Text + Regie (JSON) → Stimme → Mimik, Gesten, Kamera, Karten, Effekte → Film.
python3 avatar_show.py --skript reden/show_….json --wav show.wav --fotos DIR --out DIR [--proben 1.0,4.5]
Fehlt die WAV, wird sie erzeugt (ein Gemini-Aufruf auf dem Ersatzmodell, danach Pausen gekürzt); fehlende Fotos kommen von Louco bzw. der Bildadresse im Plan (0.jpg, 1.jpg …).
Regie je Zeile: Liste aus [Anker, Mimik, linker Flügel, Glas-Flügel, {Extras}], gilt jeweils bis zum nächsten Eintrag. Anker = Wortanfang, „^“ Zeilenbeginn, „$“ Zeilenende, auch mit Versatz („wow+0.2“).
„staerke“ im Skript dämpft alles gemeinsam (1 = Zeichentrick mit vollem Schwung, 0.5 = ruhiger Moderator ohne Strahlen und Hüpfer).
Extras: kam Kamera (0.66 normal), sprung, winkt, zit Zittern, beben, dreh Pirouette, sowie jeder Kurvenname der Figur (roll, pitch, krone_h …)."""
import argparse, base64, io, json, math, os, pathlib, random, re, subprocess, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
import avatar_2d as A, avatar_stimme as V

ROOT = V.ROOT; FPS = V.FPS; W, H = 1080, 1920
ROT, TINTE, CREME, WEISS, GOLD = A.RED, A.INK, A.CREAM, A.WHITE, A.GOLD
GX, GY = 520, 1392          # hier steht das Gesicht im Bild (über dem Textbereich von Instagram)
KAM = .66
VOR, NACH = .30, 1.25
KARTE_ENDE = 1078           # Unterkante der Event-Karte

freundlich = dict(offL=1, sorge=.55)
MIMIK = dict(
    frech={}, nett=dict(offL=1, sorge=.5, lidU=.35, brauhoch=.3), freude=dict(**freundlich, brauhoch=.55, lidU=.4, rot=.5), staunen=dict(offL=1, weit=1, brauhoch=.7, pup=-.3, maul=.75),
    sterne=dict(offL=1, weit=1, stern=1, brauhoch=.7, maul=.85, rot=.4), verliebt=dict(offL=1, weit=.75, herz=1, sorge=.6, rot=1, maul=.4),
    schmacht=dict(offL=1, sorge=.85, lid=.42, rot=.8, brauhoch=.3), frieren=dict(offL=1, sorge=1, lidU=.4, lid=.32, kalt=1, maul=.2),
    lachen=dict(offL=1, sorge=.2, lach=1, rot=.8, brauhoch=.6, maul=.7), skepsis=dict(zorn=0, brauhoch=-.1, lid=.3, brauR=1.4, pup=-.15),
    singen=dict(**freundlich, lid=1, brauhoch=.7, maul=.35), eitel=dict(offL=1, lid=.6, brauhoch=.9, sorge=.25), zwinkern=dict(lidL=1, brauR=1.1, rot=.4, brauhoch=.1),
    schlau=dict(lid=.18, brauR=1.3, brauL=.2), ernst=dict(zorn=.55, lid=.2), wut=dict(zorn=1, lid=.1), kampf=dict(zorn=1, nah=.75, maul=.9), prost=dict(lidL=1, brauR=1.2, rot=.6, maul=.4))
GRUND = dict(rot=(ROT, "#E93A2E", WEISS, WEISS, ROT), tinte=(TINTE, "#29292C", WEISS, ROT, WEISS), creme=(CREME, "#EAE4D8", TINTE, ROT, WEISS))      # Fläche, Strahlen, Schrift, Pille, Pillenschrift

norm = lambda s: re.sub(r"[^a-zäöüß0-9]", "", s.lower())
back = lambda u, k=1.6: 1 + (k + 1) * (min(1, max(0, u)) - 1) ** 3 + k * (min(1, max(0, u)) - 1) ** 2      # leicht über das Ziel hinaus
weich = lambda u: (lambda v: v * v * (3 - 2 * v))(min(1, max(0, u)))


# ---------- Stimme und Fotos ----------
def pausen(roh, W, Z, wav, tempo=1.10, innen=.13, zwischen=.30):
    """Lange Sprechpausen in der Mitte herausschneiden, Wortzeiten wandern mit. zeile["luft"] = zusätzliche Pause nach der Zeile (Zeit für die Reaktion)"""
    sr = 44100; x = V.laden(roh, sr); grenz = np.cumsum([len(norm(z["text"])) for z in Z]); n = 0
    for w in W: w["z"] = min(len(Z) - 1, int(np.searchsorted(grenz, n, side="right"))); n += len(norm(w["w"]))
    if {w["z"] for w in W} != set(range(len(Z))): raise SystemExit("Stimme passt nicht zum Text: " + " ".join(w["w"] for w in W))
    k = sr // 100; e = np.array([np.sqrt((x[i:i + k] ** 2).mean()) for i in range(0, len(x) - k, k)]); leise = np.r_[False, e < e.max() * .018, False]
    kante = np.flatnonzero(np.diff(leise.astype(int))).reshape(-1, 2) * .01; R = [(a, b) for a, b in kante if b - a >= .08]; erste = {next(i for i, w in enumerate(W) if w["z"] == z) for z in range(len(Z))}
    for i, w in enumerate(W):      # Whisper setzt Wortanfänge manchmal schon in die Pause davor
        for a, b in R:
            if b < w["e"] and (a - .02 <= w["a"] < b - .05 or (i in erste and w["a"] <= a < w["e"] - .3 and b - a >= .2)): w["a"] = round(b - .03, 2)
    anf = [next(w["a"] for w in W if w["z"] == z) for z in range(len(Z))]; weg = []
    for a, b in R:
        q = [z for z, t in enumerate(anf) if z and a - .15 <= t <= b + .35]; cap = .03 if a <= .02 else zwischen + Z[q[0] - 1].get("luft", 0) if q else innen
        if b - a > cap: s = a + cap * .55; weg.append((s, s + b - a - cap))
    P = [0.] + [q for ab in weg for q in ab] + [len(x) / sr]; f = int(.006 * sr); teile = []
    for a, b in zip(P[::2], P[1::2]): y = x[int(a * sr):int(b * sr)].copy(); r = np.linspace(0, 1, min(f, len(y))); y[:len(r)] *= r; y[len(y) - len(r):] *= r[::-1]; teile.append(y)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", f"atempo={tempo},loudnorm=I=-14:TP=-1.5", "-ar", str(sr), str(wav)], input=(np.concatenate(teile) * 32767).astype(np.int16).tobytes(), check=True)
    m = lambda t: round((t - sum(min(b, t) - a for a, b in weg if a < t)) / tempo, 3)
    return [dict(w, a=m(w["a"]), e=m(w["e"])) for w in W]


def stimme(sk, wav):
    roh = wav.with_name(wav.stem + "_roh.wav"); Z = sk["zeilen"]; T = [z["text"] for z in Z]
    if not roh.exists(): V.STIL = sk["stil"]; V.sprechen("\n\n".join(T), roh)
    W = pausen(roh, V.woerter(roh, " ".join(T)), Z, wav, sk.get("tempo", 1.10)); wav.with_suffix(".json").write_text(json.dumps(dict(text=T, woerter=W), ensure_ascii=False, indent=1))


def hole_fotos(plan, d):
    sys.path.insert(0, str(ROOT)); from efa import config, louco
    d.mkdir(parents=True, exist_ok=True); config.load("events.frankfurt", need_assets=False)
    for i, e in enumerate(plan["events"]):
        if (d / f"{i}.jpg").exists(): continue
        if e.get("photo_url"): louco.download(e["photo_url"], d / f"{i}.jpg"); continue
        f = louco.event_photo(louco.details(e["id"]), d)
        if not f: raise SystemExit(f"Kein Foto für {e['title']}")      # nie ohne echtes Bild
        (d / f"{i}.jpg").write_bytes(pathlib.Path(f[0]).read_bytes())


# ---------- Regie → Kurven ----------
def ablauf(skript, woerter, q=1.):
    """Zeiten der Zeilen und Regie-Einträge mit absoluten Sekunden"""
    Z = skript["zeilen"]; grenz = np.cumsum([len(norm(z["text"])) for z in Z]); n = 0; je = [[] for _ in Z]
    for w in woerter: je[min(len(Z) - 1, int(np.searchsorted(grenz, n, side="right")))].append(w); n += len(norm(w["w"]))
    for z, wz in zip(Z, je): z["a"], z["e"] = wz[0]["a"] + VOR, wz[-1]["e"] + VOR
    def zeit(z, q, anker):
        m = re.match(r"(\^|\$|[^+\-]+)([+\-][\d.]+)?$", anker); wo, d = m[1], float(m[2] or 0)
        if wo == "^": return z["a"] + d
        if wo == "$": return z["e"] + d
        for w in q:
            if norm(w["w"]).startswith(norm(wo)): return w["a"] + VOR + d
        raise SystemExit(f"Anker „{wo}“ fehlt in: {z['text']}")
    E = []; X = []
    for i, (z, wz) in enumerate(zip(Z, je)):
        z["x"] = 0. if i == 0 else z["a"] - .20; X.append(z["x"])      # Szenenwechsel kurz vor dem ersten Wort
        if z.get("event") is not None and q < .75:      # ruhig: Karte mit dem Flügel anzeigen, kurz hinschauen, zurück
            E += [(z["x"] - .04, "nett", "zeigen", "ruhe", dict(blicky=1.3, blickx=-.4, yaw=-6, pitch=-6)), (z["x"] + .62, "nett", "ruhe", "ruhe", {})]
        elif z.get("event") is not None:      # Karte hereinwischen: ausholen, wischen, hinschauen, dann zurück in die Kamera
            E += [(z["x"] - .20, "frech", "brust", "ruhe", dict(dehn=-.03)), (z["x"] - .01, "freude", "zeigen", "ruhe", dict(blicky=1.5, blickx=-.5, yaw=-7, pitch=-8, neig=3)),
                  (z["x"] + .38, "freude", "praes", "ruhe", dict(blicky=1.2, yaw=-3, pitch=-5))]
        E += [(zeit(z, wz, r[0]), r[1], r[2], r[3], r[4] if len(r) > 4 else {}) for r in z["regie"]]
        if z.get("wort"): z["wt"] = zeit(z, wz, z["wort"][1])
    E.sort(key=lambda r: r[0]); return Z, E


def kurven(wav, woerter, E, q=1.):
    ganz = {"offL", "lid", "lidL", "blickx", "blicky", "lidU"}; fest = lambda d: min(.95, d + .5 * (1 - q)); tr = .7 + .3 * q      # was der Regler nicht schwächt; ruhiger = weniger Überschwingen, langsamer
    V.GESTEN = []; C, _ = V.kurven(wav, woerter, VOR, NACH); t = C["t"]; n = len(t)
    wer = np.searchsorted([r[0] for r in E], t + 1e-6, side="right") - 1; wer = np.clip(wer, 0, None)
    def spur(f): return np.array([f(E[k]) for k in range(len(E))], float)[wer]
    ziel = lambda r: {k: v * (1 if k in ganz else max(0, 2 * q - 1) if k == "maul" else q) for k, v in {**MIMIK[r[1]], **r[4]}.items()}
    def zieh(name, hz=5.5, d=.62, null=0.): return V.feder(spur(lambda r: ziel(r).get(name, null)), hz * tr, fest(d))
    for k in ("offL", "weit", "zorn", "sorge", "lidU", "rot", "pup", "brauhoch", "herz", "stern"): C[k] = zieh(k)
    C["lach"] = zieh("lach", 7, .9); C["kalt"] = zieh("kalt", 2.6, .9); C["krone_h"] = np.maximum(0, zieh("krone_h", 3.2, .42)); C["nah"] = zieh("nah", 3.2, .55); C["fuss"] = zieh("fuss", 3, .7); C["dehn"] = zieh("dehn", 4.5, .45)
    for k in ("brauL", "brauR"): C[k] = np.clip(C[k], -.4, .8) * (.4 + .6 * q) + zieh(k)
    for k in ("yaw", "pitch", "roll", "neig"): C[k] = C[k] * (.4 + .5 * q) + zieh(k, 2.8, .55)
    C["blickx"], C["blicky"] = zieh("blickx", 7, .9), zieh("blicky", 7, .9)
    lid = zieh("lid", 6, .85); C["lidL"] = np.clip(np.maximum.reduce([C["lidL"] * (lid < .5), lid, zieh("lidL", 7, .85)]), 0, 1); C["lidR"] = np.clip(np.maximum(C["lidR"] * (lid < .5), lid), 0, 1)
    for k in A.HALTUNG:
        if k != "ruhe": C["g_" + k] = V.feder(np.convolve(spur(lambda r: r[2] == k), np.ones(3) / 3, "same"), 3.1 * tr, fest(.60)) * (.5 + .5 * q)
    for k in A.HALTUNG_R:
        if k != "ruhe": C["r_" + k] = V.feder(np.convolve(spur(lambda r: r[3] == k), np.ones(3) / 3, "same"), 2.7 * tr, fest(.58)) * (.5 + .5 * q)
    s_ = lambda f, p=0.: np.sin(2 * math.pi * (f * t + p)); C["winkt"] = 18 * V.feder(spur(lambda r: r[4].get("winkt", 0)) * s_(2.7), 5, .7); C["fan"] = 6 * V.feder(spur(lambda r: r[2] in ("hoch", "zuck", "zeigen")), 3, .5) + 1.5 * s_(.42)
    C["jaw"] = np.clip(np.maximum(C["jaw"] * (.62 + .50 * q + .25 * q * (spur(lambda r: r[1] in ("kampf", "sterne", "staunen", "singen")))), zieh("maul", 6, .7) * (.92 + .08 * s_(1.3))), 0, 1.32)
    zit = zieh("zit", 5, .9); C["zit"] = 8 * zit * s_(13); C["jaw"] = np.clip(C["jaw"] + .16 * zit * (s_(10) > 0), 0, 1.32); C["roll"] += 1.4 * zit * s_(11, .2)
    lw = zieh("lachen", 5, .8); C["hub"] += .10 * lw * np.abs(s_(2.9)); C["pitch"] += 4 * lw * s_(5.8); C["roll"] += 5 * zieh("wieg", 2, .8) * s_(1.05); C["neig"] += 5 * zieh("wieg", 2, .8) * s_(1.05, -.06)
    C["arm"] += 7 * lw * s_(2.9); C["hand"] += zieh("hand", 3, .5); C["dreh"] = np.zeros(n); C["beben"] = zieh("beben", 6, .9)
    akz = np.zeros(n)      # betonte Wörter: Nicken, Brauen, kleiner Hüpfer, Glas wippt mit
    for w in woerter:
        if len(norm(w["w"])) >= 5: akz += np.exp(-((t - w["a"] - VOR - .10) / .085) ** 2)
    akz = V.feder(np.clip(akz, 0, 1), 4.6, fest(.5)) * q ** 1.5; C["hub"] *= q; C["pitch"] += 6 * akz; C["hub"] += .075 * akz; C["brauhoch"] += .45 * akz; C["arm"] += 5 * akz; C["dehn"] += .018 * akz; C["krone_h"] += 9 * np.maximum(0, akz)
    for r in E:
        a = r[0]; u = t - a
        if r[4].get("sprung"):      # ausholen, hoch, landen
            g = r[4]["sprung"] * q; C["hub"] += g * 1.25 * np.where((u > .06) & (u < .46), np.sin(np.pi * np.clip((u - .06) / .40, 0, 1)), 0)
            C["dehn"] += g * np.interp(u, [-.10, 0, .06, .16, .40, .48, .58, .75], [0, -.10, -.04, .09, .04, -.09, .02, 0], 0, 0); C["krone_h"] += g * 60 * np.where((u > .16) & (u < .62), np.sin(np.pi * np.clip((u - .16) / .46, 0, 1)), 0)
        if r[4].get("dreh"): C["dreh"] += np.where((u > 0) & (u < r[4].get("dauer", .8)), r[4]["dreh"] * np.array([weich(q / r[4].get("dauer", .8)) for q in u]), 0)
    C["kam"] = V.feder(spur(lambda r: r[4].get("kam", KAM)), 2.6, .62); C["q"] = np.full(n, q); return C


# ---------- Effekte (reines SVG, aus der Zeit berechnet) ----------
def g_(inner, x, y, rot=0, s=1., o=1.): return f"<g transform='translate({x:.1f} {y:.1f}) rotate({rot:.1f}) scale({s:.3f})' opacity='{max(0, min(1, o)):.2f}'>{inner}</g>"
def regen(seed, n, a, e, leben, f, t):
    """n Teilchen, gleichmäßig zwischen a und e geboren; f(zufall, alter 0…1, sekunden) → SVG"""
    out = ""
    for j in range(n):
        r = random.Random(seed * 1000 + j); b = a + (e - a) * (j + r.random()) / n; u = (t - b) / leben
        if 0 < u < 1: out += f(r, u, t - b)
    return out
STERN4 = "M0 -34 C4 -8 8 -4 34 0 C8 4 4 8 0 34 C-4 8 -8 4 -34 0 C-8 -4 -4 -8 0 -34 Z"
NOTE = "M-8 26 a15 12 0 1 0 14 -13 L6 -34 C18 -30 30 -24 30 -6 C36 -30 18 -40 6 -54 L-6 -54 L-6 12 Z"


def fx_magie(z, t, C, i):
    f = lambda r, u, s: g_(f"<path d='{STERN4}' fill='{r.choice([GOLD, WEISS, GOLD])}'/>", r.uniform(60, 1020), r.uniform(640, 1330) - 60 * u, 90 * u, 1.5 * r.uniform(.5, 1.2) * math.sin(math.pi * u))
    return regen(1, 46, z["x"], z["e"] + .4, .8, f, t) + regen(2, 26, z["wt"] - .05, z["wt"] + .25, .9, lambda r, u, s: (lambda w: g_(f"<path d='{STERN4}' fill='{GOLD}'/>", GX + math.cos(w) * 720 * u ** .6, GY - 60 + math.sin(w) * 640 * u ** .6, 200 * u, 2.1 * (1 - u)))(r.uniform(0, 6.28)), t), ""
def fx_frost(z, t, C, i):
    a = z["wt"]; k = float(C["kalt"][i]); fl = "".join(f"<path d='M0 -20 V20 M-17 -10 L17 10 M-17 10 L17 -10' stroke='#fff' stroke-width='6' stroke-linecap='round' transform='rotate({q})'/>" for q in (0,))
    f = lambda r, u, s: g_(fl, r.uniform(0, 1080) + 60 * math.sin(4 * u + r.random() * 6), 430 + 1560 * u, 200 * u, r.uniform(.6, 1.6), .95 * min(1, 8 * u))
    return f"<rect width='1080' height='1920' fill='#3E9BD6' opacity='{.80 * max(0, min(1, k)):.2f}'/>", regen(3, 60, a - .5, a + 1.0, 1.7, f, t)
def fx_herzen(z, t, C, i):
    f = lambda gr: lambda r, u, s: g_(f"<path d='{A.HERZ}' fill='{ROT}' {A.st(8)}/>", r.uniform(40, 1040) + 40 * math.sin(5 * u + r.random() * 6), 1880 - r.uniform(700, 1250) * u, 18 * math.sin(6 * u + r.random() * 6), gr * r.uniform(.5, 1.2) * min(1, 6 * u), min(1, 3 * (1 - u)))
    return regen(4, 20, z["x"] + .5, z["e"] + .6, 1.9, f(1.), t), regen(5, 12, z["wt"] - .1, z["wt"] + .7, 1.5, f(1.4), t)
def fx_konzert(z, t, C, i):
    o = weich((t - z["x"]) / .5); s = "".join(f"<path d='M{x} -40 L{x + 560 * math.sin(w) - 190:.0f} 1960 L{x + 560 * math.sin(w) + 190:.0f} 1960 Z' fill='{c}' opacity='{.20 * o:.2f}'/>" for x, w, c in [(120, .5 + .5 * math.sin(2.6 * t), ROT), (400, .4 * math.sin(3.1 * t + 1), GOLD), (700, .4 * math.sin(2.7 * t + 3), WEISS), (980, -.5 + .5 * math.sin(2.9 * t + 2), ROT)])
    f = lambda r, u, q: g_(f"<path d='{NOTE}' fill='{r.choice([WEISS, GOLD])}' {A.st(6)}/>", GX + r.choice([-1, 1]) * r.uniform(150, 520), 1650 - 760 * u, 22 * math.sin(7 * u + r.random() * 6), r.uniform(.9, 1.7) * min(1, 6 * u), min(1, 3 * (1 - u)))
    return s, regen(6, 16, z["wt"] - .1, z["e"] + .2, 1.2, f, t)
def fx_silvester(z, t, C, i):
    feuer = ""
    for j, (dt, x, y, c) in enumerate([(.15, 170, 770, GOLD), (.8, 910, 760, WEISS), (1.35, 160, 1010, WEISS), (1.9, 930, 980, GOLD), (2.4, 190, 770, GOLD), (2.75, 890, 780, WEISS)]):
        u = (t - z["x"] - dt) / .9
        if 0 < u < 1:
            q = 1 - (1 - u) ** 3; feuer += "".join(f"<path d='M{x + math.cos(w) * 250 * q * .55:.0f} {y + math.sin(w) * 250 * q * .55 + 60 * u * u:.0f} L{x + math.cos(w) * 250 * q:.0f} {y + math.sin(w) * 250 * q + 90 * u * u:.0f}' stroke='{c}' stroke-width='{13 * (1 - u):.1f}' stroke-linecap='round'/>" for w in [k * math.pi / 8 for k in range(16)])
    def f(r, u, s):
        li = r.random() < .5; vx, vy = (1 if li else -1) * r.uniform(150, 900), -r.uniform(650, 1330)
        return g_(f"<rect x='-13' y='-8' width='26' height='16' fill='{r.choice([GOLD, WEISS, TINTE, '#FFDC7A'])}'/>", (-20 if li else 1100) + vx * s, 1500 + vy * s + 900 * s * s, 700 * u * r.choice([-1, 1]), 1.2 * abs(math.cos(9 * u + r.random() * 6)) + .35)
    return feuer, regen(7, 90, z["wt"] - .1, z["wt"] + .35, 2.2, f, t)
def fx_schwan(z, t, C, i):
    fe = f"<path d='{A.finger(0, -40, 90, 84, 34, .16)}' fill='{WEISS}' {A.st(6)}/><path d='M0 -36 Q8 6 0 40' fill='none' {A.st(4)}/>"
    f = lambda r, u, s: g_(fe, r.uniform(40, 1040) + 80 * math.sin(6 * u + r.random() * 6), 500 + 1420 * u, 50 * math.sin(6 * u + r.random() * 6), r.uniform(.7, 1.3), min(1, 4 * u, 4 * (1 - u)))
    return regen(8, 12, z["x"] + .3, z["e"], 2.4, f, t), regen(9, 9, z["wt"] - .1, z["wt"] + .5, 1.6, f, t)
def fx_kampf(z, t, C, i):
    k = max(0, min(1, float(C["nah"][i]) / .7)); r = random.Random(int(t * 15))
    if k < .05: return "", ""
    L = "".join((lambda w, b, q: f"<path d='M{GX + math.cos(w) * q:.0f} {GY - 60 + math.sin(w) * q:.0f} L{GX + math.cos(w - b) * 1700:.0f} {GY - 60 + math.sin(w - b) * 1700:.0f} L{GX + math.cos(w + b) * 1700:.0f} {GY - 60 + math.sin(w + b) * 1700:.0f} Z' fill='{r.choice([WEISS, WEISS, GOLD])}' opacity='{.9 * k:.2f}'/>")(j * 6.283 / 30 + r.uniform(-.06, .06), r.uniform(.012, .035), r.uniform(470, 640)) for j in range(30))
    puff = regen(10, 12, z["wt"], z["wt"] + .6, .55, lambda q, u, s: "".join(g_(f"<circle r='40' fill='{WEISS}' {A.st(8)}/>", GX + v * (250 + 260 * u), GY - 190 - 90 * u + q.uniform(-30, 30), 0, (.4 + .9 * u), 2.4 * (1 - u)) for v in (-1, 1)), t)
    return f"<clipPath id='bild'><rect y='584' width='{W}' height='{H}'/></clipPath><g clip-path='url(#bild)'>{L}</g>", puff
def fx_turnen(z, t, C, i):
    f = lambda r, u, s: g_(f"<path d='{STERN4}' fill='{r.choice([GOLD, WEISS, '#F7B8C8'])}'/>", r.uniform(40, 1040), r.uniform(620, 1500), 120 * u, 1.7 * r.uniform(.5, 1.2) * math.sin(math.pi * u))
    k = random.Random(5); ring = "".join((lambda u, x, y, c: "".join(f"<circle cx='{x + math.cos(w) * 300 * (1 - (1 - u) ** 3):.0f}' cy='{y + math.sin(w) * 300 * (1 - (1 - u) ** 3) + 80 * u * u:.0f}' r='{15 * (1 - u):.1f}' fill='{c}'/>" for w in [q * math.pi / 9 for q in range(18)]) if 0 < u < 1 else "")((t - z["wt"] - .12 * j) / 1.0, k.uniform(100, 980), k.uniform(820, 1250), [GOLD, WEISS, "#F7B8C8", GOLD, WEISS][j]) for j in range(5))
    return regen(11, 40, z["x"] + .3, z["e"] + .3, .8, f, t) + ring, ""
FX = dict(magie=fx_magie, frost=fx_frost, herzen=fx_herzen, konzert=fx_konzert, silvester=fx_silvester, schwan=fx_schwan, kampf=fx_kampf, turnen=fx_turnen)


# ---------- Seite ----------
def seite(skript, plan, fotos):
    from PIL import Image
    b64 = lambda p: base64.b64encode(pathlib.Path(p).read_bytes()).decode(); S = ROOT / "efa" / "assets" / "fonts"; ev = plan["events"]; bilder = []
    for i, e in enumerate(ev):
        im = Image.open(pathlib.Path(fotos) / f"{i}.jpg").convert("RGB"); a = im.width / im.height
        if a < .85: h = round(im.width / .85); o = int((im.height - h) * .35); im = im.crop((0, o, im.width, o + h))      # Hochformat etwas beschneiden, sonst wird die Karte zu schmal
        im.thumbnail((1200, 1200), Image.LANCZOS); f = io.BytesIO(); im.save(f, "JPEG", quality=92); bilder.append((base64.b64encode(f.getvalue()).decode(), im.width / im.height))
    html, k0 = [], skript["kopf"]
    for k, z in enumerate(skript["zeilen"]):
        fl, st, sc, pi, ps = GRUND[z["grund"]]; html.append(f"<div class='grund' id='g{k}' style='background:{fl}' data-a='{fl}' data-b='{st}'>" + (f"<div style='position:absolute;left:{GX - 560}px;top:{GY - 440}px;width:1120px;height:1120px;border-radius:50%;background:{ROT}'></div>" if z["grund"] == "tinte" else "") + "</div>")
        if z.get("event") is None: continue
        e = ev[z["event"]]; wann = z.get("wann") or f"{e['when']} · {e['time']} Uhr"; ort = " · ".join(q for q in (z.get("ort") or e.get("venue"), e.get("price")) if q)
        html.append(f"<div class='txt' id='t{k}' style='color:{sc}'><div class='pille' style='background:{pi};color:{ps}'>{wann}</div><div class='titel'>{(z.get('titel') or e['title']).replace(' – ', '&nbsp;– ').replace('vs. ERC ', 'vs. ERC&nbsp;')}</div><div class='ort'>{ort}</div></div>")
        html.append(f"<div class='karte' id='karte{k}' data-asp='{bilder[z['event']][1]:.4f}'><img src='data:image/jpeg;base64,{bilder[z['event']][0]}'><div class='quelle'>{e['credit']}</div></div>")
    mini = "".join(f"<div class='mini' id='m{i}'><img src='data:image/jpeg;base64,{b}'></div>" for i, (b, _) in enumerate(bilder))
    css = f"""@font-face{{font-family:AB;src:url(data:font/woff2;base64,{b64(S / 'archivo-black-latin-400-normal.woff2')})}}
@font-face{{font-family:SG;font-weight:500;src:url(data:font/woff2;base64,{b64(S / 'space-grotesk-latin-500-normal.woff2')})}} @font-face{{font-family:SG;font-weight:700;src:url(data:font/woff2;base64,{b64(S / 'space-grotesk-latin-700-normal.woff2')})}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:{W}px;height:{H}px;overflow:hidden;position:relative;font-family:SG;background:{ROT}}} .grund,#buehne>svg{{position:absolute;inset:0;overflow:hidden}} #buehne{{position:absolute;inset:0}}
.txt{{position:absolute;left:80px;width:920px;top:272px;transform-origin:0 50%}} .txt>div{{width:fit-content;transform-origin:0 50%}} .pille{{font-family:AB;font-size:38px;line-height:1;padding:13px 24px 12px;border-radius:14px;text-transform:uppercase;white-space:nowrap}}
.titel{{font-family:AB;font-size:80px;line-height:.98;letter-spacing:-1px;text-transform:uppercase;margin-top:16px;max-width:920px;text-wrap:balance}} .ort{{font-size:34px;font-weight:700;margin-top:12px;line-height:1.15;white-space:nowrap}}
.karte{{position:absolute;background:#fff;padding:14px 14px 0;border-radius:18px;box-shadow:0 22px 50px rgba(0,0,0,.34)}} .karte img{{display:block;width:100%;border-radius:8px}} .quelle{{height:36px;line-height:36px;font-size:20px;font-weight:500;color:#77746d;text-align:right;padding-right:4px}}
.mini{{position:absolute;background:#fff;padding:9px;border-radius:14px;box-shadow:0 12px 30px rgba(0,0,0,.3)}} .mini img{{display:block;width:204px;height:204px;object-fit:cover;border-radius:7px}}
#kopf{{position:absolute;left:80px;right:80px;top:150px}} #balken{{display:flex;gap:10px}} #balken div{{flex:1;height:8px;border-radius:4px;background:rgba(140,130,125,.42);overflow:hidden}} #balken i{{display:block;height:100%;transform-origin:0 0}}
#zeile{{font-family:AB;font-size:44px;line-height:1;text-transform:uppercase;margin-top:32px;white-space:nowrap}} #zeile span{{font-family:SG;font-weight:700;font-size:32px;text-transform:none;margin-left:16px}}
#auf{{position:absolute;left:80px;top:196px;color:#fff;font-family:AB;text-transform:uppercase;transform-origin:0 100%}} #aus{{position:absolute;left:80px;top:270px;color:#fff;font-family:AB;text-transform:uppercase}}"""
    n = sum(z.get("event") is not None for z in skript["zeilen"]); js = f"""
for(const e of document.querySelectorAll('.txt')){{const q=e.querySelector('.titel');let s=80;while(s>46&&(q.scrollWidth>920||q.offsetHeight>2.05*s)){{s-=2;q.style.fontSize=s+'px'}}
 const o=e.querySelector('.ort');let u=34;while(u>24&&o.offsetWidth>920){{u--;o.style.fontSize=u+'px'}}
 const k=document.getElementById('karte'+e.id.slice(1)),oben=272+e.offsetHeight+26,hoch={KARTE_ENDE}-oben-50,a=+k.dataset.asp;let w=Math.min(906,hoch*a);k.style.width=(w+28)+'px';k.querySelector('img').style.height=(w/a)+'px';k.style.left=({W}/2-(w+28)/2)+'px';k.style.top=(oben+(hoch-w/a)*.4)+'px'}}
const $=i=>document.getElementById(i);
window.bild=s=>{{for(const e of document.querySelectorAll('.grund,.txt,.karte,.mini,#auf,#aus,#kopf'))e.style.display='none';
 for(const [k,r,w] of s.g){{const e=$('g'+k);e.style.display='block';e.style.clipPath=r>2400?'none':`circle(${{r}}px at {GX}px {GY}px)`;e.style.backgroundImage=w===null?'none':`repeating-conic-gradient(from ${{w}}deg at {GX}px {GY}px, ${{e.dataset.a}} 0deg 11.9deg, ${{e.dataset.b}} 12deg 23.9deg, ${{e.dataset.a}} 24deg)`}}
 for(const [k,L] of s.t){{const e=$('t'+k);e.style.display='block';L.forEach((m,j)=>{{e.children[j].style.transform=m[0];e.children[j].style.opacity=m[1]}})}}
 for(const [i,m] of s.k){{const e=$(i);e.style.display='block';e.style.transform=m}}
 if(s.auf){{$('auf').style.display='block';$('auf').style.transform=s.auf}} if(s.aus){{$('aus').style.display='block';s.aus.forEach((m,j)=>$('aus').children[j].style.transform=m)}}
 if(s.p){{$('kopf').style.display='block';$('kopf').style.color=s.p[2];[...document.querySelectorAll('#balken i')].forEach((b,j)=>{{b.style.background=s.p[2];b.style.transform=`scaleX(${{j<s.p[0]?1:j==s.p[0]?s.p[1]:0}})`}})}}
 $('hinten').innerHTML=s.hinten;$('figur').innerHTML=s.figur;$('vorn').innerHTML=s.vorn}}"""
    sv = lambda i: f"<svg id='{i}' xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'></svg>"; grund = "".join(h for h in html if h.startswith("<div class='grund'")); rest = "".join(h for h in html if not h.startswith("<div class='grund'"))
    return f"""<!doctype html><meta charset=utf-8><style>{css}</style><body><div id=buehne>{grund}{sv('hinten')}{mini}{rest}
<div id=auf><div style='font-size:{k0['gross']}px;line-height:.92'>{k0['wort']}</div><div style='font-size:84px;line-height:1;margin-top:8px'>in Frankfurt</div></div>
<div id=aus><div style='font-size:124px;line-height:.94;transform-origin:0 50%'>Mehr Events<br>+ Tickets</div><div style='display:inline-block;background:#fff;color:{ROT};font-size:104px;line-height:1;padding:26px 44px 22px;border-radius:26px;margin-top:44px'>Link in Bio</div></div>
<div id=kopf><div id=balken>{'<div><i></i></div>' * n}</div><div id=zeile>{k0['wort']}<span>in Frankfurt · {k0['datum']}</span></div></div>{sv('figur')}{sv('vorn')}</div><script>{js}</script>"""


def comic(wort, x, y, rot, gr, u):
    """Ausruf als Comic-Schriftzug; u = Sekunden seit dem Auftritt"""
    L = wort.split("|"); x = max(x, 44 + (.68 * gr * max(map(len, L)) + 50) / 2)      # „|“ = neue Zeile; nie über den linken Rand
    s = back(u / .22, 2.6) * (1 + .02 * math.sin(14 * u)); st = lambda f, w, c: "".join(f"<text y='{j * gr * .98:.0f}' text-anchor='middle' font-family='AB' font-size='{gr}' fill='{f}' stroke='{c}' stroke-width='{w}' stroke-linejoin='round' paint-order='stroke'>{q}</text>" for j, q in enumerate(L))
    return g_(st(TINTE, 44, TINTE) + st(WEISS, 24, ROT) + st(WEISS, 0, WEISS), x, y, rot + 2 * math.sin(9 * u), s)


def zustand(i, C, Z, T):
    """alles, was im Bild i zu sehen ist"""
    t = float(C["t"][i]); k = max(j for j, z in enumerate(Z) if t >= z["x"] - 1e-6); z = Z[k]; u = t - z["x"]; r = lambda v: round(float(v), 3); S = dict(g=[], t=[], k=[]); q_ = float(C["q"][i]); w9 = r(9 * t) if q_ >= .75 else None      # None = Fläche ohne Strahlen
    if k and u < .5: S["g"].append((k - 1, 9999, w9))
    S["g"].append((k, r(60 + 2400 * weich(u / .42)) if k else 9999, w9))
    n_ev = [j for j, q in enumerate(Z) if q.get("event") is not None]; naechste = Z[k + 1]["x"] if k + 1 < len(Z) else T
    if z.get("event") is not None:
        S["t"].append((k, [(f"translateX({r(-1100 * (1 - back((u - .06 * j - .16 * (k == 1)) / .36, 1.1 * max(0, 2 * q_ - 1))))}px) scale({r(1 + .10 * max(0, 2 * q_ - 1) * math.exp(-((u - .42 - .06 * j) / .07) ** 2))})", 1) for j in range(3)]))
        q = back((u - .03) / .46, 1.5 * max(0, 2 * q_ - 1)); kipp = (-2.6, 2.2)[k % 2] * q_
        S["k"].append((f"karte{k}", f"translate({r(1250 * (1 - q))}px,{r(-260 * (1 - q) + 5 * q_ * math.sin(2.1 * t))}px) rotate({r(kipp + 26 * q_ * (1 - q) + .5 * q_ * math.sin(1.7 * t))}deg) scale({r(1 + .012 * u)})"))
        if k != 1 or u > .34: S["p"] = (n_ev.index(k), r(min(1, u / (naechste - z["x"]))), GRUND[z["grund"]][2])
    if k and Z[k - 1].get("event") is not None and u < .34:      # alte Karte und Schrift fliegen mit dem Flügelschlag nach links weg
        v = u / .34; S["k"].insert(0, (f"karte{k - 1}", f"translate({r(-1500 * v ** 1.7)}px,{r(-90 * v)}px) rotate({r(q_ * ((-2.6, 2.2)[(k - 1) % 2] - 34 * v))}deg)"))
    if k == 0 or (k == 1 and u < .40):      # Auftakt: Fotowand mit allen Events, wird weggefegt
        v = 0 if k == 0 else u / .40; S["auf"] = f"translate({r(-2600 * v ** 1.2)}px,0) scale({r(1 + .03 * max(0, 2 * q_ - 1) * math.sin(5 * t))})"
        for j in range(8):
            q = random.Random(j); S["k"].append((f"m{j}", f"translate({r(62 + (j % 4) * 243 - 1500 * v ** 1.5)}px,{r(486 + (j // 4) * 246 + 7 * q_ * math.sin(3 * t + j) - 200 * v * q.random())}px) rotate({r(q.uniform(-6, 6) - 60 * v * q.random())}deg)"))
    if z.get("ende"): S["aus"] = [f"translateX({r(-1100 * (1 - back(u / .4, 1.2)))}px)", f"scale({r(back((u - .45) / .3, 2) * (1 + .035 * q_ * math.sin(7 * t)))}) rotate({r(q_ * (-2 + 1.5 * math.sin(3.5 * t)))}deg)"]
    hinten = vorn = ""
    for q in ([Z[k - 1]] if k and u < .5 else []) + [z]:
        if q.get("fx"):
            h, v = FX[q["fx"]](q, t, C, i); o = 1 if q is z else 1 - u / .5
            hinten += f"<g opacity='{o:.2f}'>{h}{v}</g>"; vorn += f"<clipPath id='unten'><rect x='0' y='{KARTE_ENDE + 14}' width='{W}' height='{H}'/></clipPath><g opacity='{o:.2f}' clip-path='url(#unten)'>{v}</g>"
    if z.get("wort") and z["wt"] - .03 <= t < min(naechste - .12, z["wt"] + (z["wort"][6] if len(z["wort"]) > 6 else 9)):
        w, _, x, y, rot, gr = z["wort"][:6]; vorn += comic(w, x, y, rot, gr, t - z["wt"] + .03)
    s = float(C["kam"][i]); b = float(C["beben"][i]) * 11; bx, by = b * math.sin(71 * t), b * math.cos(57 * t); c = {q: float(v[i]) for q, v in C.items()}
    # Kamera: das Gesicht bleibt an seinem Platz; weiter weg rutscht die Figur etwas nach oben, damit man die Füße sieht
    S["figur"] = f"<g transform='translate({GX + bx:.1f} {GY + by - 90 * max(0, (KAM - s) / .16):.1f}) scale({s:.4f}) translate(-600 -620)'><ellipse cx='600' cy='1512' rx='290' ry='34' fill='#000' opacity='.16'/>{A.figure(c)}</g>"
    S["hinten"], S["vorn"] = hinten, vorn; return S


def zeichne(html, C, Z, T, ziel, nummern):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        exe = next((x for x in (os.environ.get("CHROME"), "/opt/pw-browsers/chromium") if x and os.path.exists(x)), None); b = p.chromium.launch(executable_path=exe); pg = b.new_page(viewport={"width": W, "height": H})
        pg.goto(pathlib.Path(html).resolve().as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(400); pg.reload(); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
        for i in nummern: pg.evaluate("s => bild(s)", zustand(i, C, Z, T)); pg.screenshot(path=str(ziel / f"{i + 1:04d}.jpg"), type="jpeg", quality=94)
        b.close()


def ton(wav, Z, T, out, musik=True, q=1.):
    """Stimme + Effekte + Musik des Accounts; der Drop fällt auf das erste Event"""
    sys.path.insert(0, str(ROOT)); from efa.gens import common as G; from efa import config
    config.load("events.frankfurt", need_assets=False); X = [z["x"] for z in Z]
    fx = [(x - .06, ("whoosh_2", "whoosh_3")[j % 2], .55 * q) for j, x in enumerate(X[1:])] + [(z["wt"] - .02, "pop_1", .5) for z in Z if z.get("wort")] + [(z["wt"], "ding_2", .5) for z in Z if z.get("fx") in ("magie", "turnen")] + [(0.02, "pop_2", .5 * q)]
    G.mix([wav], [("alles", VOR - G.VOFF, T)], fx, T, out / "mix.wav"); roh = out / "roh.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", str(out / "bilder" / "%04d.jpg"), "-i", str(out / "mix.wav"), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{T:.3f}", str(roh)], check=True)
    if musik: G.add_music(roh, X[1])
    G.ig_export(roh, out / "show.mp4"); return out / "show.mp4"


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--skript", required=True); p.add_argument("--wav", required=True); p.add_argument("--fotos", required=True); p.add_argument("--out", required=True); p.add_argument("--proben", default=""); p.add_argument("--ohne-musik", action="store_true"); a = p.parse_args()
    out = pathlib.Path(a.out); d = out / "bilder"; d.mkdir(parents=True, exist_ok=True); sk = json.loads(pathlib.Path(a.skript).read_text()); wav = pathlib.Path(a.wav); plan = json.loads((ROOT / sk["plan"]).read_text())
    if not wav.exists(): stimme(sk, wav)
    hole_fotos(plan, pathlib.Path(a.fotos)); woerter = json.loads(wav.with_suffix(".json").read_text())["woerter"]
    q = float(sk.get("staerke", 1)); Z, E = ablauf(sk, woerter, q); C = kurven(wav, woerter, E, q); n = len(C["t"]); T = n / FPS; html = out / "show.html"; html.write_text(seite(sk, plan, a.fotos))
    if a.proben: zeichne(html, C, Z, T, d, [min(n - 1, round(float(x) * FPS)) for x in a.proben.split(",")]); print([(round(z["x"], 2), round(z.get("wt", 0), 2)) for z in Z], T); raise SystemExit
    for f in d.glob("*.jpg"): f.unlink()
    k = min(3, os.cpu_count() or 1)
    with ProcessPoolExecutor(k) as ex: list(ex.map(zeichne, [html] * k, [C] * k, [Z] * k, [T] * k, [d] * k, [list(range(j, n, k)) for j in range(k)]))
    print(ton(wav, Z, T, out, not a.ohne_musik, q), f"{T:.1f} s")
