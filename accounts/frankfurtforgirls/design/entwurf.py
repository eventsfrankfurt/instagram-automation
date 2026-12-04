"""frankfurtforgirls – Design „Soft Editorial“ (Reel 1080x1920, statische Entwurfs-Frames).
Farben: Creme #F6EFE6, Mokka #3B2A24, Rosé #F2C6CF, Bordeaux #7A2E3A. Schriften: Fraunces (Serif), DM Sans.
Sicherer Bereich: Inhalt zwischen y≈220 und y≈1500, rechts 120 px frei (Reel-Buttons)."""
import json, pathlib

OUT = pathlib.Path(__file__).parent / "out_girls"
CREAM, MOKKA, ROSE, BORD = "#F6EFE6", "#3B2A24", "#F2C6CF", "#7A2E3A"
P = json.load(open(pathlib.Path(__file__).parent / "picked.json"))

CSS = f"""
@font-face{{font-family:F;src:url(../fonts/fraunces-latin-300-italic.woff2);font-weight:300;font-style:italic}}
@font-face{{font-family:F;src:url(../fonts/fraunces-latin-400-italic.woff2);font-weight:400;font-style:italic}}
@font-face{{font-family:F;src:url(../fonts/fraunces-latin-600-italic.woff2);font-weight:600;font-style:italic}}
@font-face{{font-family:F;src:url(../fonts/fraunces-latin-400-normal.woff2);font-weight:400}}
@font-face{{font-family:F;src:url(../fonts/fraunces-latin-600-normal.woff2);font-weight:600}}
@font-face{{font-family:S;src:url(../fonts/dm-sans-latin-500-normal.woff2);font-weight:500}}
@font-face{{font-family:S;src:url(../fonts/dm-sans-latin-700-normal.woff2);font-weight:700}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden}}
body{{position:relative;font-family:S;color:var(--ink);background:var(--bg)}}
body::after{{content:"";position:absolute;inset:0;pointer-events:none;opacity:.35;mix-blend-mode:multiply;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 .45  0 0 0 0 .38  0 0 0 0 .33  0 0 0 .22 0'/></filter><rect width='240' height='240' filter='url(%23n)'/></svg>")}}
.a{{position:absolute}}
.mast{{left:80px;right:80px;top:228px;display:flex;align-items:center;gap:22px;font-weight:700;font-size:25px;letter-spacing:.32em;text-transform:uppercase}}
.mast i{{flex:1;height:2px;background:currentColor;opacity:.35}}
.arch{{overflow:hidden;border-radius:999px 999px 0 0;background:#d9cfc4}}
.arch img{{width:100%;height:100%;object-fit:cover;display:block;filter:saturate(.92) contrast(1.02)}}
.arch::after{{content:"";position:absolute;inset:0;border-radius:inherit;box-shadow:inset 0 0 0 2px rgba(255,255,255,.25)}}
.frame{{position:absolute;border:2px solid currentColor;border-radius:999px 999px 0 0;opacity:.5}}
.it{{font-family:F;font-style:italic;font-weight:300}}
.se{{font-family:F;font-weight:600;letter-spacing:-.01em}}
.cap{{font-weight:700;letter-spacing:.24em;text-transform:uppercase}}
.pill{{display:inline-block;padding:14px 26px 12px;border-radius:99px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;font-size:26px}}
.credit{{font-size:19px;letter-spacing:.08em;color:#fff;opacity:.85;text-shadow:0 1px 6px rgba(0,0,0,.5)}}
.badge{{width:230px;height:230px}}
"""

def page(body, bg, ink):
    return f"<!doctype html><html><head><meta charset=utf-8><style>{CSS}</style></head><body style='--bg:{bg};--ink:{ink}'>{body}</body></html>"

def badge(x, y, fill, ink, text="nur für frankfurter girls ✦ ", rot=-12):
    return f"""<svg class="a badge" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" viewBox="0 0 230 230">
<circle cx="115" cy="115" r="113" fill="{fill}"/><defs><path id="c" d="M115,115 m-82,0 a82,82 0 1,1 164,0 a82,82 0 1,1 -164,0"/></defs>
<text font-family="S" font-weight="700" font-size="21" fill="{ink}"><textPath href="#c" textLength="505" lengthAdjust="spacing">{text.upper()}</textPath></text>
<text x="115" y="136" text-anchor="middle" font-family="F" font-style="italic" font-weight="400" font-size="62" fill="{ink}">♡</text></svg>"""

def ph(eid):
    return "../img/" + pathlib.Path(P[eid]["photo"]).name

