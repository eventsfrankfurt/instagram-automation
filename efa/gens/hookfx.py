"""Hook-Szenen passend zum gezogenen Hook (efa/hooks.py → POOL, Carl 10.12.2026: „Hook und Text sollen zusammenhängen“).

Jede Pool-ID (teaser1 … hart5) hat ihre eigene Mechanik (Pixel-Raster, Shuffle, Chat, Entweder-oder, Stopp, Falsch-Stempel,
Suche, Schick das an). Die Texte im Bild sind genau die Sätze, die gesprochen werden; jeder Satz erscheint, wenn er
gesprochen wird (Zeit aus dem Zeichenanteil an der Sprechdauer). Farben/Schriften kommen aus dem Stil des Accounts
(Skin), die Schrift-Familien sind im CSS des jeweiligen Generators definiert. Hook-IDs ohne Mechanik (hook1/2/5, lib)
→ None, dann baut der Generator seinen normalen Hook.

Sicherer Bereich: Inhalt zwischen y 240 und 1500, x 80–960.
"""
import hashlib, html as H, math, pathlib, re, tempfile
from PIL import Image

MECHS = ("teaser1", "teaser3", "teaser4", "teaser5", "hart1", "hart2", "hart4", "hart5")
X0, W, Y0, Y1 = 80, 880, 240, 1500
BOUNCE = "cubic-bezier(.3,1.5,.5,1)"
CACHE = pathlib.Path(tempfile.gettempdir()) / "efa_hookfx"

SKINS = {
    "events.frankfurt": dict(bg="#1C1C1E", fg="#F4F1EA", acc="#E1251B", accfg="#FFFFFF", soft="#F4F1EA", softfg="#1C1C1E",
                             head="font-family:AB;text-transform:uppercase;letter-spacing:-1px", hk=.74, lh=.95,
                             body="font-family:SG;font-weight:700", bk=.55, upper=False,
                             frame="", pad=0, radius="24px", rots=[0], shadow="", imgfx="", over=""),
    "frankfurtforgirls": dict(bg="#F6EFE6", fg="#3B2A24", acc="#7A2E3A", accfg="#F6EFE6", soft="#F2C6CF", softfg="#3B2A24",
                              head="font-family:F;font-style:italic;font-weight:600", hk=.47, lh=1.05,
                              body="font-family:S;font-weight:700", bk=.53, upper=False,
                              frame="", pad=0, radius="200px 200px 22px 22px", rots=[0], shadow="", imgfx="", over='<div class="grain"></div>'),
    "069studentlife": dict(bg="transparent", fg="#1C1C1E", acc="#D7261E", accfg="#FFFFFF", soft="#F4E04D", softfg="#1C1C1E",
                           head="font-family:U;font-weight:900;text-transform:uppercase", hk=.9, lh=1.04,
                           body="font-family:M;font-weight:800", bk=.56, upper=False,
                           frame="#FFFFFF", pad=14, radius="0", rots=[-3, 2, -2, 3, 1, -2], shadow="box-shadow:0 14px 30px rgba(28,28,30,.22)", imgfx="", over=""),
    "069millenials": dict(bg="#0B0B0B", fg="#EDEDE6", acc="#FF5A1F", accfg="#0B0B0B", soft="#EDEDE6", softfg="#0B0B0B",
                          head="font-family:A;text-transform:uppercase;letter-spacing:.005em", hk=.44, lh=.9,
                          body="font-family:M;font-weight:700;text-transform:uppercase", bk=.62, upper=True,
                          frame="#f4f4ef", pad=12, radius="0", rots=[-2, 2, 1, -1, 2, -2], shadow="box-shadow:0 20px 40px rgba(0,0,0,.55)",
                          imgfx="filter:contrast(1.2) saturate(1.15)", over='<div class="grain"></div>'),
}

