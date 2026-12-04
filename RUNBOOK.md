# Runbook für Läufe (Claude)

Reels für alle Accounts (Karussells pausiert). Formate je Account in `account.json` → `formats`:
events.frankfurt monat/woche/wochenende · 069studentlife woche/wochenende/monat/studipartys ·
frankfurtforgirls wochenende/monat/girlsnight · 069millenials woche/wochenende/monat/feierabend.
Generator je Account (`account.json` → `generator`): `efa` (events.frankfurt, mit Karussell), `studi`, `girls`, `millenials`
(efa/gens, nur Reel). Sprechtexte/Captions der drei neuen Accounts kommen aus `efa/texte.py` (Ton laut `tone`).
**Louco ist die einzige Quelle der Wahrheit für Events.** Ein Event, das nicht in Louco ist, wird nirgends erwähnt –
nicht im Reel, nicht in der Caption, nicht als „Tipp“ oder Zusatz. Die Recherche (Web) **prüft und ergänzt nur**
Louco-Events (Fakten, Bilder, Line-up); sie fügt nie Events hinzu. Widerspricht das Web Louco und lässt es sich nicht
klären, wird das Event weggelassen und in NOTES.md gemeldet – nicht „korrigiert“ gepostet.
Auswahl je Account: Regeln in `accounts/<handle>/account.json` → `filter` (siehe CLAUDE.md); prüfen mit
`python3 -m efa.auswahl`. Bereitschaft aller Accounts: `python3 tools/readiness.py` (→ `status/readiness.json`).

**Ein Lauf = ein Account.** `ACCOUNT` ist der Ordnername unter `accounts/` (z. B. `events.frankfurt`).
Jeder Befehl bekommt `--account $ACCOUNT`. Nie Dateien, Captions, Bilder oder Notizen eines anderen Accounts
lesen, kopieren oder committen. Gearbeitet wird nur in `out/$ACCOUNT/<format>/`, abgelegt nur in
`accounts/$ACCOUNT/posts/<format>/<start>/`.

## Geplanter Lauf (ohne Slack, ein Durchgang)

Eingaben: `ACCOUNT`, `FORMAT`, `DATUM` (heutiges Datum in Europe/Berlin, YYYY-MM-DD).

1. Repo liegt als Quelle der Sitzung vor (sonst: `add_repo` für `eventsfrankfurt/instagram-automation` mit Push-Rechten
   und klonen). In das Repo wechseln, `git pull --rebase origin main`.
2. `bash setup.sh`
3. `python3 -m efa.run plan --account $ACCOUNT --format $FORMAT --date $DATUM`
   Bei `monat` prüfen, dass `start` in `plan.json` der 1. des Folgemonats ist.
4. Auswahl selbst prüfen (Zielgruppe des Accounts laut `filter`, keine U18-/Kinder-/Familien-Events, keine Pakete/Gutscheine,
   nur die Stadt des Accounts); bei Bedarf nur gegen `candidates` tauschen (die stammen aus Louco) – nie Events von außerhalb.
   Bricht `plan` mit „fällt aus“ ab, ist das gewollt: nichts bauen, im Bericht melden.
   Hook prüfen (plan.json → `hook`, lines.txt Zeile 1, erste Caption-Zeile): stimmt er mit den Events überein
   (z. B. „ab 6 €“ = günstigstes Event)? Sonst Hook in allen drei Stellen gleich anpassen.
5. `python3 -m efa.run enrich --account $ACCOUNT --format $FORMAT`, dann Recherche wie unten in „Lauf B“, Schritt 3.
   `lines.txt` und Captions an die geprüften Fakten anpassen.
6. `python3 -m efa.run render --account $ACCOUNT --format $FORMAT` (GEMINI_API_KEY muss in der Umgebung gesetzt sein;
   fehlt er: abbrechen und melden – nie mit `--silent` (nur für Tests) ablegen oder posten).
   `voice/voice_check.txt` gegen `lines.txt`, die Thumbnails und 3–4 Standbilder aus `reel.mp4` (ffmpeg) prüfen.
   Bei Fehlern korrigieren und neu rendern (`--reuse-voice`, wenn nur der Schnitt falsch ist).
7. `out/$ACCOUNT/$FORMAT/NOTES.md` schreiben: Eventliste mit Louco-Links, Abweichungen aus der Recherche,
   Bildquellen, Ergebnis der Prüfungen.
