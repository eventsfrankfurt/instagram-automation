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
    if fmt in ("woche", "girlsnight", "studipartys"):   # Mo–So der Woche, die ref enthält (Post am Montag)
        start = ref - dt.timedelta(days=ref.weekday())
        return start, start + dt.timedelta(days=6)
    if fmt == "heute":       # Tages-Reel (Post morgens)
        return ref, ref
    if fmt == "morgen":      # Tages-Reel für den nächsten Tag (Post nachmittags)
        return ref + dt.timedelta(days=1), ref + dt.timedelta(days=1)
    if fmt == "feierabend":  # Mo–Do der Woche, die ref enthält
        start = ref - dt.timedelta(days=ref.weekday())
        return start, start + dt.timedelta(days=3)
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

def _num(v):
    m = re.search(r"([\d.,]+)", v or "")
    return float(m.group(1).replace(",", ".")) if m else None

def price_value(e):
    """Mindestpreis in Euro aus Louco: price, sonst kleinster Ticketpreis > 0. 0 nur bei is_free_event.
    „€0.00“ ohne is_free_event heißt bei Louco „unbekannt“, nicht gratis → None."""
    if e.get("is_free_event"):
        return 0.0
    vals = [v for v in [_num(e.get("price"))] + [_num(t.get("min_price")) for t in (e.get("tickets") or []) if isinstance(t, dict)] if v]
    return min(vals) if vals else None

def _price(e):
    if e.get("is_free_event"):
        return "Eintritt frei"
    v = price_value(e)
    if v:
        s = f"{v:.2f}".replace(".", ",").replace(",00", "")
        return f"ab {s} €"
    return ""

def main_title(name, minlen):
    """Louco schreibt oft „Untertitel - HAUPTTITEL“ („Die Originalproduktion von Sasson/Sautter - DAS PHANTOM DER OPER“):
    steht nur der letzte Teil in Großbuchstaben, ist er der Titel. Tour-/Ensemble-Namen am Ende zählen nicht."""
    t = re.sub(r"\s+", " ", name).strip(); head, _, last = t.rpartition(" - ")
    if len(t) > minlen and head and len(last) > 5 and last.isupper() and not head.isupper() and not re.search(r"TOUR|BALLET", last):
        return last
    return t

def short_title(name, maxlen=34):
    t = main_title(name, maxlen).replace(" | ", " · ")
    for sep in [" · ", " • ", " – ", " - ", ": "]:
        if len(t) > maxlen and sep in t:
            t = t.split(sep)[0]
    t = re.sub(r"\b(Tour|Tournee)\s*20\d\d(/\d\d)?\b", "", t, flags=re.I).strip(" -–|:")
    return t if len(t) <= maxlen + 8 else t[:maxlen].rsplit(" ", 1)[0] + "…"

def clean_venue(v):
    v = re.sub(r"\s*\(.*?\)", "", v or "").strip().split(" - ")[0].strip()
    return re.sub(r"^(myticket|süwag energie)\s+", "", v, flags=re.I).strip()

def spoken_title(name):
    t = main_title(name, 30)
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
                time=(e.get("start_time") or "")[:5], multi=(ed - d).days >= 2, venue=clean_venue(v.get("name")), spoken=(e.get("extern") or {}).get("spoken") or spoken_title(e["name"]).replace(" vs. ", " gegen "),
                city=(e.get("address") or {}).get("city") or "", price=_price(e), main=main, tag=(subs[0] if subs else main),
                score=(e.get("favorites") or 0) * 5 + (e.get("clicked") or 0) + (e.get("views") or 0) * 0.5,
                share_url=e.get("share_url"), raw=e, cats=[c["name"] for c in e.get("categories", [])],
                price_eur=price_value(e), extern=bool(e.get("extern")), source=(e.get("extern") or {}).get("source", "Louco"),
                text=" ".join([e["name"], re.sub(r"<[^>]+>", " ", e.get("description") or ""),
                               " ".join(c["name"] for c in e.get("categories", []))]).lower())

def excluded(n):
    """Gilt für alle Accounts: keine Kinder-/Familien-Events, keine Pakete/Merch, nur die eigene Stadt."""
    text = (n["name"] + " " + n["tag"] + " " + n["main"]).lower()
    if any(w in text for w in C.EXCLUDE_WORDS) or not any(c in n["city"].lower() for c in C.CITY_MATCH):
        return True
    if any(c in C.EXCLUDE_CATEGORIES for c in n.get("cats", [])):
        return True
    if any(v in n["venue"].lower() for v in C.EXCLUDE_VENUES):
        return True
    text = n.get("text") or n["name"].lower()                       # Titel + Beschreibung
    ages = [int(a) for a in re.findall(r"\bab (\d{1,2}) jahr", text)]  # „ab 7 Jahren“ = Kinderstück
    return bool(ages and min(ages) < 16) or any(w in text for w in C.EXCLUDE_DESC_WORDS)

