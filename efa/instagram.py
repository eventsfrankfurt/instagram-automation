"""Veröffentlichen über die offizielle Instagram API (Meta-App „Events Frankfurt“, Unified Login), streng pro Account.

Konfiguration in accounts/<handle>/account.json, Block "instagram":
  "user_id":         Instagram-User-ID des Accounts (nicht geheim). Fehlt sie, wird accounts/instagram_accounts.json benutzt.
  "token_env":       Name der Umgebungsvariable mit dem Systemnutzer-Token, z. B. IG_TOKEN_EVENTSFRANKFURT
                     (GitHub-Secret bzw. Variable der Claude-Umgebung). Standard: Wert aus instagram_accounts.json.
  "token_via_proxy": true → der Token wird vom Proxy der Cloud-Umgebung als „Authorization: Bearer“ eingesetzt
                     (Netzwerk-Secret für graph.facebook.com und rupload.facebook.com). Nur EIN Account pro Umgebung.
  "autopost":        welche Typen automatisch gepostet werden: "reel", "story" (Reel-Video als Story), "carousel"
  "location_id":     Standort (Facebook-Orts-ID, z. B. Frankfurt am Main) für Reels

Vor jedem Post wird geprüft, dass der Token zum Handle des Accounts gehört – sonst Abbruch.
Karussells brauchen öffentlichen Speicher: MEDIA_BASE_URL, S3_BUCKET, S3_ENDPOINT, AWS_ACCESS_KEY_ID,
AWS_SECRET_ACCESS_KEY (Dateien unter <handle>/<ordner>/…). Ohne Speicher: Reel ohne eigenes Titelbild.

  python -m efa.instagram check    --account HANDLE                 Verbindung prüfen, postet nichts
  python -m efa.instagram reel     --account HANDLE --out DIR
  python -m efa.instagram carousel --account HANDLE --out DIR
  python -m efa.instagram auto     --account HANDLE --out DIR [--posts DIR]
        postet, was "autopost" erlaubt, und schreibt posted.json (in --posts, sonst DIR).
        Ist Instagram für den Account nicht eingerichtet, wird übersprungen (Exit 0).
"""
import sys, argparse, calendar, json, os, pathlib, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from . import config as C, tags as ig_tags

API = os.environ.get("IG_API_HOST", "https://graph.facebook.com").rstrip("/") + "/" + os.environ.get("IG_API_VERSION", "v25.0")
PROXY_TOKEN = "proxy-injected"   # Platzhalter; der Proxy ersetzt den Authorization-Header


def ig():
    return C.ACCOUNT_CFG.get("instagram") or {}

def _registry():
    p = C.ACCOUNTS / "instagram_accounts.json"
    if not p.exists():
        return {}
    for a in json.loads(p.read_text(encoding="utf8"))["accounts"]:
        if a["handle"].lower() == (C.HANDLE or "").lower():
            return a
    return {}

def _token_env():
    return ig().get("token_env") or _registry().get("token_env") or f"IG_ACCESS_TOKEN_{C.ENV_SUFFIX}"

def _token():
    if ig().get("token_via_proxy"):
        return PROXY_TOKEN
    key = _token_env()
    if not os.environ.get(key):
        raise SystemExit(f"{key} fehlt – Token für Account {C.ACCOUNT} als Secret/Variable setzen.")
    return os.environ[key].strip()

def _user_id():
    uid = ig().get("user_id") or _registry().get("user_id") or os.environ.get(f"IG_USER_ID_{C.ENV_SUFFIX}")
    if not uid:
        raise SystemExit(f"Instagram-User-ID für {C.ACCOUNT} fehlt (account.json → instagram.user_id).")
    return str(uid)

def configured():
    try:
        _user_id()
    except SystemExit:
        return False
    return bool(ig().get("token_via_proxy") or os.environ.get(_token_env()))

def storage_configured():
    return all(os.environ.get(k) for k in ("MEDIA_BASE_URL", "S3_BUCKET"))

def _plan(out):
    p = json.loads((pathlib.Path(out) / "plan.json").read_text(encoding="utf8"))
    C.check_plan(p)
    return p

def _call(method, path, **params):
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}" + ("" if method == "POST" or not params else "?" + data.decode())
    tok = _token()
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method,
                                 headers={"Authorization": f"Bearer {tok}"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:400].replace(tok, "***")
        raise SystemExit(f"Instagram-API {e.code} bei {method} {path}: {body}")

def check():
    """Prüft, dass Token und User-ID zum Account gehören. Gibt das Profil zurück."""
    uid = _user_id(); _token()   # fehlende Konfiguration vor jedem Netzwerkzugriff melden
    me = _call("GET", uid, fields="id,username,followers_count,media_count")
    if me.get("username", "").lower() != C.HANDLE.lower():
        raise SystemExit(f"User-ID {uid} gehört zu @{me.get('username')}, nicht zu @{C.HANDLE}. Abbruch, nichts gepostet.")
    return me

