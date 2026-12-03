"""Veröffentlichen über die offizielle Instagram-API (Instagram Login).

Zugangsdaten sind pro Account getrennt. <SUFFIX> = "env_suffix" aus accounts/<handle>/account.json
(events.frankfurt → EVENTS_FRANKFURT). Es gibt bewusst keinen Rückgriff auf Variablen ohne Suffix.
  IG_ACCESS_TOKEN_<SUFFIX>   langlebiger Token des Business/Creator-Accounts
  IG_USER_ID_<SUFFIX>        Instagram-User-ID
  MEDIA_BASE_URL             öffentliche Basis-URL, unter der hochgeladene Bilder erreichbar sind (für Karussells)
  + Speicher (S3/R2): S3_BUCKET, S3_ENDPOINT, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
    Dateien landen unter <handle>/<ordner>/…, also je Account getrennt.

  python -m efa.instagram carousel --account HANDLE --out DIR
  python -m efa.instagram reel     --account HANDLE --out DIR
"""
import argparse, json, os, pathlib, time, urllib.parse, urllib.request
from . import config as C

def _env(name):
    key = f"{name}_{C.ENV_SUFFIX}"
    if not os.environ.get(key):
        raise SystemExit(f"{key} fehlt – Zugangsdaten für Account {C.ACCOUNT} setzen.")
    return os.environ[key]

def _plan(out):
    p = json.loads((pathlib.Path(out) / "plan.json").read_text(encoding="utf8"))
    C.check_plan(p)
    return p

API = "https://graph.instagram.com/v23.0"

def _call(method, path, **params):
    params["access_token"] = _env("IG_ACCESS_TOKEN")
    data = urllib.parse.urlencode(params).encode()
    url = f"{API}/{path}" + ("" if method == "POST" else "?" + data.decode())
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method)
    return json.load(urllib.request.urlopen(req, timeout=120))

def upload_public(path, key):
    import boto3
    s3 = boto3.client("s3", endpoint_url=os.environ.get("S3_ENDPOINT") or None)
    s3.upload_file(str(path), os.environ["S3_BUCKET"], key, ExtraArgs={"ContentType": "image/jpeg" if str(path).endswith(".jpg") else "image/png"})
    return f"{os.environ['MEDIA_BASE_URL'].rstrip('/')}/{key}"

def _wait(cid, tries=60):
    for _ in range(tries):
        st = _call("GET", cid, fields="status_code")["status_code"]
        if st == "FINISHED": return
        if st == "ERROR": raise SystemExit(f"Instagram meldet Fehler bei {cid}")
        time.sleep(5)
    raise SystemExit("Instagram-Verarbeitung dauert zu lange")

def post_carousel(out):
    out = pathlib.Path(out); _plan(out); uid = _env("IG_USER_ID")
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
    """Reel per Upload der Datei (resumable), Titelbild = thumb_reel.png."""
    out = pathlib.Path(out); _plan(out); uid = _env("IG_USER_ID")
    caption = (out / "caption_reel.txt").read_text(encoding="utf8")
    cover = upload_public(out / "thumb_reel.png", f"{C.ACCOUNT}/{out.name}/thumb_reel.png")
    c = _call("POST", f"{uid}/media", media_type="REELS", upload_type="resumable", caption=caption, cover_url=cover, share_to_feed="true")
    data = (out / "reel.mp4").read_bytes()
    req = urllib.request.Request(c["uri"], data=data, method="POST", headers={
        "Authorization": f"OAuth {_env('IG_ACCESS_TOKEN')}", "offset": "0", "file_size": str(len(data))})
    urllib.request.urlopen(req, timeout=600).read()
    _wait(c["id"])
    return _call("POST", f"{uid}/media_publish", creation_id=c["id"])

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["carousel", "reel"]); ap.add_argument("--out", required=True)
    ap.add_argument("--account", required=True)
    a = ap.parse_args(); C.load(a.account)
    print(json.dumps(post_carousel(a.out) if a.what == "carousel" else post_reel(a.out)))
