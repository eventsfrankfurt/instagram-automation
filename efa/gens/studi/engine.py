"""069studentlife – Papercut-Szenen (Hook, Event-Karten, Outro). Wird von efa/gens/studi/__init__.py mit plan.json befüllt.
Sticker: st/ und lib/ (aus Carls Bögen, ohne Sachsenhausen-Schild und Markenartikel)."""
import json, os, pathlib, random, sys

W, H = 1080, 1920
INK, CREAM, RED, YEL = "#1C1C1E", "#F7F0E7", "#D7261E", "#F4E04D"
TAPES = ["tape_beige", "tape_gelb", "tape_kariert", "tape_rot", "tape_blau", "tape_rosa"]
BASE = os.path.dirname(os.path.abspath(__file__))

def src(name):
    return f"st/{name}.png" if os.path.exists(os.path.join(BASE, f"st/{name}.png")) else f"lib/{name}.png"

class Gen:
    def __init__(self, seed=7): self.r = random.Random(seed)
    def torn(self, amp=1.2, n=26):
        r = self.r; pts = []
        for k in range(n + 1): pts.append((k / n * 100, r.uniform(0, amp)))
        for k in range(n + 1): pts.append((100 - r.uniform(0, amp * .7), k / n * 100))
        for k in range(n + 1): pts.append((100 - k / n * 100, 100 - r.uniform(0, amp)))
        for k in range(n + 1): pts.append((r.uniform(0, amp * .7), 100 - k / n * 100))
        return "polygon(" + ",".join(f"{x:.2f}% {y:.2f}%" for x, y in pts) + ")"

def A(name, dur, delay, ease="cubic-bezier(.2,1.4,.4,1)", static=False):
    return "" if static else f"animation:{name} {dur}s {ease} {delay:.3f}s both"

def ransom(g, text, delay, size, seed, static):
    r = random.Random(seed)
    cols = [("#fff", INK), (INK, "#fff"), (RED, "#fff"), (YEL, INK), ("#fff", INK)]
    out = []
    for k, ch in enumerate(text):
        if ch == " ": out.append('<span style="display:inline-block;width:.3em"></span>'); continue
        bg, fg = cols[(k + seed) % len(cols)]
        out.append(f'<span class="lt" style="--r:{r.uniform(-7,7):.1f}deg;--y:{r.uniform(-8,8):.0f}px;background:{bg};color:{fg};font-size:{size}px;'
                   f'clip-path:{g.torn(2.5, 6)};{A("slap", .35, delay + k * .045, static=static)}">{ch}</span>')
    return "".join(out)

def sticker(name, x, y, size, rot, delay, cls="st", static=False, ymax=H):
    anim = "" if static else f'{A("pop", .45, delay)},float 2.4s ease-in-out {delay + .45:.3f}s infinite alternate'
    return (f'<img class="{cls}" src="{src(name)}" style="left:{x}px;top:{y}px;max-width:{size}px;max-height:{min(size, ymax - 40 - y)}px;--r:{rot}deg;{anim}">')

def marks(x, y, rot, delay, static, s=1, name="marker_striche"):
    return sticker(name, x, y, int(80 * s), rot, delay, cls="mk", static=static)

def confetti(x0, y0, x1, y1, n, delay, seed, static):
    r = random.Random(seed)
    return "".join(sticker(f"konfetti{r.randrange(22):02d}", r.randint(x0, x1), r.randint(y0, y1), r.randint(34, 62), r.randint(-60, 60),
                           delay + k * .025, cls="mk", static=static) for k in range(n))

def daystrip(days, active, x, y, delay, static, cell=96):
    out = [f'<div class="days" style="left:{x}px;top:{y}px">']
    for k, d in enumerate(days):
        on = d in active
        out.append(f'<span class="day {"on" if on else ""}" style="width:{cell}px;--r:{(-3 if k % 2 else 2)}deg;{A("slap", .3, delay + k * .05, static=static)}">{d}</span>')
    return "".join(out) + "</div>"

