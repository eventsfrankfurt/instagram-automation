"""frankfurtforgirls – Reel „Soft Editorial“ aus plan.json (nur Louco-Events).

Creme #F6EFE6, Mokka #3B2A24, Rosé #F2C6CF, Bordeaux #7A2E3A · Fraunces + DM Sans · Bogen-Fotos, Magazin-Kopfzeile,
Rund-Siegel „ausgehen in frankfurt“. Titelbild: Bogen 1000 x 1190 (Foto ≥ 50 % der Fläche).
Sicherer Bereich: Inhalt zwischen y≈150 und ≈1500, rechts 120 px frei.
"""
import datetime as dt, html as H, pathlib
from . import common, hookfx
from .. import config as C, texte

CREAM, MOKKA, ROSE, BORD = "#F6EFE6", "#3B2A24", "#F2C6CF", "#7A2E3A"
A = common.anim


def css():
    f = (common.FONTS).as_uri()
    return f"""
@font-face{{font-family:F;src:url({f}/fraunces-latin-300-italic.woff2);font-weight:300;font-style:italic}}
@font-face{{font-family:F;src:url({f}/fraunces-latin-400-italic.woff2);font-weight:400;font-style:italic}}
@font-face{{font-family:F;src:url({f}/fraunces-latin-600-italic.woff2);font-weight:600;font-style:italic}}
@font-face{{font-family:F;src:url({f}/fraunces-latin-400-normal.woff2);font-weight:400}}
@font-face{{font-family:F;src:url({f}/fraunces-latin-600-normal.woff2);font-weight:600}}
@font-face{{font-family:S;src:url({f}/dm-sans-latin-500-normal.woff2);font-weight:500}}
@font-face{{font-family:S;src:url({f}/dm-sans-latin-700-normal.woff2);font-weight:700}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden;background:{CREAM}}}
body{{position:relative;font-family:S;color:{MOKKA}}}
.scene{{position:absolute;inset:0;display:none;overflow:hidden}}
.grain{{position:absolute;inset:0;pointer-events:none;opacity:.35;mix-blend-mode:multiply;z-index:20;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .45  0 0 0 0 .38  0 0 0 0 .33  0 0 0 .22 0'/></filter><rect width='240' height='240' filter='url(%23n)'/></svg>")}}
.a{{position:absolute}}
.mast{{left:80px;right:80px;display:flex;align-items:center;gap:22px;font-weight:700;font-size:25px;letter-spacing:.32em;text-transform:uppercase}}
.mast i{{flex:1;height:2px;background:currentColor;opacity:.35}}
.arch{{overflow:hidden;border-radius:999px 999px 0 0;background:#d9cfc4}}
.arch .im{{position:absolute;inset:0;background-size:cover;background-position:center}}
.it{{font-family:F;font-style:italic;font-weight:300}}
.se{{font-family:F;font-weight:600;letter-spacing:-.01em}}
.cap{{font-weight:700;letter-spacing:.24em;text-transform:uppercase}}
.pill{{display:inline-block;padding:14px 26px 12px;border-radius:99px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;font-size:26px}}
.credit{{font-size:19px;letter-spacing:.08em;color:#fff;opacity:.85;text-shadow:0 1px 6px rgba(0,0,0,.5)}}
@keyframes rise{{from{{opacity:0;transform:translateY(70px)}}to{{opacity:1;transform:none}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes up{{from{{opacity:0;transform:translateY(34px)}}to{{opacity:1;transform:none}}}}
@keyframes zoom{{from{{transform:scale(1.12)}}to{{transform:scale(1.0)}}}}
@keyframes spin{{from{{opacity:0;transform:rotate(-140deg) scale(.4)}}to{{opacity:1;transform:rotate(-12deg) scale(1)}}}}
@keyframes turn{{from{{transform:rotate(-12deg)}}to{{transform:rotate(18deg)}}}}
@keyframes pop{{0%{{opacity:0;transform:scale(.6)}}70%{{opacity:1;transform:scale(1.05)}}100%{{opacity:1;transform:scale(1)}}}}
@keyframes enter{{from{{opacity:0}}to{{opacity:1}}}}
"""


