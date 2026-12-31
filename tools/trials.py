"""Trial-Versionen der geposteten Reels bauen und veröffentlichen (Workflow „Trial Reels“, Carl 30.12.2026).

Fällig ist ein Post-Ordner, wenn
  - der Account account.json → "trials" (Anzahl Versionen) hat und trial_kit.tar im Ordner liegt (efa/trial.py),
  - das NORMALE Reel schon gepostet ist (posted.json, höchstens MAX_AGE_H alt) – es soll für Instagram das Original sein,
  - der Zeitraum noch läuft und es nicht zu spät am Tag ist (LATEST),
  - trial_<version>.json fehlt oder der Versuch vor dem Veröffentlichen gescheitert ist (höchstens MAX_TRIES).
Notbremse: Kommt eine Version als normales Reel heraus (im_feed_geteilt: true), werden keine weiteren Trials gepostet,
bis in dieser trial_<n>.json "geprueft": true steht.

  python tools/trials.py pending [--ordner DIR]                        fällige Versionen als JSON (für die Workflow-Matrix)
  python tools/trials.py run --ordner DIR --version N --out DIR [--test]   bauen und posten (--test: nur bauen)
  … --extra 3,4   weitere Versionen von Hand nachlegen (Carl, 30.12.2026): zählt nicht gegen "trials", gilt auch nach LATEST. Alles andere
                  bleibt: normales Reel gepostet, Zeitraum läuft noch, nichts doppelt, Notbremse.
"""
import argparse, datetime as dt, json, os, pathlib, sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from efa import config as C, trial

TZ = ZoneInfo("Europe/Berlin")
MAX_AGE_H, MAX_TRIES = 20, 3
LATEST = {"heute": 17}   # Uhrzeit Berlin, ab der nichts mehr gepostet wird; sonst 22 Uhr


def _json(p):
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else {}


def folders():
    for acc in C.accounts():
        n = int(_json(C.ACCOUNTS / acc / "account.json").get("trials") or 0)
        for f in sorted((C.ACCOUNTS / acc / "posts").glob(f"*/*/{trial.KIT}")) if n else []:
            yield acc, n, f.parent


def stopped():
    """Trials, die als normales Reel herausgekommen sind und noch niemand geprüft hat."""
    return [str(t.relative_to(ROOT)) for t in C.ACCOUNTS.glob("*/posts/*/*/trial_[0-9].json")
            if _json(t).get("im_feed_geteilt") is True and not _json(t).get("geprueft")]


def due(folder, n, now, extra=None):
    local, plan = now.astimezone(TZ), _json(folder / "plan.json")
    at = (_json(folder / "posted.json").get("reel") or {}).get("at")
    if not at or plan.get("end", "") < local.date().isoformat() or (not extra and local.hour >= LATEST.get(plan["format"], 22)):
        return []
    if now - dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%S%z") > dt.timedelta(hours=MAX_AGE_H):
        return []
    out = []
    for v in extra or range(1, n + 1):
        r = _json(folder / f"trial_{v}.json")
        if not r or (not r.get("publish_versucht") and r.get("versuche", 1) < MAX_TRIES):
            out.append(v)
    return out


def pending(only=None, extra=None):
    now, res = dt.datetime.now(dt.timezone.utc), []
    if stopped() and (extra or not only):
        print("GESTOPPT – als normales Reel erschienen, bitte prüfen:", stopped(), file=sys.stderr); return []
    for acc, n, f in folders():
        rel = str(f.relative_to(ROOT))
        if only and rel != only.strip("/"): continue
        res += [{"account": acc, "ordner": rel, "version": v} for v in (due(f, n, now, extra) if extra or not only else range(1, n + 1))]
    return res


def run(ordner, version, out, test, extra=None):
    folder = (ROOT / ordner).resolve(); acc = folder.relative_to(C.ACCOUNTS).parts[0]
    C.load(acc, need_assets=None)
    if test:
        print(json.dumps(trial.variant(folder, version, out))); return 0
    import igapi, ig_trial
    from efa import instagram
    a = next(x for x in igapi.accounts() if x["handle"] == acc); token = os.environ.get(a["token_env"], "").strip()
    dst = folder / f"trial_{version}.json"; old = _json(dst)
    if version not in due(folder, version, dt.datetime.now(dt.timezone.utc), extra) or stopped():
        print("Nicht (mehr) fällig – nichts gepostet."); return 0
    res = {"at": ig_trial.now(), "versuche": old.get("versuche", 0) + 1, "published": False}
    try:
        ig_trial.check(a, token)
        res.update(trial.variant(folder, version, out))
        video = instagram.with_cover(out).read_bytes()
        cap = (pathlib.Path(out) / "caption_reel.txt").read_text(encoding="utf8")
        if (dup := instagram.online(cap)):      # schon veröffentlicht, nur das Ergebnis fehlt hier → nie zweimal
            res.update(publish_versucht=True, media_id=dup["id"]); raise RuntimeError("Trial mit dieser Caption ist schon online")
        ig_trial.post(a, token, video, cap, f"{folder.parent.name}-{folder.name}-{version}", res)
    except (Exception, SystemExit) as e:
        res["error"] = f"{type(e).__name__}: {e}".replace(token or "\0", "***")
    dst.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if res.get("im_feed_geteilt") is True:
        print("::error::Als normales Reel erschienen – weitere Trials sind gestoppt."); return 1
    return 0 if res["published"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["pending", "run"]); ap.add_argument("--ordner")
    ap.add_argument("--version", type=int); ap.add_argument("--out"); ap.add_argument("--test", action="store_true"); ap.add_argument("--extra", default="")
    a = ap.parse_args(); extra = [int(x) for x in a.extra.split(",") if x.strip()]
    if extra and not a.ordner: ap.error("--extra nur zusammen mit --ordner")
    if a.cmd == "pending": print(json.dumps(pending(a.ordner, extra)))
    else: sys.exit(run(a.ordner, a.version, a.out, a.test, extra))