def rules(fmt):
    """Filterregeln des Accounts (account.json → filter), Format-Regeln überschreiben die allgemeinen."""
    f = C.ACCOUNT_CFG.get("filter") or {}
    r = {k: v for k, v in f.items() if k != "formats"}
    for k, v in ((f.get("formats") or {}).get(fmt) or {}).items():
        r[k] = {**r[k], **v} if isinstance(v, dict) and isinstance(r.get(k), dict) else v
    return r

def _has(text, words):
    return any(re.search(r"(?<![a-zäöüß])" + re.escape(w.lower()), text) for w in words or ())

def account_filter(x, r):
    """None = passt, sonst Grund für den Ausschluss (landet in plan.json → rejected)."""
    if _has(x["text"], r.get("exclude_keywords")): return "Stichwort ausgeschlossen"
    if any(c in (r.get("exclude_categories") or ()) for c in x["cats"]): return "Kategorie ausgeschlossen"
    if any(v in x["venue"].lower() for v in (r.get("exclude_venues") or ())): return "Location ausgeschlossen"
    if r.get("require_keywords") or r.get("require_categories"):
        if not (_has(x["text"], r.get("require_keywords")) or any(c in (r.get("require_categories") or ()) for c in x["cats"])):
            return "passt nicht zum Format"
    mp = r.get("max_price")
    if mp is not None:
        if x["price_eur"] is None and not r.get("allow_unknown_price"): return "Preis unbekannt"
        if x["price_eur"] is not None and x["price_eur"] > mp: return f"teurer als {mp:g} €"
    if r.get("weekdays") and not x["multi"]:
        if C.WEEKDAYS[dt.date.fromisoformat(x["date"]).weekday()] not in r["weekdays"]: return "falscher Wochentag"
    if x["time"] and not x["multi"]:
        if r.get("min_time") and x["time"] < r["min_time"]: return f"beginnt vor {r['min_time']}"
        if r.get("max_time") and x["time"] > r["max_time"]: return f"beginnt nach {r['max_time']}"
    return None

def account_score(x, r):
    s = sum(b for w, b in (r.get("keyword_bonus") or {}).items() if _has(x["text"], [w]))          # Titel + Beschreibung
    s += sum(b for w, b in (r.get("title_keyword_bonus") or {}).items() if _has(x["name"].lower(), [w]))  # nur Titel
    s += sum(b for c, b in (r.get("category_bonus") or {}).items() if c in x["cats"])
    if x["price_eur"] == 0: s += r.get("free_bonus", 0)
    return s

