"""Baut die Assets aus Text-Dateien und Downloads auf (Repo enthält nur Text).
Gemeinsam (efa/assets): Schriften, Whoosh, Symbolbilder. Pro Account (accounts/<handle>/.assets): Logo.
Aufruf: python3 -m efa.bootstrap_assets
"""
import base64, io, pathlib, subprocess, tarfile, tempfile, urllib.request
import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).parent
A = HERE / "assets"; T = HERE / "assets_text"; ACCOUNTS = HERE.parent / "accounts"
STOCK = {  # Unsplash-Fotos (frei nutzbar, im Bild als „Symbolbild: Unsplash“ gekennzeichnet)
    "candles": "photo-1555883451-aeb2991f0a9e", "comedy": "photo-1585699324551-f6c309eedeca",
    "crowd": "photo-1470229722913-7c0e2dbbafd3", "disco": "photo-1559424452-eeb3a13ffe2b",
    "dj": "photo-1470225620780-dba8ba36b745", "mic": "photo-1511671782779-c97d3d27a1d4",
    "party": "photo-1514525253161-7a46d19cd819", "theater": "photo-1503095396549-807759245b35",
}
FONTS = [("@fontsource/archivo-black", "archivo-black-latin-400-normal.woff2"),
         ("@fontsource/space-grotesk", "space-grotesk-latin-500-normal.woff2"),
         ("@fontsource/space-grotesk", "space-grotesk-latin-700-normal.woff2"),
         # frankfurtforgirls (Soft Editorial)
         ("@fontsource/fraunces", "fraunces-latin-300-italic.woff2"), ("@fontsource/fraunces", "fraunces-latin-400-italic.woff2"),
         ("@fontsource/fraunces", "fraunces-latin-600-italic.woff2"), ("@fontsource/fraunces", "fraunces-latin-400-normal.woff2"),
         ("@fontsource/fraunces", "fraunces-latin-600-normal.woff2"),
         ("@fontsource/dm-sans", "dm-sans-latin-500-normal.woff2"), ("@fontsource/dm-sans", "dm-sans-latin-700-normal.woff2"),
         # 069millenials (Indie Sleaze)
         ("@fontsource/anton", "anton-latin-400-normal.woff2"), ("@fontsource/space-mono", "space-mono-latin-400-normal.woff2"),
         ("@fontsource/space-mono", "space-mono-latin-700-normal.woff2"), ("@fontsource/rock-salt", "rock-salt-latin-400-normal.woff2")]

THREE = "three@0.188.0"      # 3D-Engine für efa/map3d (MIT)

def main():
    (A / "fonts").mkdir(parents=True, exist_ok=True); (A / "stock").mkdir(exist_ok=True)
    # Logo je Account: dunkle Version + weiße Version
    for acc in sorted(ACCOUNTS.glob("*/logo.png.b64")):
        out = acc.parent / ".assets"; out.mkdir(exist_ok=True)
        logo = Image.open(io.BytesIO(base64.b64decode(acc.read_text()))).convert("RGBA")
        logo.save(out / "logo_t.png")
        a = np.array(logo); a[a[..., 3] > 0, :3] = 255
        Image.fromarray(a).save(out / "logo_white.png")
        print("Logo bereit:", acc.parent.name)
    # Whoosh
    ogg = A / "whoosh.ogg"; ogg.write_bytes(base64.b64decode((T / "whoosh.ogg.b64").read_text()))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(ogg), "-ar", "44100", str(A / "whoosh.wav")], check=True)
    # Schriften aus npm
    with tempfile.TemporaryDirectory() as tmp:
        for pkg in sorted({p for p, _ in FONTS}):
            tgz = subprocess.check_output(["npm", "pack", pkg, "--silent"], cwd=tmp).decode().strip().splitlines()[-1]
            with tarfile.open(pathlib.Path(tmp) / tgz) as tf:
                for p, f in FONTS:
                    if p == pkg:
                        (A / "fonts" / f).write_bytes(tf.extractfile(f"package/files/{f}").read())
        (A / "three").mkdir(exist_ok=True)
        tgz = subprocess.check_output(["npm", "pack", THREE, "--silent"], cwd=tmp).decode().strip().splitlines()[-1]
        with tarfile.open(pathlib.Path(tmp) / tgz) as tf:
            for f in ("three.module.js", "three.core.js"):
                (A / "three" / f).write_bytes(tf.extractfile(f"package/build/{f}").read())
    # Symbolbilder
    for k, pid in STOCK.items():
        dst = A / "stock" / f"{k}.jpg"
        if not dst.exists():
            dst.write_bytes(urllib.request.urlopen(urllib.request.Request(
                f"https://images.unsplash.com/{pid}?w=1600&q=82&fm=jpg", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())
    print("Assets bereit:", sorted(str(p.relative_to(A)) for p in A.rglob("*") if p.is_file()))

if __name__ == "__main__":
    main()
