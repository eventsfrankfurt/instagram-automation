"""Rendert HTML-Frames (1080x1920) zu PNG. Aufruf: python3 render.py <ordner>  (rendert alle *.html darin)."""
import asyncio, pathlib, sys
from playwright.async_api import async_playwright


async def main(folder):
    files = sorted(pathlib.Path(folder).glob("*.html"))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome",
                                    args=["--no-sandbox", "--allow-file-access-from-files"])
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        for f in files:
            await pg.goto(f"file://{f.resolve()}")
            await pg.evaluate("document.fonts.ready")
            await pg.wait_for_timeout(300)
            await pg.screenshot(path=str(f.with_suffix(".png")))
        await b.close()
    print(len(files), "Frames")

asyncio.run(main(sys.argv[1]))
