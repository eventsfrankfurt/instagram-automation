"""069millenials – Reel „Indie Sleaze“ aus plan.json (nur Louco-Events).

Schwarz #0B0B0B, Off-White #EDEDE6, Neon-Orange #FF5A1F · Anton, Space Mono, Rock Salt · Blitzlicht-Schnappschüsse mit
Digicam-Datum, „● REC“, Edding-Kritzeleien. Titelbild: Schnappschuss 1020 x 1120 (Foto ≥ 50 % der Fläche).
Claim „keiner feiert wie millennials“ nur in der Bio, nicht im Reel. CTA „markier deine freunde“.
"""
import datetime as dt, html as H, pathlib
from . import common, hookfx
from .. import config as C

BLK, WHT, ORG = "#0B0B0B", "#EDEDE6", "#FF5A1F"
A = common.anim
WORD = {"woche": "DIE WOCHE", "wochenende": "WOCHENENDE", "feierabend": "FEIERABEND", "heute": "HEUTE", "morgen": "MORGEN"}
SCRAWL = {"woche": "{n} abende, null ausreden", "wochenende": "freitag ist schon verplant",
          "monat": "der monat in {n} nächten", "feierabend": "nach der arbeit noch raus?",
          "heute": "heute nicht couch", "morgen": "morgen schon verplant"}


def esc(t): return H.escape(t or "")


def css():
    f = common.FONTS.as_uri()
    return f"""
@font-face{{font-family:A;src:url({f}/anton-latin-400-normal.woff2)}}
@font-face{{font-family:M;src:url({f}/space-mono-latin-400-normal.woff2);font-weight:400}}
@font-face{{font-family:M;src:url({f}/space-mono-latin-700-normal.woff2);font-weight:700}}
@font-face{{font-family:R;src:url({f}/rock-salt-latin-400-normal.woff2)}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:{BLK}}}
body{{position:relative;color:{WHT};font-family:M}}
.scene{{position:absolute;inset:0;display:none;overflow:hidden;background:{BLK}}}
.grain{{position:absolute;inset:0;pointer-events:none;opacity:.5;mix-blend-mode:screen;z-index:20;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='1.1' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .13 0'/></filter><rect width='300' height='300' filter='url(%23n)'/></svg>")}}
.a{{position:absolute}}
.snap{{position:absolute;background:#f4f4ef;padding:18px;box-shadow:0 30px 60px rgba(0,0,0,.6)}}
.snap .ph{{position:relative;width:100%;height:100%;overflow:hidden;background:#222}}
.snap .im{{position:absolute;inset:0;background-size:cover;background-position:center;filter:contrast(1.22) saturate(1.18) brightness(1.04)}}
.snap .ph::before{{content:"";position:absolute;inset:0;z-index:1;background:radial-gradient(ellipse at 50% 38%,rgba(255,255,255,.28),rgba(255,255,255,0) 45%),radial-gradient(ellipse at 50% 50%,rgba(0,0,0,0) 55%,rgba(0,0,0,.55) 100%)}}
.flash{{position:absolute;inset:0;z-index:3;background:#fff;opacity:0}}
.stamp{{position:absolute;z-index:2;right:26px;bottom:20px;font-family:M;font-weight:700;font-size:40px;color:#FF8A2A;letter-spacing:.06em;text-shadow:0 0 8px rgba(255,110,20,.9),0 0 2px #ffb36b}}
.credit{{position:absolute;z-index:2;left:24px;bottom:22px;font-size:17px;color:#fff;opacity:.8}}
.rec{{left:80px;font-weight:700;font-size:28px;letter-spacing:.12em;display:flex;align-items:center;gap:14px}}
.rec b{{width:22px;height:22px;border-radius:50%;background:{ORG};box-shadow:0 0 14px {ORG}}}
.tr{{right:140px;font-weight:700;font-size:28px;letter-spacing:.12em}}
.big{{font-family:A;text-transform:uppercase;line-height:.86;letter-spacing:.005em}}
.scr{{font-family:R;color:{ORG};line-height:1.15}}
.mono{{font-family:M;font-weight:700;letter-spacing:.08em;text-transform:uppercase}}
.draw{{stroke-dasharray:1400;stroke-dashoffset:1400}}
@keyframes drop{{0%{{opacity:0;transform:translateY(-140px) rotate(var(--r)) scale(1.08)}}100%{{opacity:1;transform:rotate(var(--r))}}}}
@keyframes flash{{0%{{opacity:.95}}100%{{opacity:0}}}}
@keyframes slam{{0%{{opacity:0;transform:rotate(-2deg) scale(1.6)}}100%{{opacity:1;transform:rotate(-2deg) scale(1)}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:.15}}}}
@keyframes write{{to{{stroke-dashoffset:0}}}}
@keyframes type{{from{{clip-path:inset(0 100% 0 0)}}to{{clip-path:inset(0 0 0 0)}}}}
@keyframes zoom{{from{{transform:scale(1.0)}}to{{transform:scale(1.07)}}}}
"""


