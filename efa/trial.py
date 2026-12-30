"""Trial-Versionen (Carl, 30.12.2026): aus jedem geposteten Reel weitere Versionen mit denselben Events in anderer Reihenfolge.
Sie gehen als Trial Reels nur an Nicht-Follower; das normale Reel bleibt unverändert.

pack():    beim Ablegen (efa.run archive, efa.top5 --archive) → trial_kit.tar im Post-Ordner: Sprachschnipsel, Fotos, Zeilen.
           Kein .zip, weil Autopost das erste *.zip im Ordner als Reel nimmt.
variant(): baut aus Post-Ordner + Kit die Version 1, 2 …: anderes erstes Event, andere Reihenfolge, anderes Titelbild,
           Caption-Zeilen passend umsortiert. Als 3D-Kamerafahrt wie das normale Reel (account.json → map3d_formats).
           Stimme und Fakten sind dieselben – kein neuer Text, kein neuer TTS-Aufruf.
Ein/aus: account.json → "trials": Anzahl Versionen je Reel (0 = aus).

  python3 -m efa.trial --account events.frankfurt --folder accounts/…/posts/heute/2026-12-31 --version 1 --out DIR
"""
import argparse, asyncio, json, pathlib, re, subprocess, tarfile, tempfile
from . import config as C, tags

KIT = "trial_kit.tar"
MAX_SIDE = 2000


def pack(out, dst):
    """Kit neben dem fertigen Post ablegen. Fehler hier dürfen den normalen Post nie aufhalten."""
    try:
        if not int(C.ACCOUNT_CFG.get("trials") or 0):
            return None
        return _pack(pathlib.Path(out), pathlib.Path(dst))
    except Exception as e:
        print(f"WARNUNG: kein Trial-Kit ({type(e).__name__}: {e}) – der normale Post ist davon nicht betroffen")
        return None


def _pack(out, dst):
    from PIL import Image
    from .cover import _sha
    p = json.loads((out / "plan.json").read_text(encoding="utf8"))
    if p.get("style") not in ("kurz", "top5"):
        print("Kein Trial-Kit: nur für Kurz-Reels und Top-5-Listen"); return None
    lines = (out / "lines.txt").read_text(encoding="utf8").splitlines()
    if p["style"] == "top5":           # Reihenfolge im Reel: Platz 5 → 1; je Spot 1–2 Fotos, in out/img/<rang>_<k>.jpg
        photos = [sorted((out / "img").glob(f"{r}_*.jpg")) for r in (5, 4, 3, 2, 1)]
    else:
        photos = [[next(f for f in (pathlib.Path(e["photo"]), out / "img" / pathlib.Path(e["photo"]).name) if f.exists())] for e in p["events"]]
    voice = [out / "voice" / f"l{i + 1}.wav" for i in range(len(lines))]
    if len(lines) != len(photos) + 2 or not all(photos) or not all(v.exists() for v in voice):
        raise ValueError(f"{len(lines)} Zeilen, {len(photos)} Events, Fotos/Stimme unvollständig")
    kit = dict(lines=lines, fotos=[], cover=None)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for i, ps in enumerate(photos):
            names = []
            for k, f in enumerate(ps):
                if _sha(f) == (p.get("cover") or {}).get("photo_sha"): kit["cover"] = [i, k]
                with Image.open(f) as im:
                    im = im.convert("RGB"); im.thumbnail((MAX_SIDE, MAX_SIDE)); im.save(tmp / f"foto{i}_{k}.jpg", quality=90)
                names.append(f"foto{i}_{k}.jpg")
            kit["fotos"].append(names)
        for i, v in enumerate(voice):
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(v), "-c:a", "flac", str(tmp / f"l{i + 1}.flac")], check=True)
        (tmp / "kit.json").write_text(json.dumps(kit, ensure_ascii=False, indent=1), encoding="utf8")
        with tarfile.open(dst / KIT, "w") as t:
            for f in sorted(tmp.iterdir()): t.add(f, f.name)
    print(f"Trial-Kit: {(dst / KIT).stat().st_size / 1e6:.1f} MB")
    return dst / KIT


def _apart(o, ids, before=None):
    """Nie zweimal dieselbe Adresse hintereinander (Carl, 30.12.2026)."""
    if not ids: return o
    from .map3d import flug      # erst hier: tools/trials.py pending läuft auf GitHub ohne numpy
    return [o[k] for k in flug.spread([ids[i] for i in o], None if before is None else ids[before])]


def order(n, version, score=None, cover=None, ids=None):
    """Neue Reihenfolge (Indizes). Vorne steht je Version ein anderes starkes Event, nie das erste des normalen Reels und
    möglichst nicht das vom normalen Titelbild; der Rest läuft rückwärts (Version 1, 3 …) bzw. verschränkt (2, 4 …)."""
    leads = sorted((i for i in range(1, n) if i != cover), key=lambda i: -(score[i] if score else 0))
    leads += [cover] if cover else []
    lead = leads[(version - 1) % len(leads)]
    rest = [i for i in range(n) if i != lead]
    rest = rest[::-1] if version % 2 else rest[1::2] + rest[0::2]
    return [lead] + _apart(rest, ids, lead)


def order_top5(version, ids=None):
    """Plätze behalten ihre Nummer: Version 1 von Platz 1 bis 5, Version 2 startet mit Platz 3 (3, 5, 4, 2, 1)."""
    o = [4, 3, 2, 1, 0] if version % 2 else [2, 0, 1, 3, 4]
    return _apart(o, ids)


