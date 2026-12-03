# Runbook für geplante Läufe (Claude)

Zwei Post-Typen (Karussell + Reel) für drei Formate: `monat`, `woche`, `wochenende`.
Louco ist die Pflichtbasis: Es werden nur Events gepostet, die in der Louco-App sind (später führt der Post dorthin).

## Lauf A – Vorschlag (Stufe 1)

1. Code holen: `git clone` von `eventsfrankfurt/instagram-automation`, dann `bash setup.sh`.
2. `python3 -m efa.run plan --format <format> --date <Posttag> --out out/<format>`
3. Auswahl prüfen (Zielgruppe 18–40, keine U18/Kinder/Pakete, nur Frankfurt); bei Bedarf gegen `candidates` tauschen.
4. In Slack posten: nummerierte Liste der Events (Titel, Datum, Ort, Louco-Link) + Hinweis
   „👍 = so bestätigt, oder Nummern nennen, die raus sollen“. `out/<format>/plan.json` als Datei anhängen.

## Lauf B – Anreichern und Produzieren (Stufe 2, nach Bestätigung)

1. Slack-Thread lesen; nicht bestätigte Events entfernen bzw. ersetzen.
2. `python3 -m efa.run enrich --out out/<format>` → holt alle Louco-Details (Beschreibung, Line-up, Ticket-Links, Bilder).
3. Recherche je Event (WebSearch/WebFetch: Veranstalter-Website, Location-Website, Ticketshop, Pressebereich):
   - Fakten gegen Louco prüfen (Datum, Uhrzeit, Preis, Ort). Abweichungen in `research.notes` notieren und im Slack-Post melden.
   - Bessere Bilder suchen und in `research.image_candidates` eintragen (URL, Quelle, Credit). Erlaubt: Location-/Atmosphäre-Fotos,
     Plakate/Flyer ohne Personenfotos, Fotos von Märkten/Sport-Arenen, Pressebilder von Veranstaltern mit Nutzungsfreigabe.
     **Nicht** verwenden: Fotos, auf denen Künstler oder andere bekannte Personen erkennbar sind; KI-Bilder, die wie echte Event-Fotos wirken.
   - Bestes Bild herunterladen und als `photo` + `credit` („Bild: <Quelle>“) im Event setzen; sonst Louco-Foto der Location behalten.
   - Optional: eine kurze, konkrete Info für die Info-Zeile (z. B. „Ausverkauft-Gefahr“, „Einlass 19 Uhr“), nur wenn belegt.
4. `lines.txt` und Captions an die geprüften Fakten anpassen.
5. `GEMINI_API_KEY=$GEMINI_API_KEY python3 -m efa.run render --out out/<format>`; `voice/voice_check.txt` und Standbilder prüfen.
6. In Slack (gleicher Thread): Thumbnails, `reel.mp4`, ZIP, beide Captions, Liste der Quellen. Bitte um finale Freigabe 👍.

## Phase 2

Nach finalem 👍: `python3 -m efa.instagram carousel|reel --out out/<format>` (nur wenn IG-Zugangsdaten gesetzt sind).
CTA auf Louco (`louco.share_url`) erst, wenn Phase 2 „run by Louco“ startet.
