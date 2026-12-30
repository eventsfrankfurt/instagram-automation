"""Künstler auf Instagram markieren (Carl, 30.12.2026: mehr Reichweite) – Comedians, Sänger, Bands, DJs, Teams.

Woher die Profile kommen (nie geraten, immer mit Quelle):
  - extern/kuenstler.json: {"name", "instagram", "quelle"} je Künstler, wächst mit der täglichen Recherche (gilt für Louco und andere Anbieter)
  - out/<handle>/<format>/kuenstler.json: dasselbe Format (nur die Liste reicht), nur für diesen einen Lauf (Woche, Wochenende, Monat)
  - extern.json → "instagram": "@profil" (oder Liste) + "instagram_quelle"
Was passiert: @profil hinter dem Titel in der Caption + Markierung im Reel und in der Story (user_tags).
Vor dem Posten fragt instagram.py jedes Profil bei Instagram ab: gibt es das Profil nicht oder passt der Name nicht, fliegt es aus Caption
und Markierung. Trial-Versionen erwähnen niemanden, sonst bekäme jeder Künstler drei Benachrichtigungen je Reel.
Ein/aus je Account: account.json → "tag_kuenstler": true.

  python3 -m efa.tags --account events.frankfurt --format heute --date 2026-12-31   zeigt je Event das Profil bzw. „fehlt“
  python3 -m efa.tags --plan out/events.frankfurt/woche/plan.json                    dasselbe für einen fertigen Plan
"""
import json, pathlib, re, unicodedata

FILE = pathlib.Path(__file__).resolve().parent.parent / "extern" / "kuenstler.json"
HANDLE = re.compile(r"^(?!.*\.\.)[a-z0-9_][a-z0-9._]{0,28}[a-z0-9_]$")
PER_EVENT, PER_POST = 2, 15          # Instagram erlaubt 20 je Post
COPY = re.compile(r"\b(tribute|revival|coverband|cover show|a night of|musik von|music of|songs of|songs von|hits von|hommage|show uber|story of)\b")


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def clean(h):
    """„@Profil“ oder Profil-Link → „profil“; None, wenn es kein gültiger Instagram-Name ist."""
    h = re.sub(r"^(https?://)?(www\.)?instagram\.com/", "", str(h or "").strip().lower()).strip("@/ ").split("?")[0].strip("/")
    return h if HANDLE.match(h) else None


def registry(out=None):
    """Alle Künstler mit gültigem Profil und Quelle; out = Arbeitsordner des Laufs, dessen kuenstler.json zusätzlich gilt."""
    every = []
    for f in ([pathlib.Path(out) / "kuenstler.json"] if out else []) + [FILE]:
        d = json.loads(f.read_text(encoding="utf8")) if f.exists() else []
        every += d["kuenstler"] if isinstance(d, dict) else d
    return [e for e in every if e.get("name") and clean(e.get("instagram")) and str(e.get("quelle", "")).startswith("https://")]


def match(title, out=None):
    """Bekannte Künstler im Event-Titel. Tribute-/Cover-Shows markieren nie das Original, nur wer vorne im Titel steht (die Band selbst)."""
    t = f" {norm(title)} "; hits = []
    for e in registry(out):
        i = t.find(f" {norm(e['name'])} ")
        if i < 0 or (COPY.search(t) and i > 0) or (e.get("nur_mit") and not any(f" {norm(w)} " in t for w in e["nur_mit"])): continue
        hits.append((i, clean(e["instagram"]), e["name"]))
    return sorted(hits)


def for_event(name, extern=None, out=None):
    """[{"instagram", "name"}] für ein Event; extern = Eintrag aus extern.json (Profil nur mit instagram_quelle)."""
    x = extern or {}; given = x.get("instagram") or []; found = []
    if str(x.get("instagram_quelle") or "").startswith("https://"):
        found = [dict(instagram=clean(h), name=name) for h in ([given] if isinstance(given, str) else given) if clean(h)]
    found += [dict(instagram=h, name=n) for _, h, n in match(name, out)]
    return list({o["instagram"]: o for o in reversed(found)}.values())[::-1][:PER_EVENT]


def mention(tags):
    return "".join(f" @{t['instagram']}" for t in tags or [])


def of_plan(p):
    """Alle Markierungen eines Posts, jede einmal, höchstens PER_POST."""
    return list({t["instagram"]: t for e in p.get("events", []) for t in e.get("instagram") or []}.values())[:PER_POST]


def strip(text, tags):
    """@profile wieder aus der Caption nehmen."""
    for t in tags: text = re.sub(rf"[ ]?@{re.escape(t['instagram'])}(?![\w]|\.\w)", "", text)
    return text


def fits(tag, profile):
    """Passt das Profil zum Künstler? Ein Namensteil (ab 3 Zeichen) muss im Profilnamen oder in der Profil-Adresse stehen."""
    have = norm(profile.get("name")) + " " + norm(profile.get("username")); flat = have.replace(" ", "")
    words = [w for w in norm(tag["name"]).split() if len(w) >= 3] or norm(tag["name"]).split()
    return any(w in flat for w in words) or norm(tag["name"]).replace(" ", "") in flat


def check(tags, lookup):
    """(gute, schlechte) Markierungen. lookup(profil) → Profil-Daten, False = gibt es nicht, None = nicht prüfbar (dann zählt die Quelle)."""
    good, bad = [], []
    for t in tags:
        prof = lookup(t["instagram"])
        (bad if prof is False or (prof and not fits(t, prof)) else good).append(t)
    return good, bad


if __name__ == "__main__":
    import argparse, datetime as dt
    from . import config as C
    ap = argparse.ArgumentParser(); ap.add_argument("--plan"); ap.add_argument("--account", default="events.frankfurt")
    ap.add_argument("--format"); ap.add_argument("--date", default=dt.date.today().isoformat()); a = ap.parse_args()
    if a.plan:
        ev = [(e["name"], e.get("venue"), e.get("instagram") or []) for e in json.loads(pathlib.Path(a.plan).read_text(encoding="utf8"))["events"]]
    else:
        from . import louco, select as sel
        C.load(a.account, need_assets=False); s, e = sel.period(a.format, a.date)
        xs = json.loads(f.read_text(encoding="utf8")) if (f := C.ROOT / "extern" / a.account / f"{s}.json").exists() and s == e else []
        out = C.ROOT / "out" / a.account / a.format
        picks, _ = sel.pick(louco.search(s.isoformat(), e.isoformat()), a.format, s, e)
        ev = [(p["name"], p["venue"], for_event(p["name"], None, out)) for p in picks] + [(x["title"], x["venue"], for_event(x["title"], x, out)) for x in (xs.get("events", []) if isinstance(xs, dict) else xs)]
    for name, venue, tags in ev: print(f"  {mention(tags).strip() or 'fehlt':32} {name[:60]} · {venue}")
