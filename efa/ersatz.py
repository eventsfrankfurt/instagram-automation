"""Ersatz-Reel ohne Datum an ruhigen Tagen (Carl, 01.01.2027, zuerst 069studentlife).

Fällt „Heute“ aus, weil zu wenige Events passen, postet der Account stattdessen eine zeitlose Top-5-Liste – höchstens `max_pro_woche` je Woche (Mo–So),
mit `abstand_tage` Pause dazwischen und nicht an `nicht_an` (da kommen schon Wochen- bzw. Wochenend-Reel). Keine Liste zweimal in `pause_wochen` Wochen.
Regeln: account.json → "ersatz"; Listen: spots/<handle>/*.json (Format wie efa/top5.py, dazu gueltig_bis), der Reihe nach dem Namen.

  python3 -m efa.ersatz --account 069studentlife [--date YYYY-MM-DD]     gibt die Datei der nächsten Liste aus (nichts = heute kein Ersatz, Grund auf stderr)
"""
import argparse, datetime as dt, json, sys
from . import config as C


def waehlen(day, cfg, gepostet, listen):
    """(Datei oder None, Grund). gepostet = [(Datum, Thema)], listen = [(Datei, Daten)]."""
    if not cfg: return None, "kein Ersatz eingerichtet"
    if C.WEEKDAYS[day.weekday()] in cfg.get("nicht_an", []): return None, "heute kommt schon ein Wochen- oder Wochenend-Reel"
    woche = [d for d, _ in gepostet if d.isocalendar()[:2] == day.isocalendar()[:2]]
    if len(woche) >= cfg["max_pro_woche"]: return None, f"diese Woche schon {len(woche)} Ersatz-Reels"
    if any(abs((day - d).days) < cfg.get("abstand_tage", 1) for d, _ in gepostet): return None, "letztes Ersatz-Reel ist zu kurz her"
    frisch = {t for d, t in gepostet if (day - d).days < cfg["pause_wochen"] * 7}
    for f, x in listen:
        if x["thema"] not in frisch and day.isoformat() <= x.get("gueltig_bis", "9999"): return f, ""
    return None, "keine frische Liste mehr – neue unter spots/<handle>/ anlegen"


def naechste(day):
    posts = [(dt.date.fromisoformat(p.parent.name), json.loads(p.read_text(encoding="utf8"))["thema"]) for p in (C.ACCOUNT_DIR / "posts" / "top5").glob("*/spots.json")]
    listen = [(f, json.loads(f.read_text(encoding="utf8"))) for f in sorted((C.ROOT / "spots" / C.ACCOUNT).glob("*.json"))]
    return waehlen(day, C.ACCOUNT_CFG.get("ersatz"), posts, listen)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--account", required=True); ap.add_argument("--date", default=dt.date.today().isoformat())
    a = ap.parse_args(); C.load(a.account, need_assets=False)
    f, grund = naechste(dt.date.fromisoformat(a.date))
    print(f.relative_to(C.ROOT)) if f else print("Kein Ersatz-Reel:", grund, file=sys.stderr)
