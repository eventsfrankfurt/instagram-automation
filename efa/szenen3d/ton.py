"""Ton für die 3D-Szenen: Geräusche selbst erzeugt (keine Lizenz nötig), dazu Musik des Accounts (Drop auf dem ersten Event) und „Heute in Frankfurt!“."""
import json, pathlib, subprocess, wave
import numpy as np
from .. import config as C

SR = 44100
HERE = pathlib.Path(__file__).resolve().parent


def _band(x, lo, hi):
    f = np.fft.rfft(x); q = np.fft.rfftfreq(len(x), 1 / SR); f *= np.clip((q - lo * .7) / (lo * .3 + 1), 0, 1) * np.clip((hi * 1.3 - q) / (hi * .3), 0, 1); return np.fft.irfft(f, len(x))


def _hall(x, sec, wet, rng):
    n = int(SR * sec); t = np.arange(n) / SR; out = x.copy()
    for c in range(2):
        ir = _band(rng.standard_normal(n), 250, 5200) * np.exp(-t * 5.5 / sec); ir /= np.sqrt((ir ** 2).sum()); m = len(x) + n; out[:, c] += wet * np.fft.irfft(np.fft.rfft(x.mean(1), m) * np.fft.rfft(ir, m), m)[:len(x)]
    return out


def _put(buf, s, t, v=1.0, pan=.5):
    i = int(t * SR)
    if i < 0: s = s[-i:]; i = 0
    s = s[:max(0, len(buf) - i)]; buf[i:i + len(s), 0] += s * v * np.sqrt(1 - pan); buf[i:i + len(s), 1] += s * v * np.sqrt(pan)


def tafel(cfg, clicks, n, R):
    """Klappern: jedes umschlagende Blatt ein kurzer Schlag, genau zum Bild; dazu der Zeigersprung der Uhr."""
    b = np.zeros((n, 2)); t = np.arange(int(SR * .05)) / SR; kinds = []
    for k in range(14):
        no = R.standard_normal(len(t)); f = R.uniform(1500, 3400); kinds.append((_band(no, 900, 7000) * np.exp(-t * R.uniform(260, 420)) * .8 + np.sin(2 * np.pi * f * t) * np.exp(-t * 330) * .5 + np.sin(2 * np.pi * R.uniform(210, 340) * t) * np.exp(-t * 120) * .55) * np.minimum(1, t * 3000))
    for at, pan in clicks:
        if 0 <= at < cfg["end"]: _put(b, kinds[int(R.integers(14))], at + R.uniform(-.006, .006), R.uniform(.12, .34), .15 + .7 * pan)
    q = np.arange(int(SR * .25)) / SR; tock = (np.sin(2 * np.pi * 620 * q) * np.exp(-q * 60) + np.sin(2 * np.pi * 180 * q) * np.exp(-q * 34)) * np.minimum(1, q * 2000)
    for T in cfg["T"][1:4]: _put(b, tock, T + .5, .55, .8)
    return _hall(b, 1.3, .30, R)


def buch(cfg, clicks, n, R):
    """Umblättern: Papierrauschen mit Flattern, beim Aufliegen ein dumpfer Schlag und das Aufstellen der Teile."""
    b = np.zeros((n, 2)); q = np.arange(int(SR * .62)) / SR; u = q / .62
    for T in cfg["T"]:
        no = R.standard_normal(len(q)); sw = _band(no, 700, 9000) * (np.sin(np.pi * np.clip(u / .78, 0, 1)) ** 1.6) * (.72 + .28 * np.sin(2 * np.pi * (14 * q + 26 * q * q))); _put(b, sw, T - .24, .55, .45)
        p = np.arange(int(SR * .22)) / SR; th = np.sin(2 * np.pi * np.cumsum(70 + 90 * np.exp(-p * 40)) / SR) * np.exp(-p * 24) * 1.1 + _band(R.standard_normal(len(p)), 400, 3800) * np.exp(-p * 55) * .7; _put(b, th, T + .25, .75)
        for k in range(9): c = np.arange(int(SR * .03)) / SR; _put(b, _band(R.standard_normal(len(c)), 1800, 9000) * np.exp(-c * 170), T + .16 + k * .028 + R.uniform(0, .012), R.uniform(.18, .42), R.uniform(.2, .8))
    return _hall(b, .35, .10, R)