def upload_public(path, key):
    import boto3
    s3 = boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT") or None)
    s3.upload_file(str(path), os.environ["S3_BUCKET"], key, ExtraArgs={"ContentType": "image/jpeg" if str(path).endswith(".jpg") else "image/png"})
    return f"{os.environ['MEDIA_BASE_URL'].rstrip('/')}/{key}"

def _wait(cid, tries=120):
    for _ in range(tries):
        st = _call("GET", cid, fields="status_code")["status_code"]
        if st == "FINISHED": return
        if st == "ERROR": raise SystemExit(f"Instagram meldet Fehler bei {cid}")
        time.sleep(5)
    raise SystemExit("Instagram-Verarbeitung dauert zu lange")

def post_carousel(out):
    out = pathlib.Path(out); _plan(out); check(); uid = _user_id()
    if not storage_configured():
        raise SystemExit("Kein öffentlicher Speicher (MEDIA_BASE_URL/S3_BUCKET) – Karussell nicht möglich.")
    caption = (out / "caption_karussell.txt").read_text(encoding="utf8")
    slides = sorted((out / "karussell").glob("*.png"))[:20]
    children = []
    for f in slides:
        url = upload_public(f, f"{C.ACCOUNT}/{out.name}/{f.name}")
        children.append(_call("POST", f"{uid}/media", image_url=url, is_carousel_item="true")["id"])
    for c in children: _wait(c)
    cid = _call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    _wait(cid)
    return _call("POST", f"{uid}/media_publish", creation_id=cid)

def with_cover(out):
    """Reel mit Titelbild als allererstem Einzelbild (1/30 s) → Instagram nimmt es als Cover (thumb_offset=0).
    Nötig, weil cover_url eine öffentliche Bild-URL verlangt und das Repo privat ist. Ergebnis: out/reel_cover.mp4."""
    import subprocess
    from .gens import common
    out = pathlib.Path(out); thumb, reel = out / "thumb_reel.png", out / "reel.mp4"
    if not thumb.exists():
        return reel
    tmp, dst = out / "reel_cover.tmp.mp4", out / "reel_cover.mp4"
    fps = common.FPS; ms = int(1000 / fps)
    f = (f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p,trim=end_frame=1[c];"
         f"[1:v]scale=1080:1920,setsar=1,fps={fps},format=yuv420p[v];[c][v]concat=n=2:v=1:a=0[vo];[1:a]adelay={ms}|{ms}[ao]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(fps), "-t", "0.2", "-i", str(thumb), "-i", str(reel),
                    "-filter_complex", f, "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-crf", "16", "-preset", "fast",
                    "-c:a", "aac", "-b:a", "192k", str(tmp)], check=True)
    common.ig_export(tmp, dst); tmp.unlink(missing_ok=True)
    return dst

def _upload(container, video):
    tok = _token()
    uri = container.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{os.environ.get('IG_API_VERSION', 'v25.0')}/{container['id']}"
    sys.path.insert(0, str(C.ROOT / "tools")); import igapi
    try:   # in Stücken: Instagram bricht Ein-Stück-Uploads längerer Reels nach ≈30 s ab
        igapi.rupload(tok, uri, pathlib.Path(video).read_bytes(), auth_prefix="Bearer" if tok == PROXY_TOKEN else "OAuth")
    except igapi.ApiError as e:
        raise SystemExit(f"Video-Upload {e}")
    _wait(container["id"])

def _location():
    loc = ig().get("location_id")
    return {"location_id": str(loc)} if loc else {}

def profile(name):
    """Öffentliche Daten eines Instagram-Profils (Business Discovery): dict · False = gibt es nicht (oder privates Konto) · None = nicht prüfbar."""
    try:
        return _call("GET", _user_id(), fields=f"business_discovery.username({name}){{username,name,followers_count,website}}")["business_discovery"]
    except SystemExit as e:
        return False if "2207013" in str(e) or "Cannot find User" in str(e) or "Invalid user id" in str(e) else None
    except Exception:
        return None

def _artists(p, caption=""):
    """(user_tags-Parameter, Caption) – falsche oder nicht vorhandene Profile fliegen vor dem Posten aus beidem heraus."""
    if not ig_tags.of_plan(p): return {}, caption
    good, bad = ig_tags.check(ig_tags.of_plan(p), profile)
    good = [t for t in good if not caption or f"@{t['instagram']}" in caption]      # in der Caption von Hand entfernt → auch nicht markieren
    print("Markiert:", [t["instagram"] for t in good], "| weggelassen:", [t["instagram"] for t in bad])
    return ({"user_tags": json.dumps([{"username": t["instagram"]} for t in good])} if good else {}), ig_tags.strip(caption, bad)

def _same(caption):
    """Caption zum Vergleichen: ohne @profile (können je Lauf wegfallen) und ohne Unterschiede bei Leerzeichen."""
    return re.sub(r"\s+", "", re.sub(r"@[\w.]+", "", unicodedata.normalize("NFC", caption or ""))).lower()

