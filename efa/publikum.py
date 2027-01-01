"""Wer geht zu welchem Event? Schätzt das Publikum je Event und prüft, ob es zur Zielgruppe des Accounts passt (Carl, 01.01.2027).

Warum: Preis und Stichwörter reichen nicht. Ein Gratis-Theaterstück mit Publikum über 60 gehört nicht in ein Studi-Reel.

1. STATISTIK: gemessene Publikumsstruktur je Sparte (Quellen unten) – Anker für die Schätzung und Ersatz, wenn Gemini ausfällt.
2. Gemini schätzt je Event (Künstler, Titel, Location, Beschreibung) Altersanteile, Frauenanteil und den Reiz je Zielgruppe.
3. pruefen() vergleicht mit account.json → filter.audience. Ohne diesen Eintrag (events.frankfurt) passiert nichts.

Öffentliche Besucherdaten je einzelnem Event gibt es nicht – die Werte sind Schätzungen, keine Messungen.

Zwischenspeicher: out/publikum.json (lokal, nicht in git) und extern/publikum.json (in git, nur per --save).
Läufe schreiben nie in die Datei im Repo, sonst scheitert dort `git pull --rebase`.

Aufruf: python3 -m efa.publikum --account 069studentlife --format woche --date 2027-01-04   (zeigt Schätzung + Urteil je Event)
        python3 -m efa.publikum --save                                                    (Zwischenspeicher ins Repo übernehmen)
"""
import hashlib, json, os, pathlib, re, time, urllib.request
from . import config as C

LOKAL, REPO = C.ROOT / "out" / "publikum.json", C.ROOT / "extern" / "publikum.json"
# Test 01.01.2027 gegen 48 von Hand beurteilte Events: die ersten beiden ≈ 90 % richtig, die kleinen etwas strenger. Jedes hat ein eigenes Gratis-Kontingent.
MODELS = ("gemini-3-flash-preview", "gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite")
BATCH = 25
GRUPPEN = {"studi": "Studierende 18–29 in Frankfurt (wenig Geld, wollen Leute treffen, mitmachen, feiern, lachen)",
           "girls": "junge Frauen 18–30, die mit Freundinnen losziehen",
           "mill": "Millennials 30–45, berufstätig (Nostalgie, Konzerte, Comedy, gutes Essen, Quiz)"}

# Anteil am Publikum in %: 18–29, 30–44, 45–59, 60+ | Frauen.
# [R] gemessen: Relevanzmonitor Kultur 2023 (Liz Mohn Center/forsa, n = 2.505, Besuch in den letzten 12 Monaten je Altersgruppe),
#     umgerechnet mit der Bevölkerung ab 18 (16/23/24/37 %). [C] Clubcommission Berlin 2019: Ø 30,2 Jahre, meist 21–40.
# [S] Schätzung ohne veröffentlichte Publikumszahlen.
STATISTIK = {
    "Klassik":          ((16, 12, 20, 52), 58),  # R
    "Oper/Ballett":     ((23, 12, 21, 44), 61),  # R
    "Theater":          ((19, 18, 22, 41), 56),  # R
    "Musical":          ((21, 26, 28, 25), 54),  # R
    "Konzert":          ((24, 26, 27, 23), 49),  # R (Rock, Pop, Metal, Hip-Hop, Schlager zusammen)
    "Ausstellung":      ((19, 22, 23, 36), 52),  # R
    "Club/Party":       ((55, 33, 10, 2), 50),   # C
    "Kabarett":         ((8, 17, 30, 45), 52),   # S
    "Lesung/Vortrag":   ((15, 20, 25, 40), 60),  # S
    "Jazz":             ((12, 20, 28, 40), 45),  # S
    "Dinner/Varieté":   ((8, 22, 35, 35), 58),   # S
    "Tribute/Oldies":   ((8, 22, 40, 30), 48),   # S
    "Hip-Hop/Pop jung": ((65, 27, 6, 2), 50),    # S
    "Slam/Open Mic":    ((55, 30, 10, 5), 55),   # S
    "Stand-up":         ((38, 38, 18, 6), 52),   # S
    "Quiz/Karaoke":     ((45, 38, 13, 4), 55),   # S
    "Workshop":         ((35, 38, 18, 9), 75),   # S
    "Markt/Flohmarkt":  ((28, 30, 24, 18), 56),  # S
    "Sport":            ((26, 32, 27, 15), 35),  # S
    "Uni":              ((80, 12, 5, 3), 52),    # S
    "Unklar":           ((18, 25, 27, 30), 50),
}
# Ersatz ohne Gemini: erster Treffer gewinnt (Titel zuerst, dann Titel + Kategorien + Location)
REGELN = [
    ("Uni", r"asta\b|fachschaft|semester|ersti|studierende|studi-|mensa|campus"),
    ("Slam/Open Mic", r"slam\b|open mic|impro"),
    ("Quiz/Karaoke", r"quiz|karaoke|bingo"),
    ("Workshop", r"workshop|töpfer|keramik|malkurs|paint|häkel|run club|lauftreff|yoga"),
    ("Tribute/Oldies", r"tribute|revival|oldies|\b[678]0er|schlager"),
    ("Club/Party", r"party|rave|clubnacht|club night|\bdjs?\b|disco|aftershow|techno|ballroom"),
    ("Markt/Flohmarkt", r"flohmarkt|vintage|weihnachtsmarkt|street food|night market"),
    ("Dinner/Varieté", r"dinner|varieté|variete|tigerpalast|gala\b"),
    ("Lesung/Vortrag", r"lesung|vortrag|podiumsdiskussion|buchvorstellung|haus am dom|literaturhaus"),
    ("Kabarett", r"kabarett|satire|die käs|die schmiere|mundart|hessisch"),
    ("Musical", r"musical"),
    ("Oper/Ballett", r"ballett|ballet|\boper\b|operette|nussknacker|schwanensee"),
    ("Klassik", r"klassik|sinfonie|symphon|philharmon|kammermusik|mahler|beethoven|mozart|orchester|orgel|\bchor\b"),
    ("Jazz", r"jazz|blues|swing"),
    ("Theater", r"theater|schauspiel|komödie|volksbühne|boulevard"),
    ("Stand-up", r"stand-?up|comedy"),
    ("Hip-Hop/Pop jung", r"hip-?hop|\brap\b|trap\b|r&b"),
    ("Sport", r" vs\.? |basketball|eishockey|fußball|sport"),
    ("Konzert", r"konzert|rock|pop|tour\b|live\b|indie|metal"),
]