8. `python3 -m efa.run archive --account $ACCOUNT --format $FORMAT` → gibt den Ablageordner aus.
9. Nur diesen Ordner committen:
   `git add accounts/$ACCOUNT/posts/$FORMAT/<start> && git commit -m "$ACCOUNT: Posts $FORMAT <start>" && git push origin main`
   (bei Netzwerkfehlern bis zu 4× mit Wartezeit wiederholen; bei Konflikt vorher `git pull --rebase`).
   Vor dem Commit mit `git status` prüfen, dass nichts außerhalb dieses Ordners geändert ist.
10. Automatisch posten (nur was `account.json` → `instagram.autopost` erlaubt; ist Instagram für den Account
    nicht eingerichtet, wird übersprungen):
    `python3 -m efa.instagram auto --account $ACCOUNT --out out/$ACCOUNT/$FORMAT --posts accounts/$ACCOUNT/posts/$FORMAT/<start>`
    Vorher nur posten, wenn alle Prüfungen aus Schritt 6 bestanden sind – sonst nicht posten und den Grund melden.
    Danach `posted.json` committen und pushen (gleicher Ordner).
11. Zusammenfassen: Account, Ordner, Events, gepostet ja/nein (Media-IDs), offene Punkte.

## Mit Freigabe über Slack (optional)

### Lauf A – Vorschlag (Stufe 1)

1. Repo holen, `bash setup.sh`.
2. `python3 -m efa.run plan --account $ACCOUNT --format <format> --date <Posttag>`
3. Auswahl prüfen (wie oben, Schritt 4).
4. In Slack posten (Kanal des Accounts): nummerierte Liste der Events (Titel, Datum, Ort, Louco-Link) + Hinweis
   „👍 = so bestätigt, oder Nummern nennen, die raus sollen“. `out/$ACCOUNT/<format>/plan.json` als Datei anhängen.

### Lauf B – Anreichern und Produzieren (Stufe 2, nach Bestätigung)

1. Slack-Thread lesen; nicht bestätigte Events entfernen bzw. ersetzen.
2. `python3 -m efa.run enrich --account $ACCOUNT --format <format>` → holt alle Louco-Details (Beschreibung, Line-up, Ticket-Links, Bilder).
3. Recherche je Event (WebSearch/WebFetch: Veranstalter-Website, Location-Website, Ticketshop, Pressebereich):
   - Fakten gegen Louco prüfen (Datum, Uhrzeit, Preis, Ort). Abweichungen in `research.notes` notieren und melden.
   - Bilder: Standard ist das Event-Bild aus Louco (`photo_kind: event`, vom Veranstalter hinterlegt, auch mit Künstlern).
     Nur ersetzen, wenn es fehlt, zu klein, unscharf oder unpassend ist. Ersatz von außerhalb Louco: Location-/Atmosphäre-Fotos,
     Plakate/Flyer, Pressebilder von Veranstaltern mit Nutzungsfreigabe – mit URL, Quelle und Credit in `research.image_candidates`.
     **Nicht** verwenden: Bilder mit unklarer Herkunft, Wasserzeichen, KI-Bilder, die wie echte Event-Fotos wirken.
   - Ersatzbild nach `out/$ACCOUNT/<format>/img/` herunterladen und im Event `photo`, `credit` („Bild: <Quelle>“),
     `photo_aspect` (Breite/Höhe) und `photo_bg` (null) setzen.
   - Optional: eine kurze, konkrete Info für die Info-Zeile (z. B. „Ausverkauft-Gefahr“, „Einlass 19 Uhr“), nur wenn belegt.
4. `lines.txt` und Captions an die geprüften Fakten anpassen.
5. `python3 -m efa.run render --account $ACCOUNT --format <format>`; `voice/voice_check.txt` und Standbilder prüfen.
6. In Slack (gleicher Thread): Thumbnails, `reel.mp4`, ZIP, beide Captions, Liste der Quellen. Bitte um finale Freigabe 👍.
7. Nach Freigabe: `archive` und Commit wie oben, Schritte 7–9.

## Instagram

Stand und Zugangsdaten: siehe `CLAUDE.md` (Unified Login, graph.facebook.com, Secret-Namen je Account).
Einrichtung je Account in `account.json` → `instagram` bzw. `accounts/instagram_accounts.json` (siehe `efa/instagram.py`).
Verbindung testen, ohne zu posten: `python3 -m efa.instagram check --account $ACCOUNT` – prüft, dass die User-ID zu genau
diesem Handle gehört. Für alle Accounts auf einmal: Workflow „Instagram-Verbindung prüfen“ (Ergebnis `status/instagram_check.json`).
Manuell posten: `python3 -m efa.instagram reel|carousel --account $ACCOUNT --out out/$ACCOUNT/<format>`.
`autopost` ist überall aus – erst nach Freigabe posten.
CTA auf Louco (`louco.share_url`) erst, wenn Phase 2 „run by Louco“ startet.
