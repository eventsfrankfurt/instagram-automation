"""Stimme und Bewegungsdaten für den Avatar: Text → WAV (Gemini, Stimme des Accounts) → Wörter mit Zeiten → Kurven je Bild.
Die Kurven (Schnabel, Blinzeln, Kopf, Arm …) nutzen avatar_2d.py und avatar_3d.py gemeinsam, beide bewegen sich also gleich."""
import json, math, os, pathlib, re, subprocess, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[4]
FPS = 30
STIL = "Sprich locker, frech und gut gelaunt, wie ein charmanter Gastgeber auf einer Party. Zügig, nicht gehetzt:"


def sprechen(text, wav, model="gemini-3.1-flash-tts-preview"):
    """Ein einziger Gemini-Aufruf. Standard ist bewusst das Ersatzmodell: das Kontingent des Hauptmodells brauchen die Tages-Reels."""
    sys.path.insert(0, str(ROOT))
    from efa import voice, config
    config.load("events.frankfurt", need_assets=False)
    pcm = voice._gemini(f"{STIL}\n\n{text}", model, os.environ["GEMINI_API_KEY"])
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-",
                    "-af", "silenceremove=start_periods=1:start_threshold=-45dB,loudnorm=I=-14:TP=-1.5", "-ar", "44100", str(wav)], input=pcm, check=True)


def laden(wav, sr):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"])
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def woerter(wav, text):
    from faster_whisper import WhisperModel
    m = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    seg, _ = m.transcribe(laden(wav, 16000), language="de", word_timestamps=True, initial_prompt=text)
    return [dict(w=w.word.strip(), a=round(float(w.start), 2), e=round(float(w.end), 2)) for s in seg for w in s.words]


def feder(x, hz=3.2, d=.62):
    """Feder-Dämpfer: macht aus Sprüngen lebendige Bewegung mit leichtem Nachschwingen"""
    y, v, out, n, w = float(x[0]), 0., [], 8, 2 * math.pi * hz
    for t in x:
        for _ in range(n): v += (w * w * (t - y) - 2 * d * w * v) / (FPS * n); y += v / (FPS * n)
        out.append(y)
    return np.array(out)


# Stichwort → Geste (Auslöser ist der Wortanfang). Dauer in Sekunden; je Satz höchstens einmal dieselbe Geste
GESTEN = [(r"^(hey|hallo|hi|moin|servus)$", "winken", 1.25), (r"^(ich|mein|meine)$", "brust", 1.3), (r"^(jeden|alle|alles|heute|morgen)$", "zeigen", 1.7),
          (r"^(link|bio)$", "runter", 1.0), (r"^(prost|party|wochenende)$", "prost", 1.5)]


