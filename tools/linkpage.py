"""Link-in-Bio-Seite aus den Reels eines Accounts (GitHub Pages).

Liest accounts/<handle>/posts/<format>/<start>/plan.json, nimmt je Format den aktuellen Lauf (Ende >= heute)
und baut statische Seiten: Startseite mit Kategorien (Heute, Diese Woche, Wochenende, Monat …) und je Kategorie
eine Event-Liste mit Foto, Zeit, Ort, Preis und Link zu Tickets/Infos beim Veranstalter.
Nur Events aus den Plänen (= aus Louco, = aus den Videos). Fotos werden heruntergeladen und verkleinert.

Aufruf: python tools/linkpage.py <handle> <zielordner> [--today YYYY-MM-DD] [--no-download]
"""
import argparse, datetime, hashlib, html, io, json, pathlib, re, shutil, sys, urllib.request, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
BERLIN = zoneinfo.ZoneInfo("Europe/Berlin")
WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
# Reihenfolge und Namen der Kategorien
# Kategorien (immer sichtbar), berechnet nach Datum aus allen Events der aktuellen Reels
CATS = [("heute", "Heute"), ("morgen", "Morgen"), ("wochenende", "Dieses Wochenende"), ("woche", "Diese Woche"),
        ("monat", "Diesen Monat")]

# Eigene Seite je Account (Carl, 08.12.2026): Farben, Schriften, Logo und Texte des Accounts.
# events.frankfurt liegt im Hauptverzeichnis, die anderen unter /<handle>/.
THEMES = {
    "events.frankfurt": dict(path="", title="events.frankfurt", tagline="Was geht in Frankfurt? Alle Events aus unseren Reels.",
        acc="#E1251B", bg="#F4F1EA", ink="#1C1C1E", mute="#6B675F", line="#E2DCD0", top_fg="#FFFFFF", hot_fg="#FFFFFF",
        disp=("archivo-black.woff2", 400, "normal"), body=("space-grotesk-500.woff2", "space-grotesk-700.woff2"), upper=True, radius=18, avatar="cover", h1em=11.7, h1max=34),
    "frankfurtforgirls": dict(path="frankfurtforgirls/", title="frankfurt for girls", tagline="Schöne Pläne für dich und deine Mädels – alles aus unseren Reels.",
        acc="#7A2E3A", bg="#F6EFE6", ink="#3B2A24", mute="#7B6A62", line="#EAD9CF", top="#F2C6CF", top_fg="#3B2A24", hot_fg="#F6EFE6",
        disp=("fraunces-600i.woff2", 600, "italic"), body=("dm-sans-500.woff2", "dm-sans-700.woff2"), upper=False, radius=26, avatar="cover", h1em=8.3, h1max=38),
    "069studentlife": dict(path="069studentlife/", title="069studentlife", tagline="Frankfurt mit Studi-Budget – alles aus unseren Reels.",
        acc="#D7261E", bg="#F7F0E7", ink="#1C1C1E", mute="#5F5A52", line="#E6DCCB", top="#F4E04D", top_fg="#1C1C1E", hot_fg="#FFFFFF",
        disp=("unbounded-900.woff2", 900, "normal"), body=("manrope-700.woff2", "manrope-800.woff2"), upper=True, radius=6, avatar="cover", h1em=11.6, h1max=34),
    "069millenials": dict(path="069millenials/", title="069millenials", tagline="Raus aus dem Alltag – alles aus unseren Reels.",
        acc="#FF5A1F", bg="#0B0B0B", ink="#EDEDE6", mute="#A3A39B", line="#2A2A28", card="#161616", top="#0B0B0B", top_fg="#EDEDE6", hot_fg="#0B0B0B",
        disp=("anton.woff2", 400, "normal"), body=("space-mono-400.woff2", "space-mono-700.woff2"), upper=True, radius=0, avatar="cover", h1em=5.7, h1max=44),
}

esc = lambda s: html.escape(str(s or ""), quote=True)
D = lambda s: datetime.date.fromisoformat(s[:10])


def runs(handle, today):
    """Alle Läufe, deren Zeitraum noch nicht vorbei ist (jedes Format)."""
    out = []
    for p in sorted((ROOT / "accounts" / handle / "posts").glob("*/*/plan.json")):
        plan = json.loads(p.read_text(encoding="utf8"))
        if D(plan["end"]) >= today and plan.get("format") != "top5":   # Top-5-Listen: eigener Bereich (top5_lists)
            out.append(plan)
    return out