def badge(x, y, fill, ink, s):
    text = "ausgehen in frankfurt ✦ ".upper()
    return f"""<div class="a" style="left:{x}px;top:{y}px;width:230px;height:230px;{A('spin', .8, s + .5, 'cubic-bezier(.2,1.2,.4,1)')}">
<svg style="width:230px;height:230px;{A('turn', 12, s + 1.3, 'linear')}" viewBox="0 0 230 230">
<circle cx="115" cy="115" r="113" fill="{fill}"/><defs><path id="c{int(s*10)}" d="M115,115 m-82,0 a82,82 0 1,1 164,0 a82,82 0 1,1 -164,0"/></defs>
<text font-family="S" font-weight="700" font-size="21" fill="{ink}"><textPath href="#c{int(s*10)}" textLength="505" lengthAdjust="spacing">{text}</textPath></text>
<text x="115" y="136" text-anchor="middle" font-family="F" font-style="italic" font-weight="400" font-size="62" fill="{ink}">♡</text></svg></div>"""


def esc(t): return H.escape(t or "")


def hook(p, s, d):
    st0 = dt.date.fromisoformat(p["start"])
    fx = hookfx.scene("frankfurtforgirls", p, s, d, f'<div class="scene" id="hook" style="background:{CREAM};color:{MOKKA}">',
                      f'<div class="a mast" style="top:150px;{A("fade", .5, s + .1, "ease")}"><span>frankfurt for girls</span><i></i><span style="letter-spacing:.18em">{st0.day}.{st0.month}.</span></div>')
    if fx:
        return fx
    fmt, st, en = p["format"], dt.date.fromisoformat(p["start"]), dt.date.fromisoformat(p["end"])
    n, mon = len(p["events"]), C.MONTHS[st.month - 1]
    if fmt == "wochenende":
        bg, ink, acc, bfill = CREAM, MOKKA, BORD, ROSE
        l1, l2 = ('<div class="it" style="font-size:96px;line-height:1">dein</div>', '<div class="se" style="font-size:158px;line-height:.95">Wochenende</div>')
        sub, issue = f"{texte.rng(p['start'], p['end'])} · {n} Tipps", f"N° {st.isocalendar()[1]}"
    elif fmt == "monat":
        bg, ink, acc, bfill = ROSE, MOKKA, BORD, CREAM
        l1 = '<div class="it" style="font-size:80px;line-height:1;white-space:nowrap">die schönsten Abende im</div>'
        l2 = f'<div class="se" style="font-size:{190 if len(mon) <= 7 else 150}px;line-height:.95;font-style:italic">{mon}</div>'
        sub, issue = f"{n} Tipps für den ganzen Monat", f"Ausgabe {mon}"
    elif fmt == "woche":
        bg, ink, acc, bfill = CREAM, MOKKA, BORD, ROSE
        l1, l2 = ('<div class="it" style="font-size:96px;line-height:1">deine</div>', '<div class="se" style="font-size:176px;line-height:.95">Woche</div>')
        sub, issue = f"{texte.rng(p['start'], p['end'])} · {n} Tipps", f"N° {st.isocalendar()[1]}"
    elif fmt in ("heute", "morgen"):
        bg, ink, acc, bfill = (ROSE, MOKKA, BORD, CREAM) if fmt == "heute" else (MOKKA, CREAM, ROSE, ROSE)
        word = "heute" if fmt == "heute" else "morgen"
        l1, l2 = ('<div class="it" style="font-size:96px;line-height:1">was geht</div>', f'<div class="se" style="font-size:180px;line-height:.95;font-style:italic">{word}</div>')
        sub, issue = f"{C.WEEKDAYS_LONG[st.weekday()]}, {st.day}. {mon} · {n} {'Idee' if n == 1 else 'Ideen'}", f"{st.day}.{st.month}."
    else:
        bg, ink, acc, bfill = MOKKA, CREAM, ROSE, ROSE
        l1 = '<div class="se" style="font-size:176px;line-height:.92;font-style:italic">Girls Night</div>'
        l2 = '<div class="it" style="font-size:88px;line-height:1.05">der Woche</div>'
        sub, issue = f"KW {st.isocalendar()[1]} · {n} {'Idee' if n == 1 else 'Ideen'}", f"N° {st.isocalendar()[1]}"
    hk = (p.get("hook") or {}).get("screen")
    if hk:   # Aufhänger ersetzt die kleine Zeile über dem Titel und ist nach 0,1 s da
        l1 = f'<div class="it" style="font-size:{86 if len(hk) <= 18 else 70}px;line-height:1.05;white-space:nowrap;font-weight:400">{esc(hk)}</div>'
        if fmt == "girlsnight": l2 = '<div class="se" style="font-size:176px;line-height:.92;font-style:italic">Girls Night</div>'
    t1 = .08 if hk else .45
    photo = pathlib.Path(p["thumb"]["photo"]).as_uri()
    return f"""<div class="scene" id="hook" style="background:{bg};color:{ink}">
<div class="a mast" style="top:150px;{A('fade', .5, s + .1, 'ease')}"><span>frankfurt for girls</span><i></i><span style="letter-spacing:.18em">{issue}</span></div>
<div class="a arch" style="left:40px;top:210px;width:1000px;height:1190px;{A('rise', .9, s)}">
  <div class="im" style="background-image:url('{photo}');{A('zoom', d + .5, s, 'linear')}"></div>
  <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 58%,{bg} 99%)"></div></div>
{badge(800, 190, bfill, MOKKA, s)}
<div class="a" style="left:70px;right:70px;top:1130px;text-align:center">
  <div style="{A('up', .5, s + t1)}">{l1}</div><div style="{A('up', .8, s + .7)}">{l2}</div></div>
<div class="a cap" style="left:0;right:0;top:1475px;text-align:center;font-size:27px;color:{acc};{A('fade', .6, s + 1.1, 'ease')}">{esc(sub)}</div>
<div class="grain"></div></div>"""


