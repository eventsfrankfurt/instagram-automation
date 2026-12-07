"""Standort-ID (Facebook-Ort) für Reels finden, z. B. „Frankfurt am Main“. Postet nichts.

Aufruf: python tools/ig_location.py "<Suchtext>" [<ID> …]   (Token: IG_TOKEN_EVENTSFRANKFURT)
Sucht über pages/search und prüft angegebene IDs (Name, Ort, ob als Standort nutzbar). Ergebnis in status/ig_location.json.
"""
import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

tok = os.environ.get("IG_TOKEN_EVENTSFRANKFURT", "")
q, ids = sys.argv[1], sys.argv[2:]
res = {"query": q, "search": None, "ids": {}}
try:
    res["search"] = igapi.call(tok, "pages/search", q=q, fields="id,name,location,link,verification_status")
except igapi.ApiError as e:
    res["search"] = {"error": e.body}
for i in ids:
    try:
        res["ids"][i] = igapi.call(tok, i, fields="id,name,location,link")
    except igapi.ApiError as e:
        res["ids"][i] = {"error": e.body}
out = igapi.ROOT / "status" / "ig_location.json"; out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
print(json.dumps(res, ensure_ascii=False, indent=1)[:3000])
