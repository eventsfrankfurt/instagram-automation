# Kurze 3D-Szenen (Entwürfe, 01.01.2027)

Drei weitere Arten, „Heute in Frankfurt“ in 3D zu zeigen, je 5,0 Sekunden, 1080 x 1920, als Schleife gebaut (Anfang = Ende). **Hängt an keinem Lauf, postet nichts.**

| Szene | Bild | Dateien |
|---|---|---|
| `tafel` | Fallblatt-Tafel im Hauptbahnhof: Foto-Wand, Uhrzeit, Titel und Ort klappen Blatt für Blatt um, die Bahnhofsuhr springt auf die Startzeit | `tafel.js` |
| `buch` | Pop-up-Buch: je Event eine Seite mit Foto-Karte, 3D-Titel und der echten Location aus dem Stadtmodell auf der gedruckten Karte ihrer Umgebung | `buch.js`, `buch_daten.py` |
| `drohnen` | Drohnen-Show über Main und Skyline: Lichter formen Foto, Titel, Uhrzeit, Ort; nutzt die Stadt-Engine `map3d/city.js` | `drohnen.js`, `drohnen_daten.py` |

Bauen: `python3 -m efa.szenen3d.bau tafel|buch|drohnen --out out/szenen` · einzelne Bilder: `--only 0.5,2.0 --spp 4` · nur Ton neu: `--reuse`.
Events: `--events DATEI` im Format von `beispiel/events.json` (`time`, `title`, `price`, `venue`, `geo`, `photo`, `credit`; `haus` = Gebäude-Nummern im Stadtmodell, wenn eine Location aus mehreren Teilen besteht). Die Zeiten sind auf drei Events ausgelegt (`bau.py` → `TIMES`).

- **`studio.js`** (Tafel, Buch): jedes Bild ist der Mittelwert aus `--spp` versetzten Aufnahmen → weiche Schatten, Bewegungs- und Tiefenunschärfe ohne Grafikkarte.
- **`ton.py`**: Geräusche selbst erzeugt (bei der Tafel genau zu jedem Blatt), Musik des Accounts mit Drop auf dem ersten Event, Stimme `beispiel/stimme.flac` („Heute in Frankfurt!“, Puck). Jeder Wechsel liegt auf dem Achtel-Raster (115 bpm).
- **Dauer** in einer Claude-Sitzung (4 Kerne): Tafel ≈ 5 min, Buch ≈ 10 min, Drohnen ≈ 1,5 min.
- **Lizenz**: Buch und Drohnen zeigen Karten- bzw. Stadtdaten → Zeile „© OpenStreetMap · Geobasis Hessen“ unten im Bild nicht entfernen.