def cover_choice(orders, fotos, normal, hand=()):
    """Titelbild je Version: erstes Foto in Reel-Reihenfolge, das weder normales Titelbild noch das einer früheren Version ist.
    hand = von Hand gewählte Titelbilder der ersten Versionen (kit.json "titelbild")."""
    out = [tuple(h) for h in hand][:len(orders)]; used = {tuple(h) for h in hand} | ({tuple(normal)} if normal else set())
    for o in orders[len(out):]:
        free = [(i, k) for i in o for k in range(len(fotos[i])) if (i, k) not in used]
        pick = free[0] if free else (o[0], 0)
        used.add(pick); out.append(pick)
    return out


def recaption(text, o, style):
    """Event-Zeilen (bzw. Top-5-Blöcke) der fertigen, geprüften Caption umsortieren; alles andere bleibt."""
    parts = text.split("\n\n")
    if style == "top5":
        at = [i for i, b in enumerate(parts) if re.match(r"#[1-5] ", b)]
        if len(at) != len(o): raise ValueError("Caption passt nicht zu den Spots")
        blocks = [parts[at[i]] for i in o]
        for a, b in zip(at, blocks): parts[a] = b
    else:
        at = [i for i, b in enumerate(parts) if len(b.splitlines()) == len(o)]
        if len(at) != 1: raise ValueError("Caption passt nicht zu den Events")
        rows = parts[at[0]].splitlines(); parts[at[0]] = "\n".join(rows[i] for i in o)
    return "\n\n".join(parts)


def variant(folder, version, out):
    """Version bauen → out/reel.mp4, thumb_reel.png, caption_reel.txt. Gibt Infos zurück."""
    from PIL import Image
    from . import cover, reel
    from .map3d import flug
    from .gens.common import add_music, ig_export
    folder, out = pathlib.Path(folder).resolve(), pathlib.Path(out).resolve(); work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    p = json.loads((folder / "plan.json").read_text(encoding="utf8")); C.check_plan(p)
    with tarfile.open(folder / KIT) as t:
        t.extractall(work / "kit", filter="data")
    kit = json.loads((work / "kit" / "kit.json").read_text(encoding="utf8")); n = len(kit["fotos"])
    top5 = p["style"] == "top5"
    normal = kit.get("cover")
    if top5:
        from . import top5 as T
        data = json.loads((folder / "spots.json").read_text(encoding="utf8")); spots = sorted(data["spots"], key=lambda x: -x["rang"])
        for s in spots: s["geo"] = next((e.get("geo") for e in p["events"] if e["id"] == f"spot{s['rang']}"), None)
        orders = [order_top5(v, T.place_ids(spots)) for v in range(1, version + 1)]
    else:
        ids = flug.place_ids(p["events"])
        orders = [order(n, v, [e["score"] for e in p["events"]], normal[0] if normal else None, ids) for v in range(1, version + 1)]
    o = orders[-1]; ci, ck = cover_choice(orders, kit["fotos"], normal, kit.get("titelbild") or [])[version - 1]      # kit.json "titelbild": [[Event, Foto], …] = von Hand gewählt
    voice = [work / "kit" / f"l{i}.flac" for i in [1] + [x + 2 for x in o] + [n + 2]]
    photo = lambda i, k=0: work / "kit" / kit["fotos"][i][k]
    if top5:
        _, parts = T.lines_for(data)
        total = T.render(data, [spots[i] for i in o], [[photo(i, k) for k in range(len(kit["fotos"][i]))] for i in o],
                         [parts[i] for i in o], voice, out, work)
        credit = ""
    else:
        from . import short
        events = [dict(p["events"][i], photo=str(photo(i))) for i in o]
        args, info = (events, voice, out / "reel.mp4", work, p["format"], p["intro_pill"], p["start"]), None
        if p["format"] in (C.ACCOUNT_CFG.get("map3d_formats") or []):      # 3D-Kamerafahrt wie das normale Reel (Carl, 30.12.2026); klappt sie nicht, Kurz-Reel
            try:
                from .map3d import reel3d
                info = reel3d.render(*args)
            except (Exception, SystemExit) as e:
                print(f"WARNUNG: 3D-Trial fehlgeschlagen ({e!r}) – normales Kurz-Reel")
        info = info or short.render(*args); total = info["TOTAL"]
        add_music(out / "reel.mp4", info.get("drop", 0.0))
        ig_export(out / "reel.mp4", out / "reel.mp4")
        credit = p["events"][ci].get("credit") or p["events"][ci].get("venue") or ""
    with Image.open(photo(ci, ck)) as im: aspect = im.width / im.height
    ph = dict(path=photo(ci, ck), aspect=aspect, credit=credit)
    page = (cover.html_top5 if top5 else cover.html)(C.ACCOUNT, p, ph)
    asyncio.run(cover._shot(page, out / "thumb_reel.png"))
    cap = tags.strip(recaption((folder / "caption_reel.txt").read_text(encoding="utf8"), o, p["style"]), tags.of_plan(p))      # Künstler nur im normalen Reel erwähnen
    (out / "caption_reel.txt").write_text(cap, encoding="utf8")
    got = reel.dur(out / "reel.mp4")
    if abs(got - total) > 1 or not 7 <= got <= 90:
        raise ValueError(f"Länge {got:.1f} s statt {total:.1f} s")
    return dict(version=version, reihenfolge=[i + 1 for i in o], laenge=round(got, 1), titelbild=ci + 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--account", required=True); ap.add_argument("--folder", required=True)
    ap.add_argument("--version", type=int, default=1); ap.add_argument("--out", required=True)
    a = ap.parse_args(); C.load(a.account, need_assets=None)
    print(json.dumps(variant(a.folder, a.version, a.out)))
