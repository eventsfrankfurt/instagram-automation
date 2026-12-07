"""Morgens automatisch posten (Workflow „Reels automatisch posten“).

Sucht in accounts/<handle>/posts/<format>/<start>/ alle Posts, die
  - in den letzten MAX_AGE_H Stunden committet wurden (ältere sind veraltet, z. B. ein Wochen-Reel am Dienstag),
  - für deren Account account.json → instagram.autopost "reel" und/oder "story" erlaubt,
  - bei denen davon noch etwas in posted.json fehlt (Reel mit Cover + Standort, danach dasselbe Video als Story),
packt reel.mp4 + caption_reel.txt aus dem ZIP aus und veröffentlicht sie mit efa.instagram (Token aus dem GitHub-Secret).
Gepostet wird nur zwischen POST_FROM und POST_UNTIL Uhr (Europe/Berlin); später committete Posts gehen am nächsten Morgen raus.

  python tools/autopost.py            posten
  python tools/autopost.py --dry-run  nur anzeigen, was gepostet würde
"""
import datetime as dt, json, os, pathlib, subprocess, sys, tempfile, zipfile
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from efa import config as C

TZ = ZoneInfo("Europe/Berlin")
MAX_AGE_H = float(os.environ.get("AUTOPOST_MAX_AGE_H", "24"))
POST_FROM, POST_UNTIL = int(os.environ.get("AUTOPOST_FROM", "5")), int(os.environ.get("AUTOPOST_UNTIL", "11"))
WINDOWS = {"morgen": (15, 21)}   # „Was geht morgen“ geht am Nachmittag/Abend raus, alles andere morgens


def committed_at(folder):
    """Zeitpunkt des Commits, der den Ordner angelegt/zuletzt geändert hat (None = nicht in der geladenen Historie)."""
    r = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(folder)], cwd=ROOT, capture_output=True, text=True)
    return dt.datetime.fromtimestamp(int(r.stdout.strip()), dt.timezone.utc) if r.stdout.strip() else None


def candidates(now):
    for acc in C.accounts():
        cfg = json.loads((C.ACCOUNTS / acc / "account.json").read_text(encoding="utf8"))
        wanted = [k for k in (cfg.get("instagram") or {}).get("autopost", []) if k in ("reel", "story")]
        if not wanted:
            continue
        for folder in sorted((C.ACCOUNTS / acc / "posts").glob("*/*")):
            if not folder.is_dir() or not (folder / "plan.json").exists():
                continue
            log = json.loads((folder / "posted.json").read_text()) if (folder / "posted.json").exists() else {}
            if all(k in log for k in wanted):
                continue
            t = committed_at(folder)
            if t is None or (now - t).total_seconds() > MAX_AGE_H * 3600:
                continue
            yield acc, folder


def main():
    dry = "--dry-run" in sys.argv
    now = dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(TZ)
    todo = list(candidates(now))
    print(f"{local:%Y-%m-%d %H:%M} Berlin – zu posten: {[str(f.relative_to(ROOT)) for _, f in todo] or 'nichts'}")
    if not todo:
        return 0
    if os.environ.get("AUTOPOST_FORCE") != "1":     # Zeitfenster je Format (Tages-Reel „morgen“ nachmittags/abends)
        def ok(folder):
            a, b = WINDOWS.get(folder.parent.name, (POST_FROM, POST_UNTIL))
            return a <= local.hour < b
        later = [f for _, f in todo if not ok(f)]
        todo = [(acc, f) for acc, f in todo if ok(f)]
        if later:
            print("Noch nicht im Zeitfenster:", [str(f.relative_to(ROOT)) for f in later])
        if not todo:
            return 0
    if dry:
        return 0
    from efa import instagram
    failed = 0
    for acc, folder in todo:
        C.load(acc, need_assets=False)
        zips = list(folder.glob("*.zip"))
        try:
            if not zips:
                raise SystemExit("kein ZIP im Ordner")
            with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(zips[0]) as z:
                names = z.namelist()
                for n in ("reel.mp4", "caption_reel.txt", "thumb_reel.png"):
                    if n in names:
                        z.extract(n, tmp)
                if "reel.mp4" not in names or "caption_reel.txt" not in names:
                    raise SystemExit("reel.mp4 oder caption_reel.txt fehlt im ZIP")
                (pathlib.Path(tmp) / "plan.json").write_bytes((folder / "plan.json").read_bytes())
                log = instagram.auto(tmp, folder)
            print(f"OK {folder.relative_to(ROOT)}: " + ", ".join(f"{k}={log[k].get('id')}" for k in ("reel", "story") if k in log))
        except SystemExit as e:
            failed += 1
            print(f"FEHLER {folder.relative_to(ROOT)}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