def polaroid(photo, x, y, w, rot, delay, static, tape="tape_beige", h=None):
    return (f'<div class="pol" style="left:{x}px;top:{y}px;width:{w}px;height:{h or int(w*.95)}px;--r:{rot}deg;{A("drop", .5, delay, static=static)}">'
            f'<div class="ph" style="background-image:url({photo})"></div></div>'
            + sticker(tape, x + w // 2 - 110, y - 30, 220, -6, delay + .3, cls="mk", static=static))

# ---------- Szenen (für Reel und Karussell gemeinsam) ----------
def hook_scene(g, sp, s0, dur, static, Hh, slide=False):
    if not slide:
        return hook_big(g, sp, s0, dur, static, Hh)
    sh = -300  # Karussell (pausiert): alte Anordnung
    p = [f'<div class="scene" id="hook">']
    deco = [("laptop", 50, 60, 240, -10), ("partyhut", 850, 50, 170, 12)]
    for k, (nm, x, y, sz, rot) in enumerate(deco):
        p.append(sticker(nm, x, y, sz, rot, s0 + .9 + k * .12, static=static, ymax=Hh))
    p.append(f'<div class="hookt" style="top:{720+sh}px">{ransom(g, sp["word"], s0 + .05, sp.get("word_size", 80), 1, static)}</div>')
    p.append(f'<div class="strip red" style="top:{900+sh+sp.get("strip_dy",0)}px;left:150px;--r:-3deg;clip-path:{g.torn()};{A("wipe", .4, s0 + .6, "cubic-bezier(.3,0,.2,1)", static)}">{sp["strip"]}</div>')
    p.append(daystrip(sp["days"], sp["active"], (W - len(sp["days"]) * 112) // 2 + 8, 1050 + sh, s0 + .85, static))
    p.append(f'<div class="stamp" style="top:{1185+sh}px;left:{sp.get("stamp_x",300)}px;{A("slap", .35, s0 + 1.0, static=static)}">{sp["stamp"]}</div>')
    top = sp["events"][sp.get("cover_event", 0)]
    p.append(polaroid(top["photo"], 380, 1035, 310, -4, s0 + 1.2, static, "tape_gelb"))
    p.append(sticker("pfeil", 760, 1150, 200, -8, s0, cls="mk", static=static))
    p.append(f'<div class="swipe">swipe</div>')
    p.append("</div>")
    return "\n".join(p)

def hook_big(g, sp, s0, dur, static, Hh):
    """Reel-Hook/Titelbild: großes Polaroid (Foto 974 x 1106 ≈ 52 % der Fläche), Titel und Streifen an dessen Unterkante."""
    top = sp["events"][sp.get("cover_event", 0)]
    p = [f'<div class="scene" id="hook">']
    p.append(polaroid(top["photo"], 40, 175, 1010, -1.8, s0 + .05, static, "tape_gelb", h=1180))
    p.append(f'<div class="stamp" style="top:250px;left:80px;--r:-6deg;transform:rotate(-6deg);{A("slap", .35, s0 + 1.0, static=static)}">{sp["stamp"]}</div>')
    p.append(sticker("partyhut", 880, 120, 170, 14, s0 + 1.2, static=static, ymax=Hh))
    big = sp.get("word_size", 80) + (14 if len(sp["word"]) <= 7 else 0)
    p.append(f'<div class="hookt" style="top:1245px">{ransom(g, sp["word"], s0 + .25, big, 1, static)}</div>')
    # Hook: der rote Streifen trägt den Aufhänger und ist nach 0,1 s da (zuerst lesbar), Wort und Foto folgen
    st_size = 66 if len(sp["strip"]) <= 18 else (54 if len(sp["strip"]) <= 23 else 46)
    st_t = s0 + (.08 if sp.get("strip_early") else .7)
    p.append(f'<div class="strip red" style="top:1390px;left:50%;--r:-3deg;transform:translateX(-50%) rotate(-3deg);font-size:{st_size}px;clip-path:{g.torn()};{A("wipe", .35, st_t, "cubic-bezier(.3,0,.2,1)", static)}">{sp["strip"]}</div>')
    if sp["days"]:
        p.append(daystrip(sp["days"], sp["active"], (W - len(sp["days"]) * 112) // 2 + 8, 1525, s0 + .9, static))
    p.append(sticker("cup", 40, 1620, 160, -14, s0 + 1.3, static=static))
    p.append(sticker("books", 860, 1630, 180, 8, s0 + 1.4, static=static))
    p.append(confetti(260, 1740, 820, 1850, 8, s0 + 1.5, 1, static))
    p.append(f'<div class="out" style="{A("leave", .3, s0 + dur - .3, "cubic-bezier(.6,0,.8,.3)", static)}"></div>')
    p.append("</div>")
    return "\n".join(p)

def card_scene(g, sp, i, e, s, dur, static, Hh, slide=False):
    side = 1 if i % 2 == 0 else -1; rot = 2.2 * side
    dy = -150 if slide else 0
    n = len(sp["events"])
    p = [f'<div class="scene" id="e{i}">']
    p.append(f'<div class="count" style="top:{20 if slide else 130}px;{A("fade", .3, s + .1, "ease", static)}">{i+1}/{n}</div>')
    p.append(f'<div class="strip day" style="top:{250+dy}px;left:{90 if side>0 else 330}px;--r:{-3*side}deg;clip-path:{g.torn()};{A("wipe", .35, s + .25, "cubic-bezier(.3,0,.2,1)", static)}">'
             f'{e["day"]} <b>{e["time"]}</b></div>')
    cw, ch = (860, 680) if not slide else (800, 560)
    cx = (W - cw) // 2
    p.append(f'<div class="card" style="left:{cx}px;top:{400+dy}px;width:{cw}px;height:{ch}px;--r:{rot}deg;clip-path:{g.torn(.8, 30)};{A("drop", .5, s, static=static)}">'
             f'<div class="ph" style="background-image:url({e["photo"]})"></div><div class="cr" style="{"left:28px" if side>0 else "right:28px"}">{e["credit"]}</div></div>')
    p.append(sticker(TAPES[i % 6], (150 if side > 0 else 650), 395 + dy, 250, -25 * side, s + .35, cls="mk", static=static))
    p.append(sticker(TAPES[(i + 2) % 6], (690 if side > 0 else 120), 400 + dy + ch - 80, 250, -25 * side, s + .4, cls="mk", static=static))
    p.append(f'<div class="price" style="top:{330+dy}px;--r:{12*side}deg;left:{770 if side>0 else 60}px;{A("slap", .4, s + .75, static=static)};font-size:{50 if len(e["price"]) <= 6 else 40}px">{e["price"]}</div>')
    p.append(marks(900 if side > 0 else 230, 300 + dy, 20 * side, s + .9, static, .9))
    ty = 1125 + dy + (ch - 680)
    p.append(f'<div class="tbox" style="top:{ty}px"><div class="title" style="--r:{-1.5*side}deg;clip-path:{g.torn(1.5, 18)};{A("wipe", .4, s + .45, "cubic-bezier(.3,0,.2,1)", static)}">{e["title"]}</div>'
             f'<div class="sub" style="{A("fade", .35, s + .7, "ease", static)}">{e["sub"]}</div></div>')
    spots = [[(50, 1560, 270, -14), (760, 1540, 250, 12)], [(60, 1560, 260, 10), (770, 1530, 250, -12)]][i % 2]
    if slide: spots = [(880, 1165, 150, -10 * side)]
    for k, nm in enumerate(e["stickers"][:len(spots)]):
        x, y, sz, r = spots[k]
        p.append(sticker(nm, x, y, sz, r, s + .55 + k * .18, static=static, ymax=Hh))
    if not static: p.append(f'<div class="out" style="{A("leave", .3, s + dur - .3, "cubic-bezier(.6,0,.8,.3)")}"></div>')
    p.append("</div>")
    return "\n".join(p)

def outro_scene(g, sp, s, dur, static, Hh, slide=False):
    dy = -230 if slide else 0
    t = sp.get("outro") or dict(wort="WELCHES", streifen="NIMMST DU MIT?", stempel="TICKETS: LINK IN BIO")
    o = [f'<div class="scene" id="outro">']
    o.append(f'<div class="hookt" style="top:{300+dy}px">{ransom(g, t["wort"], s + .05, 100, 3, static)}</div>')
    o.append(f'<div class="strip red" style="top:{470+dy}px;left:120px;--r:-2deg;clip-path:{g.torn()};{A("wipe", .4, s + .5, "cubic-bezier(.3,0,.2,1)", static)}">{t["streifen"]}</div>')
    o.append(f'<div class="hint" style="top:{640+dy}px;{A("fade", .4, s + .9, "ease", static)}">Schreib’s in die Kommentare</div>')
    o.append(f'<img class="logo" src="logo069.png" style="top:{780+dy}px;{A("drop", .6, s + 1.1, static=static)}">')
    o.append(f'<div class="stamp" style="top:{1330+dy}px;left:250px;{A("slap", .35, s + 1.6, static=static)}">{t["stempel"]}</div>')
    o.append(f'<div class="handle" style="top:{1450+dy}px;{A("fade", .4, s + 1.9, "ease", static)}">@069studentlife</div>')
    if slide:
        deco = [("eintritt", 40, 1190, 180, -10), ("schlange_rot", 890, 1150, 130, 8)]
    else:
        deco = [("eintritt", 50, 1500, 280, -10), ("schlange_rot", 860, 1440, 230, 8), ("herz", 470, 1590, 130, -6)]
        o.append(confetti(60, 60, 1000, 240, 16, s + 1.2, 5, static))
    for k, (nm, x, y, sz, r) in enumerate(deco):
        o.append(sticker(nm, x, y, sz, r, s + 1.4 + k * .12, static=static, ymax=Hh))
    o.append(marks(140, 830 + dy, -30, s + 1.5, static)); o.append(marks(860, 1140 + dy, 150, s + 1.7, static))
    o.append("</div>")
    return "\n".join(o)

NOISE = ("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
         "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/>"
         "<feColorMatrix values='0 0 0 0 .35  0 0 0 0 .3  0 0 0 0 .25  0 0 0 .22 0'/></filter>"
         "<rect width='300' height='300' filter='url(%23n)'/></svg>")

def css(Hh):
    return f"""
@font-face{{font-family:U;src:url(fonts/unbounded-latin-900-normal.woff2);font-weight:900}}
@font-face{{font-family:U;src:url(fonts/unbounded-latin-800-normal.woff2);font-weight:800}}
@font-face{{font-family:M;src:url(fonts/manrope-latin-800-normal.woff2);font-weight:800}}
@font-face{{font-family:M;src:url(fonts/manrope-latin-700-normal.woff2);font-weight:700}}
@font-face{{font-family:K;src:url(fonts/permanent-marker-latin-400-normal.woff2)}}
*{{box-sizing:border-box;margin:0}}
html,body{{width:{W}px;height:{Hh}px;overflow:hidden}}
body{{background:url("{NOISE}"),{CREAM};font-family:M,sans-serif;color:{INK}}}
.scene{{position:absolute;inset:0;display:none}}
.st{{position:absolute;transform:rotate(var(--r));filter:drop-shadow(5px 0 0 #fff) drop-shadow(-5px 0 0 #fff) drop-shadow(0 5px 0 #fff) drop-shadow(0 -5px 0 #fff) drop-shadow(0 12px 14px rgba(0,0,0,.28))}}
.mk{{position:absolute;transform:rotate(var(--r));filter:drop-shadow(0 6px 8px rgba(0,0,0,.18))}}
.hookt{{position:absolute;left:0;right:0;text-align:center;white-space:nowrap}}
.lt{{display:inline-block;font-family:U;font-weight:900;padding:10px 9px 6px;margin:0 2px;line-height:1;transform:translateY(var(--y)) rotate(var(--r));box-shadow:0 8px 14px rgba(0,0,0,.2)}}
.strip{{position:absolute;font-family:U;font-weight:900;font-size:66px;padding:22px 34px 18px;transform:rotate(var(--r));transform-origin:left center;filter:drop-shadow(0 8px 10px rgba(0,0,0,.2));white-space:nowrap;-webkit-mask-image:linear-gradient(#000,#000);-webkit-mask-repeat:no-repeat;-webkit-mask-size:100% 100%}}
.strip.red{{background:{RED};color:#fff}}
.strip.day{{background:{INK};color:#fff;font-size:54px}} .strip.day b{{color:{YEL}}}
.days{{position:absolute;display:flex;gap:16px}}
.day{{display:inline-block;text-align:center;font-family:U;font-weight:900;font-size:34px;padding:16px 0 12px;background:#fff;color:#b9b2a5;transform:rotate(var(--r));box-shadow:0 6px 10px rgba(0,0,0,.15)}}
.day.on{{background:{YEL};color:{INK}}}
.stamp{{position:absolute;font-family:U;font-weight:800;font-size:40px;border:6px solid {INK};padding:14px 24px 10px;background:#fff;transform:rotate(-4deg);--r:-4deg}}
.hint{{position:absolute;left:0;right:0;text-align:center;font-family:K;font-size:62px}}
.count{{position:absolute;left:70px;font-family:K;font-size:64px}}
.card{{position:absolute;background:#fff;padding:24px 24px 64px;transform:rotate(var(--r))}}
.pol{{position:absolute;background:#fff;padding:18px 18px 56px;transform:rotate(var(--r));box-shadow:0 14px 22px rgba(0,0,0,.25)}}
.ph{{width:100%;height:100%;background-size:cover;background-position:center}}
.cr{{position:absolute;bottom:18px;font-size:24px;font-weight:700;color:#8a8478}}
.price{{position:absolute;width:250px;height:250px;border-radius:50%;background:{YEL};display:grid;place-items:center;text-align:center;font-family:U;font-weight:900;font-size:50px;line-height:1;transform:rotate(var(--r));box-shadow:0 0 0 8px #fff,0 14px 20px rgba(0,0,0,.28)}}
.tbox{{position:absolute;left:80px;right:80px}}
.title{{position:relative;background:#fff;font-family:U;font-weight:900;font-size:74px;line-height:1.05;padding:28px 36px 24px;transform:rotate(var(--r));transform-origin:left center;filter:drop-shadow(0 10px 12px rgba(0,0,0,.2));-webkit-mask-image:linear-gradient(#000,#000);-webkit-mask-repeat:no-repeat;-webkit-mask-size:100% 100%}}
.sub{{position:relative;margin:26px 30px 0;font-size:44px;font-weight:800}}
.logo{{position:absolute;left:115px;width:850px;--r:0deg}}
.handle{{position:absolute;left:0;right:0;text-align:center;font-size:40px;font-weight:800}}
.swipe{{position:absolute;right:90px;top:1215px;font-family:K;font-size:56px;transform:rotate(-6deg)}}
.out{{position:absolute;inset:0;background:{CREAM};clip-path:polygon(0 0,0 0,0 100%,0 100%);opacity:0}}
@keyframes slap{{0%{{opacity:0;transform:translateY(var(--y,0)) rotate(calc(var(--r,0deg) - 14deg)) scale(2.2)}}60%{{opacity:1}}100%{{opacity:1;transform:translateY(var(--y,0)) rotate(var(--r,0deg)) scale(1)}}}}
@keyframes pop{{0%{{opacity:0;transform:rotate(calc(var(--r) - 20deg)) scale(.2)}}100%{{opacity:1;transform:rotate(var(--r)) scale(1)}}}}
@keyframes float{{0%{{transform:rotate(var(--r)) translateY(0)}}100%{{transform:rotate(calc(var(--r) + 4deg)) translateY(-10px)}}}}
@keyframes drop{{0%{{opacity:0;transform:rotate(calc(var(--r) + 9deg)) scale(1.35) translateY(-120px)}}100%{{opacity:1;transform:rotate(var(--r)) scale(1)}}}}
@keyframes wipe{{0%{{opacity:1;-webkit-mask-size:0% 100%}}100%{{opacity:1;-webkit-mask-size:100% 100%}}}}
@keyframes fade{{0%{{opacity:0;transform:translateY(16px) rotate(var(--r,0deg))}}100%{{opacity:1;transform:translateY(0) rotate(var(--r,0deg))}}}}
@keyframes leave{{0%{{opacity:1;clip-path:polygon(0 0,0 0,-10% 100%,0 100%)}}100%{{opacity:1;clip-path:polygon(0 0,115% 0,100% 100%,0 100%)}}}}
"""

def page(body, Hh, scenes):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><base href="{pathlib.Path(BASE).as_uri()}/"><style>{css(Hh)}</style></head><body>
{body}
<script>
const SC={json.dumps(scenes)};
window.seek=function(t){{
  for(const [n,s,d] of SC) document.getElementById(n).style.display=(t>=s&&t<s+d)?'block':'none';
  for(const a of document.getAnimations()){{a.pause();a.currentTime=t*1000;}}
}};
window.show=function(n){{for(const [m] of SC) document.getElementById(m).style.display=(m==n)?'block':'none';}};
window.seek(0);
</script></body></html>"""

def build(spec_path):
    sp = json.load(open(spec_path)); out = sp["out"]; os.makedirs(os.path.join(BASE, out), exist_ok=True)
    VD = sp.get("voice_dur") or [0] * (len(sp["events"]) + 2)
    VOFF = .25
    hook_d = max(3.4, VD[0] + VOFF + .35)
    cards = [max(3.3, VD[i + 1] + VOFF + .35) for i in range(len(sp["events"]))]
    outro_d = max(3.6, VD[-1] + VOFF + 1.6)
    scenes = [["hook", 0.0, hook_d]]; t = hook_d
    for i in range(len(sp["events"])): scenes.append([f"e{i}", t, cards[i]]); t += cards[i]
    scenes.append(["outro", t, outro_d]); total = t + outro_d
    # Reel
    g = Gen(7); body = [hook_scene(g, sp, 0, hook_d, False, H)]
    for i, e in enumerate(sp["events"]): body.append(card_scene(g, sp, i, e, scenes[i + 1][1], cards[i], False, H))
    body.append(outro_scene(g, sp, scenes[-1][1], outro_d, False, H))
    open(os.path.join(BASE, f"{out}_reel.html"), "w").write(page("\n".join(body), H, scenes))
    # Karussell (statisch)
    g = Gen(7); SH = 1350
    sb = [hook_scene(g, sp, 0, 1, True, SH, slide=True)]
    for i, e in enumerate(sp["events"]): sb.append(card_scene(g, sp, i, e, 0, 1, True, SH, slide=True))
    sb.append(outro_scene(g, sp, 0, 1, True, SH, slide=True))
    sscenes = [["hook", 0, 1]] + [[f"e{i}", 0, 1] for i in range(len(sp["events"]))] + [["outro", 0, 1]]
    open(os.path.join(BASE, f"{out}_slides.html"), "w").write(page("\n".join(sb), SH, sscenes))
    # Töne
    sfx = []
    for k in range(4): sfx.append((.9 + k * .12, "pop_2", .3))
    sfx += [(.05, "paper_1", .9), (.6, "paper_2", .8), (1.0, "pop_1", .6), (hook_d - .3, "whoosh_1", .35)]
    for i in range(len(sp["events"])):
        s, d = scenes[i + 1][1], cards[i]
        sfx += [(s, "paper_1" if i % 2 else "paper_2", .9), (s + .75, "pop_1", .55), (s + .55, "pop_2", .3), (s + .73, "pop_2", .3), (s + d - .3, "whoosh_1", .35)]
    s = scenes[-1][1]; sfx += [(s + .05, "paper_1", .9), (s + .5, "paper_2", .8), (s + 1.1, "whoosh_3", .4), (s + 1.6, "pop_1", .6)]
    json.dump({"total": total, "scenes": scenes, "sfx": sorted(sfx), "voff": VOFF}, open(os.path.join(BASE, f"{out}_timeline.json"), "w"), indent=1)
    print(out, "Länge", round(total, 2))

if __name__ == "__main__":
    build(sys.argv[1])
