"""Sprechender Avatar als Film. 2D rendert hier selbst (Sekunden), 3D nimmt die Bilder aus avatar_reden.py.
python3 avatar_film.py --wav stimme.wav --stil 2d|3d --bilder DIR --out DIR [--proben 1,40]
→ avatar_<stil>_reden.mp4 (1080x1920, Logo-Rot, Ton) und avatar_<stil>_reden_transparent.webm (zum Einblenden in Reels)"""
import argparse, json, os, pathlib, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from concurrent.futures import ProcessPoolExecutor
import avatar_stimme as V

W, H, FH = 1080, 1920, 1290          # Film und Höhe der Figur; Figur steht in der Reel-Sicherheitszone (y 220–1500 ist textfrei nutzbar)
OBEN = 330


def zeichne_2d(C, ziel, nur=None):
    import avatar_2d as A
    from playwright.sync_api import sync_playwright
    ziel.mkdir(parents=True, exist_ok=True); n = len(C["t"])
    with sync_playwright() as p:
        exe = next((x for x in (os.environ.get("CHROME"), "/opt/pw-browsers/chromium") if x and os.path.exists(x)), None)
        b = p.chromium.launch(executable_path=exe); pg = b.new_page(viewport={"width": W, "height": FH})
        pg.set_content("<style>*{margin:0}svg{display:block}</style><div id=d></div>")
        for i in (nur or range(n)):
            bild = f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{FH}' viewBox='-112 -136 1410 1684'>{A.figure({k: float(v[i]) for k, v in C.items()})}</svg>"
            pg.evaluate("h => { document.getElementById('d').innerHTML = h }", bild); pg.screenshot(path=str(ziel / f"{i + 1:04d}.png"), omit_background=True)
        b.close()


def kelche(d):
    K = {}
    for f in d.glob("kelch*.json"): K.update(json.loads(f.read_text()))
    return K


def figur(d, i, K):
    f = Image.open(d / f"{i:04d}.png").convert("RGBA")
    if str(i) in K:          # durchsichtiges Glas: Rauschen im Alphakanal glätten (vormultipliziert, nur im Kelch)
        m = Image.new("L", f.size, 0); ImageDraw.Draw(m).polygon([(x * f.width, y * f.height) for x, y in K[str(i)]], fill=255); m = np.asarray(m.filter(ImageFilter.GaussianBlur(1.5)), float)[..., None] / 255
        a = np.asarray(f, float); al = a[..., 3:] / 255; pm = np.concatenate([a[..., :3] * al, a[..., 3:]], 2)
        gl = np.stack([np.asarray(Image.fromarray(pm[..., c].round().astype(np.uint8)).filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(1.6)), float) for c in range(4)], 2)
        leer = m * (al < .75)      # nur wo man wirklich hindurchsieht; Sekt und Rand bleiben scharf
        pm = pm * (1 - leer) + gl * leer; q = np.maximum(pm[..., 3:] / 255, 1e-3); f = Image.fromarray(np.concatenate([np.clip(pm[..., :3] / q, 0, 255), pm[..., 3:]], 2).round().astype(np.uint8), "RGBA")
    return f.resize((W, FH), Image.LANCZOS) if f.width != W else f


def hintergrund(stil):
    """Logo-Rot; in 3D mit weichem Lichtschein und Bodenschatten, in 2D flach mit ovalem Schatten"""
    yy, xx = np.mgrid[0:H, 0:W]; rot = np.array([225, 37, 27.]); bg = np.zeros((H, W, 3)) + rot
    if stil == "3d": bg += np.clip(1 - np.hypot((xx - 540) / 760, (yy - 860) / 900), 0, 1)[..., None] ** 1.3 * (np.array([247, 78, 62]) - rot)
    y0 = OBEN + FH - (58 if stil == "3d" else 44); r = np.hypot((xx - 545) / (330 if stil == "3d" else 290), (yy - y0) / 42)
    s = np.clip(1.25 - r, 0, 1) ** 1.2 * .42 if stil == "3d" else (r < 1) * .16
    return Image.fromarray((bg * (1 - s[..., None])).round().astype(np.uint8))


def film(stil, d, wav, out, vor, n):
    out.mkdir(parents=True, exist_ok=True); K = kelche(d); bg = hintergrund(stil); mp4, webm = out / f"avatar_{stil}_reden.mp4", out / f"avatar_{stil}_reden_transparent.webm"
    ton = ["-itsoffset", f"{vor:.3f}", "-i", str(wav)]; T = f"{n / V.FPS:.3f}"
    a = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(V.FPS), "-i", "-", *ton, "-vf", "scale=out_range=tv:out_color_matrix=bt709,format=yuv420p",
                          "-c:v", "libx264", "-profile:v", "main", "-level", "4.0", "-preset", "medium", "-b:v", "3500k", "-maxrate", "3500k", "-bufsize", "7000k", "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-af", "aresample=async=1:first_pts=0,apad", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-t", T, "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
    b = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{FH}", "-r", str(V.FPS), "-i", "-", *ton, "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "28", "-b:v", "0", "-row-mt", "1", "-cpu-used", "5",
                          "-af", "aresample=async=1:first_pts=0,apad", "-c:a", "libopus", "-b:a", "96k", "-t", T, str(webm)], stdin=subprocess.PIPE)
    for i in range(1, n + 1):
        f = figur(d, i, K); s = bg.copy(); s.paste(f, (0, OBEN), f); a.stdin.write(s.tobytes()); b.stdin.write(f.tobytes())
    for p in (a, b):
        p.stdin.close()
        if p.wait(): raise SystemExit("ffmpeg fehlgeschlagen")
    return mp4, webm


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--wav", required=True); p.add_argument("--stil", choices=["2d", "3d"], required=True); p.add_argument("--bilder", required=True); p.add_argument("--out", required=True); p.add_argument("--proben", default="")
    a = p.parse_args(); wav, d = pathlib.Path(a.wav), pathlib.Path(a.bilder); C, vor = V.kurven(wav, json.loads(wav.with_suffix(".json").read_text())["woerter"]); n = len(C["t"])
    if a.proben: zeichne_2d(C, d, [int(x) - 1 for x in a.proben.split(",")]); raise SystemExit
    if a.stil == "2d":
        k = min(3, os.cpu_count() or 1)      # Bilder auf mehrere Browser verteilen
        with ProcessPoolExecutor(k) as ex: list(ex.map(zeichne_2d, [C] * k, [d] * k, [list(range(j, n, k)) for j in range(k)]))
    fehlt = [i for i in range(1, n + 1) if not (d / f"{i:04d}.png").exists()]
    if fehlt: raise SystemExit(f"{len(fehlt)} Bilder fehlen in {d} (zuerst avatar_reden.py)")
    print(*film(a.stil, d, wav, pathlib.Path(a.out), vor, n))