CSS = """<style>
.hx{position:absolute}.hx-im{position:absolute;inset:0;background-size:cover;background-position:center}
@keyframes hx-up{from{transform:translateY(70px);opacity:0}to{transform:none;opacity:1}}
@keyframes hx-pop{from{transform:scale(0)}to{transform:scale(1)}}
@keyframes hx-fade{from{opacity:0}to{opacity:1}}
@keyframes hx-hide{from{opacity:1}to{opacity:0}}
@keyframes hx-drop{0%{transform:translateY(-140px) rotate(var(--r,0deg)) scale(1.12);opacity:0}70%{transform:translateY(8px) rotate(var(--r,0deg));opacity:1}100%{transform:rotate(var(--r,0deg));opacity:1}}
@keyframes hx-stamp{0%{transform:scale(2.4) rotate(var(--r,0deg));opacity:0}60%{transform:scale(.94) rotate(var(--r,0deg));opacity:1}100%{transform:scale(1) rotate(var(--r,0deg));opacity:1}}
@keyframes hx-inL{from{transform:translateX(-110%)}to{transform:none}}
@keyframes hx-inR{from{transform:translateX(110%)}to{transform:none}}
@keyframes hx-type{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
@keyframes hx-shake{0%,100%{transform:none}20%{transform:translateX(-18px)}40%{transform:translateX(16px)}60%{transform:translateX(-10px)}80%{transform:translateX(6px)}}
@keyframes hx-dots{0%,100%{opacity:.25}50%{opacity:1}}
</style>"""


def A(n, d, t, ease="cubic-bezier(.2,.9,.25,1)"):
    return f"animation:hx-{n} {d}s {ease} {max(t, 0):.3f}s both"


def esc(t):
    return H.escape(t or "")


def mech(p):
    i = (p.get("hook") or {}).get("id", "")
    return i[5:] if i.startswith("pool:") and i[5:] in MECHS else None


def sentences(s):
    return [x for x in re.split(r"(?<=[?!.])\s+", (s or "").strip()) if x]


def fit(txt, w, hmax, smax, k, lh, smin=40):
    """Größte Schrift (≤ smax), mit der txt in w x hmax passt (Umbruch an Wörtern, grob geschätzt). → (Größe, Höhe)."""
    words = txt.split()
    for s in range(int(smax), smin - 1, -2):
        lines, cur = 1, 0.0
        for wd in words:
            ww = (len(wd) + 1) * k * s * 1.06
            if cur and cur + ww > w:
                lines += 1; cur = ww
            else:
                cur += ww
        if lines * s * lh <= hmax and max(len(wd) * k * s for wd in words) <= w:
            return s, int(math.ceil(lines * s * lh))
    return smin, int(hmax)


def tiny(src, w, touri):
    CACHE.mkdir(parents=True, exist_ok=True)
    src = pathlib.Path(src)
    dst = CACHE / f"{hashlib.md5(str(src.resolve()).encode()).hexdigest()[:12]}_{w}.png"
    if not dst.exists():
        im = Image.open(src).convert("RGB")
        im.resize((w, max(1, round(w * im.height / im.width))), Image.BILINEAR).save(dst)
    return touri(dst)


def pix(src, steps, touri, pos="50%"):
    """Verpixeltes Foto; steps [(Breite in px, verschwindet bei t | None)] von grob nach fein."""
    o = ""
    for w, t in reversed(steps):
        o += (f"<div class='hx-im' style=\"background-image:url('{tiny(src, w, touri)}');background-position:{pos} center;"
              f"image-rendering:pixelated;{A('hide', .01, t, 'steps(1)') if t is not None else ''}\"></div>")
    return o


