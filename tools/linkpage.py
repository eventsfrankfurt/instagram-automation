"""Link-in-Bio-Seite aus den Reels eines Accounts (GitHub Pages).

Liest accounts/<handle>/posts/<format>/<start>/plan.json, nimmt je Format den aktuellen Lauf (Ende >= heute)
und baut statische Seiten: Startseite mit Kategorien (Heute, Diese Woche, Wochenende, Monat …) und je Kategorie
eine Event-Liste mit Foto, Zeit, Ort, Preis und Link zu Tickets/Infos beim Veranstalter.
Nur Events aus den Plänen (= aus Louco, = aus den Videos). Fotos werden heruntergeladen und verkleinert.

Aufruf: python tools/linkpage.py <handle> <zielordner> [--today YYYY-MM-DD] [--no-download]
"""
import argparse, datetime, hashlib, html, io, json, pathlib, shutil, sys, urllib.request, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
BERLIN = zoneinfo.ZoneInfo("Europe/Berlin")
WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
# Reihenfolge und Namen der Kategorien
# Kategorien (immer sichtbar), berechnet nach Datum aus allen Events der aktuellen Reels
CATS = [("heute", "Heute"), ("morgen", "Morgen"), ("wochenende", "Dieses Wochenende"), ("woche", "Diese Woche"),
        ("monat", "Diesen Monat")]
# Louco-Seite nur als Ersatz, wenn es keinen Ticket-Link gibt (Captions/Bio ohne Louco-Werbung bis Phase 2)
LOUCO_FALLBACK = True

esc = lambda s: html.escape(str(s or ""), quote=True)
D = lambda s: datetime.date.fromisoformat(s[:10])


def runs(handle, today):
    """Alle Läufe, deren Zeitraum noch nicht vorbei ist (jedes Format)."""
    out = []
    for p in sorted((ROOT / "accounts" / handle / "posts").glob("*/*/plan.json")):
        plan = json.loads(p.read_text(encoding="utf8"))
        if D(plan["end"]) >= today:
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
    if e.get("extern") and (e.get("url") or "").startswith("https://"):   # andere Anbieter: offizielle Seite aus der Recherche
        return e["url"], "Tickets & Infos"
    L = e.get("louco") or {}
    for t in L.get("ticket_links") or []:
        u = t if isinstance(t, str) else (t or {}).get("url")
        if u and u.startswith("https://"):
            return u, "Tickets"
    if (L.get("venue_website") or "").startswith("https://"):
        return L["venue_website"], "Infos"
    u = e.get("share_url") or L.get("share_url")
    if LOUCO_FALLBACK and u and u.startswith("https://"):
        return u, "Infos"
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


def rng(a, b):
    if a == b:
        return f"{WD[a.weekday()]}, {a.day}. {MON[a.month - 1]}"
    if a.month == b.month:
        return f"{a.day}.–{b.day}. {MON[a.month - 1]}"
    return f"{a.day}. {MON[a.month - 1]} – {b.day}. {MON[b.month - 1]}"


CSS = """
@font-face{font-family:AB;src:url(%(r)sassets/archivo-black.woff2) format('woff2');font-display:swap}
@font-face{font-family:SG;font-weight:500;src:url(%(r)sassets/space-grotesk-500.woff2) format('woff2');font-display:swap}
@font-face{font-family:SG;font-weight:700;src:url(%(r)sassets/space-grotesk-700.woff2) format('woff2');font-display:swap}
:root{--red:#E1251B;--cream:#F4F1EA;--ink:#1C1C1E;--mute:#6B675F;--line:#E2DCD0}
*{box-sizing:border-box;margin:0}
body{background:var(--cream);color:var(--ink);font:500 16px/1.45 SG,system-ui,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:560px;margin:0 auto;padding:0 18px 48px}
.top{background:var(--red);color:#fff;padding:28px 18px 26px;text-align:center}
.top img{width:88px;height:88px;border-radius:50%%;background:var(--red);box-shadow:0 0 0 3px #fff}
.top h1{font:400 30px/1 AB,Impact,sans-serif;text-transform:uppercase;letter-spacing:-.5px;margin-top:14px}
.top p{opacity:.9;margin-top:6px;font-size:15px}
.back{display:inline-flex;align-items:center;gap:6px;font-weight:700;font-size:15px;color:#fff;margin-bottom:12px;min-height:44px}
.cats{display:grid;gap:12px;margin-top:22px}
.cat{display:flex;align-items:center;justify-content:space-between;gap:14px;background:#fff;border:1.5px solid var(--line);border-radius:18px;padding:18px 20px;min-height:76px}
.cat:active,.cat:hover{border-color:var(--ink)}
.cat b{display:block;font:400 22px/1.05 AB,Impact,sans-serif;text-transform:uppercase}
.cat small{color:var(--mute);font-size:14px}
.cat .n{flex:none;min-width:44px;height:44px;border-radius:999px;background:var(--red);color:#fff;display:grid;place-items:center;font-weight:700}
.cat.zero{opacity:.55}.cat.zero .n{background:var(--line);color:var(--mute)}
.cat.hot{background:var(--ink);color:#fff;border-color:var(--ink)}.cat.hot small{color:#CFCAC0}.cat.hot .n{background:#fff;color:var(--red)}
.list{display:grid;gap:14px;margin-top:20px}
.ev{background:#fff;border:1.5px solid var(--line);border-radius:18px;overflow:hidden}
.ev .ph{aspect-ratio:16/9;background:var(--red) center/cover no-repeat;display:flex;align-items:flex-end;padding:12px}
.ev .ph.none{background:linear-gradient(135deg,var(--red),#9E1912)}
.ev .ph span{background:#fff;color:var(--ink);font-weight:700;font-size:13px;padding:4px 10px;border-radius:999px}
.ev .bd{padding:14px 16px 16px}
.ev .wh{color:var(--red);font-weight:700;font-size:14px;text-transform:uppercase;letter-spacing:.02em}
.ev h2{font-size:19px;line-height:1.25;margin-top:4px}
.ev .mt{color:var(--mute);font-size:14px;margin-top:4px}
.btn{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:12px;min-height:46px;border-radius:999px;background:var(--ink);color:#fff;font-weight:700}
.btn.alt{background:var(--cream);color:var(--ink);border:1.5px solid var(--line)}
.empty{text-align:center;color:var(--mute);margin-top:30px}
.foot{text-align:center;color:var(--mute);font-size:13px;margin-top:28px}
.foot a{text-decoration:underline}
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
<meta name="description" content="{esc(desc)}"><meta name="theme-color" content="#E1251B">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{r}assets/logo.png"><link rel="icon" href="{r}assets/logo.png">
<style>{CSS % {"r": r}}</style></head><body>{body}{page.data}{JS}</body></html>"""


