"""Musik im Instagram-Katalog suchen (Instagram Audio API, nur für Drittanbieter freigegebene Titel).
Postet nichts. Aufruf: python tools/ig_audio.py <handle> "<suche>"  → status/audio_search.json
"""
import json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

handle, query = sys.argv[1], sys.argv[2]
acc = next(a for a in igapi.accounts() if a["handle"] == handle)
token = os.environ.get(acc["token_env"], "")
res = {"account": handle, "query": query}
try:
    r = igapi.call(token, "ig_audio", audio_type="music", user_id=acc["user_id"], search_query=query)
    res["treffer"] = [{k: a.get(k) for k in ("audio_id", "title", "display_artist", "duration_in_ms", "audio_type")} for a in r.get("audio", [])]
except igapi.ApiError as e:
    res["error"] = {"code": e.code, "body": e.body}
out = igapi.ROOT / "status" / "audio_search.json"
out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
print(json.dumps(res, ensure_ascii=False, indent=1))
