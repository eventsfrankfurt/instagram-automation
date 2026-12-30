"""Messung: python3 -m efa.map3d.bench <reel.html>  →  Sekunden je Bild für verschiedene Einstellungen (nur zum Prüfen)."""
import asyncio, json, os, pathlib, re, sys, time
from .. import config as C
C.load("events.frankfurt", need_assets=None)
from . import reel3d as R
SRC = pathlib.Path(sys.argv[1]); TS = [1.4, 2.0, 5.0, 8.0, 11.0]
def page(**kw):
    h = SRC.read_text(encoding="utf8"); m = re.search(r"window\.CITY=(\{.*?\})</script>", h, re.S); c = json.loads(m.group(1)); c.update(kw)
    f = SRC.with_name("bench_" + "_".join(f"{k}{v}" for k, v in kw.items()) + ".html"); f.write_text(h[:m.start(1)] + json.dumps(c) + h[m.end(1):], encoding="utf8"); return f
async def run(name, workers, args=None, drop=None, **kw):
    from playwright.async_api import async_playwright
    srv = R._Server(page(**kw)); g, s = [], []
    async with async_playwright() as p:
        path = dict(R._browsers()).get("Chrome")
        async def work(w):
            b = await p.chromium.launch(executable_path=path, args=args or R.CHROME_ARGS, ignore_default_args=drop); pg = await b.new_page(viewport={"width": 1080, "height": 1920}); await pg.goto(srv.url)
            await pg.wait_for_function("window.ready", timeout=60000); await pg.evaluate("window.ready"); await pg.evaluate("seek(3);new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"); return b, pg
        tabs = await asyncio.gather(*[work(w) for w in range(workers)]); t0 = time.time()
        async def shoot(w, pg):
            for t in TS[w % 2::2] if workers > 2 else TS[:3]:
                a = time.time(); await pg.evaluate(f"(()=>{{seek({t + w * .1});const g=document.getElementById('city').getContext('webgl2');g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array(4));}})()"); b = time.time(); await pg.screenshot(type="jpeg", quality=92, timeout=90000); g.append(b - a); s.append(time.time() - b)
        await asyncio.gather(*[shoot(w, pg) for w, (b, pg) in enumerate(tabs)]); wall = time.time() - t0
        for b, _ in tabs: await b.close()
    srv.close(); print(f"{name:34} {wall / len(g):5.2f} s je Bild gesamt | 3D {sum(g) / len(g):5.2f} | Screenshot {sum(s) / len(s):5.2f} | {len(g)} Bilder", flush=True)
async def main():
    os.system("lscpu | grep -E 'Model name|^CPU\\(s\\)|Thread|L3|MHz'; free -g | sed -n 2p; df -h /dev/shm | tail -1")
    V = [("4 Browser (jetzt)", 4, {}), ("2 Browser", 2, {}), ("1 Browser", 1, {}), ("4, Kantenglättung 2", 4, dict(msaa=2)), ("4, Kantenglättung 0", 4, dict(msaa=0)), ("4, ohne Spiegelung", 4, dict(reflect=False)), ("4, /dev/shm", 4, {"drop": ["--disable-dev-shm-usage"]})]
    for n, w, k in V: await run(n, w, **k)
asyncio.run(main())