def build(handle, out, today, download):
    out = pathlib.Path(out)
    for sub in ["heute", "morgen", "woche", "wochenende", "monat", "girlsnight", "studipartys", "feierabend", "img"]:
        shutil.rmtree(out / sub, ignore_errors=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    A = ROOT / "tools" / "linkpage_assets"     # Schriften + Logo liegen im Repo (efa/assets und .assets sind nicht eingecheckt)
    for f in ["archivo-black.woff2", "space-grotesk-500.woff2", "space-grotesk-700.woff2"]:
        shutil.copy(A / f, out / "assets" / f)
    shutil.copy(A / f"logo_{handle}.png", out / "assets" / "logo.png")

    cats = collect(handle, today, out / "img", download)
    data = lambda cat=None: "<script>window.LP=" + json.dumps({"built": today.isoformat(), "cat": cat, "pool": collect.pool},
                                                               ensure_ascii=False).replace("</", "<\\/") + "</script>"
    page.data = data()
    head = lambda r, sub, back=False: (f'<header class="top">{"<a class=back href=" + chr(34) + r + chr(34) + ">← Alle Kategorien</a><br>" if back else ""}'
                                       f'<img src="{r}assets/logo.png" alt="events.frankfurt" width="88" height="88">'
                                       f'<h1>{esc(sub[0])}</h1><p>{esc(sub[1])}</p></header>')
    foot = (f'<p class="foot">Alle Events aus unseren Reels · Stand {today.day}.{today.month}.{today.year}<br>'
            f'<a href="https://www.instagram.com/{handle}/">@{handle} auf Instagram</a></p>')

    tiles = ""
    for key, name in CATS:
        c = cats[key]
        cls = " zero" if not c["items"] else (" hot" if key == "heute" else "")
        tiles += (f'<a class="cat{cls}" href="{key}/"><span><b>{esc(name)}</b>'
                  f'<small>{esc(rng(*c["range"]))}</small></span><span class="n">{len(c["items"])}</span></a>')
    body = head("", ("events.frankfurt", "Was geht in Frankfurt? Alle Events aus unseren Reels.")) + \
        f'<main class="wrap"><nav class="cats">{tiles or "<p class=empty>Gerade keine Events – schau bald wieder rein.</p>"}</nav>{foot}</main>'
    (out / "index.html").write_text(page("events.frankfurt – Events in Frankfurt", body, "", "Alle Events aus den Reels von events.frankfurt: heute, diese Woche, am Wochenende."), encoding="utf8")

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
        (out / key / "index.html").write_text(page(f"{name} · events.frankfurt", body, "../", f"{name} in Frankfurt: {len(c['items'])} Events."), encoding="utf8")

    (out / "events.json").write_text(json.dumps({"handle": handle, "built": today.isoformat(),
        "categories": {k: {"range": [v["range"][0].isoformat(), v["range"][1].isoformat()], "items": v["items"]} for k, v in cats.items()}},
        ensure_ascii=False, indent=1), encoding="utf8")
    (out / ".nojekyll").write_text("")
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