def pick(events, fmt, start, end, n=None):
    r = rules(fmt)
    n = n or r.get("n") or C.FORMAT_N.get(fmt, 8)
    seen, cands, rejected = set(), [], []
    for e in events:
        x = normalize(e)
        key = x["name"].lower()
        if key in seen or excluded(x):
            continue
        sd, ed = dt.date.fromisoformat(x["date"]), dt.date.fromisoformat(x["end"])
        if ed < start or sd > end or (ed - sd).days > C.MAX_MULTI_DAYS:
            continue
        why = account_filter(x, r)
        acc = account_score(x, r)
        if not why and r.get("min_account_score") is not None and acc < r["min_account_score"]:
            why = f"passt nicht zur Zielgruppe ({acc:g} Punkte)"
        if not why and r.get("allow_multi") is False and x["multi"]:
            why = "mehrtägig"
        if why:
            rejected.append({"id": x["id"], "name": x["name"], "why": why}); continue
        x["signal"] = acc
        x["score"] += acc
        x["score"] += max((b for k, b in C.VENUE_BONUS.items() if k in x["venue"].lower()), default=0)
        x["score"] += C.CATEGORY_BONUS.get(x["tag"], C.CATEGORY_BONUS.get(x["main"], 0))
        if sd < start:  # läuft schon (z. B. Weihnachtsmarkt)
            x["date"] = start.isoformat(); x["ongoing"] = True
        seen.add(key)
        x["score"] += 3 if x["price"] else 0
        x["score"] += 6 if x.get("raw", {}).get("venue", {}).get("image_url") else 0
        cands.append(x)
    if r.get("audience") and cands:      # Wer geht wirklich hin? (Carl, 01.01.2027) – Altersanteile, Frauenanteil, Reiz je Zielgruppe
        from . import publikum
        prof, passend = publikum.schaetzen(cands), []
        for x in cands:
            x["publikum"] = p = prof[publikum.key(x)]
            why, fit = publikum.pruefen(p, r["audience"], x["signal"])
            if why: rejected.append({"id": x["id"], "name": x["name"], "why": why}); continue
            x["score"] *= 0.5 + fit          # passendere Events zuerst
            passend.append(x)
        cands = passend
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
    # Mischung (Carl, 08.12.2026): IMMER 30–50 % Louco, den Rest mit den beliebtesten Events anderer Anbieter auffüllen.
    # Runde 1: mindestens 30 % Louco (die besten). Runde 2: auffüllen, Louco höchstens 50 %, andere den Rest.
    # Runde 3: fehlt es an anderen Anbietern, füllt Louco die Liste trotzdem auf (lieber voll als zu kurz).
    import math
    has_ext = any(x.get("extern") for x in order)
    lo_min = math.ceil(n * r.get("louco_min_share", 0.3)) if has_ext else 0
    louco_cap = n if not has_ext else math.floor(n * r.get("louco_share", 0.5))
    ext_cap = 0 if not has_ext else n - lo_min
    cnt = {"louco": 0, "ext": 0}
    # Silvester (Carl 18.12.2026): an diesem Abend sind fast alles Partys → keine Grenze von 2 je Kategorie
    tag_cap = n if (start.month, start.day) == (12, 31) and start == end else 2

    def ok(x):
        if per_venue.get(x["venue"], 0) >= 1 or per_cat.get(x["tag"], 0) >= tag_cap: return False
        if (x["multi"] or x.get("ongoing")) and multi >= 1: return False
        if fmt == "woche" and per_day.get(x["date"], 0) >= 2 and not x["multi"]: return False
        return True

    for stage in ("louco_min", "mix", "fill"):
        for x in order:
            if len(picks) >= n: break
            if x in picks: continue
            side = "ext" if x.get("extern") else "louco"
            if stage == "louco_min" and (side == "ext" or cnt["louco"] >= lo_min): continue
            if stage == "mix" and cnt[side] >= (ext_cap if side == "ext" else louco_cap): continue
            if not ok(x): continue
            picks.append(x); per_venue[x["venue"]] = 1; per_cat[x["tag"]] = per_cat.get(x["tag"], 0) + 1
            per_day[x["date"]] = per_day.get(x["date"], 0) + 1; multi += 1 if (x["multi"] or x.get("ongoing")) else 0
            cnt[side] += 1
    pick.mix = dict(cnt, louco_min=lo_min, louco_max=louco_cap, andere_max=ext_cap)
    picks.sort(key=lambda x: (not (x["multi"] or x.get("ongoing")), x["date"], x["time"]))
    pick.rejected = rejected
    if len(picks) < r.get("min_n", 1):   # zu wenig passende Events → Format fällt diese Runde aus
        pick.skipped = f"nur {len(picks)} passende Events, mindestens {r.get('min_n')} nötig"
        return [], cands
    pick.skipped = None
    return picks, cands

def publikum_text(x):
    p = x.get("publikum")
    return f"  {p['u30']} % unter 30 · {p['a30_44']} % 30–44 · {p['ue60']} % über 60 · {p['frauen']} % Frauen [{p['quelle']}]" if p else ""

def when_label(x, fmt):
    d = dt.date.fromisoformat(x["date"])
    if fmt in ("heute", "morgen"):
        return "ganztags" if (x["multi"] or x.get("ongoing") or not x["time"]) else f"{x['time']} Uhr"
    if x["multi"] or x.get("ongoing"):
        e = dt.date.fromisoformat(x["end"])
        return f"bis {e.day}.{e.month}." if fmt != "wochenende" else "Fr–So"
    return f"{C.WEEKDAYS[d.weekday()]} {d.day}.{d.month}."

def when_spoken(x, fmt):
    d = dt.date.fromisoformat(x["date"])
    if fmt in ("heute", "morgen"):
        t = x["time"]
        if x["multi"] or x.get("ongoing") or not t:
            return "Den ganzen Tag"
        h, m = t.split(":")[:2]
        return f"Um {int(h)} Uhr" + (f" {int(m)}" if m != "00" else "")
    if x["multi"] or x.get("ongoing"):
        e = dt.date.fromisoformat(x["end"])
        return "Das ganze Wochenende" if fmt == "wochenende" else f"Bis zum {ORD[e.day]}"
    if fmt == "monat":
        return f"Am {ORD[d.day]}"
    t = x["time"]
    return f"{C.WEEKDAYS_LONG[d.weekday()]}{', ' + t.replace(':00', '') + ' Uhr' if t else ''}"
