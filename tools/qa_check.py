"""Automatische Prüfung eines fertigen Reels vor dem Ablegen/Posten (für Läufe ohne Claude, z. B. Tages-Reels).

Prüft: Reel vorhanden und 7–90 s lang, mindestens 3 Events, keine Symbolbilder, alle Events im Zeitraum,
Sprachaufnahme passt zum Skript (Spracherkennung voice/voice_check.txt gegen lines.txt).
Exit 0 = ok, 1 = nicht posten. Ergebnis zusätzlich in <out>/qa.json.

Aufruf: python tools/qa_check.py out/events.frankfurt/heute
"""
import difflib, json, pathlib, re, subprocess, sys, unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def main(out):
    out = pathlib.Path(out); probs = []
    plan = json.loads((out / "plan.json").read_text(encoding="utf8"))
    reel = out / "reel.mp4"
    if not reel.exists():
        probs.append("reel.mp4 fehlt")
    else:
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(reel)],
                                 capture_output=True, text=True).stdout or 0)
        if not 7 <= d <= 90:     # Kurz-Reels (events.frankfurt) ≈ 11 s
            probs.append(f"Länge {d:.1f} s außerhalb 7–90 s")
    ev = plan.get("events", [])
    if len(ev) < 3:
        probs.append(f"nur {len(ev)} Events")
    if any(e.get("photo_kind") == "stock" for e in ev):
        probs.append("Symbolbild im Reel")
    s, e = plan["start"], plan["end"]
    if any(not x.get("multi") and not (s <= x["date"] <= e) for x in ev):
        probs.append("Event außerhalb des Zeitraums")
    vc, ln = out / "voice" / "voice_check.txt", out / "lines.txt"
    score = None
    if vc.exists() and ln.exists():
        heard = norm(" ".join(re.sub(r"^\d+:\s*", "", l) for l in vc.read_text(encoding="utf8").splitlines()))
        script = norm(ln.read_text(encoding="utf8"))
        score = difflib.SequenceMatcher(None, heard, script, autojunk=False).ratio()      # autojunk drückte lange Texte (Top 5) auf ≈ 0,3–0,6
        if score < 0.6:
            probs.append(f"Sprachaufnahme weicht vom Skript ab (Ähnlichkeit {score:.2f})")
    else:
        probs.append("voice_check.txt fehlt (Stimme nicht geprüft)")
    res = {"ok": not probs, "probleme": probs, "aehnlichkeit_stimme": score, "events": len(ev)}
    (out / "qa.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False))
    return 0 if not probs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
