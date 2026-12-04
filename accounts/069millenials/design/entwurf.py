"""069millenials – Design „Indie Sleaze“ (Reel 1080x1920, statische Entwurfs-Frames).
Blitzlicht-Schnappschüsse mit weißem Rand und orangem Digicam-Datumsstempel, Schwarz, Neon-Orange, Edding-Kritzeleien.
Farben: Schwarz #0B0B0B, Off-White #EDEDE6, Neon-Orange #FF5A1F. Schriften: Anton, Space Mono, Rock Salt.
Sicherer Bereich: Inhalt zwischen y≈220 und y≈1500, rechts 120 px frei."""
import json, pathlib

OUT = pathlib.Path(__file__).parent / "out_millenials"
BLK, WHT, ORG = "#0B0B0B", "#EDEDE6", "#FF5A1F"
P = json.load(open(pathlib.Path(__file__).parent / "picked.json"))

CSS = f"""
@font-face{{font-family:A;src:url(../fonts/anton-latin-400-normal.woff2)}}
@font-face{{font-family:M;src:url(../fonts/space-mono-latin-400-normal.woff2);font-weight:400}}
@font-face{{font-family:M;src:url(../fonts/space-mono-latin-700-normal.woff2);font-weight:700}}
@font-face{{font-family:R;src:url(../fonts/rock-salt-latin-400-normal.woff2)}}
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1080px;height:1920px;overflow:hidden}}
body{{position:relative;background:{BLK};color:{WHT};font-family:M}}
body::after{{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;mix-blend-mode:screen;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='1.1' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .13 0'/></filter><rect width='300' height='300' filter='url(%23n)'/></svg>")}}
.a{{position:absolute}}
.snap{{position:absolute;background:#f4f4ef;padding:18px 18px 18px;box-shadow:0 30px 60px rgba(0,0,0,.6)}}
.snap .ph{{position:relative;width:100%;height:100%;overflow:hidden;background:#222}}
.snap img{{width:100%;height:100%;object-fit:cover;display:block;filter:contrast(1.22) saturate(1.18) brightness(1.04)}}
.snap .ph::before{{content:"";position:absolute;inset:0;z-index:1;background:radial-gradient(ellipse at 50% 38%,rgba(255,255,255,.28),rgba(255,255,255,0) 45%),radial-gradient(ellipse at 50% 50%,rgba(0,0,0,0) 55%,rgba(0,0,0,.55) 100%);mix-blend-mode:normal}}
.stamp{{position:absolute;z-index:2;right:26px;bottom:20px;font-family:M;font-weight:700;font-size:40px;color:#FF8A2A;letter-spacing:.06em;text-shadow:0 0 8px rgba(255,110,20,.9),0 0 2px #ffb36b}}
.rec{{left:80px;top:232px;font-weight:700;font-size:28px;letter-spacing:.12em;display:flex;align-items:center;gap:14px}}
.rec b{{width:22px;height:22px;border-radius:50%;background:{ORG};box-shadow:0 0 14px {ORG}}}
.tr{{right:140px;top:232px;font-weight:700;font-size:28px;letter-spacing:.12em}}
.big{{font-family:A;text-transform:uppercase;line-height:.86;letter-spacing:.005em}}
.scr{{font-family:R;color:{ORG};line-height:1.15}}
.mono{{font-family:M;font-weight:700;letter-spacing:.08em;text-transform:uppercase}}
.credit{{position:absolute;z-index:2;left:24px;bottom:22px;font-size:17px;color:#fff;opacity:.8}}
"""

def page(body):
    return f"<!doctype html><html><head><meta charset=utf-8><style>{CSS}</style></head><body>{body}</body></html>"

def ph(eid):
    return "../img/" + pathlib.Path(P[eid]["photo"]).name

def snap(eid, x, y, w, h, rot, stamp, credit="Foto: Louco"):
    return (f'<div class="snap" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;transform:rotate({rot}deg)">'
            f'<div class="ph"><img src="{ph(eid)}"><div class="stamp">{stamp}</div><div class="credit">{credit}</div></div></div>')

def scribble_circle(x, y, w, h, rot=-4):
    return (f'<svg class="a" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" width="{w}" height="{h}" viewBox="0 0 200 100" preserveAspectRatio="none">'
            f'<path d="M30,18 C80,2 170,6 188,40 C204,76 140,96 90,94 C34,92 4,74 10,46 C14,26 50,12 110,10" fill="none" stroke="{ORG}" stroke-width="4.5" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')

