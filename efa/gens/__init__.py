"""Reel-Generatoren je Account. account.json → "generator": "efa" (events.frankfurt, efa/reel.py) | "studi" | "girls" | "millenials".

Alle Generatoren bekommen denselben plan.json (nur Louco-Events, angereichert) und dieselben Sprach-Schnipsel
(eine WAV je Zeile aus lines.txt). Sie liefern thumb_reel.png und reel.mp4.
"""
import importlib


def render(name, plan, voice_files, out):
    return importlib.import_module(f".{name}", __name__).render(plan, voice_files, out)


def thumb(name, plan, out):
    return importlib.import_module(f".{name}", __name__).thumb(plan, out)