def ranges(today):
    """Zeitraum je Kategorie, jeweils ab heute."""
    fri = today + datetime.timedelta(days=(4 - today.weekday()) % 7) if today.weekday() < 4 else today
    sun = today + datetime.timedelta(days=6 - today.weekday())
    last = (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
    return {"heute": (today, today), "morgen": (today + datetime.timedelta(days=1),) * 2,
            "wochenende": (fri, sun), "woche": (today, sun), "monat": (today, last)}


def link_of(e):
    """Louco hat immer Vorrang (Carl, 07.12.2026): Louco-Events verlinken auf die Louco-Seite – auch wenn Louco selbst
    weiter zu einem Ticketshop führt (Affiliate). Nur Events anderer Anbieter bekommen deren offizielle Seite."""
    if e.get("extern"):
        return ((e["url"], "Tickets & Infos") if (e.get("url") or "").startswith("https://") else (None, None))
    L = e.get("louco") or {}
    u = e.get("share_url") or L.get("share_url")
    if u and u.startswith("https://"):
        return u, "Tickets & Infos"
    for t in L.get("ticket_links") or []:
        u = t if isinstance(t, str) else (t or {}).get("url")
        if u and u.startswith("https://"):
            return u, "Tickets"
    return None, None


def image_url(e):
    if e.get("extern"):
        return e.get("photo_url")
    L = e.get("louco") or {}
    media = [m for m in L.get("media") or [] if not m.get("url", "").lower().split("?")[0].endswith((".mp4", ".mov", ".webm"))]
    for slot in ("card", "hero", "details"):
        for m in media:
            if m.get("slot") == slot and m.get("ratio") == "16:9":
                return m["url"]
    return media[0]["url"] if media else None


def fetch_img(url, dest_dir, download):
    if not url or not download:
        return None
    name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg"
    dest = dest_dir / name
    if dest.exists():
        return name
    try:
        from PIL import Image
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link page builder)"})
        data = urllib.request.urlopen(req, timeout=30).read()
        im = Image.open(io.BytesIO(data)).convert("RGB")
        im.thumbnail((900, 900))
        dest_dir.mkdir(parents=True, exist_ok=True)
        im.save(dest, "JPEG", quality=80, optimize=True, progressive=True)
        return name
    except Exception as x:
        print("Bild nicht geladen:", url[:80], x, file=sys.stderr)
        return None


def when_text(e, plan):
    d = D(e["date"])
    t = e.get("time") or ""
    if not t:
        import re
        m = re.search(r"(\d{1,2}[:.]\d{2})\s*Uhr", e.get("info") or "")
        t = m.group(1).replace(".", ":") if m else ""
    if e.get("multi"):
        return f"{WD[D(plan['start']).weekday()]}–{WD[D(plan['end']).weekday()]}", d, t
    return f"{WD[d.weekday()]} {d.day}.{d.month}.", d, t


def venue_price(e):
    info = [x.strip() for x in (e.get("info") or "").split("·")]
    venue = e.get("venue") or next((x for x in info if x and "Uhr" not in x and "€" not in x and "frei" not in x.lower()), "")
    price = e.get("price") or next((x for x in info if "€" in x or "frei" in x.lower()), "")
    return venue, price


def collect(handle, today, img_dir, download):
    pool = {}                                   # Event-ID → Eintrag (aus allen aktuellen Reels, ohne Doppelte)
    for plan in runs(handle, today):
        ps, pe = D(plan["start"]), D(plan["end"])
        for e in plan["events"]:
            d = D(e["date"])
            multi = bool(e.get("multi"))
            span = (max(ps, d), pe) if multi else (d, d)
            if span[1] < today or e["id"] in pool:
                continue
            w, _, t = when_text(e, plan)
            venue, price = venue_price(e)
            url, label = link_of(e)
            kind = e.get("kind") or e.get("tag") or ""
            pool[e["id"]] = {"id": e["id"], "title": e.get("title") or e.get("name"), "when": w, "time": t, "date": d.isoformat(),
                             "span": [span[0].isoformat(), span[1].isoformat()], "venue": venue, "price": price,
                             "kind": "" if kind in ("Event", "Events") else kind, "url": url, "label": label,
                             "img": fetch_img(image_url(e), img_dir, download), "multi": multi}
    cats = {}
    for key, (a, b) in ranges(today).items():
        items = [it for it in pool.values() if D(it["span"][0]) <= b and D(it["span"][1]) >= a]
        items.sort(key=lambda x: (x["multi"], x["date"], x["time"] or "99"))
        cats[key] = {"range": (a, b), "items": items}
    collect.pool = sorted(pool.values(), key=lambda x: (x["multi"], x["date"], x["time"] or "99"))
    return cats


