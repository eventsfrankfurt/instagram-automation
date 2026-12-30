"""Lädt ein fertiges Reel aus dem Repo als TRIAL REEL hoch (nur für Nicht-Follower sichtbar) und veröffentlicht es.
Nur nach Carls Freigabe starten (Workflow „Reel veröffentlichen“, Eingabe trial_ordner).

Aufruf: python tools/ig_trial.py <handle> <post-ordner>     z. B. accounts/events.frankfurt/posts/top5/2026-12-18

Freigabe für Follower: MANUAL – das Reel wird nie von selbst normal gepostet, nur von Hand in der Instagram-App.
Sicherungen, damit nie aus Versehen ein normales Reel daraus wird:
  1. Vorab ein Container mit ungültiger Strategie: nimmt Instagram ihn an, wird trial_params ignoriert → Abbruch.
  2. Lehnt Instagram trial_params ab (z. B. zu wenig Follower), wird NICHT ohne den Parameter neu versucht.
  3. Ein Ordner wird nur einmal als Trial gepostet (status/trial/<handle>.json).
Ergebnis (ohne Token) in status/trial/<handle>.json.
"""
import datetime, json, os, pathlib, sys, tempfile, time, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

ROOT = igapi.ROOT
sys.path.insert(0, str(ROOT))
UNKNOWN_STRATEGY = 2207075   # „Unbekannte Abschlussstrategie für Test-Reels“ – Meldungstext kommt übersetzt, der Code nicht


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def trial(strategy):
    return {"trial_params": json.dumps({"graduation_strategy": strategy})}


def container(token, uid, **params):
    return igapi.call(token, f"{uid}/media", method="POST", media_type="REELS", upload_type="resumable", **params)


def wait(token, cid, limit=900):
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
        container(token, uid, **trial("UNGUELTIG"))
    except igapi.ApiError as e:
        step("probe_abgelehnt", code=e.code, antwort=e.body)
        if not (isinstance(e.body, dict) and e.body.get("error_subcode") == UNKNOWN_STRATEGY):
            raise RuntimeError(f"Probe scheiterte aus einem anderen Grund, trial_params nicht bestätigt: {e.body}")
    else:
        raise RuntimeError("Instagram ignoriert trial_params (ungültiger Wert angenommen) – nichts veröffentlicht")

    from efa import config as C, instagram
    C.load(handle, need_assets=False)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(next(iter(sorted(folder.glob("*.zip"))))) as z:
            for n in ("reel.mp4", "caption_reel.txt", "thumb_reel.png"):
                z.extract(n, tmp)
        caption = (pathlib.Path(tmp) / "caption_reel.txt").read_text(encoding="utf8")
        video = instagram.with_cover(tmp).read_bytes()
    step("video_bereit", bytes=len(video))

    params = dict(caption=caption, thumb_offset="0", **instagram._location(), **trial("MANUAL"))
    try:
        c = container(token, uid, **params)
    except igapi.ApiError as e:
        if "location_id" not in params or "location" not in json.dumps(e.body).lower():
            raise
        step("standort_abgelehnt", antwort=e.body); params.pop("location_id")
        c = container(token, uid, **params)
    cid = res["container_id"] = c["id"]
    step("trial_container_angelegt", container_id=cid)
    igapi.rupload(token, c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{igapi.VERSION}/{cid}", video)
    wait(token, cid)
    step("video_verarbeitet")

    res["publish_versucht"] = True
    res["media_id"] = igapi.call(token, f"{uid}/media_publish", method="POST", creation_id=cid)["id"]
    res["published"] = True
    step("veroeffentlicht", media_id=res["media_id"])
    try:   # nur Zusatzinfos – ein Fehler hier ändert nichts am Ergebnis
        info = igapi.call(token, res["media_id"], fields="permalink,timestamp,media_product_type,is_shared_to_feed")
        res["permalink"] = info.get("permalink"); step("info", **info)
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
    if any(h["ordner"] == rel and h.get("publish_versucht") for h in hist):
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
