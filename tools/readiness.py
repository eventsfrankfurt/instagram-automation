"""Bereitschafts-Check für autonome Läufe. Baut und postet nichts.

Aufruf: python3 tools/readiness.py [--date YYYY-MM-DD]
Prüft je Account: Konfiguration, Stimme, Generator, Louco-Auswahl live für die nächsten Läufe; dazu Umgebung
(GEMINI_API_KEY, IG-Tokens), Louco-API und Instagram-Status. Ergebnis: status/readiness.json + Tabelle.
Grundsatz: Louco ist die einzige Quelle für Events – die Auswahl kommt nur aus louco.search.
"""
import argparse, datetime as dt, json, os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from efa import config as C, louco, select as sel  # noqa: E402

# Welcher Generator baut welches Reel. Nur „efa“ ist im Repo vollständig (plan → enrich → render → archive).
GENERATOR_INFO = {"efa": "efa/reel.py (+ Karussell)", "studi": "efa/gens/studi (Papercut)",
                  "girls": "efa/gens/girls.py (Soft Editorial)", "millenials": "efa/gens/millenials.py (Indie Sleaze)"}
NEXT_POST_DAY = {"woche": 0, "girlsnight": 0, "studipartys": 0, "feierabend": 0, "wochenende": 3}  # Mo / Do


def next_dates(today):
    out = {}
    for fmt, wd in NEXT_POST_DAY.items():
        out[fmt] = today + dt.timedelta(days=(wd - today.weekday()) % 7)
    out["monat"] = today.replace(day=27) if today.day <= 27 else (today.replace(day=1) + dt.timedelta(days=32)).replace(day=27)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--date", default=dt.date.today().isoformat())
    today = dt.date.fromisoformat(ap.parse_args().date)
    rep = {"checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "env": {}, "accounts": {}, "blocker": []}

    rep["env"]["GEMINI_API_KEY"] = bool(os.environ.get("GEMINI_API_KEY"))
    reg = json.loads((ROOT / "accounts/instagram_accounts.json").read_text())["accounts"]
    for a in reg:
        rep["env"][a["token_env"]] = bool(os.environ.get(a["token_env"]))
    try:
        branch = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
        behind = subprocess.check_output(["git", "-C", str(ROOT), "rev-list", "--count", "origin/main..HEAD"], text=True).strip()
        rep["git"] = {"branch": branch, "commits_not_in_main": int(behind)}
        if int(behind):
            rep["blocker"].append(f"{behind} Commits sind nicht auf main – geplante Läufe ziehen main.")
    except Exception as e:
        rep["git"] = {"error": str(e)}
    if not rep["env"]["GEMINI_API_KEY"]:
        rep["blocker"].append("GEMINI_API_KEY fehlt in der Claude-Umgebung – Reels ohne Stimme nicht baubar.")
    ig = ROOT / "status/instagram_check.json"
    rep["instagram"] = json.loads(ig.read_text()) if ig.exists() else None

    nd = next_dates(today)
    cache = {}
    for acc in C.accounts():
        cfg = C.load(acc, need_assets=False)
        r = {"formats": {}, "voice": cfg.get("tts_voice") or None, "tone": bool(cfg.get("tone")) or acc == "events.frankfurt",
             "logo": (C.ACCOUNT_ASSETS / "logo_white.png").exists(), "autopost": cfg.get("instagram", {}).get("autopost"),
             "generator": (cfg.get("generator", "efa"), GENERATOR_INFO.get(cfg.get("generator", "efa"), "unbekannt"))}
        for fmt in cfg.get("formats", ["monat", "woche", "wochenende"]):
            start, end = sel.period(fmt, nd.get(fmt, today))
            key = (start, end)
            if key not in cache:
                cache[key] = louco.search(start.isoformat(), end.isoformat())
            picks, cands = sel.pick(cache[key], fmt, start, end)
            r["formats"][fmt] = {"posttag": nd.get(fmt, today).isoformat(), "zeitraum": f"{start}–{end}", "louco_events": len(cache[key]),
                                 "gewaehlt": len(picks), "faellt_aus": sel.pick.skipped,
                                 "events": [f"{x['date']} {x['title']} ({x['venue']})" for x in picks]}
        rep["accounts"][acc] = r
        gen = r["generator"][0]
        if not (ROOT / "efa" / ("reel.py" if gen == "efa" else f"gens/{gen}.py")).exists() and not (ROOT / "efa/gens" / gen / "__init__.py").exists():
            rep["blocker"].append(f"{acc}: Reel-Generator {gen} fehlt")
        if not r["voice"]:
            rep["blocker"].append(f"{acc}: keine Stimme gesetzt")
    out = ROOT / "status/readiness.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")

    print(f"Stand {rep['checked_at']} · Branch {rep['git'].get('branch')} · nicht auf main: {rep['git'].get('commits_not_in_main')}")
    print("Umgebung:", ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in rep["env"].items()))
    for acc, r in rep["accounts"].items():
        print(f"\n{acc}: Generator {r['generator'][0]} · Stimme {r['voice'] or '–'} · Logo {'✓' if r['logo'] else '✗'} · autopost {r['autopost']}")
        for fmt, f in r["formats"].items():
            state = f"FÄLLT AUS ({f['faellt_aus']})" if f["faellt_aus"] else f"{f['gewaehlt']} Events"
            print(f"  {fmt:12} Post {f['posttag']} · {f['zeitraum']} · Louco {f['louco_events']:3} → {state}")
    print("\nBlocker:"); [print(" -", b) for b in rep["blocker"]]


if __name__ == "__main__":
    main()
