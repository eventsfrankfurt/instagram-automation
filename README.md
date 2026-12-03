# events.frankfurt – Content-Automatisierung

Erzeugt aus den Louco-Events automatisch Karussell, Thumbnails (Karussell + Reel), Reel mit Stimme und Captions
im festen Design (Frankfurt-Rot, Archivo Black / Space Grotesk, Adler-Logo).

## Formate und Rhythmus

| Format | Inhalt | Wann erzeugen | Farbe |
|---|---|---|---|
| `woche` | Mo–So der laufenden Woche, 8 Tipps | Montag früh | Creme |
| `wochenende` | Fr–So, 7 Tipps, Teaser-Reel (verpixelt, 2× „Must See“) | Donnerstag früh | Schwarz |
| `monat` | ganzer nächster Monat, 8 Highlights | am 27. des Vormonats | Rot |

## Ablauf

```bash
bash setup.sh
python3 -m efa.run plan   --format wochenende --date 2026-12-10 --out out/we
# plan.json, lines.txt (Sprechtext), caption_*.txt prüfen/anpassen
GEMINI_API_KEY=… python3 -m efa.run render --out out/we
# optional, wenn Instagram verbunden ist:
python3 -m efa.instagram carousel --out out/we
python3 -m efa.instagram reel --out out/we
```

Ergebnis in `out/…`: `karussell/*.png`, `thumb_karussell.png`, `thumb_reel.png`, `reel.mp4`,
`caption_karussell.txt`, `caption_reel.txt`, ZIP mit allem, `voice/voice_check.txt` (erkannter Sprechtext je Szene).

## Feste Regeln

- **Quelle:** öffentliche Louco-API (`/search/events`, Stadt-ID 8060 = Frankfurt), keine Anmeldung nötig.
- **Auswahl:** Punkte aus Merkliste/Klicks/Aufrufen, Bonus für bekannte Locations und Zielgruppen-Kategorien;
  über Tage verteilt; max. 1 Event pro Location, max. 2 pro Kategorie, max. 1 Dauer-Event (z. B. Weihnachtsmarkt).
- **Ausgeschlossen:** U18-/Kinder-/Familien-Events, Dauerkarten/Pakete/Gutscheine, Events länger als 45 Tage, Orte außerhalb Frankfurt.
- **Bilder:** immer echtes Foto der Location aus Louco (keine Künstlerfotos). Nur wenn keins da ist: Symbolbild (Unsplash, gekennzeichnet).
- **Stimme:** ganzer Text in *einem* Gemini-Durchgang (gleichbleibende Stimme), dann per Spracherkennung exakt in Szenen geschnitten.
  Aussprache-Hilfen in `efa/run.py` → `PRONOUNCE`.
- **Ton:** nur Whoosh bei Szenenwechseln, keine weiteren Effekte, keine Musik (Trend-Sound in Instagram hinzufügen).
- **Phase 1:** kein Hinweis auf Louco in Posts; Tickets „direkt bei den Veranstaltern“.

## Umgebungsvariablen

| Variable | Wofür |
|---|---|
| `GEMINI_API_KEY` | Stimme (Gemini TTS, bezahlter Tarif empfohlen) |
| `IG_ACCESS_TOKEN`, `IG_USER_ID` | Veröffentlichen auf Instagram |
| `S3_BUCKET`, `S3_ENDPOINT`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BASE_URL` | öffentlicher Speicher für Karussell-Bilder |
| `CHROME_PATH` (optional) | Browser für das Rendern |