def stamp(date_iso):
    d = dt.date.fromisoformat(date_iso)
    return f"'{d.year % 100:02d} {d.month:02d} {d.day:02d}"


def snap(photo, x, y, w, h, rot, st, s, d, credit=""):
    return (f'<div class="snap" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;--r:{rot}deg;transform:rotate({rot}deg);{A("drop", .45, s, "cubic-bezier(.2,1,.3,1)")}">'
            f'<div class="ph"><div class="im" style="background-image:url(\'{pathlib.Path(photo).as_uri()}\');{A("zoom", d, s, "linear")}"></div>'
            f'<div class="stamp">{st}</div><div class="credit">{esc(credit)}</div>'
            f'<div class="flash" style="{A("flash", .35, s + .42, "ease-out")}"></div></div></div>')


def underline(x, y, w, s, rot=-2):
    return (f'<svg class="a" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" width="{w}" height="40" viewBox="0 0 300 40" preserveAspectRatio="none">'
            f'<path class="draw" style="{A("write", .6, s, "ease-out")}" d="M4,22 C80,10 170,12 296,16 M30,32 C110,24 200,24 280,28" fill="none" stroke="{ORG}" stroke-width="5" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')


def circle(x, y, w, h, s, rot=-4):
    return (f'<svg class="a" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" width="{w}" height="{h}" viewBox="0 0 200 100" preserveAspectRatio="none">'
            f'<path class="draw" style="{A("write", .55, s, "ease-out")}" d="M30,18 C80,2 170,6 188,40 C204,76 140,96 90,94 C34,92 4,74 10,46 C14,26 50,12 110,10" fill="none" stroke="{ORG}" stroke-width="4.5" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')


def top_bar(left, right, s, right_color=WHT):
    return (f'<div class="a rec" style="top:160px"><b style="{A("blink", 1, s, "steps(1)")};animation-iteration-count:infinite"></b>{left}</div>'
            f'<div class="a tr" style="top:160px;color:{right_color}">{right}</div>')


def hook(p, s, d):
    fmt, st, en = p["format"], dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    n = len(p["events"])
    word = WORD.get(fmt) or C.MONTHS[st.month - 1].upper()
    size = 205 if len(word) <= 9 else 190
    size = 200 if fmt == "monat" else size
    rng = f"{C.MONTHS[st.month - 1][:3].upper()} {st.year}" if fmt == "monat" else (
        "MO–DO" if fmt == "feierabend" else (f"{C.WEEKDAYS[st.weekday()].upper()} {st.day}.{st.month}." if fmt in ("heute", "morgen") else f"{st.day}.–{en.day}.{en.month}."))
    fx = hookfx.scene("069millenials", p, s, d, '<div class="scene" id="hook">', top_bar('REC', rng, s))
    if fx:
        return fx
    t = p["thumb"]
    hk = (p.get("hook") or {}).get("screen")
    scr = hk or SCRAWL[fmt].format(n=n)
    return f"""<div class="scene" id="hook">{top_bar('REC', rng, s)}
{snap(t['photo'], 30, 215, 1020, 1120, -2.5, stamp(p['start']), s + .05, d, t.get('credit', ''))}
<div class="a big" style="left:70px;right:110px;top:1245px;font-size:{size}px;white-space:nowrap;text-shadow:0 10px 30px rgba(0,0,0,.6);{A('slam', .35, s + .7, 'cubic-bezier(.2,1.3,.4,1)')}">{word}</div>
<div class="a scr" style="left:90px;right:140px;top:1432px;font-size:{52 if len(scr) <= 20 else 44 if len(scr) <= 26 else 36}px;transform:rotate(-3deg);white-space:nowrap;{A('fade', .25, s + (.1 if hk else 1.1), 'ease')}">{esc(scr)}</div>
{underline(90, 1494, 660, s + (.35 if hk else 1.3))}
<div class="grain"></div></div>"""


