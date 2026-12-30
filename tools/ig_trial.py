"""Ein Video als TRIAL REEL veröffentlichen (nur für Nicht-Follower sichtbar). Benutzt von tools/trials.py.

Trials gehen NUR mit öffentlicher Video-Adresse (video_url). Beim direkten Datei-Upload (upload_type=resumable) nimmt
Instagram trial_params an, veröffentlicht aber ein normales Reel (Test 30.12.2026; Meta-Doku: „Other parameters are not
supported“). Das Video liegt dafür kurz als Datei an einem temporären GitHub-Release dieses öffentlichen Repos und wird
danach gelöscht. Kein share_to_feed und kein Standort mitschicken – so wie in Metas Beispiel.
Freigabe für Follower: MANUAL – wird nie von selbst normal gepostet, nur von Hand in der Instagram-App.
"""
import datetime, json, os, pathlib, sys, time, urllib.error, urllib.request

os.environ.setdefault("IG_API_VERSION", "v27.0")   # Version aus Metas Trial-Beispiel
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

MIN_FOLLOWER = 200   # darunter gibt es laut Instagram-Hilfe keine Trial Reels


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def container(token, uid, video_url, caption):
    """Trial-Container als JSON wie in Metas Beispiel."""
    body = {"media_type": "REELS", "video_url": video_url, "caption": caption, "trial_params": {"graduation_strategy": "MANUAL"}}
    req = urllib.request.Request(f"{igapi.HOSTS[0]}/{igapi.VERSION}/{uid}/media", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=120))["id"]
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:1500].replace(token, "***")
        try:
            text = json.loads(text)["error"]
        except (ValueError, KeyError, TypeError):
            pass
        raise igapi.ApiError(e.code, text)


class PublicVideo:
    """Video für ein paar Minuten öffentlich bereitstellen: Datei an einem temporären GitHub-Release, danach gelöscht."""
    def __init__(self, video, name):
        self.video, self.repo = video, os.environ["GITHUB_REPOSITORY"]
        self.tag = f"trial-tmp-{os.environ.get('GITHUB_RUN_ID', int(time.time()))}-{name}"

    def _gh(self, method, url, data=None, ctype="application/json"):
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json", "Content-Type": ctype})
        with urllib.request.urlopen(req, timeout=180) as f:
            body = f.read()
        return json.loads(body) if body else {}

    def __enter__(self):
        api = f"https://api.github.com/repos/{self.repo}/releases"
        rel = self._gh("POST", api, json.dumps({"tag_name": self.tag, "target_commitish": os.environ["GITHUB_SHA"], "prerelease": True,
                                                "name": "Temporär: Video für Instagram-Upload"}).encode())
        self.rel = f"{api}/{rel['id']}"
        try:
            up = f"https://uploads.github.com/repos/{self.repo}/releases/{rel['id']}/assets?name=reel.mp4"
            self.url = self._gh("POST", up, self.video, "video/mp4")["browser_download_url"]
            with urllib.request.urlopen(self.url, timeout=60) as f:      # ohne Anmeldung erreichbar?
                self.direct = f.geturl()                                  # Adresse ohne Weiterleitung (gilt rund 1 h)
        except BaseException:
            self.__exit__(); raise
        return self

    def __exit__(self, *_):
        for url in (self.rel, f"https://api.github.com/repos/{self.repo}/git/refs/tags/{self.tag}"):
            try:
                self._gh("DELETE", url)
            except OSError as e:
                print(f"Aufräumen fehlgeschlagen ({self.tag}): {e}")


def wait(token, cid, limit=600):
    t0 = time.time()
    while time.time() - t0 < limit:
        st = igapi.call(token, cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Verarbeitung fehlgeschlagen: {st}")
        time.sleep(5)
    raise RuntimeError("Instagram-Verarbeitung dauert zu lange")


def check(acc, token):
    """Vor dem Bauen: Token gehört zum Handle, genug Follower."""
    if not token:
        raise RuntimeError(f"Secret {acc['token_env']} ist leer")
    prof = igapi.call(token, acc["user_id"], fields="username,followers_count")
    if prof.get("username") != acc["handle"]:
        raise RuntimeError(f"Token gehört zu {prof.get('username')}, nicht zu {acc['handle']}")
    if (prof.get("followers_count") or 0) < MIN_FOLLOWER:
        raise RuntimeError(f"{prof.get('followers_count')} Follower – Trial Reels gehen erst ab {MIN_FOLLOWER}")


def post(acc, token, video, caption, name, res):
    """Hochladen und veröffentlichen; Ergebnis Stück für Stück in res (publish_versucht, media_id, permalink, im_feed_geteilt)."""
    uid = acc["user_id"]
    with PublicVideo(video, name) as pub:
        for k, url in enumerate((pub.url, pub.direct)):   # hier wird noch nichts veröffentlicht
            try:
                cid = container(token, uid, url, caption); wait(token, cid); break
            except (igapi.ApiError, RuntimeError) as e:
                print("Container-Fehler:", e)
                if k: raise
    res["publish_versucht"] = True
    res["media_id"] = igapi.call(token, f"{uid}/media_publish", method="POST", creation_id=cid)["id"]
    res["published"] = True
    try:   # false = Trial, true = normales Reel (Test 30.12.2026) → tools/trials.py stoppt dann weitere Trials
        info = igapi.call(token, res["media_id"], fields="permalink,is_shared_to_feed")
        res["permalink"], res["im_feed_geteilt"] = info.get("permalink"), info.get("is_shared_to_feed")
    except igapi.ApiError as e:
        res["info_fehlt"] = str(e)
