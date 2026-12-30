"""Messung: python3 -m efa.map3d.bench <reel.html>  →  Sekunden je Bild für verschiedene Einstellungen (nur zum Prüfen)."""
import asyncio, json, os, pathlib, re, sys, time
from .. import config as C
C.load("events.frankfurt", need_assets=None)
from . import reel3d as R
SRC = pathlib.Path(sys.argv[1]); TS = [1.4, 2.0, 5.0, 8.0, 11.0]
def page(**kw):
    h = SRC.read_text(encoding="utf8"); m = re.search(r"window\.CITY=(\{.*?\})</script>", h, re.S); c = json.loads(m.group(1)); c.update(kw)
    f = SRC.with_name("bench_" + "_".join(f"{k}{v}" for k, v in kw.items()) + ".html"); f.write_text(h[:m.start(1)] + json.dumps(c) + h[m.end(1):], encoding="utf8"); return f
def cpu():
    v = [int(x) for x in open('/proc/stat').readline().split()[1:]]; return (sum(v) - v[3] - v[4]) / 100, v[7] / 100
EGL = ["--no-sandbox", "--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=gl-egl"]
SAVE = os.environ.get('BENCH_SAVE')
async def run(name, workers, args=None, drop=None, env=None, br='Chrome', **kw):
    from playwright.async_api import async_playwright
    srv = R._Server(page(**kw)); g, s = [], []
    async with async_playwright() as p:
        path = None if br == 'Chromium' else dict(R._browsers()).get("Chrome")
        async def work(w):
            b = await p.chromium.launch(executable_path=path, args=args or R.CHROME_ARGS, ignore_default_args=drop, env={**os.environ, **(env or {})}); pg = await b.new_page(viewport={"width": 1080, "height": 1920}); await pg.goto(srv.url)
            await pg.wait_for_function("window.ready", timeout=60000); await pg.evaluate("window.ready"); await pg.evaluate("seek(3);new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))"); return b, pg
        tabs = await asyncio.gather(*[work(w) for w in range(workers)]); t0 = time.time(); c0 = cpu()
        async def shoot(w, pg):
            for t in TS[w % 2::2] if workers > 2 else TS[:3]:
                a = time.time(); await pg.evaluate(f"(()=>{{seek({t + w * .1});const g=document.getElementById('city').getContext('webgl2');g.readPixels(0,0,1,1,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array(4));}})()"); b = time.time(); x = await pg.screenshot(type="jpeg", quality=92, timeout=90000); SAVE and pathlib.Path(SAVE, f"{re.sub('[^a-z0-9]+', '_', name.lower())}_{t + w * .1:.1f}.jpg").write_bytes(x); g.append(b - a); s.append(time.time() - b)
        await asyncio.gather(*[shoot(w, pg) for w, (b, pg) in enumerate(tabs)]); wall = time.time() - t0; c1 = cpu()
        info = await tabs[0][1].evaluate("(()=>{const g=document.getElementById('city').getContext('webgl2'),e=g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'?'})()"); ver = tabs[0][0].version
        for b, _ in tabs: await b.close()
    srv.close(); print(f"{name:34} {wall / len(g):5.2f} s je Bild gesamt | 3D {sum(g) / len(g):5.2f} | Screenshot {sum(s) / len(s):5.2f} | CPU {(c1[0] - c0[0]) / len(g):5.1f} s je Bild, gestohlen {(c1[1] - c0[1]) / len(g):.1f} | {len(g)} Bilder | {ver} {info[:90]}", flush=True)
async def main():
    os.system("lscpu | grep -E 'Model name|^CPU\\(s\\)|Thread|L3|MHz'; free -g | sed -n 2p; df -h /dev/shm | tail -1")
    L5 = {"LP_NATIVE_VECTOR_WIDTH": "512"}
    V = [("SwiftShader", 4, {}), ("SwiftShader 1 Browser", 1, {}), ("Chromium", 4, dict(br="Chromium")), ("Chromium Glättung 0", 4, dict(br="Chromium", msaa=0)), ("Mesa", 4, dict(args=EGL)), ("Mesa Glättung 0", 4, dict(args=EGL, msaa=0)), ("Mesa 512", 4, dict(args=EGL, env=L5)),
         ("Glättung 0", 4, dict(msaa=0)), ("FXAA", 4, dict(msaa=0, fxaa=1)), ("Glättung 0, halbe Auflösung", 4, dict(msaa=0, w=540, h=960)), ("Glättung 0, ohne Häuser", 4, dict(msaa=0, nob=1)), ("Glättung 0, ohne Bäume", 4, dict(msaa=0, notrees=1)), ("Glättung 0, ohne Effekte", 4, dict(msaa=0, nofx=1))]
    if len(sys.argv) > 2: V = [v for i, v in enumerate(V) if str(i) in sys.argv[2]]
    os.system('cat /sys/kernel/mm/transparent_hugepage/enabled; uname -r; nproc; sysctl -n kernel.perf_event_paranoid')
    for n, w, k in V:
        try: await asyncio.wait_for(run(n, w, **k), 150)
        except Exception as e: print(n, 'Fehler', repr(e)[:150], flush=True)
asyncio.run(main())