class Fx:
    def __init__(s, acc, p, s0, d, voff, vdur, touri):
        s.k = SKINS[acc]; s.p = p; s.s0 = s0; s.d = d; s.touri = touri
        h = p.get("hook") or {}
        s.S = sentences(h.get("spoken", ""))
        s.ctx = h.get("ctx") or {}
        total = max(1, sum(len(x) for x in s.S))
        s.vstart, s.vdur = s0 + voff, max(1.2, vdur)
        acc_c, s.T = 0, []
        for x in s.S:                       # Satz erscheint 0,15 s bevor er gesprochen wird
            s.T.append(s.vstart + acc_c / total * s.vdur - .15); acc_c += len(x)
        s.photos = [it["photo"] for it in p["events"] if it.get("photo")]

    def t(s, i):
        return s.T[min(i, len(s.T) - 1)] if s.T else s.s0

    def up(s, x):
        return x.upper() if s.k["upper"] else x

    def head(s, txt, y, hmax, smax, col, t, anim="up", extra=""):
        size, h = fit(txt, W, hmax, smax, s.k["hk"], s.k["lh"])
        return (f"<div class='hx' style='left:{X0}px;width:{W}px;top:{y}px;{s.k['head']};font-size:{size}px;line-height:{s.k['lh']};color:{col};"
                f"{A(anim, .5 if anim == 'up' else .45, t)};{extra}'>{esc(txt)}</div>"), h

    def body(s, txt, y, hmax, smax, col, t):
        size, h = fit(txt, W, hmax, smax, s.k["bk"], 1.2)
        return (f"<div class='hx' style='left:{X0}px;width:{W}px;top:{y}px;{s.k['body']};font-size:{size}px;line-height:1.2;color:{col};"
                f"{A('up', .45, t)}'>{esc(s.up(txt))}</div>"), h

    def tile(s, x, y, w, h, inner, k, t):
        r = s.k["rots"][k % len(s.k["rots"])]; p = s.k["pad"]
        bg = s.k["frame"] or "transparent"
        return (f"<div class='hx' style='--r:{r}deg;left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;padding:{p}px;background:{bg};{s.k['shadow']};"
                f"border-radius:{s.k['radius'] if not p else '0'};{A('drop', .5, t, 'ease-out')}'><div style='position:relative;width:100%;height:100%;overflow:hidden;"
                f"border-radius:{s.k['radius'] if not p else '0'};{s.k['imgfx']}'>{inner}</div></div>")

    def badge(s, x, y, dia, txt, t, size=None):
        return (f"<div class='hx' style='left:{x:.0f}px;top:{y:.0f}px;width:{dia}px;height:{dia}px;border-radius:50%;background:{s.k['acc']};color:{s.k['accfg']};"
                f"display:flex;align-items:center;justify-content:center;{s.k['head']};font-size:{size or int(dia * .55)}px;line-height:1;"
                f"box-shadow:0 10px 24px rgba(0,0,0,.3);z-index:5;{A('pop', .45, t, BOUNCE)}'>{txt}</div>")

    def row3(s, y, h, t, k0=0):
        w = (W - 2 * 28) / 3; out = ""
        for k in range(3):
            ph = s.photos[(k0 + k) % len(s.photos)]
            out += s.tile(X0 + k * (w + 28), y, w, h, pix(ph, [(6, t + .9 + k * .12), (12, None)], s.touri), k, t + k * .1)
        return out

    def foot(s, txt, hmax=250, smax=110):
        """Schlusssatz (Antwort) unten, Akzentfarbe; gibt (html, y) zurück."""
        size, h = fit(txt, W, hmax, smax, s.k["hk"], s.k["lh"])
        y = Y1 - h
        return (f"<div class='hx' style='left:{X0}px;width:{W}px;top:{y}px;{s.k['head']};font-size:{size}px;line-height:{s.k['lh']};color:{s.k['acc']};"
                f"{A('up', .5, s.t(len(s.S) - 1) if len(s.S) > 1 else s.t(0) + .8)}'>{esc(txt)}</div>"), y

    # ── Mechaniken ──────────────────────────────────────────────────────────
    def teaser1(s):   # Pixel-Raster: Kacheln werden schärfer, Frage-Badge
        hd, h1 = s.head(s.S[0], Y0, 300, 130, s.k["fg"], s.t(0))
        ft, fy = s.foot(" ".join(s.S[1:]) or "", 260, 92) if len(s.S) > 1 else ("", Y1)
        m = min(6, len(s.photos)); rows = math.ceil(m / 2)
        top, bot = Y0 + h1 + 40, fy - 40
        th = (bot - top - (rows - 1) * 22) / rows; tw = (W - 22) / 2
        tiles = "".join(s.tile(X0 + (k % 2) * (tw + 22), top + (k // 2) * (th + 22), tw, th,
                               pix(s.photos[k], [(7, s.t(0) + .8 + k * .1), (13, s.t(0) + 1.8 + k * .1), (26, None)], s.touri), k, s.t(0) + .2 + k * .08)
                        for k in range(m))
        q = s.badge(X0 + W / 2 - 80, top + (bot - top) / 2 - 80, 160, "?", s.t(0) + 1.0)
        return hd + tiles + q + ft

    def teaser3(s):   # Shuffle: Karte springt durch alle Events, Zähler
        hd, h1 = s.head(s.S[0], Y0, 260, 150, s.k["fg"], s.t(0))
        ft, fy = s.foot(" ".join(s.S[1:]), 300, 100) if len(s.S) > 1 else ("", Y1)
        m = max(1, min(8, len(s.photos)))
        top, bot = Y0 + h1 + 50, fy - 50
        ch = bot - top; cw = min(700, ch * .82); cx = X0 + (W - cw) / 2
        t0, step = s.t(0) + .5, min(.42, max(.22, (s.t(len(s.S) - 1) - s.t(0) - .4) / m))
        layers = "".join(f"<div class='hx-im' style='{A('hide', .01, t0 + (m - 1 - k) * step, 'steps(1)') if k else ''}'>{pix(s.photos[k], [(14, None)], s.touri)}</div>" for k in range(m))
        nums = "".join(f"<div class='hx' style='inset:0;display:flex;align-items:center;justify-content:center;background:{s.k['acc']};border-radius:50%;"
                       f"{A('hide', .01, t0 + (m - 1 - k) * step, 'steps(1)') if k else ''}'>{m - k}/{m}</div>" for k in range(m))
        card = s.tile(cx, top, cw, ch, layers, 0, s.t(0) + .2)
        num = (f"<div class='hx' style='left:{cx + cw - 150:.0f}px;top:{top - 50:.0f}px;width:200px;height:200px;z-index:6;color:{s.k['accfg']};{s.k['head']};"
               f"font-size:70px;line-height:1;{A('pop', .45, s.t(0) + .35, BOUNCE)}'>{nums}</div>")
        return hd + card + num + ft

    def teaser4(s):   # Chat: Frage, Tipp-Punkte, Antwort, verpixelte Vorschau, „zeig!“
        k = s.k
        def bub(side, txt, t, bg, fg, inner=None):
            rad = "48px 48px 48px 10px" if side == "left" else "48px 48px 10px 48px"
            return (f"<div style='align-self:{'flex-start' if side == 'left' else 'flex-end'};max-width:800px;background:{bg};color:{fg};{k['body']};font-size:54px;line-height:1.2;"
                    f"padding:30px 42px;border-radius:{rad};transform-origin:{side} bottom;{A('pop', .4, t, BOUNCE)}'>{inner if inner is not None else esc(s.up(txt))}</div>")
        a = s.S[0]; b = " ".join(s.S[1:]) or "Hier kommen Ideen."
        tb = s.t(1) if len(s.S) > 1 else s.t(0) + 1.2
        dots = "".join(f"<span style='display:inline-block;width:24px;height:24px;border-radius:50%;background:{k['accfg']};margin:0 7px;"
                       f"animation:hx-dots .9s ease-in-out {k2 * .2:.2f}s infinite'></span>" for k2 in range(3))
        typing = (f"<div style='position:absolute;right:0;top:0;background:{k['acc']};padding:36px 42px;border-radius:48px 48px 10px 48px;"
                  f"animation:hx-pop .4s {BOUNCE} {s.t(0) + .8:.3f}s both, hx-hide .01s steps(1) {tb:.3f}s both'>{dots}</div>")
        th = "".join(f"<div style='position:relative;width:200px;height:200px;overflow:hidden;border-radius:24px'>{pix(ph, [(6, tb + 1.0 + j * .12), (12, None)], s.touri)}</div>"
                     for j, ph in enumerate((s.photos * 3)[:3]))
        thumbs = (f"<div style='align-self:flex-end;background:{k['acc']};padding:22px;border-radius:48px 48px 10px 48px;display:flex;gap:16px;"
                  f"transform-origin:right bottom;{A('pop', .4, tb + .5, BOUNCE)}'>{th}</div>")
        zeig = "Zeig!" if s.p.get("account") == "events.frankfurt" else "zeig!"
        return (f"<div class='hx' style='left:{X0}px;width:{W}px;top:{Y0 + 20}px;display:flex;flex-direction:column;gap:36px'>"
                f"{bub('left', a, s.t(0), k['soft'], k['softfg'])}"
                f"<div style='position:relative;align-self:flex-end;min-height:120px'>{typing}{bub('right', b, tb, k['acc'], k['accfg'])}</div>"
                f"{thumbs}{bub('left', zeig, min(tb + 1.3, s.s0 + s.d - 1.0), k['soft'], k['softfg'])}</div>")

    def teaser5(s):   # Entweder-oder: zwei Kategorien gegeneinander, Bild wird schärfer
        from ..hooks import _kats
        k1, k2 = s.ctx.get("k1") or "", s.ctx.get("k2") or ""
        def ph_for(cat, avoid=None):
            for it in s.p["events"]:
                if cat and cat in _kats([it]) and it.get("photo") and it["photo"] != avoid:
                    return it["photo"]
            return next((x for x in s.photos if x != avoid), s.photos[0])
        p1 = ph_for(k1); p2 = ph_for(k2, p1)
        ft, fy = s.foot(" ".join(s.S[1:]), 260, 96) if len(s.S) > 1 else ("", Y1)
        top, bot = Y0, fy - 50; bh = (bot - top - 30) / 2
        def blk(y, ph, lab, anim, t, side):
            return (f"<div class='hx' style='left:0;top:{y:.0f}px;width:1080px;height:{bh:.0f}px;overflow:hidden;{s.k['imgfx']};{A(anim, .6, t, 'cubic-bezier(.7,0,.2,1)')}'>"
                    f"{pix(ph, [(12, s.t(0) + 1.4), (24, s.t(0) + 2.4), (48, None)], s.touri)}"
                    f"<div class='hx' style='{side}:{X0 if side == 'left' else 120}px;bottom:30px;background:{s.k['soft']};color:{s.k['softfg']};{s.k['head']};"
                    f"font-size:{fit(lab, 600, 100, 84, s.k['hk'], 1)[0]}px;line-height:1.1;padding:12px 30px'>{esc(lab)}</div></div>")
        oder = "oder" if not s.k["upper"] else "ODER"
        return (blk(top, p1, k1, "inL", s.t(0), "left") + blk(top + bh + 30, p2, k2, "inR", s.t(0) + .15, "right")
                + s.badge(740, top + bh - 95, 220, oder, s.t(0) + .5, 64) + ft)

    def hart1(s):     # Stopp: 1 s Vollfläche, dann Frage mit Wackler, Kacheln, Antwort
        k = s.k; stop = s.S[0]
        t_end = max(s.s0 + .9, s.t(1) if len(s.S) > 1 else s.s0 + 1.0)
        size = fit(stop, W, 400, 360, k["hk"], k["lh"])[0]
        flash = (f"<div class='hx' style='inset:0;background:{k['acc']};z-index:20;{A('hide', .01, t_end, 'steps(1)')}'>"
                 f"<div class='hx' style='left:0;right:0;top:{860 - size // 2}px;text-align:center;{k['head']};font-size:{size}px;line-height:1;color:{k['accfg']};"
                 f"{A('stamp', .3, s.s0 + .05, 'ease-out')}'>{esc(stop)}</div></div>")
        q = s.S[1] if len(s.S) > 1 else ""
        hd, h1 = s.head(q, Y0, 300, 140, k["fg"], t_end, "shake")
        ft, fy = s.foot(" ".join(s.S[2:]), 360, 110) if len(s.S) > 2 else ("", Y1)
        top = Y0 + h1 + 50; th = min(440, fy - 50 - top)
        return flash + hd + s.row3(top, th, t_end + .3) + ft

    def hart2(s):     # Falsch-Stempel über dem Zitat, Gegenbeweis
        k = s.k; quote = f"„{s.S[0]}“"
        hd, h1 = s.head(quote, Y0, 380, 130, k["fg"], s.t(0))
        st = s.S[1] if len(s.S) > 1 else "Falsch!"
        ssz = fit(st, 560, 160, 140, k["hk"], 1)[0]
        stamp = (f"<div class='hx' style='--r:-9deg;left:{X0 + 180}px;top:{Y0 + h1 - int(ssz * .55)}px;z-index:8;border:12px solid {k['acc']};"
                 f"background:{k['bg'] if k['bg'] != 'transparent' else '#F7F0E7'};color:{k['acc']};{k['head']};font-size:{ssz}px;line-height:1.05;padding:6px 36px;"
                 f"{A('stamp', .35, s.t(1), 'ease-out')}'>{esc(st)}</div>")
        ft, fy = s.foot(" ".join(s.S[2:]), 300, 110) if len(s.S) > 2 else ("", Y1)
        top = Y0 + h1 + int(ssz * .7) + 40; th = min(440, fy - 50 - top)
        return hd + stamp + s.row3(top, th, s.t(1) + .3) + ft

    def hart4(s):     # Suche: Frage, Suchfeld tippt, verpixelte Treffer
        k = s.k
        hd, h1 = s.head(s.S[0], Y0, 230, 120, k["fg"], s.t(0))
        q = f"plan {s.ctx.get('fuer', 'für heute')} frankfurt".lower()
        y = Y0 + h1 + 36
        bar = (f"<div class='hx' style='left:{X0}px;top:{y}px;width:{W}px;height:120px;border-radius:60px;background:{k['soft']};{A('pop', .4, s.t(0) + .3, BOUNCE)}'>"
               f"<div class='hx' style='left:46px;top:0;line-height:120px;{k['body']};text-transform:none;font-size:42px;color:{k['softfg']};white-space:nowrap;"
               f"{A('type', 1.0, s.t(0) + .6, f'steps({len(q)})')}'>{esc(q)}</div>"
               f"<div class='hx' style='right:12px;top:12px;width:96px;height:96px;border-radius:50%;background:{k['acc']}'><svg viewBox='0 0 96 96' width='96' height='96'>"
               f"<circle cx='43' cy='43' r='17' fill='none' stroke='{k['accfg']}' stroke-width='8'/><path d='M56 56 L72 72' stroke='{k['accfg']}' stroke-width='8' stroke-linecap='round'/></svg></div></div>")
        ft, fy = s.foot(" ".join(s.S[1:]), 260, 96) if len(s.S) > 1 else ("", Y1)
        y += 160; rh = min(190, (fy - 40 - y - 2 * 24) / 3); out = ""
        for j, it in enumerate((s.p["events"] * 3)[:3]):
            t = s.t(0) + 1.7 + j * .2
            lab = re.sub(r"\s*\(.*?\)", "", it.get("kind") or it.get("tag") or "").strip()[:18] + ("" if it.get("multi") or not it.get("time") else f" · {it['time']} Uhr")
            out += (f"<div class='hx' style='left:{X0}px;top:{y + j * (rh + 24):.0f}px;width:{W}px;height:{rh:.0f}px;{A('up', .4, t)}'>"
                    f"<div class='hx' style='left:0;top:0;width:{rh:.0f}px;height:{rh:.0f}px;border-radius:22px;overflow:hidden'>{pix(it['photo'], [(5, t + 1.0), (10, None)], s.touri)}</div>"
                    f"<div class='hx' style='left:{rh + 36:.0f}px;top:10px;display:flex;flex-direction:column;gap:16px'>"
                    f"<div style='width:{420 - j * 60}px;height:34px;background:{k['fg']}'></div><div style='width:{300 + j * 50}px;height:34px;background:{k['fg']};opacity:.4'></div>"
                    f"<div style='align-self:flex-start;background:{k['acc']};color:{k['accfg']};{k['body']};font-size:30px;padding:6px 20px;border-radius:999px;white-space:nowrap'>{esc(s.up(lab))}</div></div></div>")
        return hd + bar + out + ft

    def hart5(s):     # Schick das an …: Teilen-Aufruf mit Pfeil
        k = s.k
        hd, h1 = s.head(s.S[0], Y0, 480, 120, k["fg"], s.t(0))
        ft, fy = s.foot(" ".join(s.S[1:]), 240, 90) if len(s.S) > 1 else ("", Y1)
        top = Y0 + h1 + 60; th = min(440, fy - 50 - top)
        arrow = (f"<svg viewBox='0 0 100 100' width='100' height='100'><path d='M22 78 L76 24 M36 24 H76 V64' fill='none' stroke='{k['accfg']}' stroke-width='12' "
                 f"stroke-linecap='round' stroke-linejoin='round'/></svg>")
        return hd + s.row3(top, th, s.t(0) + .9) + s.badge(X0 + W - 150, top - 70, 190, arrow, s.t(0) + 1.4) + ft


def scene(acc, p, s0, d, open_tag, header="", voff=0.25, vdur=None, touri=None):
    """Ganze Hook-Szene oder None (Hook ohne eigene Mechanik). open_tag = öffnendes Szenen-Tag des Generators."""
    m = mech(p)
    if not m or acc not in SKINS or not any(it.get("photo") for it in p.get("events", [])):
        return None
    fx = Fx(acc, p, s0, d, voff, vdur if vdur is not None else d - .6, touri or (lambda x: pathlib.Path(x).as_uri()))
    if not fx.S:
        return None
    return f"{open_tag}{CSS}{header}{getattr(fx, m)()}{fx.k['over']}</div>"