def key(x):
    """Gleiches Event an anderen Tagen = gleiche Schätzung (spart Abfragen, hält Heute/Morgen/Woche einheitlich)."""
    return hashlib.sha1(f"{x['name']}|{x['venue']}".lower().encode()).hexdigest()[:12]


def _lesen(p):
    try:
        return json.loads(p.read_text(encoding="utf8"))
    except (OSError, ValueError):
        return {}


def regel(x):
    titel, rest = x["name"].lower(), " ".join([x["name"], x["venue"], *x.get("cats", [])]).lower()
    art = next((a for t in (titel, rest) for a, rx in REGELN if re.search(rx, t)), "Unklar")
    (a, b, c, d), f = STATISTIK[art]
    return {"art": art, "u30": a, "a30_44": b, "a45_59": c, "ue60": d, "frauen": f, "quelle": "Statistik"}


PROMPT = """Du schätzt für Events in Frankfurt am Main, WER tatsächlich im Publikum sitzt oder feiert. Nicht wen der Veranstalter gern hätte.

Gemessene Durchschnitte je Sparte (Anteil am Publikum in %: 18–29 / 30–44 / 45–59 / 60+ | Frauen). Starte beim passenden Wert und
verschiebe ihn nach Künstler (Alter der Fans, Karrierestart, TikTok oder Radio), Location, Uhrzeit, Preis und Thema:
{anker}

Für jedes Event:
- u30, a30_44, a45_59, ue60: Anteile am Publikum in %, zusammen 100
- frauen: Frauenanteil in %
- studi, girls, mill: Reiz 0–10 je Zielgruppe. 0 = nie hingehen, 5 = ganz okay, 8 = würden es sofort den Freunden schicken.
  Streng sein: Gratis oder günstig allein macht nichts interessant. Die meisten Events liegen bei 2–5.
{gruppen}
- familie: true, wenn sich das Event vor allem an Kinder oder an Familien mit Kindern richtet (Disney-Eisshow, Kinderhörspiel live). Profisport, Ballett und Lesungen für Erwachsene: false
- grund: höchstens 8 Wörter, warum dieses Publikum
Kennst du den Act nicht, urteile nach Beschreibung, Location und Sparte. Nichts erfinden.

EVENTS:
{events}"""
ZAHLEN = ("u30", "a30_44", "a45_59", "ue60", "frauen", "studi", "girls", "mill")
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["nr", *ZAHLEN, "familie", "grund"],
          "properties": {"nr": {"type": "INTEGER"}, **{k: {"type": "INTEGER"} for k in ZAHLEN}, "familie": {"type": "BOOLEAN"}, "grund": {"type": "STRING"}}}}


