"""Veröffentlicht einen schon hochgeladenen, fertig verarbeiteten Reel-Container (media_publish).
Nur nach Freigabe aufrufen. Prüft: Token gehört zum Handle, Container-ID = letzter Upload-Test dieses Accounts, Status FINISHED.

Aufruf: python tools/ig_publish.py <handle> <container_id>
Ergebnis (ohne Token) in status/published/<handle>.json (Verlauf in history).
"""
import datetime, json, os, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import igapi

ROOT = igapi.ROOT


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def main():
    handle, cid = sys.argv[1], sys.argv[2].strip()
    acc = next(a for a in igapi.accounts() if a["handle"] == handle)
    token = os.environ.get(acc["token_env"], "")
    last = json.loads((ROOT / "status" / "upload_test" / f"{handle}.json").read_text(encoding="utf8"))
    out = ROOT / "status" / "published" / f"{handle}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    hist = json.loads(out.read_text(encoding="utf8")).get("history", []) if out.exists() else []
    res = {"account": handle, "container_id": cid, "file": last.get("file"), "at": now()}
    try:
        if not token:
            raise RuntimeError(f"Secret {acc['token_env']} ist leer")
        if last.get("container_id") != cid or not last.get("ok"):
            raise RuntimeError("Container-ID passt nicht zum letzten erfolgreichen Upload dieses Accounts")
        if any(h.get("container_id") == cid and h.get("ok") for h in hist):
            raise RuntimeError("Dieser Container wurde schon veröffentlicht")
        prof = igapi.call(token, acc["user_id"], fields="username")
        if prof.get("username") != handle:
            raise RuntimeError(f"Token gehört zu {prof.get('username')}, nicht zu {handle}")
        st = igapi.call(token, cid, fields="status_code")
        if st.get("status_code") != "FINISHED":
            raise RuntimeError(f"Container nicht bereit: {st.get('status_code')}")
        pub = igapi.call(token, f"{acc['user_id']}/media_publish", method="POST", creation_id=cid)
        res["media_id"] = pub["id"]
        res["permalink"] = igapi.call(token, pub["id"], fields="permalink").get("permalink")
        res["ok"] = True
    except igapi.ApiError as e:
        res["ok"] = False; res["error"] = {"code": e.code, "body": e.body}
    except Exception as e:
        res["ok"] = False; res["error"] = str(e).replace(token, "***") if token else str(e)
    out.write_text(json.dumps({**res, "history": hist + [res]}, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
