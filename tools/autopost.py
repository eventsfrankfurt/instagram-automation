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
WINDOWS = {"morgen": (11, 21)}   # „Was geht morgen“ geht ab Mittag raus, alles andere morgens


def committed_at(folder):
    """Zeitpunkt des Commits, der den Ordner angelegt/zuletzt geändert hat (None = nicht in der geladenen Historie).
    Bei flachem Checkout (fetch-depth) enthält der unterste Commit scheinbar ALLE Dateien – der zählt nicht
    (Fehler 08.12.2026: altes Wochenend-Reel vom 03.12. wurde dadurch als „neu“ gepostet)."""
    r = subprocess.run(["git", "log", "-1", "--format=%H %ct", "--", str(folder)], cwd=ROOT, capture_output=True, text=True)
    if not r.stdout.strip():
        return None
    sha, ts = r.stdout.split()
    shallow = ROOT / ".git" / "shallow"
    if shallow.exists() and sha in shallow.read_text().split():
        return None
    return dt.datetime.fromtimestamp(int(ts), dt.timezone.utc)


def posted(folder):
    """posted.json – immer auch vom neuesten Stand auf GitHub: Ein Lauf, der in der Warteschlange stand, kennt sonst nicht, was der
    Lauf davor gerade gepostet hat (Doppelposts am 31.12.2026)."""
    f = folder / "posted.json"
    log = json.loads(f.read_text()) if f.exists() else {}
    if os.environ.get("GITHUB_ACTIONS"):
        subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=ROOT, check=True)
        r = subprocess.run(["git", "show", f"origin/main:{f.relative_to(ROOT).as_posix()}"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            log = {**log, **json.loads(r.stdout)}
    return log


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
            plan = json.loads((folder / "plan.json").read_text(encoding="utf8"))
            today = now.astimezone(TZ).date().isoformat()
            if plan.get("end", "9999") < today:          # Zeitraum schon vorbei → nie posten
                continue
            top5 = folder.parent.name == "top5"    # Top-5-Listen (Carl 17.12.2026): Mo/Do gebaut, erst am Posttag (Di/Fr) posten
            if top5 and plan.get("start", "") != today:
                continue
            t = committed_at(folder)
            if t is None or (now - t).total_seconds() > MAX_AGE_H * (3 if top5 else 1) * 3600:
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
                log = posted(folder)
                if log: (folder / "posted.json").write_text(json.dumps(log, indent=1))      # instagram.auto lässt aus, was darin steht
                for attempt in range(3):   # Instagram meldet zeitweise „container is not in the status to upload“ – neu versuchen
                    try:
                        log = instagram.auto(tmp, folder); break
                    except SystemExit as e:
                        if attempt == 2 or "not in the status to upload" not in str(e):
                            raise
                        print(f"Upload-Fehler, neuer Versuch in 30 s ({attempt + 1}/3): {folder.relative_to(ROOT)}"); import time; time.sleep(30)
            print(f"OK {folder.relative_to(ROOT)}: " + ", ".join(f"{k}={log[k].get('id')}" for k in ("reel", "story") if k in log))
        except (SystemExit, subprocess.CalledProcessError) as e:
            failed += 1
            print(f"FEHLER {folder.relative_to(ROOT)}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