def _gemini(teil, schluessel):
    anker = "\n".join(f"  {a}: {' / '.join(map(str, v))} | {f}" for a, (v, f) in STATISTIK.items() if a != "Unklar")
    zeilen = "\n".join(f"{i}. {x['name']} | {x['venue']} | {', '.join(x.get('cats', []))} | {x.get('time') or '?'} Uhr | {x.get('price') or 'Preis ?'} | "
                       + re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (x.get("raw") or {}).get("description") or ""))[:280] for i, x in enumerate(teil))
    text = PROMPT.format(anker=anker, gruppen="\n".join(f"  {k} = {v}" for k, v in GRUPPEN.items()), events=zeilen)
    body = json.dumps({"contents": [{"parts": [{"text": text}]}],
                       "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "responseSchema": SCHEMA}}).encode()
    fehler = []
    for model in MODELS:
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                     headers={"Content-Type": "application/json", "x-goog-api-key": schluessel})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=75))
            out = {}
            for z in json.loads("".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])):
                s = sum(z[k] for k in ZAHLEN[:4])
                if not (0 <= z["nr"] < len(teil) and 90 <= s <= 110 and all(0 <= z[k] <= 100 for k in ZAHLEN)): continue
                out[key(teil[z["nr"]])] = {**{k: z[k] for k in ZAHLEN}, "familie": bool(z["familie"]), "grund": z["grund"][:80], "quelle": model, "name": teil[z["nr"]]["name"][:80]}
            if out: return out
            fehler.append(f"{model}: leere Antwort")
        except Exception as e:
            fehler.append(f"{model}: {type(e).__name__} {getattr(e, 'code', '')}"); time.sleep(3)
    print("Publikum: Gemini nicht nutzbar, nehme Statistik je Sparte –", " | ".join(fehler))
    return {}


def schaetzen(xs):
    """{key: Profil} für normalisierte Events. Zwischenspeicher → Gemini → Statistik je Sparte (fällt nie aus)."""
    lokal = _lesen(LOKAL); alle = {**lokal, **_lesen(REPO)}      # Repo-Stand gewinnt: alle Läufe urteilen gleich
    neu, gesehen = [], set()
    for x in xs:
        if key(x) not in alle and key(x) not in gesehen: neu.append(x); gesehen.add(key(x))
    schluessel = os.environ.get("GEMINI_API_KEY", "")
    if neu and schluessel:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            LOKAL.parent.mkdir(parents=True, exist_ok=True)
            for d in ex.map(lambda t: _gemini(t, schluessel), [neu[i:i + BATCH] for i in range(0, len(neu), BATCH)]):
                lokal.update(d); alle.update(d)
                LOKAL.write_text(json.dumps(lokal, ensure_ascii=False, indent=1), encoding="utf8")   # nach jedem Paket sichern
    return {key(x): alle.get(key(x)) or regel(x) for x in xs}


def pruefen(p, a, signal=0):
    """(Grund für den Ausschluss oder None, Passung 0–1). a = account.json → filter.audience, signal = Stichwort-Punkte des Accounts."""
    anteil = sum(p[k] for k in a["ages"])
    was = f"{anteil} % {a['label']}, {p['ue60']} % über 60"
    if p.get("familie"): return "Kinder-/Familien-Event", 0
    if p["quelle"] == "Statistik" and p["art"] == "Unklar":       # weder Gemini noch Sparte: nur mit klarem Zielgruppen-Stichwort
        return (None, 0.4) if signal > 0 else ("Publikum unbekannt", 0)
    if p["ue60"] > a.get("max_ue60", 100): return f"Publikum zu alt ({was})", 0
    if anteil < a["min_share"]: return f"falsches Publikum ({was})", 0
    if p["frauen"] < a.get("min_women", 0): return f"zu wenig Frauen im Publikum ({p['frauen']} %)", 0
    reiz = p.get(a["group"])
    if reiz is not None and reiz < a.get("min_appeal", 0): return f"für die Zielgruppe zu uninteressant ({reiz}/10)", 0
    return None, round(0.5 * anteil / 100 + 0.05 * (5 if reiz is None else reiz), 3)


if __name__ == "__main__":
    import argparse, datetime as dt
    ap = argparse.ArgumentParser(); ap.add_argument("--account"); ap.add_argument("--format"); ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--save", action="store_true", help="out/publikum.json nach extern/publikum.json übernehmen")
    o = ap.parse_args()
    if o.save:
        d = {**_lesen(LOKAL), **_lesen(REPO)}
        REPO.write_text(json.dumps(dict(sorted(d.items(), key=lambda kv: kv[1].get("name", ""))), ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        print(len(d), "Schätzungen in", REPO.relative_to(C.ROOT)); raise SystemExit
    from . import louco, select as sel
    a = C.load(o.account, need_assets=False)["filter"]["audience"]
    s, e = sel.period(o.format, o.date)
    xs = [x for x in map(sel.normalize, louco.search(s.isoformat(), e.isoformat())) if not sel.excluded(x)]
    for k, x in {key(x): x for x in xs}.items():
        p = schaetzen(xs)[k]; why, fit = pruefen(p, a)
        print("✓" if not why else "✗", f"{x['name'][:50]:50} {x['venue'][:20]:20} u30 {p['u30']:3} · 60+ {p['ue60']:3} · Frauen {p['frauen']:3} · Reiz {p.get(a['group'], '–')}  {why or ''}  [{p.get('grund', p.get('art'))}]")
