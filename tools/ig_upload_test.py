"""Upload-Test für Reels: lädt ein Video als Reel-Container hoch und wartet, bis Instagram es verarbeitet hat.
VERÖFFENTLICHT NICHTS – media_publish wird nie aufgerufen. Ein nicht veröffentlichter Container verfällt nach 24 h.

Aufruf: python tools/ig_upload_test.py <handle> <video.mp4> [caption.txt]
Ergebnis (ohne Token) in status/upload_test.json.
"""
import datetime, json, os, pathlib, sys, time, urllib.error, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

ROOT = igapi.ROOT
OUT = ROOT / "status" / "upload_test.json"   # je Account zusätzlich status/upload_test/<handle>.json


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def main():
    handle, video = sys.argv[1], pathlib.Path(sys.argv[2])
    caption = pathlib.Path(sys.argv[3]).read_text(encoding="utf8") if len(sys.argv) > 3 else ""
    acc = next(a for a in igapi.accounts() if a["handle"] == handle)
    token = os.environ.get(acc["token_env"], "")
    rel = str(video.relative_to(ROOT)) if video.is_absolute() and ROOT in video.parents else str(video)
    res = {"account": handle, "file": rel,
           "bytes": video.stat().st_size, "started": now(), "published": False, "steps": []}

    def step(name, **kw):
        res["steps"].append({"step": name, "at": now(), **kw}); print(name, kw, flush=True)

    try:
        if not token:
            raise RuntimeError(f"Secret {acc['token_env']} ist leer")
        prof = igapi.call(token, acc["user_id"], fields="id,username")
        if prof.get("username") != handle:
            raise RuntimeError(f"Token gehört zu {prof.get('username')}, nicht zu {handle}")
        step("token_ok", username=prof["username"])

        c = igapi.call(token, f"{acc['user_id']}/media", method="POST", media_type="REELS",
                       upload_type="resumable", caption=caption, share_to_feed="true")
        cid = c["id"]; res["container_id"] = cid
        step("container_angelegt", container_id=cid)

        data = video.read_bytes()
        uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{igapi.VERSION}/{cid}"
        req = urllib.request.Request(uri, data=data, method="POST", headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data))})
        t0 = time.time()
        try:
            up = json.load(urllib.request.urlopen(req, timeout=600))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Video-Upload {e.code}: {e.read().decode(errors='replace')[:400].replace(token, '***')}")
        step("video_hochgeladen", sekunden=round(time.time() - t0, 1), antwort=up)

        t0 = time.time(); last = None
        while time.time() - t0 < 900:
            st = igapi.call(token, cid, fields="status_code,status")
            if st.get("status_code") != last:
                step("status", status_code=st.get("status_code"), status=st.get("status"))
                last = st.get("status_code")
            if last in ("FINISHED", "ERROR", "EXPIRED"):
                break
            time.sleep(10)
        res["status_code"] = last
        res["ok"] = last == "FINISHED"
        res["verarbeitung_sekunden"] = round(time.time() - t0)
    except igapi.ApiError as e:
        res["ok"] = False; res["error"] = {"code": e.code, "body": e.body}
    except Exception as e:
        res["ok"] = False; res["error"] = str(e).replace(token, "***") if token else str(e)
    res["finished"] = now()
    res["hinweis"] = "Nicht veröffentlicht. Der Container verfällt nach 24 h von selbst."
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    (OUT.parent / "upload_test").mkdir(exist_ok=True)
    (OUT.parent / "upload_test" / f"{handle}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k != "steps"}, ensure_ascii=False, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
