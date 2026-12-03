"""Veröffentlichen über die offizielle Instagram API (Meta-App „Events Frankfurt“, Unified Login), streng pro Account.

Konfiguration in accounts/<handle>/account.json, Block "instagram":
  "user_id":         Instagram-User-ID des Accounts (nicht geheim). Fehlt sie, wird accounts/instagram_accounts.json benutzt.
  "token_env":       Name der Umgebungsvariable mit dem Systemnutzer-Token, z. B. IG_TOKEN_EVENTSFRANKFURT
                     (GitHub-Secret bzw. Variable der Claude-Umgebung). Standard: Wert aus instagram_accounts.json.
  "token_via_proxy": true → der Token wird vom Proxy der Cloud-Umgebung als „Authorization: Bearer“ eingesetzt
                     (Netzwerk-Secret für graph.facebook.com und rupload.facebook.com). Nur EIN Account pro Umgebung.
  "autopost":        welche Typen geplante Läufe automatisch posten, z. B. ["reel"] oder ["reel", "carousel"]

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
import argparse, json, os, pathlib, time, urllib.error, urllib.parse, urllib.request
from . import config as C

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

def post_reel(out):
    """Reel per Upload der Datei (resumable, rupload.facebook.com). Titelbild = thumb_reel.png, wenn Speicher vorhanden."""
    out = pathlib.Path(out); _plan(out); check(); uid = _user_id()
    caption = (out / "caption_reel.txt").read_text(encoding="utf8")
    extra = {}
    if storage_configured():
        extra["cover_url"] = upload_public(out / "thumb_reel.png", f"{C.ACCOUNT}/{out.name}/thumb_reel.png")
    c = _call("POST", f"{uid}/media", media_type="REELS", upload_type="resumable", caption=caption, share_to_feed="true", **extra)
    data = (out / "reel.mp4").read_bytes()
    tok = _token()
    auth = f"Bearer {tok}" if tok == PROXY_TOKEN else f"OAuth {tok}"
    uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{os.environ.get('IG_API_VERSION', 'v25.0')}/{c['id']}"
    req = urllib.request.Request(uri, data=data, method="POST", headers={
        "Authorization": auth, "offset": "0", "file_size": str(len(data))})
    try:
        urllib.request.urlopen(req, timeout=600).read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Video-Upload {e.code}: {e.read().decode(errors='replace')[:400].replace(tok, '***')}")
    _wait(c["id"])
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
        r = post_reel(out) if kind == "reel" else post_carousel(out)
        log[kind] = dict(id=r.get("id"), at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), account=C.ACCOUNT, start=p["start"])
        log_path.write_text(json.dumps(log, indent=1)); print(f"{kind} gepostet: {r.get('id')}")
    return log

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "carousel", "reel", "auto"])
    ap.add_argument("--account", required=True); ap.add_argument("--out"); ap.add_argument("--posts")
    a = ap.parse_args(); C.load(a.account)
    if a.what != "check" and not a.out: ap.error("--out fehlt")
    if a.what == "check": print(json.dumps(check()))
    elif a.what == "auto": auto(a.out, a.posts)
    else: print(json.dumps(post_carousel(a.out) if a.what == "carousel" else post_reel(a.out)))