def kurven(wav, W, vor=.4, nach=1.1):
    """Kurven je Bild. Winkel in Grad, sonst 0…1. vor/nach = stumme Bilder davor und danach"""
    x = laden(wav, 16000); T = vor + len(x) / 16000 + nach; n = int(round(T * FPS)); t = np.arange(n) / FPS; z = lambda: np.zeros(n)
    # Schnabel: Energie im Vokalbereich, schnell auf, etwas langsamer zu, ein Bild Vorlauf
    k = 400; F = np.array([np.abs(np.fft.rfft(x[max(0, c - k):c + k] * np.hanning(len(x[max(0, c - k):c + k])), 1024)) for c in range(k, len(x) - k, 80)])
    e = np.sqrt((F[:, 13:180] ** 2).mean(1)); e = np.clip(e / np.percentile(e, 93), 0, 1.15); e = np.where(e < .07, 0, e) ** .65
    te = (np.arange(len(e)) * 80 + k) / 16000 + vor - 1 / FPS; raw = np.interp(t, te, e, 0, 0); jaw = z(); y = 0.
    for i, r in enumerate(raw): y += (r - y) * (.85 if r > y else .55); jaw[i] = y
    C = dict(jaw=np.clip(jaw, 0, 1.1)); laut = feder(np.interp(t, te, np.convolve(e, np.ones(30) / 30, "same"), 0, 0), 2.2, .8)
    G = {g: z() for g in ("winken", "brust", "zeigen", "runter", "prost")}; satz, da = 0, set(); starts = []
    for i, w in enumerate(W):
        if i == 0 or W[i - 1]["w"][-1] in ".!?:": satz += 1; starts.append(w["a"] + vor)
        for rx, g, d in GESTEN:
            if re.match(rx, re.sub(r"[^a-zäöüß]", "", w["w"].lower())) and (satz, g) not in da and not (g == "brust" and any(q[1] == "brust" for q in da)):
                da.add((satz, g)); a = w["a"] + vor - .12; G[g][(t >= a) & (t < a + d)] = 1
    s_ = lambda f, p=0.: np.sin(2 * math.pi * (f * t + p)); akz = z()
    for a in starts: akz += np.exp(-((t - a - .1) / .16) ** 2)
    g = {k_: feder(np.convolve(v, np.ones(6) / 6, "same"), 2.4, .68) for k_, v in G.items()}      # weich anlaufen, leicht überschwingen
    C["wing"] = 62 * g["winken"] + 20 * feder(G["winken"] * s_(2.6), 5, .7) + 34 * g["zeigen"] - 16 * g["brust"] + 6 * g["runter"] + 40 * g["prost"] + 2.5 * s_(.42) + 5 * laut
    for k_, v in g.items(): C["g_" + k_] = v                                 # Armhaltungen der 2D-Figur (HALTUNG in avatar_2d.py)
    C["winkt"] = 17 * feder(G["winken"] * s_(2.6), 5, .7)
    C["wingvor"] = 46 * g["brust"] + 10 * g["runter"]                       # Flügel nach vorn vor den Bauch
    C["fan"] = 5 * g["winken"] + 7 * g["zeigen"] + 8 * g["prost"] - 7 * g["brust"] + 1.2 * s_(.42, .15)
    C["arm"] = 8 * g["prost"] - 7 * g["zeigen"] + 2.2 * s_(.5, .3) + 5 * feder(akz, 3, .6)
    C["hand"] = 9 * g["prost"] + 2.5 * s_(.37, .1)
    C["yaw"] = 7 * s_(.21) + 4 * s_(.47, .3) - 9 * g["winken"] + 7 * g["zeigen"] - 5 * g["prost"] - 3 * g["brust"]
    C["pitch"] = 6 * feder(akz, 3.4, .5) + 5 * (laut - .35 * (laut > .02)) + 7 * g["runter"] - 5 * g["prost"] - 3 * g["zeigen"] + 1.2 * s_(.3, .4)
    C["roll"] = 3 * s_(.27, .2) - 5 * g["winken"] - 6 * g["runter"] + 5 * g["brust"] + 5 * g["prost"]
    C["hub"] = .16 * feder(akz, 2.8, .45) + .10 * g["prost"] + .03 * s_(.42)                     # Körper hoch/runter
    C["neig"] = 1.8 * s_(.21, .05) + 2 * g["winken"] - 2.5 * g["prost"]
    C["atem"] = .5 + .5 * s_(.42)
    hoch = .55 * g["zeigen"] + .5 * g["winken"] + .8 * g["runter"] + .4 * feder(akz, 3, .6)
    C["brauR"] = hoch + .6 * g["prost"] + .10 * laut; C["brauL"] = 1.0 * hoch - .5 * g["prost"]
    C["blickx"] = feder(.5 * (G["prost"] * (t < t[-1] - 1.1)) - .35 * G["winken"], 5, .9); C["blicky"] = feder(-.5 * G["runter"], 5, .9)
    b = z(); zeiten = [a - .06 for a in starts[1:]] + [starts[0] + 2.9, starts[0] + 5.0, T - .25]
    for a in zeiten: b = np.maximum(b, np.interp(t - a, [-.08, 0, .04, .17], [0, 1, 1, 0], 0, 0))
    C["lidL"], C["lidR"] = b.copy(), b.copy()
    if G["prost"].any():                                                     # Zwinkern nach „Prost“
        a = t[np.argmax(G["prost"])] + .62; zw = np.interp(t - a, [0, .1, .5, .64], [0, 1, 1, 0], 0, 0); C["lidL"] = np.maximum(C["lidL"], zw)
        C["lidR"][t > a - .2] = 0; C["brauL"] -= .5 * zw; C["brauR"] += .5 * zw
    kopf = C["pitch"] + 0; C["krone_p"] = -.45 * (feder(kopf, 3.0, .28) - kopf); C["krone_r"] = -.45 * (feder(C["roll"], 3.0, .28) - C["roll"])
    C["t"] = t; return C, vor


if __name__ == "__main__":
    text, wav = sys.argv[1], pathlib.Path(sys.argv[2])
    if not wav.exists(): sprechen(text, wav)
    W = woerter(wav, text); wav.with_suffix(".json").write_text(json.dumps(dict(text=text, woerter=W), ensure_ascii=False, indent=1))
    print(" ".join(f"{w['w']}[{w['a']}-{w['e']}]" for w in W))