def when_pill(it):
    if it["multi"]:
        return it["when"]
    t = it.get("time") or ""
    t = (t[:2].lstrip("0") + " Uhr") if t.endswith(":00") else (t + " Uhr" if t else "")
    return f"{it['when']}{' · ' + t if t else ''}"


def card(it, i, n, s, d):
    wd = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"][dt.date.fromisoformat(it["date"]).weekday()]
    tl = len(it["title"]); ts = 84 if tl <= 18 else (72 if tl <= 30 else 60)
    price = it.get("price") or ""
    photo = pathlib.Path(it["photo"]).as_uri()
    kind = "" if it.get("kind") in (None, "Event") else f'<span class="cap" style="font-size:22px;color:{BORD};opacity:.8">{esc(it["kind"])}</span>'
    return f"""<div class="scene" id="e{i}" style="background:{CREAM};{A('enter', .35, s, 'ease')}">
<div class="a mast" style="top:200px;{A('fade', .4, s + .1, 'ease')}"><span class="it" style="font-size:44px;letter-spacing:0;text-transform:none;font-weight:400">{i + 1:02d}<span style="opacity:.45"> / {n:02d}</span></span><i></i><span>{'' if it['multi'] else wd}</span></div>
<div class="a arch" style="left:110px;top:290px;width:860px;height:880px;{A('rise', .75, s)}">
  <div class="im" style="background-image:url('{photo}');{A('zoom', d + .4, s, 'linear')}"></div></div>
<div class="a credit" style="right:130px;top:1130px;{A('fade', .4, s + .6, 'ease')}">{esc(it['credit'])}</div>
<div class="a pill" style="left:150px;top:1110px;background:{ROSE};color:{MOKKA};{A('pop', .45, s + .45)}">{esc(when_pill(it))}</div>
<div class="a" style="left:110px;right:150px;top:1205px;{A('up', .6, s + .55)}">{kind}<div class="se" style="font-size:{ts}px;line-height:1.02;margin-top:{10 if kind else 0}px">{esc(it['title'])}</div></div>
<div class="a" style="left:110px;right:150px;top:1440px;display:flex;justify-content:space-between;align-items:center;gap:20px;{A('fade', .5, s + .85, 'ease')}">
  <span class="cap" style="font-size:24px;color:{BORD}">{esc(it['venue'])}</span>
  <span class="it" style="font-size:46px;font-weight:400;white-space:nowrap">{esc(price)}</span></div>
<div class="grain"></div></div>"""


