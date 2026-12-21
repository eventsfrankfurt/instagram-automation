"""Fertiges Karussell aus karussells/<handle>/<name>/ posten (Carl, 21.12.2026).

Ordner: 01.jpg … (max. 10, Instagram-API-Grenze), caption.txt, post.json (= Freigabe zum Posten).
Die Bilder müssen vorher öffentlich erreichbar sein (Workflow „Karussell posten“ legt sie kurz auf GitHub Pages).
Ergebnis: posted.json im Ordner (Media-ID, Permalink) bzw. Abbruch mit Fehlermeldung (Token geschwärzt).

  python tools/post_carousel.py karussells/events.frankfurt/<name> https://eventsfrankfurt.github.io/k/<name>
"""
import json, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from efa import config as C

folder, base = pathlib.Path(sys.argv[1]), sys.argv[2].rstrip("/")
post = json.loads((folder / "post.json").read_text(encoding="utf8"))
if (folder / "posted.json").exists():
    sys.exit(f"{folder} ist schon gepostet – nichts zu tun.")
C.load(post["account"], need_assets=False)
from efa import instagram as I

slides = sorted(folder.glob("*.jpg"))
if not 2 <= len(slides) <= 10:
    sys.exit(f"{len(slides)} Bilder – die Instagram-API erlaubt 2 bis 10 pro Karussell.")
caption = (folder / "caption.txt").read_text(encoding="utf8").strip()
me = I.check(); uid = I._user_id()
print(f"Account @{me['username']} geprüft, {len(slides)} Bilder")
children = [I._call("POST", f"{uid}/media", image_url=f"{base}/{f.name}", is_carousel_item="true")["id"] for f in slides]
for c in children:
    I._wait(c)
cid = I._call("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
I._wait(cid)
r = I._call("POST", f"{uid}/media_publish", creation_id=cid)
info = I._call("GET", r["id"], fields="id,permalink,timestamp")
(folder / "posted.json").write_text(json.dumps({"carousel": info, "bilder": len(slides),
                                                "gepostet": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}, indent=1) + "\n")
print("Karussell gepostet:", info.get("permalink"))
