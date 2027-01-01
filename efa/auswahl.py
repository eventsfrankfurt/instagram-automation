"""Event-Auswahl eines Accounts prüfen, ohne etwas zu bauen.

Aufruf: python3 -m efa.auswahl --account 069studentlife --format woche --date 2026-12-07 [--json out.json]
Zeigt die gewählten Events, die Ausschlüsse mit Grund und ob das Format ausfällt. Nutzt die Regeln aus
accounts/<handle>/account.json → filter (allgemein + filter.formats.<format>) und die globalen Ausschlüsse aus config.py.
"""
import argparse, datetime as dt, json
from . import config as C, louco, select as sel

ap = argparse.ArgumentParser()
ap.add_argument("--account", required=True); ap.add_argument("--format", required=True)
ap.add_argument("--date", default=dt.date.today().isoformat()); ap.add_argument("--json")
ap.add_argument("--events", help="Louco-Events aus Datei statt API (zum Testen)")
a = ap.parse_args()
cfg = C.load(a.account, need_assets=False)
if a.format not in cfg.get("formats", list(C.FORMAT_N)):
    raise SystemExit(f"{a.account} hat kein Format {a.format!r}. Formate: {', '.join(cfg.get('formats', []))}")
start, end = sel.period(a.format, a.date)
events = json.load(open(a.events)) if a.events else louco.search(start.isoformat(), end.isoformat())
picks, cands = sel.pick(events, a.format, start, end)
print(f"{a.account} · {a.format} · {start} – {end} · {len(events)} Louco-Events, {len(cands)} passend")
if sel.pick.skipped:
    print("FÄLLT AUS:", sel.pick.skipped)
for x in picks:
    print(f"  ✓ {x['date']} {x['time'] or '     '}  {x['title'][:42]:42}  {x['venue'][:24]:24}  {x['price'] or '–'}  ({x['score']:.0f})" + sel.publikum_text(x))
for r in sel.pick.rejected[:40]:
    print(f"  ✗ {r['name'][:50]:50}  {r['why']}")
if a.json:
    json.dump({"account": a.account, "format": a.format, "start": str(start), "end": str(end), "skipped": sel.pick.skipped,
               "picks": [{k: x[k] for k in ("id", "date", "time", "title", "venue", "price", "score", "share_url")} for x in picks],
               "rejected": sel.pick.rejected}, open(a.json, "w"), ensure_ascii=False, indent=1)