def outro(p, s, d):
    evs = p["events"][:3]
    arches = "".join(
        f'<div class="a arch" style="left:{130 + k * 290 + (145 if len(evs) == 1 else 70 if len(evs) == 2 else 0)}px;top:{330 + (k % 2) * 60}px;width:240px;height:330px;{A("rise", .6, s + .1 + k * .15)}">'
        f'<div class="im" style="background-image:url(\'{pathlib.Path(e["photo"]).as_uri()}\')"></div></div>' for k, e in enumerate(evs))
    return f"""<div class="scene" id="outro" style="background:{ROSE};{A('enter', .35, s, 'ease')}">
<div class="a mast" style="top:200px;{A('fade', .4, s + .1, 'ease')}"><span>frankfurt for girls</span><i></i><span style="letter-spacing:.18em">bis bald</span></div>
{arches}
<div class="a" style="left:80px;right:80px;top:830px;text-align:center">
  <div class="it" style="font-size:92px;line-height:1.05;{A('up', .6, s + .5)}">Mit wem</div>
  <div class="se" style="font-size:150px;line-height:.95;font-style:italic;{A('up', .7, s + .7)}">gehst du hin?</div>
  <div style="font-size:42px;margin-top:46px;font-weight:500;{A('fade', .5, s + 1.1, 'ease')}">Markier deine Mädels ♡</div></div>
<div class="a" style="left:0;right:0;top:1320px;text-align:center;{A('pop', .45, s + 1.4)}"><span class="pill" style="background:{MOKKA};color:{CREAM};font-size:36px;padding:18px 34px 16px">Tickets · Link in Bio</span></div>
<div class="a cap" style="left:0;right:0;top:1440px;text-align:center;font-size:26px;color:{BORD};{A('fade', .5, s + 1.6, 'ease')}">@frankfurtforgirls</div>
<div class="grain"></div></div>"""


def build(p, scenes):
    body = [hook(p, scenes[0][1], scenes[0][2])]
    for i, it in enumerate(p["events"]):
        body.append(card(it, i, len(p["events"]), scenes[i + 1][1], scenes[i + 1][2]))
    body.append(outro(p, scenes[-1][1], scenes[-1][2]))
    html = f"<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><style>{css()}</style></head><body>{''.join(body)}{common.seek_script(scenes)}</body></html>"
    sfx = [(0.05, "swish_1", .5), (scenes[0][1] + .6, "ding_2", .25)]
    for n, s, d in scenes[1:]:
        sfx.append((max(s - .15, 0), "whoosh_4", .3))
    sfx.append((scenes[-1][1] + 1.1, "ding_2", .3))
    return html, sfx


def render(p, voice_files, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes, total = common.timeline(voice_files, hook_min=3.4, card_min=3.2, outro_min=3.6, outro_tail=1.6)
    html, sfx = build(p, scenes)
    (out / "work" / "reel.html").write_text(html, encoding="utf8")
    return common.finish(out / "work" / "reel.html", scenes, total, sfx, voice_files, out, thumb_at=scenes[0][2] - 0.3)


def thumb(p, out):
    out = pathlib.Path(out); (out / "work").mkdir(parents=True, exist_ok=True)
    scenes = [["hook", 0, 3.4]] + [[f"e{i}", 3.4 + i * 3.2, 3.2] for i in range(len(p["events"]))]
    scenes.append(["outro", scenes[-1][1] + 3.2, 3.6])
    html, _ = build(p, scenes)
    (out / "work" / "thumb.html").write_text(html, encoding="utf8")
    common.shoot(out / "work" / "thumb.html", 0, None, 3.1, out / "thumb_reel.png")
