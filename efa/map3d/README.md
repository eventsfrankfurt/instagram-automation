# Frankfurt in 3D

Kamerafahrt durch das 3D-Stadtmodell. **Einstieg (≈ 2,5 s):** Stadt von oben mit großem Titel („MORGEN in Frankfurt“), an den Locations schlagen
nacheinander Lichtstrahlen mit Pin ein, dann stürzt die Kamera auf den Strahl des ersten Events zu. **Danach:** Je Event fliegt die Kamera zur Location, das Gebäude leuchtet rot, ein Strich führt vom Dach
zur gerahmten Karte mit Event-Bild, Zeit und Titel. Ohne Grafikkarte lauffähig (Chrome + SwiftShader).

| Datei | Aufgabe |
|---|---|
| `reel3d.py` | Reel bauen (gleiche Sprachzeilen wie `efa/short.py`): Karten, Strich, Kopfzeile, Bilder, Ton |
| `flug.py` | Location → Gebäude, freie Kameraposition (Sichttest gegen die Höhenkarte), Flugbahn, kein Flug durch Hochhäuser |
| `city.js` | Engine (three.js): Fenster, Straßen, Autos, Main-Spiegelung, Abendhimmel, Markierung, Bewegungsunschärfe |
| `venues.json` | Koordinaten bekannter Locations (Schlüssel = `flug.norm(Name)`); Louco-Events bringen ihre Koordinaten mit (`plan.json` → `geo`) |
| `data/` | Stadtmodell, gepackt (`*.xz`, werden beim ersten Lauf entpackt) |
| `build_city.py`, `build_ground.py` | Daten neu bauen (nur bei neuen Gebäuden nötig, z. B. 1× im Jahr) |

Testen: `python3 -m efa.run render --account events.frankfurt --format heute --map3d [--reuse-voice | --silent]`.
**Einstieg, Takt:** Die Einschläge liegen auf den Achteln vor dem Drop (ab 6 Strahlen Sechzehntel), Karte 1 klappt genau auf dem Drop auf
(`account.json` → `music.drop`, `music.bpm`; ohne `bpm` 120). `flug.overview` wählt den Blick: Skyline groß, Venue 1 und möglichst viele weitere im Bild;
Orte außerhalb des Bildes bekommen keinen Einschlag. Der Ton des Einschlags wird erzeugt (`reel3d.strike`, keine Lizenz nötig).
**Die Karte ist immer dieselbe** (Carl, 30.12.2026): Von Video zu Video ändern sich nur markierte Gebäude, Pins und Kamerafahrt, am 31.12. zusätzlich Nachtlicht und Feuerwerk. Alle Gebäude sind in jeder Entfernung da (keine Fernstufen). Geprüft: 2 verschiedene Reels, 8 gleiche Kameras, 0 Pixel Abweichung.
**Einstieg zeigt immer alle Pins** (Carl, 30.12.2026): `flug.overview` rückt so weit weg, bis alle Orte im Bild sind; **Pins stehen immer senkrecht**, nie gekippt; bei engen Nachbarn rückt der hintere auf einem geraden Stiel nach oben (`flug.pin_lifts`); gleicher Ort = ein Pin. Kontrolle im Log: „n Pins für n Events …, x s alle im Bild“.
**Fenster sind fest am Haus verankert** (30.12.2026): Wandrichtung gerundet (`wall`), Zufall ganzzahlig (`hw`) – dieselben Fenster leuchten bei jeder Kamera und in jedem Browser. Nicht durch Zufall aus Weltkoordinaten ersetzen.
**Tempo auf GitHub** (gemessen 30.12.2026 auf 3 Rechnern): SwiftShader mit 4-fach-Glättung 3,4–3,7 s je Bild, Mesa/llvmpipe ohne 0,7–0,9 s. Deshalb dort Chrome mit Mesa (`MESA_ARGS`, erzwingen mit `MAP3D_GL=mesa`), 4-fach-Glättung nur im Überblick, danach FXAA an Gebäudekanten. In Claude-Sitzungen ist SwiftShader schneller. Kein `--use-angle=swiftshader`. Reihenfolge bei Fehlern: Chrome mit Mesa → Chrome → Playwright-Chromium. Nach 35 min (`MAP3D_MAX_S`) gibt 3D auf und das normale Kurz-Reel wird gebaut.
Formate: `account.json` → `map3d_formats` (events.frankfurt: alle, auch `top5` und die Trial-Versionen – Carl, 30.12.2026). Klappt 3D nicht, baut `efa.run` das normale Kurz-Reel, `efa.top5` das bisherige Layout.
Reihenfolge: `flug.spread` trennt Events mit derselben Adresse (nie zweimal hintereinander).
Location falsch oder ohne Markierung: Koordinaten in `venues.json` eintragen; dritter Wert `0` = nur ungefährer Ort oder Haus fehlt im Stadtmodell (z. B. Hochhaus ONE/NFT Skybar) → Leuchtring statt markiertem Haus
(Stadtteil, Straße) → Ring am Boden statt eines leuchtenden Gebäudes. `MAP3D_WORKERS` = parallele Chrome-Prozesse (Standard: Zahl der Kerne, höchstens 4).