def hook(fmt):
    """Titelbild/Hook je Format."""
    if fmt == "wochenende":
        bg, ink, acc = CREAM, MOKKA, BORD
        big = '<div class="it" style="font-size:96px;line-height:1">dein</div><div class="se" style="font-size:158px;line-height:.95">Wochenende</div>'
        sub, issue, eid, bfill = "18.–20. Dezember · 5 Tipps", "N° 51", "evnt_nuyw984bxo", ROSE
    elif fmt == "monat":
        bg, ink, acc = ROSE, MOKKA, BORD
        big = '<div class="it" style="font-size:80px;line-height:1;white-space:nowrap">die schönsten Abende im</div><div class="se" style="font-size:190px;line-height:.95;font-style:italic">Januar</div>'
        sub, issue, eid, bfill = "8 Tipps für den ganzen Monat", "Ausgabe Januar", "evnt_vl0txivvtx", CREAM
    else:  # girlsnight
        bg, ink, acc = MOKKA, CREAM, ROSE
        big = '<div class="se" style="font-size:176px;line-height:.92;font-style:italic">Girls Night</div><div class="it" style="font-size:88px;line-height:1.05">der Woche</div>'
        sub, issue, eid, bfill = "Di 15.12. · ein Abend, drei Ideen", "N° 51", "evnt_mg55zktntr", ROSE
    # Foto (Bogen) ≥ halbe Fläche: 1000 x 1190 minus Bogenecken ≈ 1,08 Mio px² von 2,07 Mio
    b = f"""
<div class="a mast" style="top:150px"><span>frankfurt for girls</span><i></i><span style="letter-spacing:.18em">{issue}</span></div>
<div class="a arch" style="left:40px;top:210px;width:1000px;height:1190px"><img src="{ph(eid)}">
  <div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 58%,{bg} 99%)"></div></div>
{badge(800, 190, bfill, MOKKA)}
<div class="a" style="left:70px;right:70px;top:1130px;text-align:center">{big}</div>
<div class="a cap" style="left:0;right:0;top:1475px;text-align:center;font-size:27px;color:{acc}">{sub}</div>"""
    return page(b, bg, ink)

def card(eid, n, total, day, when, title, venue, price, credit="Foto: Louco"):
    b = f"""
<div class="a mast"><span class="it" style="font-size:44px;letter-spacing:0;text-transform:none;font-weight:400">{n:02d}<span style="opacity:.45"> / {total:02d}</span></span><i></i><span>{day}</span></div>
<div class="a arch" style="left:110px;top:310px;width:860px;height:860px"><img src="{ph(eid)}"></div>
<div class="a credit" style="right:130px;top:1130px">{credit}</div>
<div class="a pill" style="left:150px;top:1110px;background:{ROSE};color:{MOKKA}">{when}</div>
<div class="a se" style="left:110px;right:150px;top:1215px;font-size:76px;line-height:1.02">{title}</div>
<div class="a" style="left:110px;right:150px;top:1418px;display:flex;justify-content:space-between;align-items:center">
  <span class="cap" style="font-size:25px;color:{BORD}">{venue}</span>
  <span class="it" style="font-size:52px;font-weight:400;white-space:nowrap">{price}</span></div>"""
    return page(b, CREAM, MOKKA)

def outro(eids):
    arches = "".join(f'<div class="a arch" style="left:{130 + k * 290}px;top:{360 + (k % 2) * 60}px;width:240px;height:330px"><img src="{ph(e)}"></div>' for k, e in enumerate(eids))
    b = f"""
<div class="a mast"><span>frankfurt for girls</span><i></i><span style="letter-spacing:.18em">bis bald</span></div>
{arches}
<div class="a" style="left:80px;right:80px;top:860px;text-align:center">
  <div class="it" style="font-size:92px;line-height:1.05">Mit wem</div>
  <div class="se" style="font-size:150px;line-height:.95;font-style:italic">gehst du hin?</div>
  <div style="font-size:40px;margin-top:46px;font-weight:500">Markier deine Girls ♡</div></div>
<div class="a" style="left:0;right:0;top:1330px;text-align:center"><span class="pill" style="background:{MOKKA};color:{CREAM}">Tickets · Link in Bio</span></div>
<div class="a cap" style="left:0;right:0;top:1452px;text-align:center;font-size:26px;color:{BORD}">@frankfurtforgirls</div>"""
    return page(b, ROSE, MOKKA)

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    frames = {
        "1_hook_wochenende": hook("wochenende"),
        "2_hook_monat": hook("monat"),
        "3_hook_girlsnight": hook("girlsnight"),
        "4_karte_a": card("evnt_vl0txivvtx", 2, 5, "Freitag", "Fr 18.12. · 20 Uhr", "Die Acht Frauen", "Kulturhaus Frankfurt", "25 €"),
        "5_karte_b": card("evnt_mg55zktntr", 1, 3, "Dienstag", "Di 15.12. · 20 Uhr", "Paula Lambert live", "Batschkapp", "Tickets"),
        "6_outro": outro(["evnt_vl0txivvtx", "evnt_mg55zktntr", "evnt_mkyymlnyao"]),
    }
    for k, v in frames.items():
        (OUT / f"{k}.html").write_text(v, encoding="utf8")