def drohnen(cfg, clicks, n, R):
    """Schwarm: luftiges Rauschen, das beim Formwechsel an- und abschwillt, beim Ankommen ein Glitzern; darunter ein tiefer Ton auf dem Takt."""
    b = np.zeros((n, 2)); q = np.arange(int(SR * .95)) / SR; u = q / .95
    for j, T in enumerate(cfg["T"]):
        no = R.standard_normal(len(q)); lo, hi = _band(no, 300, 1400), _band(R.standard_normal(len(q)), 2500, 9000); env = np.sin(np.pi * u) ** 2; w = (lo * .8 * env + hi * .35 * env * u); _put(b, w, T - .32, .42, .35); _put(b, np.roll(w, 900), T - .32, .42, .65)
        p = np.arange(int(SR * 1.0)) / SR; boom = np.sin(2 * np.pi * np.cumsum(46 + 60 * np.exp(-p * 14)) / SR) * np.exp(-p * 4.5) * np.minimum(1, p * 400); _put(b, boom, T, .75)
        scale = [1174.7, 1396.9, 1760, 2093, 2349.3, 2793.8, 3520]
        for k in range(20): c = np.arange(int(SR * .5)) / SR; f = scale[int(R.integers(7))]; _put(b, (np.sin(2 * np.pi * f * c) + .3 * np.sin(2 * np.pi * f * 2.01 * c)) * np.exp(-c * 11) * np.minimum(1, c * 900), T + .18 + k * .021 + R.uniform(0, .02), R.uniform(.03, .09), R.uniform(.1, .9))
    return _hall(b, 1.8, .42, R)


def klicks(work):
    """Zeitpunkte der umschlagenden Blätter aus der Szene holen (gleicher Zufall wie im Bild)."""
    js = (HERE / "tafel.js").read_text(encoding="utf8"); a, b = js.index("// ---------- Inhalte"), js.index("function letters()"); c, d = js.index("const PY ="), js.index("function rbox("); cfg = json.loads((work / "cfg.json").read_text(encoding="utf8"))
    st = (HERE / "studio.js").read_text(encoding="utf8"); r = st[st.index("export const rng"):]; r = r[:r.index("\n")].replace("export ", "")
    src = f"{r}\nconst CFG={json.dumps(cfg)},T=CFG.T,EV=CFG.events,END=CFG.end,D=.078;\n{js[a:b]}\n{js[c:d]}\nbuildCells();console.log(JSON.stringify(clicks));"
    return json.loads(subprocess.run(["node", "-e", src], capture_output=True, text=True, check=True).stdout)


def film(name, cfg, work, fr, out):
    from ..gens.common import ig_export
    n = int(SR * cfg["end"]); R = np.random.default_rng(11); (work / "cfg.json").write_text(json.dumps({k: cfg[k] for k in ("T", "events", "end", "wort", "tagKurz", "tag")}), encoding="utf8")
    x = dict(tafel=tafel, buch=buch, drohnen=drohnen)[name](cfg, klicks(work) if name == "tafel" else [], n, R); x = np.tanh(x * 1.1 / max(1e-6, np.percentile(np.abs(x), 99.9)))
    with wave.open(str(work / "fx.wav"), "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * .8 * 32767).astype("<i2").tobytes())
    m = C.ACCOUNT_CFG["music"]; start = m["drop"] - cfg["T"][1]; E = cfg["end"]; voice = HERE / "beispiel" / "stimme.flac"; lvl = dict(tafel=-17, buch=-19, drohnen=-19)[name]
    fc = (f"[0:a]atrim=start={start:.3f}:duration={E},asetpts=PTS-STARTPTS,aresample={SR},aformat=channel_layouts=stereo,loudnorm=I=-17:TP=-2,aresample={SR}[m];[1:a]aformat=channel_layouts=stereo,loudnorm=I={lvl}:TP=-2,aresample={SR}[f];"
          f"[2:a]aresample={SR},aformat=channel_layouts=stereo,loudnorm=I=-13:TP=-1.5,aresample={SR},adelay=60:all=1,apad=whole_dur={E},asplit[v][k];[m][f]amix=inputs=2:normalize=0[b];[b][k]sidechaincompress=threshold=0.03:ratio=5:attack=5:release=180[bd];"
          f"[bd][v]amix=inputs=2:normalize=0,atrim=0:{E},afade=t=in:d=0.02,afade=t=out:st={E - .09}:d=0.09,loudnorm=I=-14:TP=-1.5,aresample={SR}[o]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(C.ROOT / m["file"]), "-i", str(work / "fx.wav"), "-i", str(voice), "-filter_complex", fc, "-map", "[o]", "-ac", "2", str(work / "mix.wav")], check=True)
    raw = work / "roh.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-i", str(fr / "f%05d.jpg"), "-i", str(work / "mix.wav"), "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", str(E), "-movflags", "+faststart", str(raw)], check=True)
    ig_export(raw, out); print(f"fertig: {out}")