def slug(t):
    t = t.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-") or "liste"


def top5_lists(handle, today, img_dir, download):
    """Top-5-Listen (Carl, 17.12.2026): je Thema die neueste schon gepostete Liste (Datum <= heute), neueste zuerst.
    Daten aus posts/top5/<datum>/spots.json; Links gehen auf die offizielle Website des Spots."""
    by = {}
    for p in sorted((ROOT / "accounts" / handle / "posts" / "top5").glob("*/spots.json")):
        d = D(p.parent.name)
        if d > today:
            continue
        data = json.loads(p.read_text(encoding="utf8"))
        by[slug(data["thema"])] = (d, data)
    out = []
    for sl, (d, data) in sorted(by.items(), key=lambda x: x[1][0], reverse=True):
        spots = []
        for s in sorted(data["spots"], key=lambda x: x["rang"]):
            web = s.get("website") or ""
            spots.append({"rang": s["rang"], "name": s["name"], "meta": " · ".join(x for x in [s.get("stadtteil"), s.get("art")] if x),
                          "adresse": s.get("adresse") or "", "chips": [v["text"] for v in s["vorteile"]],
                          "url": web if web.startswith("https://") else None,
                          "img": fetch_img(((s.get("fotos") or [{}])[0]).get("url"), img_dir, download)})
        out.append({"slug": sl, "thema": data["thema"], "date": d, "spots": spots})
    return out


def rng(a, b):
    if a == b:
        return f"{WD[a.weekday()]}, {a.day}. {MON[a.month - 1]}"
    if a.month == b.month:
        return f"{a.day}.–{b.day}. {MON[a.month - 1]}"
    return f"{a.day}. {MON[a.month - 1]} – {b.day}. {MON[b.month - 1]}"


CSS = """
@font-face{font-family:DI;font-weight:%(dw)s;font-style:%(ds)s;src:url(%(r)sassets/%(df)s) format('woff2');font-display:swap}
@font-face{font-family:BO;font-weight:500;src:url(%(r)sassets/%(b1)s) format('woff2');font-display:swap}
@font-face{font-family:BO;font-weight:700;src:url(%(r)sassets/%(b2)s) format('woff2');font-display:swap}
:root{--red:%(acc)s;--cream:%(bg)s;--ink:%(ink)s;--mute:%(mute)s;--line:%(line)s;--card:%(card)s;--top:%(top)s;--topfg:%(top_fg)s;--hotfg:%(hot_fg)s;--rad:%(radius)spx}
*{box-sizing:border-box;margin:0}
body{background:var(--cream);color:var(--ink);font:500 16px/1.45 BO,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:560px;margin:0 auto;padding:0 18px 48px}
.top{background:var(--top);color:var(--topfg);padding:28px 20px 26px;text-align:center;overflow:hidden}
.top img{display:block;margin:0 auto;width:96px;height:96px;border-radius:50%%;object-fit:%(avatar)s;box-shadow:0 0 0 3px var(--topfg)}
.top h1{font:%(dw)s %(ds)s 30px/1.1 DI,Impact,sans-serif;text-transform:%(tt)s;margin:16px auto 0;max-width:520px;overflow-wrap:anywhere;text-wrap:balance}
.top h1.fit{font-size:min(%(h1max)spx,calc((min(100vw,560px) - 44px) / %(h1em)s));white-space:nowrap}
.top p{opacity:.9;margin:8px auto 0;max-width:400px;font-size:15px;text-wrap:balance}
.back{display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:15px;color:var(--topfg);margin-bottom:10px;min-height:44px}
.cats{display:grid;gap:12px;margin-top:22px}
.cat{display:flex;align-items:center;justify-content:space-between;gap:14px;background:var(--card);border:1.5px solid var(--line);border-radius:var(--rad);padding:18px 20px;min-height:76px}
.cat:active,.cat:hover{border-color:var(--ink)}
.cat>span:first-child{min-width:0}
.cat b{display:block;font:%(dw)s %(ds)s clamp(18px,5.4vw,22px)/1.15 DI,Impact,sans-serif;text-transform:%(tt)s;text-wrap:balance}
.cat small{color:var(--mute);font-size:14px}
.cat .n{flex:none;min-width:44px;height:44px;border-radius:999px;background:var(--red);color:var(--hotfg);display:grid;place-items:center;font-weight:700}
.cat.zero{opacity:.55}.cat.zero .n{background:var(--line);color:var(--mute)}
.cat.hot{background:var(--red);color:var(--hotfg);border-color:var(--red)}.cat.hot small{color:var(--hotfg);opacity:.85}.cat.hot .n{background:var(--hotfg);color:var(--red)}
.list{display:grid;gap:14px;margin-top:20px}
.ev{background:var(--card);border:1.5px solid var(--line);border-radius:var(--rad);overflow:hidden}
.ev .ph{aspect-ratio:16/9;background:var(--red) center/cover no-repeat;display:flex;align-items:flex-end;padding:12px}
.ev .ph.none{background:var(--red)}
.ev .ph span{background:var(--cream);color:var(--ink);font-weight:700;font-size:13px;padding:4px 10px;border-radius:999px}
.ev .bd{padding:14px 16px 16px}
.ev .wh{color:var(--red);font-weight:700;font-size:14px;text-transform:uppercase;letter-spacing:.02em}
.ev h2{font-size:19px;line-height:1.25;margin-top:4px}
.ev .mt{color:var(--mute);font-size:14px;margin-top:4px}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:12px;min-height:46px;border-radius:999px;background:var(--ink);color:var(--cream);font-weight:700}
.empty{text-align:center;color:var(--mute);margin-top:30px}
.foot{text-align:center;color:var(--mute);font-size:13px;margin-top:28px;text-wrap:balance}
.foot a{text-decoration:underline}
.sec{font:%(dw)s %(ds)s 20px/1.2 DI,Impact,sans-serif;text-transform:%(tt)s;margin:30px 2px 0}
.ev .ph .rk{background:var(--red);color:var(--hotfg);font:%(dw)s %(ds)s 20px/1 DI,Impact,sans-serif;padding:8px 12px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chips span{background:var(--cream);border:1px solid var(--line);border-radius:999px;padding:4px 10px;font-size:13px;font-weight:700}
"""


