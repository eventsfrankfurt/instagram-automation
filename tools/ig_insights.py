"""Sammelt Statistiken für alle Instagram-Accounts: Account-Werte der letzten Tage und Werte je Post.
Schreibt insights/<handle>/<datum>.json und insights/<handle>/latest.json. Postet nichts."""
import datetime, json, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

ACCOUNT_METRICS = ["reach", "views", "accounts_engaged", "total_interactions", "likes", "comments", "saves", "shares", "follows_and_unfollows", "profile_links_taps"]
MEDIA_METRICS = ["views", "reach", "saved", "shares", "likes", "comments", "total_interactions"]
DEMOGRAPHICS = ["follower_demographics", "engaged_audience_demographics"]
REEL_EXTRA = ["ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]

today = datetime.date.today()
since = int(datetime.datetime.combine(today - datetime.timedelta(days=7), datetime.time()).timestamp())
until = int(datetime.datetime.combine(today, datetime.time()).timestamp())


def metric(tok, host, path, name, **extra):
    try:
        d = igapi.call(tok, path, host=host, metric=name, **extra).get("data", [])
        if not d: return None
        v = d[0]
        if "total_value" in v: return v["total_value"].get("value", v["total_value"])
        vals = v.get("values") or []
        return vals[-1].get("value") if vals else None
    except igapi.ApiError as e:
        return {"error": e.body.get("message") if isinstance(e.body, dict) else str(e.body)}


def demographics(tok, host, path, name, breakdown):
    """{"18-24": 120, …} bzw. {"F": 300, …}"""
    try:
        d = igapi.call(tok, path, host=host, metric=name, period="lifetime", timeframe="this_month", metric_type="total_value", breakdown=breakdown).get("data", [])
        res = [r for v in d for br in (v.get("total_value") or {}).get("breakdowns", []) for r in br.get("results", [])]
        return {r["dimension_values"][0]: r["value"] for r in res} or None
    except igapi.ApiError as e:
        return {"error": e.body.get("message") if isinstance(e.body, dict) else str(e.body)}


summary = {}
for a in igapi.accounts():
    tok = os.environ.get(a["token_env"], "").strip()
    if not tok:
        summary[a["handle"]] = "kein Token"; continue
    try:
        host, prof = igapi.find_host(tok, a["user_id"])
    except igapi.ApiError as e:
        summary[a["handle"]] = f"Token ungültig: {e.body}"; continue
    rec = {"date": today.isoformat(), "profile": prof, "account_last_7_days": {}, "media": []}
    for m in ACCOUNT_METRICS:
        rec["account_last_7_days"][m] = metric(tok, host, f"{a['user_id']}/insights", m, period="day", metric_type="total_value", since=since, until=until)
    # Wer folgt, wen erreichen wir? Alter und Geschlecht (Carl, 01.01.2027) – Instagram liefert das erst ab 100 Followern
    rec["demografie"] = {f"{m}_{b}": demographics(tok, host, f"{a['user_id']}/insights", m, b) for m in DEMOGRAPHICS for b in ("age", "gender")}
    try:
        media = igapi.call(tok, f"{a['user_id']}/media", host=host,
                           fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count", limit=25).get("data", [])
    except igapi.ApiError as e:
        media = []; rec["media_error"] = e.body
    for md in media:
        item = {k: md.get(k) for k in ("id", "media_type", "media_product_type", "timestamp", "permalink", "like_count", "comments_count")}
        item["caption_start"] = (md.get("caption") or "")[:80]
        mets = MEDIA_METRICS + (REEL_EXTRA if md.get("media_product_type") == "REELS" else [])
        item["insights"] = {m: metric(tok, host, f"{md['id']}/insights", m) for m in mets}
        rec["media"].append(item)
    d = pathlib.Path("insights") / a["handle"]; d.mkdir(parents=True, exist_ok=True)
    (d / f"{today.isoformat()}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    (d / "latest.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    summary[a["handle"]] = f"{len(rec['media'])} Posts, Follower {prof.get('followers_count')}"
print(json.dumps(summary, indent=1, ensure_ascii=False))
