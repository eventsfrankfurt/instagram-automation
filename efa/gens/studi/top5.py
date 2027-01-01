"""069studentlife – Top-5-Liste im Papercut-Stil (Ersatz-Reel an ruhigen Tagen, Carl 01.01.2027, siehe efa/ersatz.py).

Gleiche Eingabe wie efa/top5.py (spots/…json), dazu optional: hook (roter Streifen), stempel, outro_bild {wort, streifen, stempel}, je Spot "sticker" (Text im
gelben Kreis) und "deko" (zwei Sticker). Hook mit großem Polaroid, Countdown 5 → 1; die drei Punkte erscheinen, wenn sie gesprochen werden.
"""
import html as H, pathlib
from .. import common
from . import engine as E

CHIP_Y, CHIP_H = 1195, 100


def spot_scene(g, i, e, s, d, voice_d):
    side = 1 if i % 2 == 0 else -1
    p = [f'<div class="scene" id="e{i}">']
    p.append(f'<div class="strip day" style="top:215px;left:{90 if side > 0 else 560}px;--r:{-3*side}deg;clip-path:{g.torn()};'
             f'{E.A("wipe", .35, s + .2, "cubic-bezier(.3,0,.2,1)")}">PLATZ <b>{e["rang"]}</b></div>')
    p.append(f'<div class="card" style="left:90px;top:345px;width:900px;height:650px;--r:{1.6*side}deg;clip-path:{g.torn(.8, 30)};{E.A("drop", .5, s)}">'
             f'<div class="ph" style="background-image:url({e["photo"]})"></div>'
             f'<div class="cr" style="{"left:28px" if side > 0 else "right:28px"}">{H.escape(e["credit"])}</div></div>')
    p.append(E.sticker(E.TAPES[i % 6], 120 if side > 0 else 700, 335, 240, -25 * side, s + .35, cls="mk"))
    p.append(f'<div class="price" style="top:270px;--r:{12*side}deg;left:{760 if side > 0 else 60}px;{E.A("slap", .4, s + .75)};'
             f'font-size:{60 if len(e["sticker"]) <= 4 else 40}px">{H.escape(e["sticker"])}</div>')
    size = min(64, int(800 / (.80 * len(e["name"]))))                # eine Zeile, auch bei langen Namen
    p.append(f'<div class="tbox" style="top:1015px;left:70px;right:70px"><div class="title" style="display:inline-block;white-space:nowrap;font-size:{size}px;--r:{-1.2*side}deg;'
             f'clip-path:{g.torn(1.5, 18)};{E.A("wipe", .4, s + .4, "cubic-bezier(.3,0,.2,1)")}">{H.escape(e["name"])}</div></div>')
    for k, (text, at) in enumerate(e["chips"]):
        t = s + max(.7 + .15 * k, common.VOFF + voice_d * at - .1)
        bg, fg = [("#fff", E.INK), (E.YEL, E.INK), (E.RED, "#fff")][k % 3]
        p.append(f'<div style="position:absolute;left:{80 + 24 * (k % 2)}px;top:{CHIP_Y + k * CHIP_H}px;background:{bg};color:{fg};font-family:M;font-weight:800;font-size:44px;'
                 f'padding:14px 30px;--r:{[-1, .8, -.6][k % 3]}deg;box-shadow:0 8px 14px rgba(0,0,0,.18);{E.A("slap", .3, t)}">{H.escape(text)}</div>')
    for k, nm in enumerate(e["deko"][:2]):
        p.append(E.sticker(nm, [60, 790][k], 1560, 230, [-12, 10][k], s + .55 + k * .18))
    p.append(f'<div class="out" style="{E.A("leave", .3, s + d - .3, "cubic-bezier(.6,0,.8,.3)")}"></div></div>')
    return "\n".join(p)


def render(data, order, photos, parts, files, out, cover=None):
    """→ out/reel.mp4; order/photos/parts/files in der Reihenfolge des Reels (Platz 5 → 1). Gibt die Länge zurück."""
    out = pathlib.Path(out); work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    scenes, total = common.timeline(files, hook_min=2.6, card_min=4.5, outro_min=3.6, outro_tail=1.2)
    g, ev = E.Gen(7), []
    for s, ps, (head, vs) in zip(order, photos, parts):
        n, pos, chips = len(head) + sum(len(v) + 2 for v in vs), len(head), []
        for v, said in zip(s["vorteile"], vs): chips.append((v["text"], pos / n)); pos += len(said) + 2      # Sprechtempo ≈ gleichmäßig
        ev.append(dict(rang=s["rang"], name=s["name"], photo=pathlib.Path(ps[0]).resolve().as_uri(), credit=s.get("foto_credit") or "", chips=chips,
                       sticker=s.get("sticker") or "TOP", deko=s.get("deko") or ["stern", "sunglasses"]))
    hero = pathlib.Path(cover).resolve().as_uri() if cover else ev[-1]["photo"]
    sp = dict(word="TOP 5", word_size=100, strip=(data.get("hook") or data["thema"]).upper(), strip_early=True, stamp=(data.get("stempel") or "FRANKFURT").upper(),
              days=[], active=[], events=[dict(photo=hero)], outro=data.get("outro_bild") or dict(wort="MERKEN", streifen="LISTE SPEICHERN!", stempel="ALLE INFOS: LINK IN BIO"))
    body = [E.hook_scene(g, sp, 0, scenes[0][2], False, E.H)]
    for i, e in enumerate(ev): body.append(spot_scene(g, i, e, scenes[i + 1][1], scenes[i + 1][2], common.dur(files[i + 1])))
    body.append(E.outro_scene(g, sp, scenes[-1][1], scenes[-1][2], False, E.H))
    (work / "reel.html").write_text(E.page("\n".join(body), E.H, scenes), encoding="utf8")
    sfx = [(.05, "paper_1", .9), (.6, "paper_2", .8), (scenes[0][2] - .3, "whoosh_1", .35)]
    for i, (_, s, d) in enumerate(scenes[1:-1]): sfx += [(s, "paper_1" if i % 2 else "paper_2", .9), (s + .75, "pop_1", .55), (s + d - .3, "whoosh_1", .35)]
    s = scenes[-1][1]; sfx += [(s + .05, "paper_1", .9), (s + .5, "paper_2", .8), (s + 1.6, "pop_1", .6)]
    common.finish(work / "reel.html", scenes, total, sorted(sfx), files, out, thumb_at=scenes[0][2] - .4)
    return total