JS = r"""<script>(function(){
var D=window.LP;if(!D)return;var WD=["So","Mo","Di","Mi","Do","Fr","Sa"],MON=["Januar","Februar","März","April","Mai","Juni","Juli","August","September","Oktober","November","Dezember"];
var NAMES={heute:"Heute",morgen:"Morgen",wochenende:"Dieses Wochenende",woche:"Diese Woche",monat:"Diesen Monat"},ORDER=["heute","morgen","wochenende","woche","monat"];
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
var iso=new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Berlin"}).format(new Date());if(iso<D.built)return;
function dt(s){var a=s.split("-");return new Date(Date.UTC(+a[0],a[1]-1,+a[2]))}function fm(d){return d.toISOString().slice(0,10)}
function add(d,n){return new Date(d.getTime()+n*864e5)}var t=dt(iso),wd=t.getUTCDay(),mo=(wd+6)%7;
var sun=add(t,6-mo),fri=mo<4?add(t,4-mo):t,last=new Date(Date.UTC(t.getUTCFullYear(),t.getUTCMonth()+1,0));
var R={heute:[t,t],morgen:[add(t,1),add(t,1)],wochenende:[fri,sun],woche:[t,sun],monat:[t,last]};
function rng(a,b){if(fm(a)==fm(b))return WD[a.getUTCDay()]+", "+a.getUTCDate()+". "+MON[a.getUTCMonth()];
 return a.getUTCMonth()==b.getUTCMonth()?a.getUTCDate()+".–"+b.getUTCDate()+". "+MON[a.getUTCMonth()]:a.getUTCDate()+". "+MON[a.getUTCMonth()]+" – "+b.getUTCDate()+". "+MON[b.getUTCMonth()]}
function items(k){var a=fm(R[k][0]),b=fm(R[k][1]);return D.pool.filter(function(x){return x.span[0]<=b&&x.span[1]>=a&&x.span[1]>=iso})}
var nav=document.querySelector(".cats");if(nav){nav.innerHTML=ORDER.map(function(k){var n=items(k).length;
 return '<a class="cat'+(n?(k=="heute"?" hot":""):" zero")+'" href="'+k+'/"><span><b>'+NAMES[k]+'</b><small>'+rng(R[k][0],R[k][1])+'</small></span><span class="n">'+n+'</span></a>'}).join("")}
var list=document.querySelector(".list");if(list&&D.cat){var L=items(D.cat);var h=document.querySelector(".top p");if(h)h.textContent=rng(R[D.cat][0],R[D.cat][1]);
 list.innerHTML=L.length?L.map(function(it){var wh=it.when+(it.time&&!it.multi?" · "+it.time+" Uhr":""),meta=[it.venue,it.price].filter(Boolean).join(" · ");
 return '<article class="ev"><div class="ph'+(it.img?"":" none")+'"'+(it.img?' style="background-image:url(../img/'+esc(it.img)+')"':"")+'>'+(it.kind?"<span>"+esc(it.kind)+"</span>":"")+
 '</div><div class="bd"><div class="wh">'+esc(wh)+'</div><h2>'+esc(it.title)+'</h2><div class="mt">'+esc(meta)+'</div>'+
 (it.url?'<a class="btn" href="'+esc(it.url)+'" target="_blank" rel="noopener">'+esc(it.label)+' →</a>':"")+'</div></article>'}).join(""):
 '<p class="empty">Hierfür gibt es gerade noch keine Events in unseren Reels.<br>Schau bald wieder rein.</p>'}
})();</script>"""


