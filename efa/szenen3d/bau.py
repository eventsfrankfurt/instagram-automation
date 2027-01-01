"""Kurze 3D-Szenen für events.frankfurt (Entwürfe vom 01.01.2027, höchstens 5 Sekunden): Tafel, Buch, Drohnen.

  python3 -m efa.szenen3d.bau tafel --out out/szenen [--events efa/szenen3d/beispiel/events.json] [--only 0.5,2.0] [--spp 4]

Postet nichts und hängt an keinem Lauf. --only: nur einzelne Bilder (Sekunden) zum Prüfen. --spp: Aufnahmen je Bild (Standard 16).
"""
import argparse, http.server, json, os, pathlib, shutil, sys, threading, time

os.environ.setdefault("MAP3D_MAX_S", "7200")
from .. import config as C
C.load("events.frankfurt")
from ..map3d import flug, reel3d

HERE = pathlib.Path(__file__).resolve().parent
FPS, END = 30, 5.0
BEAT = 60 / 115                         # „Upbeat Funk Retro Vlog“, Drop bei 17,0 s liegt auf dem ersten Event
DROP = 5.0 - 8 * BEAT                   # 8 Schläge für drei Events, Schluss genau bei 5,0 s
TIMES = [-.15, DROP, DROP + 2.5 * BEAT, DROP + 5 * BEAT, END - .15]


class Server:
    def __init__(self, work):
        dirs = [pathlib.Path(work), HERE, HERE.parent / "map3d", C.ASSETS / "three", C.ASSETS / "fonts", flug.DATA]
        class Q(http.server.SimpleHTTPRequestHandler):
            def translate_path(self, p):
                n = pathlib.Path(p.split("?")[0]).name
                return str(next((d / n for d in dirs if (d / n).is_file()), dirs[0] / "fehlt"))
            def log_message(self, *x): pass
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); self.url = f"http://127.0.0.1:{self.s.server_address[1]}/szene.html"
        threading.Thread(target=self.s.serve_forever, daemon=True).start()


def page(name, cfg, css="", body="", extra=""):
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>
@font-face{{font-family:AB;src:url(archivo-black-latin-400-normal.woff2)}} @font-face{{font-family:SG;font-weight:700;src:url(space-grotesk-latin-700-normal.woff2)}} @font-face{{font-family:SG;font-weight:500;src:url(space-grotesk-latin-500-normal.woff2)}}
*{{margin:0;padding:0;box-sizing:border-box}} body{{width:1080px;height:1920px;overflow:hidden;background:#000;position:relative;font-family:SG}} canvas{{position:absolute;left:0;top:0;width:1080px;height:1920px;display:block}}
#q{{position:absolute;left:0;right:0;bottom:26px;text-align:center;font:500 20px SG;letter-spacing:.3px}} {css}</style></head><body><canvas id='c'></canvas>{body}
<script>window.SZENE={json.dumps(cfg, ensure_ascii=False)}</script>{extra}<script type='module' src='{name}.js'></script></body></html>"""


def main():
    a = argparse.ArgumentParser(); a.add_argument("szene", choices=["tafel", "buch", "drohnen"]); a.add_argument("--out", default="out/szenen"); a.add_argument("--events", default=str(HERE / "beispiel" / "events.json"))
    a.add_argument("--only"); a.add_argument("--spp", type=int, default=16); a.add_argument("--workers", type=int, default=reel3d.WORKERS); a.add_argument("--reuse", action="store_true"); a = a.parse_args()
    src = pathlib.Path(a.events); d = json.loads(src.read_text(encoding="utf8")); work = pathlib.Path(a.out).resolve() / a.szene; fr = work / "frames"; fr.mkdir(parents=True, exist_ok=True)
    if not a.reuse:
        for f in fr.glob("*.jpg"): f.unlink()
    for i, e in enumerate(d["events"]): shutil.copy(src.parent / e["photo"], work / f"foto{i}.jpg"); e["photo"] = f"foto{i}.jpg"
    tk = d["tag"].split(", "); cfg = dict(d, T=TIMES, end=END, spp=a.spp, tagKurz=f"{tk[0][:2]} {tk[1]}" if len(tk) > 1 else d["tag"])
    credit = " · ".join(dict.fromkeys(e["credit"].replace("Bild: ", "") for e in d["events"] if "Veranstalter" not in e["credit"]))
    mod = __import__(f"efa.szenen3d.{a.szene}_daten", fromlist=["x"]) if (HERE / f"{a.szene}_daten.py").exists() else None
    opt = mod.prepare(cfg, work, credit) if mod else {}
    (work / "szene.html").write_text(page(opt.pop("script", a.szene), cfg, **opt), encoding="utf8")
    s = Server(work); frames = [round(float(x) * FPS) for x in a.only.split(",")] if a.only else list(range(round(END * FPS))); t0 = time.time()
    reel3d._frames(s.url, fr, frames, min(a.workers, len(frames))); print(f"{len(frames)} Bilder in {time.time() - t0:.0f} s")
    if not a.only:
        from . import ton
        ton.film(a.szene, cfg, work, fr, pathlib.Path(a.out).resolve() / f"{a.szene}.mp4")


if __name__ == "__main__": main()
