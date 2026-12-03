"""Zeitraum bestimmen, Events filtern, bewerten und auswählen."""
import datetime as dt, re
from . import config as C

ORD = {1: "ersten", 2: "zweiten", 3: "dritten", 4: "vierten", 5: "fünften", 6: "sechsten", 7: "siebten", 8: "achten", 9: "neunten",
       10: "zehnten", 11: "elften", 12: "zwölften", 13: "dreizehnten", 14: "vierzehnten", 15: "fünfzehnten", 16: "sechzehnten",
       17: "siebzehnten", 18: "achtzehnten", 19: "neunzehnten", 20: "zwanzigsten", 21: "einundzwanzigsten", 22: "zweiundzwanzigsten",
       23: "dreiundzwanzigsten", 24: "vierundzwanzigsten", 25: "fünfundzwanzigsten", 26: "sechsundzwanzigsten",
       27: "siebenundzwanzigsten", 28: "achtundzwanzigsten", 29: "neunundzwanzigsten", 30: "dreißigsten", 31: "einunddreißigsten"}

def period(fmt, ref):
    """Zeitraum für ein Format. ref = Tag, an dem gepostet wird."""
    ref = dt.date.fromisoformat(ref) if isinstance(ref, str) else ref
    if fmt == "woche":      # Mo–So der Woche, die ref enthält (Post am Montag)
        start = ref - dt.timedelta(days=ref.weekday())
        return start, start + dt.timedelta(days=6)
    if fmt == "wochenende":  # nächster Fr–So (Post am Donnerstag)
        start = ref + dt.timedelta(days=(4 - ref.weekday()) % 7)
        return start, start + dt.timedelta(days=2)
    if fmt == "monat":      # Monat von ref, ab ref; am Monatsende: nächster Monat
        if ref.day >= 25:
            ref = (ref.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
        first = ref.replace(day=1)
        last = (first + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
        return first, last
    raise ValueError(fmt)

def _price(e):
    p = e.get("price") or ""
    m = re.search(r"([\d.,]+)", p)
    if e.get("is_free_event"):
        return "Eintritt frei"
    if m:
        v = float(m.group(1).replace(",", "."))
        if v > 0:
            s = f"{v:.2f}".replace(".", ",").replace(",00", "")
            return f"ab {s} €"
    return ""

def short_title(name, maxlen=34):
    t = re.sub(r"\s+", " ", name).strip().replace(" | ", " · ")
    for sep in [" · ", " • ", " – ", " - ", ": "]:
        if len(t) > maxlen and sep in t:
            t = t.split(sep)[0]
    t = re.sub(r"\b(Tour|Tournee)\s*20\d\d(/\d\d)?\b", "", t, flags=re.I).strip(" -–|:")
    return t if len(t) <= maxlen + 8 else t[:maxlen].rsplit(" ", 1)[0] + "…"

def clean_venue(v):
    v = re.sub(r"\s*\(.*?\)", "", v or "").strip().split(" - ")[0].strip()
    return re.sub(r"^(myticket|süwag energie)\s+", "", v, flags=re.I).strip()

def spoken_title(name):
    t = re.sub(r"\s+", " ", name).strip()
    for sep in [" | ", " • ", " – ", " - ", ": "]:
        if sep in t and len(t) > 30: t = t.split(sep)[0]
    return t.strip(" .!?:;,-–")

def normalize(e):
    if (e.get("main_category") or {}).get("name") == "Sport":
        e = dict(e, name=re.sub(r"\s+(-|–|vs\.?|:)\s+", " vs. ", e["name"], count=1))
    d = dt.date.fromisoformat(e["start_date"]); ed = dt.date.fromisoformat(e.get("end_date") or e["start_date"])
    subs = [c["name"] for c in e.get("categories", []) if not c.get("is_main")]
    main = (e.get("main_category") or {}).get("name", "")
    v = e.get("venue") or {}
    return dict(id=e["id"], name=e["name"], title=short_title(e["name"], 40 if " vs. " in e["name"] else 34), date=d.isoformat(), end=ed.isoformat(),
                time=(e.get("start_time") or "")[:5], multi=(ed - d).days >= 2, venue=clean_venue(v.get("name")), spoken=spoken_title(e["name"]).replace(" vs. ", " gegen "),
                city=(e.get("address") or {}).get("city") or "", price=_price(e), main=main, tag=(subs[0] if subs else main),
                score=(e.get("favorites") or 0) * 5 + (e.get("clicked") or 0) + (e.get("views") or 0) * 0.5,
                share_url=e.get("share_url"), raw=e)

def excluded(n):
    text = (n["name"] + " " + n["tag"] + " " + n["main"]).lower()
    return any(w in text for w in C.EXCLUDE_WORDS) or not any(c in n["city"].lower() for c in C.CITY_MATCH)

def pick(events, fmt, start, end, n=None):
    n = n or C.FORMATS[fmt]["n"]
    seen, cands = set(), []
    for e in events:
        x = normalize(e)
        key = x["name"].lower()
        if key in seen or excluded(x):
            continue
        sd, ed = dt.date.fromisoformat(x["date"]), dt.date.fromisoformat(x["end"])
        if ed < start or sd > end or (ed - sd).days > C.MAX_MULTI_DAYS:
            continue
        x["score"] += max((b for k, b in C.VENUE_BONUS.items() if k in x["venue"].lower()), default=0)
        x["score"] += C.CATEGORY_BONUS.get(x["tag"], C.CATEGORY_BONUS.get(x["main"], 0))
        if sd < start:  # läuft schon (z. B. Weihnachtsmarkt)
            x["date"] = start.isoformat(); x["ongoing"] = True
        seen.add(key)
        x["score"] += 3 if x["price"] else 0
        x["score"] += 6 if x.get("raw", {}).get("venue", {}).get("image_url") else 0
        cands.append(x)
    cands.sort(key=lambda x: -x["score"])
    picks, per_cat, per_venue, per_day, multi = [], {}, {}, {}, 0
    def bucket(x):
        d = dt.date.fromisoformat(x["date"])
        return d.isocalendar()[1] if fmt == "monat" else d.isoformat()
    cap = 2 if fmt == "monat" else 1
    order, used = [], {}
    for x in cands:                      # 1. Durchgang: über die Tage/Wochen verteilen
        b = bucket(x)
        if used.get(b, 0) < cap and not x["multi"]:
            order.append(x); used[b] = used.get(b, 0) + 1
    order += [x for x in cands if x not in order]   # 2. Durchgang: Rest nach Punkten
    for x in order:
        if len(picks) >= n: break
        if per_venue.get(x["venue"], 0) >= 1: continue
        if per_cat.get(x["tag"], 0) >= 2: continue
        if x["multi"] or x.get("ongoing"):
            if multi >= 1: continue
        if fmt == "woche" and per_day.get(x["date"], 0) >= 2 and not x["multi"]: continue
        picks.append(x); per_venue[x["venue"]] = 1; per_cat[x["tag"]] = per_cat.get(x["tag"], 0) + 1
        per_day[x["date"]] = per_day.get(x["date"], 0) + 1; multi += 1 if (x["multi"] or x.get("ongoing")) else 0
    picks.sort(key=lambda x: (not (x["multi"] or x.get("ongoing")), x["date"], x["time"]))
    return picks, cands

def when_label(x, fmt):
    d = dt.date.fromisoformat(x["date"])
    if x["multi"] or x.get("ongoing"):
        e = dt.date.fromisoformat(x["end"])
        return f"bis {e.day}.{e.month}." if fmt != "wochenende" else "Fr–So"
    return f"{C.WEEKDAYS[d.weekday()]} {d.day}.{d.month}."

def when_spoken(x, fmt):
    d = dt.date.fromisoformat(x["date"])
    if x["multi"] or x.get("ongoing"):
        e = dt.date.fromisoformat(x["end"])
        return "Das ganze Wochenende" if fmt == "wochenende" else f"Bis zum {ORD[e.day]}"
    if fmt == "monat":
        return f"Am {ORD[d.day]}"
    t = x["time"]
    return f"{C.WEEKDAYS_LONG[d.weekday()]}{', ' + t.replace(':00', '') + ' Uhr' if t else ''}"