def underline(x, y, w, rot=-2):
    return (f'<svg class="a" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" width="{w}" height="40" viewBox="0 0 300 40" preserveAspectRatio="none">'
            f'<path d="M4,22 C80,10 170,12 296,16 M30,32 C110,24 200,24 280,28" fill="none" stroke="{ORG}" stroke-width="5" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')

HOOKS = {
    "woche":      ("DIE WOCHE",  205, "14.–20.12.", "evnt_n1svp7qwkg", "'26 12 20", "5 abende, null ausreden"),
    "wochenende": ("WOCHENENDE", 190, "18.–20.12.", "evnt_mkycx9rk94", "'26 12 18", "keiner feiert wie millennials"),
    "monat":      ("JANUAR",     200, "JAN 2027",   "evnt_aum90kbun8", "'27 01 01", "der monat in 8 nächten"),
    "feierabend": ("FEIERABEND", 190, "MO–DO AB 18", "evnt_gqyy6b4md4", "'26 12 18", "nach der arbeit noch raus?"),
}

def hook(fmt):
    word, size, rng, eid, st, scr = HOOKS[fmt]
    # Wörter mit Trennstelle werden zweizeilig gesetzt, sonst einzeilig
    word_html = word.replace("&shy;", "<br>") if "&shy;" in word else word
    b = f"""
<div class="a rec" style="top:160px"><b></b>REC</div><div class="a tr" style="top:160px">{rng}</div>
{snap(eid, 30, 215, 1020, 1120, -2.5, st)}
<div class="a big" style="left:70px;right:110px;top:1245px;font-size:{size}px;white-space:nowrap;text-shadow:0 10px 30px rgba(0,0,0,.6);transform:rotate(-2deg)">{word_html}</div>
<div class="a scr" style="left:90px;right:140px;top:1438px;font-size:36px;transform:rotate(-3deg)">{scr}</div>
{underline(90, 1492, 620)}"""
    return page(b)

def card(eid, n, total, day, title, meta, price, st, tsize=118):
    b = f"""
<div class="a rec"><b></b>{n:02d}/{total:02d}</div><div class="a tr" style="color:{ORG}">{day}</div>
{snap(eid, 100, 290, 860, 790, 2.2, st)}
<div class="a big" style="left:80px;right:140px;top:1150px;font-size:{tsize}px">{title}</div>
<div class="a mono" style="left:84px;top:1388px;font-size:28px;opacity:.85">{meta}</div>
<div class="a scr" style="right:150px;top:1236px;font-size:46px;transform:rotate(-8deg);display:none">{price}</div>
<div class="a scr" style="left:110px;top:1452px;font-size:40px;transform:rotate(-4deg);white-space:nowrap">{price}</div>
{scribble_circle(76, 1428, 300, 104, -4)}"""
    return page(b)

def outro(eids):
    snaps = (snap(eids[0], 110, 330, 470, 470, -7, "'26 12 18") + snap(eids[1], 500, 380, 470, 470, 5, "'26 12 20")
             + snap(eids[2], 300, 640, 470, 470, -1.5, "'26 12 18"))
    b = f"""
<div class="a rec"><b></b>REC</div><div class="a tr">SEE YOU THERE</div>
{snaps}
<div class="a big" style="left:70px;right:110px;top:1130px;font-size:170px;transform:rotate(-2deg)">WER KOMMT<br>MIT?</div>
<div class="a scr" style="left:90px;top:1430px;font-size:38px;transform:rotate(-3deg)">schick's deiner crew →</div>
<div class="a mono" style="left:84px;top:1505px;font-size:24px;opacity:.7">@069MILLENIALS · TICKETS: LINK IN BIO</div>"""
    return page(b)

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    frames = {f"{i + 1}_hook_{f}": hook(f) for i, f in enumerate(HOOKS)}
    frames["5_karte_a"] = card("evnt_mkycx9rk94", 1, 5, "FREITAG", "17 Jahre Alex<br>im Westerland", "BATSCHKAPP · FR 18.12. · 19:30", "29,85 €", "'26 12 18", 112)
    frames["6_karte_b"] = card("evnt_n1svp7qwkg", 4, 5, "SONNTAG", "Bird's View", "NACHTLEBEN · SO 20.12. · 20:00", "27,90 €", "'26 12 20", 150)
    frames["7_outro"] = outro(["evnt_aum90kbun8", "evnt_n1svp7qwkg", "evnt_mkycx9rk94"])
    for k, v in frames.items():
        (OUT / f"{k}.html").write_text(v, encoding="utf8")
