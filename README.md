# Event-Accounts – Content-Automatisierung

Erzeugt aus den Louco-Events automatisch Karussell, Thumbnails (Karussell + Reel), Reel mit Stimme und Captions –
für **jeden Instagram-Account getrennt**.

## Struktur

```
accounts/
  events.frankfurt/            ← ein Ordner pro Instagram-Account (Name = Handle)
    account.json               ← Stadt, Louco-Stadt-ID, Farben, Hashtags, Aussprache, Bonuspunkte
    logo.png.b64               ← Logo des Accounts
    posts/<format>/<start>/    ← fertige Posts dieses Accounts (ZIP, Captions, plan.json, NOTES.md)
efa/                           ← gemeinsamer Code (Auswahl, Design, Reel, Stimme), ohne Account-Daten
out/<account>/<format>/        ← Arbeitsordner der Läufe (nicht im Repo)
```

**Trennung der Accounts – feste Regeln im Code:**

- Jeder Befehl braucht `--account`. Ohne oder bei Tippfehler bricht er ab, es gibt keinen Standard-Account.
- `plan.json` speichert den Account. `enrich`, `render`, `archive` und der Instagram-Upload brechen ab,
  wenn der Plan zu einem anderen Account gehört.
- Arbeitsordner (`out/<account>/…`), ZIP-Name (`<account>_<format>_<start>.zip`), Ablage
  (`accounts/<account>/posts/…`) und Speicherpfad für Instagram-Uploads (`<account>/…`) tragen immer den Account.
- Instagram-Zugangsdaten gibt es nur pro Account (`IG_ACCESS_TOKEN_<SUFFIX>`), ohne Rückgriff auf gemeinsame Variablen.
- Commits eines Laufs enthalten nur `accounts/<account>/posts/<format>/<start>/`.

## Neuen Account anlegen

1. Ordner `accounts/<handle>/` anlegen und `account.json` aus `accounts/events.frankfurt/` kopieren.
   Anpassen: `handle`, `handle_spoken` (wie die Stimme den Handle sagt), `city`, `louco_city_id`, `city_match`
   (Ortsnamen, die als „in der Stadt“ zählen), `env_suffix`, `colors`, `hashtags`, `hashtags_format`,
   `pronounce`, `venue_bonus`, `category_bonus`.
2. Logo als Base64 ablegen: `base64 -w0 logo.png > accounts/<handle>/logo.png.b64` (PNG mit transparentem Hintergrund).
3. `bash setup.sh` – erzeugt die Logo-Varianten in `accounts/<handle>/.assets/`.
4. Für Instagram: in `account.json` den Block `instagram` setzen (`user_id`, `token_via_proxy`, `autopost`) und den Token
   hinterlegen. Der Proxy-Weg geht nur für einen Account pro Umgebung; weitere Accounts nutzen `IG_ACCESS_TOKEN_<SUFFIX>`
   oder eine eigene Umgebung. `python3 -m efa.instagram check --account <handle>` prüft, dass der Token zum Handle passt.
5. Eigene geplante Aufgaben für den Account anlegen (siehe `RUNBOOK.md`).

## Formate und Rhythmus

| Format | Inhalt | Wann erzeugen | Farbe |
|---|---|---|---|
| `woche` | Mo–So der laufenden Woche, 8 Tipps | Montag früh | Creme |
| `wochenende` | Fr–So, 7 Tipps, Teaser-Reel (verpixelt, 2× „Must See“) | Donnerstag früh | Schwarz |
| `monat` | ganzer nächster Monat, 8 Highlights | am 27. des Vormonats | Hauptfarbe |

## Ablauf

```bash
bash setup.sh
python3 -m efa.run plan    --account events.frankfurt --format wochenende --date 2026-12-10
# out/events.frankfurt/wochenende/: plan.json, lines.txt (Sprechtext), caption_*.txt prüfen/anpassen
python3 -m efa.run enrich  --account events.frankfurt --format wochenende
python3 -m efa.run render  --account events.frankfurt --format wochenende     # braucht GEMINI_API_KEY
python3 -m efa.run archive --account events.frankfurt --format wochenende     # → accounts/events.frankfurt/posts/…
# optional, wenn Instagram verbunden ist:
python3 -m efa.instagram carousel --account events.frankfurt --out out/events.frankfurt/wochenende
python3 -m efa.instagram reel     --account events.frankfurt --out out/events.frankfurt/wochenende
```

Ergebnis im Arbeitsordner: `karussell/*.png`, `thumb_karussell.png`, `thumb_reel.png`, `reel.mp4`,
`caption_karussell.txt`, `caption_reel.txt`, ZIP mit allem, `voice/voice_check.txt` (erkannter Sprechtext je Szene).
`archive` kopiert ZIP, Captions, `plan.json` und – falls vorhanden – `NOTES.md` in den Ordner des Accounts.

## Feste Regeln (alle Accounts)

- **Quelle:** öffentliche Louco-API (`/search/events`, Stadt-ID aus `account.json`), keine Anmeldung nötig.
- **Auswahl:** Punkte aus Merkliste/Klicks/Aufrufen, Bonus für bekannte Locations und Zielgruppen-Kategorien (je Account);
  über Tage verteilt; max. 1 Event pro Location, max. 2 pro Kategorie, max. 1 Dauer-Event (z. B. Weihnachtsmarkt).
- **Ausgeschlossen:** U18-/Kinder-/Familien-Events, Dauerkarten/Pakete/Gutscheine, Events länger als 45 Tage, Orte außerhalb der Stadt.
- **Bilder:** 1. Event-Bild aus Louco (Titel-/Kartenbild des Events, bei Video ein Standbild; Credit „Bild: Veranstalter“),
  2. Location-Foto aus Louco, 3. Symbolbild (Unsplash, gekennzeichnet). Event-Bilder unter 400 px werden übersprungen.
  Passt ein Bild nicht ins Format (Plakat, Logo, Hochformat), wird es ganz gezeigt – auf seiner Randfarbe bzw. einer
  unscharfen Kopie –, nie abgeschnitten. Das Titelbild nimmt bevorzugt ein echtes Foto statt Logo/Plakat.
- **Stimme:** ganzer Text in *einem* Gemini-Durchgang (gleichbleibende Stimme), dann per Spracherkennung exakt in Szenen geschnitten.
  Aussprache-Hilfen je Account in `account.json` → `pronounce`.
- **Ton:** nur Whoosh bei Szenenwechseln, keine weiteren Effekte, keine Musik (Trend-Sound in Instagram hinzufügen).
- **Phase 1:** kein Hinweis auf Louco in Posts; Tickets „direkt bei den Veranstaltern“.

## Umgebungsvariablen

| Variable | Wofür |
|---|---|
| `GEMINI_API_KEY` | Stimme (Gemini TTS, bezahlter Tarif empfohlen) |
| `IG_ACCESS_TOKEN_<SUFFIX>` | Instagram-Token je Account, nur wenn nicht `instagram.token_via_proxy` (dann Netzwerk-Secret der Umgebung) |
| `S3_BUCKET`, `S3_ENDPOINT`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MEDIA_BASE_URL` | öffentlicher Speicher für Karussell-Bilder |
| `CHROME_PATH` (optional) | Browser für das Rendern |