def page(title, body, r, desc):
    return f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}"><meta name="theme-color" content="{page.th['acc']}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{r}assets/logo.png"><link rel="icon" href="{r}assets/logo.png?v={page.lv}">
<style>{CSS % dict(page.vars, r=r)}</style></head><body>{body}{page.data}{JS}</body></html>"""


def build(handle, out, today, download):
    th = THEMES[handle]
    out = pathlib.Path(out) / th["path"]
    page.th = th
    page.vars = dict(acc=th["acc"], bg=th["bg"], ink=th["ink"], mute=th["mute"], line=th["line"], card=th.get("card", "#FFFFFF"),
                     top=th.get("top", th["acc"]), top_fg=th["top_fg"], hot_fg=th["hot_fg"], radius=th["radius"], avatar=th["avatar"],
                     df=th["disp"][0], dw=th["disp"][1], ds=th["disp"][2], b1=th["body"][0], b2=th["body"][1],
                     tt="uppercase" if th["upper"] else "none", h1em=th["h1em"], h1max=th["h1max"])
    for sub in ["heute", "morgen", "woche", "wochenende", "monat", "girlsnight", "studipartys", "feierabend", "top5", "img"]:
        shutil.rmtree(out / sub, ignore_errors=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    A = ROOT / "tools" / "linkpage_assets"     # Schriften + Logo liegen im Repo (efa/assets und .assets sind nicht eingecheckt)
    for f in [th["disp"][0], *th["body"]]:
        shutil.copy(A / f, out / "assets" / f)
    shutil.copy(A / f"logo_{handle}.png", out / "assets" / "logo.png")
    page.lv = hashlib.sha1((A / f"logo_{handle}.png").read_bytes()).hexdigest()[:8]   # neues Logo sofort sichtbar (Cache)

    cats = collect(handle, today, out / "img", download)
    data = lambda cat=None: "<script>window.LP=" + json.dumps({"built": today.isoformat(), "cat": cat, "pool": collect.pool},
                                                               ensure_ascii=False).replace("</", "<\\/") + "</script>"
    page.data = data()
    head = lambda r, sub, back=False: (f'<header class="top">{"<a class=back href=" + chr(34) + r + chr(34) + ">← Alle Kategorien</a><br>" if back else ""}'
                                       f'<img src="{r}assets/logo.png?v={page.lv}" alt="{esc(th['title'])}" width="96" height="96">'
                                       f'<h1{" class=fit" if not back else ""}>{esc(sub[0])}</h1><p>{esc(sub[1])}</p></header>')
    foot = (f'<p class="foot">Alle Events aus unseren Reels · Stand {today.day}.{today.month}.{today.year}<br>'
            f'<a href="https://www.instagram.com/{handle}/">@{handle} auf Instagram</a></p>')

    tiles = ""
    for key, name in CATS:
        c = cats[key]
        cls = " zero" if not c["items"] else (" hot" if key == "heute" else "")
        tiles += (f'<a class="cat{cls}" href="{key}/"><span><b>{esc(name)}</b>'
                  f'<small>{esc(rng(*c["range"]))}</small></span><span class="n">{len(c["items"])}</span></a>')
    lists = top5_lists(handle, today, out / "img", download)
    t5 = ""
    if lists:
        t5 = '<h2 class="sec">Top-5-Listen</h2><nav class="cats t5">' + "".join(
            f'<a class="cat" href="top5/{L["slug"]}/"><span><b>Top 5 {esc(L["thema"])}</b><small>in Frankfurt</small></span><span class="n">5</span></a>'
            for L in lists) + "</nav>"
    body = head("", (th["title"], th["tagline"])) + \
        f'<main class="wrap"><nav class="cats">{tiles or "<p class=empty>Gerade keine Events – schau bald wieder rein.</p>"}</nav>{t5}{foot}</main>'
    (out / "index.html").write_text(page(f"{th['title']} – Events in Frankfurt", body, "", f"Alle Events aus den Reels von @{handle}: heute, diese Woche, am Wochenende."), encoding="utf8")

    for key, name in CATS:
        c, cards = cats[key], ""
        for it in c["items"]:
            ph = f'style="background-image:url(../img/{esc(it["img"])})"' if it["img"] else ""
            meta = " · ".join(x for x in [it["venue"], it["price"]] if x)
            wh = it["when"] + (f" · {it['time']} Uhr" if it["time"] and not it["multi"] else "")
            btn = (f'<a class="btn" href="{esc(it["url"])}" target="_blank" rel="noopener">{esc(it["label"])} →</a>' if it["url"] else "")
            cards += (f'<article class="ev"><div class="ph{"" if it["img"] else " none"}" {ph}>'
                      f'{"<span>" + esc(it["kind"]) + "</span>" if it["kind"] else ""}</div>'
                      f'<div class="bd"><div class="wh">{esc(wh)}</div><h2>{esc(it["title"])}</h2>'
                      f'<div class="mt">{esc(meta)}</div>{btn}</div></article>')
        if not cards:
            cards = '<p class="empty">Hierfür gibt es gerade noch keine Events in unseren Reels.<br>Schau bald wieder rein.</p>'
        body = head("../", (name, rng(*c["range"])), back=True) + f'<main class="wrap"><section class="list">{cards}</section>{foot}</main>'
        page.data = data(key)
        (out / key).mkdir(exist_ok=True)
        (out / key / "index.html").write_text(page(f"{name} · {th['title']}", body, "../", f"{name} in Frankfurt: {len(c['items'])} Events."), encoding="utf8")

    for L in lists:
        cards = ""
        for it in L["spots"]:
            ph = f'style="background-image:url(../../img/{esc(it["img"])})"' if it["img"] else ""
            chips = "".join(f"<span>{esc(c)}</span>" for c in it["chips"])
            btn = f'<a class="btn" href="{esc(it["url"])}" target="_blank" rel="noopener">Website →</a>' if it["url"] else ""
            cards += (f'<article class="ev"><div class="ph{"" if it["img"] else " none"}" {ph}><span class="rk">#{it["rang"]}</span></div>'
                      f'<div class="bd"><div class="wh">{esc(it["meta"])}</div><h2>{esc(it["name"])}</h2>'
                      f'<div class="chips">{chips}</div><div class="mt">{esc(it["adresse"])}</div>{btn}</div></article>')
        name = f"Top 5 {L['thema']}"
        body = (f'<header class="top"><a class=back href="../../">← Alle Kategorien</a><br><img src="../../assets/logo.png?v={page.lv}" alt="{esc(th["title"])}" width="96" height="96">'
                f'<h1>{esc(name)}</h1><p>in Frankfurt</p></header><main class="wrap"><section class="list">{cards}</section>{foot}</main>')
        page.data = ""
        (out / "top5" / L["slug"]).mkdir(parents=True, exist_ok=True)
        (out / "top5" / L["slug"] / "index.html").write_text(page(f"{name} · {th['title']}", body, "../../", f"{name} in Frankfurt – die Liste aus unserem Reel."), encoding="utf8")

    (out / "events.json").write_text(json.dumps({"handle": handle, "built": today.isoformat(),
        "categories": {k: {"range": [v["range"][0].isoformat(), v["range"][1].isoformat()], "items": v["items"]} for k, v in cats.items()}},
        ensure_ascii=False, indent=1), encoding="utf8")
    (out / ".nojekyll").write_text("")
    if not th["path"]:
      (out / "404.html").write_text('<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=/">'
                                  '<title>events.frankfurt</title><a href="/">Zur Startseite</a>', encoding="utf8")
    print(f"{handle}: {', '.join(f'{k} {len(v['items'])}' for k, v in cats.items()) or 'keine Events'} → {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("handle"); ap.add_argument("out")
    ap.add_argument("--today"); ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    today = D(a.today) if a.today else datetime.datetime.now(BERLIN).date()
    build(a.handle, a.out, today, not a.no_download)
