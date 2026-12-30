"""Stimme: ganzer Text in EINEM Gemini-Durchgang (gleichbleibende Stimme), danach an den Zeilen zerschnitten."""
import base64, json, os, pathlib, re, subprocess, time, urllib.request, urllib.error
import numpy as np
from . import config as C

# Aussprache für alle Accounts – nur für die Stimme, lines.txt, Bildtexte und Caption bleiben unverändert.
# „Main“ (Fluss) las die Stimme englisch (Carl, 30.12.2026) → „Mein“ klingt richtig; „Main Event/Stage/Floor“ bleibt englisch.
SAY = [(re.compile(r"\bMain(?=(?:ufer|kai|hattan|tower|insel|brücke|seite|metropole|ova)?\b)(?!\s+(?:Event|Stage|Floor|Act|Hall|Room|Show|Character)\b)", re.I), "Mein")]

def say(text):
    for rx, to in SAY: text = rx.sub(to, text)
    return text

def _gemini(text, model, key):
    body = json.dumps({"contents": [{"parts": [{"text": text}]}],
                       "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": C.TTS_VOICE}}}}}).encode()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    d = json.load(urllib.request.urlopen(req, timeout=300))
    return base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])

def _load(p, sr=16000):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"])
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def _norm(w): return re.sub(r"[^a-zäöüß0-9]", "", w.lower())

def synthesize(lines, work):
    """Gibt Liste von WAV-Pfaden (eine pro Zeile) und das genutzte Modell zurück."""
    work = pathlib.Path(work); work.mkdir(parents=True, exist_ok=True)
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise SystemExit("GEMINI_API_KEY fehlt")
    pcm, used, last = None, None, None
    for model in (C.TTS_MODEL, *C.TTS_FALLBACK_MODELS):
        for attempt in range(2):
            try:
                text = say("\n\n".join(lines))
                if C.TTS_STYLE: text = f"{C.TTS_STYLE}\n\n{text}"
                pcm = _gemini(text, model, key); used = model; break
            except urllib.error.HTTPError as e:
                last = f"{model}: {e.code}"
                if e.code in (500, 503) and attempt == 0: time.sleep(10); continue
                break
        if pcm: break
    if not pcm:
        raise SystemExit(f"Keine Stimme erzeugt ({last}). Kontingent/Schlüssel prüfen.")
    full = work / "voice_full.wav"
    (work / "voice_full.pcm").write_bytes(pcm)
    tempo = ["-af", f"atempo={C.TTS_TEMPO}"] if abs(C.TTS_TEMPO - 1) > 1e-3 else []   # z. B. 069studentlife +10 %
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(work / "voice_full.pcm"), *tempo, "-ar", "44100", str(full)], check=True)
    return split(lines, full, work), used

def split(lines, full, work):
    from faster_whisper import WhisperModel
    m = WhisperModel(os.environ.get("WHISPER_MODEL", "small"), device="cpu", compute_type="int8")
    segs, _ = m.transcribe(_load(full), language="de", word_timestamps=True)
    ws = [(w.word, w.start, w.end) for s in segs for w in s.words]
    nw = len(ws)
    # Skript und Erkennung Wort für Wort abgleichen
    import difflib
    def toks(t): return [x for x in (_norm(y) for y in re.split(r"[\s\-–|/]+", t)) if x]
    stoks, sline = [], []
    for li, l in enumerate(lines):
        for t in toks(l): stoks.append(t); sline.append(li)
    wtoks, wmap = [], []
    for wi, w in enumerate(ws):
        for t in toks(w[0]): wtoks.append(t); wmap.append(wi)
    sm = difflib.SequenceMatcher(None, stoks, wtoks, autojunk=False)
    s2w = {}
    for a, b, size in sm.get_matching_blocks():
        for k in range(size): s2w[a + k] = wmap[b + k]
    bounds = []
    for li in range(1, len(lines)):
        idxs = [k for k, x in enumerate(sline) if x == li]
        cand = None
        for off, k in enumerate(idxs):
            if k in s2w: cand = max(0, s2w[k] - off); break
        if cand is None: cand = round(nw * idxs[0] / len(stoks))
        # an der größten Pause ±2 Wörter einrasten
        best, bg = cand, -1
        for j2 in range(max(1, cand - 2), min(nw - 1, cand + 2) + 1):
            gap = ws[j2][1] - ws[j2 - 1][2] - 0.05 * abs(j2 - cand)
            if gap > bg and (not bounds or j2 > bounds[-1]): best, bg = j2, gap
        bounds.append(max(best, (bounds[-1] + 1) if bounds else 1))
    starts = [0] + bounds; ends = bounds + [nw]
    out = []
    for i, (a, b) in enumerate(zip(starts, ends)):
        t0 = max(0, ws[a][1] - 0.08); t1 = ws[b - 1][2] + 0.2; d = t1 - t0
        p = pathlib.Path(work) / f"l{i+1}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{d:.3f}", "-i", str(full),
                        "-af", f"afade=t=in:d=0.02,afade=t=out:st={max(0, d-0.08):.3f}:d=0.08", str(p)], check=True)
        out.append(p)
    (pathlib.Path(work) / "voice_check.txt").write_text("\n".join(
        f"{i+1}: {''.join(w[0] for w in ws[a:b]).strip()}" for i, (a, b) in enumerate(zip(starts, ends))), encoding="utf8")
    return out