def card(it, i, n, s, d):
    wd = ["MONTAG", "DIENSTAG", "MITTWOCH", "DONNERSTAG", "FREITAG", "SAMSTAG", "SONNTAG"][dt.date.fromisoformat(it["date"]).weekday()]
    tl = len(it["title"]); ts = 150 if tl <= 12 else (118 if tl <= 22 else 92 if tl <= 34 else 78)
    meta = " · ".join(x for x in [it["venue"].upper(), it["when"].upper(), it.get("time") if not it["multi"] else ""] if x)
    price = it.get("price") or ""
    pr = (f'<div class="a scr" style="left:110px;top:1452px;font-size:40px;transform:rotate(-4deg);white-space:nowrap;{A("fade", .3, s + 1.0, "ease")}">{esc(price)}</div>'
          + circle(76, 1428, max(300, 40 + 26 * len(price)), 104, s + 1.05)) if price else ""
    return f"""<div class="scene" id="e{i}">{top_bar(f'{i + 1:02d}/{n:02d}', '' if it['multi'] else wd, s, ORG)}
{snap(it['photo'], 100, 290, 860, 790, 2.2 if i % 2 == 0 else -2.2, stamp(it['date']), s + .05, d, it['credit'])}
<div class="a big" style="left:80px;right:140px;top:1150px;font-size:{ts}px;{A('slam', .3, s + .6, 'cubic-bezier(.2,1.3,.4,1)')}">{esc(it['title'])}</div>
<div class="a mono" style="left:84px;right:140px;top:1388px;font-size:26px;opacity:.85;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;{A('type', .6, s + .85, 'steps(24)')}">{esc(meta)}</div>
{pr}<div class="grain"></div></div>"""


def outro(p, s, d):
    evs = (p["events"] * 3)[:3]
    pos = [(110, 330, 470, 470, -7), (500, 380, 470, 470, 5), (300, 640, 470, 470, -1.5)]
    snaps = "".join(snap(e["photo"], x, y, w, h, r, stamp(e["date"]), s + .1 + k * .3, d) for k, (e, (x, y, w, h, r)) in enumerate(zip(evs, pos)))
    return f"""<div class="scene" id="outro">{top_bar('REC', 'SEE YOU THERE', s)}
{snaps}
<div class="a big" style="left:70px;right:110px;top:1130px;font-size:170px;{A('slam', .35, s + 1.1, 'cubic-bezier(.2,1.3,.4,1)')}">WER KOMMT<br>MIT?</div>
<div class="a scr" style="left:90px;top:1430px;font-size:38px;transform:rotate(-3deg);{A('fade', .4, s + 1.5, 'ease')}">markier deine freunde →</div>
<div class="a mono" style="left:84px;top:1492px;font-size:28px;background:{ORG};color:{BLK};padding:8px 18px;{A('fade', .4, s + 1.8, 'ease')}">LINK IN BIO · @069MILLENIALS</div>
<div class="grain"></div></div>"""


def build(p, scenes):
    body = [hook(p, scenes[0][1], scenes[0][2])]
    for i, it in enumerate(p["events"]):
        body.append(card(it, i, len(p["events"]), scenes[i + 1][1], scenes[i + 1][2]))
    body.append(outro(p, scenes[-1][1], scenes[-1][2]))
    html = f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><style>{css()}</style></head><body>{''.join(body)}{common.seek_script(scenes)}</body></html>"
    sfx = [(0.4, "camera_shutter_1", .6), (0.75, "record_scratch_1", .25)]
    for n, s, d in scenes[1:-1]:
        sfx += [(s + .38, "camera_shutter_3", .55), (s + .62, "click_2", .3)]
    s = scenes[-1][1]
    sfx += [(s + .1 + k * .3 + .38, "camera_shutter_3", .45) for k in range(3)] + [(s + 1.1, "whoosh_5", .3)]
    return html, sfx


def render(p, voice_files, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes, total = common.timeline(voice_files, hook_min=3.3, card_min=3.1, outro_min=3.6, outro_tail=1.6)
    html, sfx = build(p, scenes)
    (out / "work" / "reel.html").write_text(html, encoding="utf8")
    return common.finish(out / "work" / "reel.html", scenes, total, sfx, voice_files, out, thumb_at=scenes[0][2] - 0.3)


def thumb(p, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes = [["hook", 0, 3.3]] + [[f"e{i}", 3.3 + i * 3.1, 3.1] for i in range(len(p["events"]))]
    scenes.append(["outro", scenes[-1][1] + 3.1, 3.6])
    html, _ = build(p, scenes)
    (out / "work" / "thumb.html").write_text(html, encoding="utf8")
    common.shoot(out / "work" / "thumb.html", 0, None, 3.0, out / "thumb_reel.png")
