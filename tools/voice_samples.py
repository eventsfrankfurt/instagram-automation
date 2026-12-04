"""Hörproben: je Account einige Gemini-Stimmen mit einem typischen Reel-Text → status/voice_samples/<handle>/<stimme>.mp3.
Braucht GEMINI_API_KEY (GitHub-Secret bzw. Umgebungsvariable). Der Schlüssel wird nie ausgegeben."""
import base64, json, os, pathlib, subprocess, sys, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "status" / "voice_samples"
MODELS = ("gemini-2.5-flash-preview-tts", "gemini-3.1-flash-tts-preview")

# Puck (events.frankfurt) und Leda (069studentlife) sind vergeben und stehen hier bewusst nicht.
SAMPLES = {
    "frankfurtforgirls": {
        "voices": ["Aoede", "Sulafat", "Despina"],
        "style": "Sprich warm, entspannt und ein bisschen verschwörerisch, wie eine gute Freundin, die Tipps gibt:",
        "text": "Girls, dieses Wochenende wird schön. Freitag: Die Acht Frauen im Kulturhaus, eine Krimikomödie mit ganz viel Musik. "
                "Samstag geht's hoch auf die Rooftop-Hütte am CityAlm, mit Glühwein und Skyline. Mit wem gehst du hin? Markier deine Girls!",
    },
    "069millenials": {
        "voices": ["Fenrir", "Zubenelgenubi", "Laomedeia"],
        "style": "Sprich locker, trocken und ein bisschen ironisch, wie jemand Anfang dreißig, der trotzdem noch jedes Wochenende rausgeht:",
        "text": "Keiner feiert wie Millennials. Freitag: siebzehn Jahre Alex im Westerland in der Batschkapp, alle Hits von damals. "
                "Danach HGich T im Bett, mit Acid-Aftershow. Und Sonntag Bird's View im Nachtleben. Wer kommt mit? Schick's deiner Crew.",
    },
}


def tts(prompt, voice, key):
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseModalities": ["AUDIO"],
                                            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}).encode()
    last = None
    for model in MODELS:
        for attempt in range(3):
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                d = json.load(urllib.request.urlopen(req, timeout=300))
                return base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]), model
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code} {e.read().decode(errors='replace')[:200]}".replace(key, "***")
                if e.code in (429, 500, 503):
                    time.sleep(10 * (attempt + 1)); continue
                break
    raise RuntimeError(last)


def main():
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        sys.exit("GEMINI_API_KEY fehlt (GitHub-Secret anlegen).")
    only = sys.argv[1:]
    report = {}
    for handle, s in SAMPLES.items():
        if only and handle not in only:
            continue
        d = OUT / handle; d.mkdir(parents=True, exist_ok=True)
        (d / "text.txt").write_text(s["text"] + "\n", encoding="utf8")
        for v in s["voices"]:
            try:
                pcm, model = tts(f"{s['style']} {s['text']}", v, key)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-",
                                "-af", "loudnorm=I=-16:TP=-1.5", "-c:a", "libmp3lame", "-b:a", "128k", str(d / f"{v}.mp3")],
                               input=pcm, check=True)
                report[f"{handle}/{v}"] = {"ok": True, "model": model}
            except Exception as e:
                report[f"{handle}/{v}"] = {"ok": False, "error": str(e).replace(key, "***")}
            print(handle, v, report[f"{handle}/{v}"], flush=True)
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    sys.exit(0 if all(r["ok"] for r in report.values()) else 1)


if __name__ == "__main__":
    main()
