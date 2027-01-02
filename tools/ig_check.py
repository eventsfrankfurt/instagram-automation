"""Prüft für jeden Instagram-Account Token, Zuordnung, Posting-Limit und Statistik-Zugriff.
Postet nichts. Schreibt status/instagram_check.json (ohne Tokens)."""
import datetime, json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

out = {"checked_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "api_version": igapi.VERSION, "accounts": {}}
for a in igapi.accounts():
    r = {"user_id": a["user_id"], "token_env": a["token_env"]}
    tok = os.environ.get(a["token_env"], "").strip()
    if not tok:
        r["ok"] = False; r["problem"] = f"Secret {a['token_env']} fehlt oder ist leer"
        out["accounts"][a["handle"]] = r; continue
    r["token_length"] = len(tok)
    try:
        host, prof = igapi.find_host(tok, a["user_id"])
    except igapi.ApiError as e:
        r["ok"] = False; r["problem"] = "Token wird von keinem Host akzeptiert"; r["errors"] = e.body
        out["accounts"][a["handle"]] = r; continue
    r["host"] = host; r["profile"] = prof
    r["handle_matches"] = prof.get("username", "").lower() == a["handle"].lower()
    for name, path, params in [
        ("publishing_limit", f"{a['user_id']}/content_publishing_limit", {"fields": "config,quota_usage"}),
        ("insights_account", f"{a['user_id']}/insights", {"metric": "reach", "period": "day", "metric_type": "total_value"}),
        ("recent_media", f"{a['user_id']}/media", {"fields": "id,media_type,timestamp,like_count,comments_count", "limit": 3}),
        ("permissions", "me/permissions", {}),
        ("bio", a["user_id"], {"fields": "website,biography"}),
    ]:
        try:
            r[name] = {"ok": True, "data": igapi.call(tok, path, host=host, **params)}
        except igapi.ApiError as e:
            r[name] = {"ok": False, "code": e.code, "error": e.body}
    # Link in der Bio (Carl 02.01.2027: Link führte erst zu Instagram): muss direkt auf die Link-Seite des Accounts zeigen
    r["bio_link_soll"] = "https://eventsfrankfurt.github.io/" + ("" if a["handle"] == "events.frankfurt" else a["handle"] + "/")
    if r["bio"]["ok"]:
        r["bio_link_ok"] = (r["bio"]["data"].get("website") or "").rstrip("/") == r["bio_link_soll"].rstrip("/")
        print(f"  {a['handle']}: Link in der Bio = {r['bio']['data'].get('website')!r} (soll {r['bio_link_soll']})")
    r["ok"] = r["handle_matches"]
    r["can_publish"] = r["publishing_limit"]["ok"]
    r["can_read_insights"] = r["insights_account"]["ok"]
    out["accounts"][a["handle"]] = r

# Künstler-Profile aus extern/kuenstler.json (Markierungen, Carl 30.12.2026): gibt es sie, passt der Name? Dazu ein erfundenes Profil als Gegenprobe.
sys.path.insert(0, str(igapi.ROOT))
from efa import config as C, instagram, tags
C.load("events.frankfurt", need_assets=False)
if instagram.configured():
    out["kuenstler"] = {}
    for t in [dict(instagram=tags.clean(e["instagram"]), name=e["name"]) for e in tags.registry()] + [dict(instagram="gibt.es.nicht.ffm4711", name="Gegenprobe")]:
        try:
            raw = igapi.call(os.environ[instagram._token_env()].strip(), instagram._user_id(), fields=f"business_discovery.username({t['instagram']}){{username,name,followers_count}}")
        except igapi.ApiError as e:
            raw = {"code": e.code, "error": e.body}
        prof = instagram.profile(t["instagram"])
        state = "gibt es nicht" if prof is False else "nicht prüfbar" if prof is None else "ok" if tags.fits(t, prof) else "NAME PASST NICHT"
        out["kuenstler"][t["instagram"]] = {"name": t["name"], "ergebnis": state, "antwort": raw.get("business_discovery", raw)}
        print(f"  @{t['instagram']:28} {t['name']:34} {state}")

p = pathlib.Path("status"); p.mkdir(exist_ok=True)
(p / "instagram_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
for h, r in out["accounts"].items():
    print(f"{h:20} ok={r.get('ok')} host={r.get('host','-')} publish={r.get('can_publish','-')} insights={r.get('can_read_insights','-')} {r.get('problem','')}")
