"""Lädt ein fertiges Reel aus dem Repo als TRIAL REEL hoch (nur für Nicht-Follower sichtbar) und veröffentlicht es.
Nur nach Carls Freigabe starten (Workflow „Reel veröffentlichen“, Eingabe trial_ordner).

Aufruf: python tools/ig_trial.py <handle> <post-ordner>     z. B. accounts/events.frankfurt/posts/top5/2026-12-18

Trials gehen NUR mit öffentlicher Video-Adresse (video_url). Beim direkten Datei-Upload (upload_type=resumable) nimmt
Instagram trial_params an, veröffentlicht aber ein normales Reel (Test 30.12.2026; Meta-Doku: „Other parameters are not
supported“). Das Video liegt dafür kurz als Datei an einem temporären GitHub-Release dieses öffentlichen Repos und wird
danach gelöscht. Kein share_to_feed und kein Standort mitschicken – so wie in Metas Beispiel.

Freigabe für Follower: MANUAL – das Reel wird nie von selbst normal gepostet, nur von Hand in der Instagram-App.
Sicherungen, damit nie aus Versehen ein normales Reel daraus wird:
  1. Vorab ein Container mit ungültiger Strategie: nimmt Instagram ihn an, wird trial_params ignoriert → Abbruch.
  2. Lehnt Instagram trial_params ab (z. B. zu wenig Follower), wird NICHT ohne den Parameter neu versucht.
  3. Ein Ordner wird nur einmal als Trial gepostet (status/trial/<handle>.json), außer der Eintrag hat "geloescht".
Ergebnis (ohne Token) in status/trial/<handle>.json.
"""
import datetime, json, os, pathlib, sys, tempfile, time, urllib.error, urllib.request, zipfile

os.environ.setdefault("IG_API_VERSION", "v27.0")   # Version aus Metas Trial-Beispiel
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

ROOT = igapi.ROOT
sys.path.insert(0, str(ROOT))
UNKNOWN_STRATEGY = 2207075   # „Unbekannte Abschlussstrategie für Test-Reels“ – Meldungstext kommt übersetzt, der Code nicht


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def container(token, uid, strategy, **params):
    """Trial-Container als JSON wie in Metas Beispiel: media_type, video_url, trial_params als Objekt."""
    body = {"media_type": "REELS", "trial_params": {"graduation_strategy": strategy}, **params}
    req = urllib.request.Request(f"{igapi.HOSTS[0]}/{igapi.VERSION}/{uid}/media", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=120))
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:1500].replace(token, "***")
        try:
            text = json.loads(text)["error"]
        except (ValueError, KeyError, TypeError):
            pass
        raise igapi.ApiError(e.code, text)


class PublicVideo:
    """Video für ein paar Minuten öffentlich bereitstellen: Datei an einem temporären GitHub-Release, danach gelöscht."""
    def __init__(self, video):
        self.video, self.repo = video, os.environ["GITHUB_REPOSITORY"]
        self.tag = f"trial-tmp-{os.environ.get('GITHUB_RUN_ID', int(time.time()))}"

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
                self.info = {"typ": f.headers.get("Content-Type"), "bytes": int(f.headers.get("Content-Length") or 0)}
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


