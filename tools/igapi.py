"""Kleiner Client für die Instagram API (Unified Login, Systemnutzer-Token).
Tokens kommen nur aus Umgebungsvariablen und werden nie ausgegeben oder gespeichert."""
import json, os, pathlib, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = os.environ.get("IG_API_VERSION", "v25.0")
HOSTS = ["https://graph.facebook.com", "https://graph.instagram.com"]


def accounts():
    return json.loads((ROOT / "accounts" / "instagram_accounts.json").read_text(encoding="utf8"))["accounts"]


class ApiError(Exception):
    def __init__(self, code, body):
        self.code, self.body = code, body
        super().__init__(f"{code}: {body}")


def _clean(text, token):
    return text.replace(token, "***") if token else text


def call(token, path, host=None, method="GET", **params):
    host = host or HOSTS[0]
    data = urllib.parse.urlencode(params).encode()
    url = f"{host}/{VERSION}/{path}" + ("" if method == "POST" or not params else "?" + data.decode())
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method,
                                 headers={"Authorization": f"Bearer {token}"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        body = _clean(e.read().decode(errors="replace")[:600], token)
        try:
            body = json.loads(body).get("error", body)
        except Exception:
            pass
        raise ApiError(e.code, body)


def find_host(token, user_id):
    """Ermittelt, welcher API-Host den Token akzeptiert. Gibt (host, profil) zurück."""
    errors = {}
    for h in HOSTS:
        try:
            prof = call(token, user_id, host=h, fields="id,username,name,followers_count,media_count")
            return h, prof
        except ApiError as e:
            errors[h] = {"code": e.code, "error": e.body}
    raise ApiError(0, errors)