## Silvester (Feuerwerk)

Steht in der Kopfzeile „Silvester“ (`efa/short.py:head`, Start 31.12.), schaltet `reel3d.render` von selbst um – alle anderen Tage bleiben unverändert:

- `feuerwerk.plan()` legt alle Raketen fest: beim Einstieg zu jedem Lichtstrahl eine, eine Salve auf dem Drop, dann über und neben den Event-Karten
  (nie davor: die Karte liegt über der Stadt), viele kleine überall in der Stadt, im Schlussbild das Finale über der Skyline und die neue Jahreszahl aus Funken.
- `city.js` (`CFG.night`, `CFG.fire`) macht den Himmel dunkel, zeichnet die Funken, beleuchtet Dächer und Straßen und spiegelt alles im Main.
- `feuerwerk.sound()` erzeugt Knall, Prasseln und Pfeifen selbst (keine Lizenz nötig); unter der Stimme wird die Spur automatisch leiser (`reel.mux(bed=…)`).

Silvester-Reel 2026 (Plan, Sprechtext, Caption): `silvester-2026/`; von Carl freigegeben, gepostet am 30.12.2026 als `posts/morgen/2026-12-31`.

## Daten und Lizenzen

- **Gebäude, Brücken, Türme:** 3D-Gebäudemodelle LoD2 der Hessischen Verwaltung für Bodenmanagement und Geoinformation, Stand 29.06.2026
  (gds.hessen.de → Downloadcenter → 3D-Daten). Laut Nutzungsbedingungen ist „jede Nutzung dieser Daten ohne Einschränkung oder Bedingung erlaubt“.
  Der Europaturm ist nachmodelliert (LoD2 enthält nur den Sockel).
- **Main, Straßen, Schienen, Parks:** © OpenStreetMap-Mitwirkende, **ODbL** – `data/ground.bin.xz` und `data/trees.bin.xz` sind daraus abgeleitet und stehen
  ebenfalls unter ODbL. Nennung „© OpenStreetMap“ ist Pflicht: steht im Outro-Bild jedes 3D-Reels – nicht entfernen.
- three.js: MIT, kommt per `efa.bootstrap_assets`.

## Daten neu bauen

1. Alle `…-LoD2.zip` der „Kreisfreien Stadt Frankfurt“ und das ZIP „… - BW“ (ALKIS-ATKIS-übergreifender Grunddatenbestand) in einen Ordner laden.
2. Overpass-Abfragen (bbox 50.045,8.47,50.20,8.80, `out geom`) als `water.json`, `green.json`, `roads.json`, `rail.json` in einen zweiten Ordner.
3. `pip install shapely mapbox_earcut pyproj lxml`, dann `python3 -m efa.map3d.build_city --lod2 ORDNER --osm ORDNER --out efa/map3d/data` (≈ 2 min).
4. `xz -6` für `city.bin`, `ground.bin`, `buildings.npy`, `trees.bin`; nur die `.xz` committen.