def online(caption, hours=48):
    """Steht ein Post mit genau dieser Caption schon auf dem Account? → {"id", "timestamp"} oder None.
    Sperre gegen Doppelposts (31.12.2026: zwei Läufe kurz nacheinander haben dieselben Reels zweimal gepostet). Fragt Instagram
    selbst, hängt also nicht an posted.json. Ist die Liste nicht abrufbar, wird nicht gepostet (der nächste Lauf holt es nach)."""
    for attempt in range(3):
        try:
            media = _call("GET", f"{_user_id()}/media", fields="id,caption,timestamp", limit=50).get("data", []); break
        except (SystemExit, OSError) as e:
            if attempt == 2: raise SystemExit(f"Doppelpost-Prüfung nicht möglich, nichts gepostet: {e}")
            time.sleep(5)
    for m in media:
        age = time.time() - calendar.timegm(time.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))
        if age <= hours * 3600 and _same(caption) and _same(m.get("caption")) == _same(caption):
            return {"id": m["id"], "timestamp": m["timestamp"]}
    return None

def _create(uid, what, **extra):
    """Container anlegen. Lehnt Instagram Markierungen oder Standort ab, ohne diese noch einmal – der Post darf daran nicht scheitern."""
    for drop in (None, "user_tags", "location_id"):
        if drop and extra.pop(drop, None) is None: continue
        if drop: print(f"{what}: neuer Versuch ohne {drop}")
        try:
            return _call("POST", f"{uid}/media", upload_type="resumable", **extra)
        except SystemExit as e:
            err = e; print(f"{what} abgelehnt: {e}")
    raise err

def post_reel(out):
    """Reel per Upload der Datei (resumable, rupload.facebook.com). Cover = thumb_reel.png (über cover_url, wenn Speicher
    vorhanden, sonst als erstes Einzelbild im Video), Standort aus account.json → instagram.location_id."""
    out = pathlib.Path(out); p = _plan(out); check(); uid = _user_id()
    artists, caption = _artists(p, (out / "caption_reel.txt").read_text(encoding="utf8"))
    if (dup := online(caption)):
        print(f"DOPPELPOST VERHINDERT: Reel ist schon online ({dup['id']}, {dup['timestamp']}) – nichts gepostet."); return dict(dup, schon_online=True)
    extra = dict(_location(), **artists)
    if storage_configured():
        extra["cover_url"] = upload_public(out / "thumb_reel.png", f"{C.ACCOUNT}/{out.name}/thumb_reel.png"); video = out / "reel.mp4"
    else:
        video = with_cover(out); extra["thumb_offset"] = "0"
    c = _create(uid, "Reel", media_type="REELS", caption=caption, share_to_feed="true", **extra)
    _upload(c, video)
    return _call("POST", f"{uid}/media_publish", creation_id=c["id"])

def post_story(out):
    """Dasselbe Reel-Video zusätzlich als Story (ohne Caption; die API kann das Reel nicht als Kachel in die Story teilen).
    Markierte Künstler können die Story direkt weiterteilen."""
    out = pathlib.Path(out); p = _plan(out); check(); uid = _user_id()
    c = _create(uid, "Story", media_type="STORIES", **_artists(p)[0])
    _upload(c, out / "reel.mp4")
    return _call("POST", f"{uid}/media_publish", creation_id=c["id"])

def auto(out, posts=None):
    """Für geplante Läufe: postet, was account.json → instagram.autopost erlaubt. Schreibt posted.json."""
    out = pathlib.Path(out); p = _plan(out)
    dst = pathlib.Path(posts) if posts else out
    log_path = dst / "posted.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    if not configured():
        print(f"Instagram für {C.ACCOUNT} nicht eingerichtet – Posten übersprungen."); return log
    for kind in ig().get("autopost", []):
        if kind in log:
            print(f"{kind} schon gepostet ({log[kind].get('id')}) – übersprungen."); continue
        if kind == "carousel" and not storage_configured():
            print("Karussell übersprungen: kein öffentlicher Speicher."); continue
        if kind == "story" and "reel" in ig().get("autopost", []) and "reel" not in log:
            print("Story übersprungen: Reel noch nicht gepostet."); continue
        r = {"reel": post_reel, "story": post_story, "carousel": post_carousel}[kind](out)
        log[kind] = dict(id=r.get("id"), at=r.get("timestamp") or time.strftime("%Y-%m-%dT%H:%M:%S%z"), account=C.ACCOUNT, start=p["start"])
        if r.get("schon_online"):      # ein früherer Lauf hat gepostet, sein posted.json fehlt hier → auch keine zweite Story
            log[kind]["schon_online"] = True; log.setdefault("story", dict(log[kind], id=None))
        log_path.write_text(json.dumps(log, indent=1))
        if not r.get("schon_online"): print(f"{kind} gepostet: {r.get('id')}")
    return log

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "carousel", "reel", "story", "auto"])
    ap.add_argument("--account", required=True); ap.add_argument("--out"); ap.add_argument("--posts")
    a = ap.parse_args(); C.load(a.account)
    if a.what != "check" and not a.out: ap.error("--out fehlt")
    if a.what == "check": print(json.dumps(check()))
    elif a.what == "auto": auto(a.out, a.posts)
    else: print(json.dumps({"carousel": post_carousel, "reel": post_reel, "story": post_story}[a.what](a.out)))
