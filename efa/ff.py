"""ffmpeg/ffprobe mit Zeitlimit: hängt ein Aufruf (auf GitHub 29.12.–01.01. mehrmals passiert, der Lauf stand dann bis zum
Abbruch), wird er beendet, gemeldet und einmal wiederholt, statt das ganze Reel zu verlieren."""
import faulthandler, os, subprocess

if os.environ.get("GITHUB_ACTIONS"): faulthandler.dump_traceback_later(600)      # dauert es > 10 min, steht im Log, wo Python gerade ist (Lauf geht weiter)


def run(cmd, timeout=180, output=False):
    """cmd muss mit „ffmpeg“/„ffprobe“ beginnen und darf beliebig oft laufen. output=True gibt stdout zurück."""
    if cmd[0] == "ffmpeg": cmd = ["ffmpeg", "-nostdin", *cmd[1:]]
    for versuch in (1, 2):
        try:
            return subprocess.run(cmd, check=True, timeout=timeout, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if output else None).stdout
        except subprocess.TimeoutExpired:
            print(f"{cmd[0]} hing nach {timeout} s (Versuch {versuch}): {' '.join(map(str, cmd))[:600]}", flush=True)
    raise SystemExit(f"{cmd[0]} hing zweimal – Lauf abgebrochen.")