def wait(token, cid, limit=300):
    t0 = time.time()
    while time.time() - t0 < limit:
        st = igapi.call(token, cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            return
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Verarbeitung fehlgeschlagen: {st}")
        time.sleep(5)
    raise RuntimeError("Instagram-Verarbeitung dauert zu lange")


def run(acc, folder, token, res):
    def step(name, **kw):
        res["steps"].append({"step": name, "at": now(), **kw}); print(name, kw, flush=True)

    handle, uid = acc["handle"], acc["user_id"]
    if not token:
        raise RuntimeError(f"Secret {acc['token_env']} ist leer")
    plan = json.loads((folder / "plan.json").read_text(encoding="utf8"))
    if plan.get("account") != handle:
        raise RuntimeError(f"Post gehört zu {plan.get('account')}, nicht zu {handle}")
    prof = igapi.call(token, uid, fields="username,followers_count")
    if prof.get("username") != handle:
        raise RuntimeError(f"Token gehört zu {prof.get('username')}, nicht zu {handle}")
    res["follower"] = prof.get("followers_count")
    step("token_ok", follower=res["follower"])

    try:
        container(token, uid, "UNGUELTIG", video_url="https://example.com/probe.mp4")
    except igapi.ApiError as e:
        step("probe_abgelehnt", code=e.code, antwort=e.body)
        if not (isinstance(e.body, dict) and e.body.get("error_subcode") == UNKNOWN_STRATEGY):
            raise RuntimeError(f"Probe scheiterte aus einem anderen Grund, trial_params nicht bestätigt: {e.body}")
    else:
        raise RuntimeError("Instagram ignoriert trial_params (ungültiger Wert angenommen) – nichts veröffentlicht")

    from efa import instagram
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(next(iter(sorted(folder.glob("*.zip"))))) as z:
            for n in ("reel.mp4", "caption_reel.txt", "thumb_reel.png"):
                z.extract(n, tmp)
        caption = (pathlib.Path(tmp) / "caption_reel.txt").read_text(encoding="utf8")
        video = instagram.with_cover(tmp).read_bytes()
    step("video_bereit", bytes=len(video))

    with PublicVideo(video) as pub:
        step("video_oeffentlich", **pub.info)
        for name, url in (("release", pub.url), ("direkt", pub.direct)):   # hier wird noch nichts veröffentlicht
            try:
                cid = res["container_id"] = container(token, uid, "MANUAL", video_url=url, caption=caption)["id"]
                step("trial_container_angelegt", container_id=cid, adresse=name)
                wait(token, cid); break
            except (igapi.ApiError, RuntimeError) as e:
                step("container_fehler", adresse=name, antwort=e.body if isinstance(e, igapi.ApiError) else str(e))
                if name == "direkt":
                    raise
    step("video_verarbeitet")

    res["publish_versucht"] = True
    res["media_id"] = igapi.call(token, f"{uid}/media_publish", method="POST", creation_id=cid)["id"]
    res["published"] = True
    step("veroeffentlicht", media_id=res["media_id"])
    try:   # nur Zusatzinfos – ein Fehler hier ändert nichts am Ergebnis
        info = igapi.call(token, res["media_id"], fields="permalink,timestamp,media_product_type,is_shared_to_feed")
        res["permalink"] = info.get("permalink"); step("info", **info)
        res["im_feed_geteilt"] = info.get("is_shared_to_feed")   # true beim Fehlversuch am 30.12. (normales Reel)
    except igapi.ApiError as e:
        step("info_fehlt", antwort=e.body)


def main():
    handle, folder = sys.argv[1], (ROOT / sys.argv[2].strip()).resolve()
    acc = next(a for a in igapi.accounts() if a["handle"] == handle)
    if (ROOT / "accounts" / handle / "posts") not in folder.parents or not (folder / "plan.json").exists():
        sys.exit(f"Kein Post-Ordner von {handle}: {sys.argv[2]}")
    rel = str(folder.relative_to(ROOT))
    out = ROOT / "status" / "trial" / f"{handle}.json"; out.parent.mkdir(parents=True, exist_ok=True)
    hist = json.loads(out.read_text(encoding="utf8"))["history"] if out.exists() else []
    if any(h["ordner"] == rel and h.get("publish_versucht") and not h.get("geloescht") for h in hist):
        sys.exit(f"{rel} wurde schon als Trial gepostet (oder der Versuch ist unklar) – erst in der App prüfen")
    token = os.environ.get(acc["token_env"], "").strip()
    res = {"account": handle, "ordner": rel, "at": now(), "published": False, "steps": []}
    try:
        run(acc, folder, token, res)
    except igapi.ApiError as e:
        res["error"] = {"code": e.code, "body": e.body}
    except (Exception, SystemExit) as e:
        res["error"] = str(e).replace(token, "***") if token else str(e)
    out.write_text(json.dumps({"history": hist + [res]}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "steps"}, ensure_ascii=False, indent=2))
    sys.exit(0 if res["published"] else 1)


if __name__ == "__main__":
    main()
