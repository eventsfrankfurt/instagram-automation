# Runbook für Läufe (Claude)

Reels für alle Accounts (Karussells pausiert). Formate je Account in `account.json` → `formats`:
events.frankfurt monat/woche/wochenende · 069studentlife woche/wochenende/monat/studipartys ·
frankfurtforgirls wochenende/monat/girlsnight · 069millenials woche/wochenende/monat/feierabend.
Generator je Account (`account.json` → `generator`): `efa` (events.frankfurt, mit Karussell), `studi`, `girls`, `millenials`
(efa/gens, nur Reel). Sprechtexte/Captions der drei neuen Accounts kommen aus `efa/texte.py` (Ton laut `tone`).
**Quellen-Mix (Carl, 07.12.2026): etwa die Hälfte der gezeigten Events aus Louco, der Rest darf von anderen Anbietern
kommen** (Veranstalter, Locations, Ticketshops wie Eventim/Reservix, frankfurt.de). **Ist ein Event in Louco und woanders,
gilt immer die Louco-Version** – `efa/extern.py` verwirft solche Dubletten automatisch. Andere Anbieter kommen nur über
`out/$ACCOUNT/<format>/extern.json` in den Plan (Felder siehe Kopf von `efa/extern.py`): nur echte, auf der offiziellen Seite
geprüfte Events in der Stadt des Accounts, mit https-Link zur Event-/Ticketseite, echtem Foto (Pressebild, Plakat, Location)
und Bildquelle. Gleiche Regeln wie für Louco: Zielgruppe des Accounts, keine U18-/Kinder-/Familien-Events, keine
Pakete/Gutscheine, nichts erfinden. Widerspricht das Web Louco und lässt es sich nicht klären, wird das Event weggelassen
und in NOTES.md gemeldet. Ohne extern.json läuft alles wie bisher nur mit Louco.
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
3. `python3 -m efa.run plan --account $ACCOUNT --format $FORMAT --date $DATUM` (erst nur Louco: zeigt, welche Louco-Events
   es gibt). Bei `monat` prüfen, dass `start` in `plan.json` der 1. des Folgemonats ist.
3a. **Andere Anbieter recherchieren** (Web). Zuerst den Auftrag holen: `python3 -m efa.extern --brief --account $ACCOUNT --format $FORMAT --date $DATUM`
   (Zielgruppe aus `account.json` → `research`, wie viele andere Events nötig sind, Filter- und Formatregeln, Pflichtquellen).
   Gesucht wird nach dem, was **bei dieser Zielgruppe** beliebt ist (alle Genres erlaubt). Passende Events im Zeitraum, die nicht in Louco sind – etwa so viele, wie der
   Plan Events hat (Carl, 08.12.2026: IMMER 30–50 % Louco, der Rest wird mit den beliebtesten anderen Events aufgefüllt –
   also genug recherchieren, dass die Liste voll wird). **Nur sehr beliebte Events** (Carl, 07.12.2026, fürs Engagement):
   bekannte Künstler/Acts, große Locations, (fast) ausverkauft, viel Reichweite oder Presse – mit `popularity` (1–10, nur ≥ 7
   wird genommen) und `popularity_reason` (Beleg). **Nur Events mit noch verfügbaren Tickets** (`tickets_available: true`, auf der
   offiziellen Seite geprüft; ausverkaufte nie). **Mengen und Quellen (Carl, 08.12.2026, gilt für ALLE Accounts und Formate):** jedes Reel 6–8 Events,
   davon **immer 30–50 % Louco** (Louco hat Vorrang), der Rest die **beliebtesten Events anderer Anbieter**. Dafür so viele
   geprüfte andere Events liefern, dass der Rest voll wird: bei 6 Events mindestens 4, bei 7–8 mindestens 5–6 (plus 1–2 Reserve).
   **Immer durchsehen und vergleichen:** Eventbrite, Luma, Eventim, Reservix, rausgegangen.de, Fever, frankfurt-tipp.de,
   die Instagram-Accounts „Frankfurt Lieblingsort“ und „Leben wie Gott in Frankfurt“ (soweit ohne Login lesbar) sowie die
   Programme der großen Locations. Über alle Anbieter vergleichen und nur die beliebtesten nehmen (Nachfrage, bekannte Acts,
   Größe der Location, Presse/Reichweite → `popularity` mit Beleg). Der Account-Filter gilt auch für sie (z. B. Studi-Budget,
   Zielgruppe frankfurtforgirls). Tipps von dort immer auf der offiziellen Event-/Ticketseite prüfen; `url` = offizielle Seite, nicht der Tipp-Account. Schwierige Namen mit Aussprache in `spoken` (z. B. „Raff Kamora“). Jedes auf der offiziellen Seite prüfen (Datum, Uhrzeit, Ort, Preis)
   und mit Foto-URL und Bildquelle nach `out/$ACCOUNT/$FORMAT/extern.json` schreiben. Prüfen mit
   `python3 -m efa.extern --account $ACCOUNT --format $FORMAT --date $DATUM` (zeigt verwendbare und verworfene, z. B.
   „in Louco vorhanden“). Dann Schritt 3 wiederholen: `plan` mischt jetzt (plan.json → `mix`, `extern_report`).
3b. **Künstler markieren** (nur events.frankfurt, Carl 30.12.2026): `plan` nennt am Ende die Events ohne Instagram-Profil. Für jeden Künstler, jede Band,
   jeden Comedian, jede Show und jedes Team darunter das offizielle Profil suchen, als Liste nach `out/$ACCOUNT/$FORMAT/kuenstler.json` schreiben
   (`[{"name": "Urban Priol", "instagram": "urbanpriol", "quelle": "https://www.urbanpriol.de/"}]`) und `plan` wiederholen. Gilt nur für diesen Lauf, nichts extra committen.
   Nur eintragen, wenn die offizielle Website, der Veranstalter oder die Location genau dieses Profil verlinkt (quelle = diese Seite). Nie raten; nichts
   Eindeutiges gefunden → weglassen, der Post geht auch ohne.
4. Auswahl selbst prüfen (Zielgruppe des Accounts laut `filter`, keine U18-/Kinder-/Familien-Events, keine Pakete/Gutscheine,
   nur die Stadt des Accounts); bei Bedarf nur gegen `candidates` tauschen oder extern.json anpassen und neu planen.
   Bricht `plan` mit „fällt aus“ ab, ist das gewollt: nichts bauen, im Bericht melden.
   Hook prüfen (plan.json → `hook`, lines.txt Zeile 1, erste Caption-Zeile): stimmt er mit den Events überein
   (z. B. „ab 6 €“ = günstigstes Event)? Sonst Hook in allen drei Stellen gleich anpassen.
5. `python3 -m efa.run enrich --account $ACCOUNT --format $FORMAT`, dann Recherche wie unten in „Lauf B“, Schritt 3.
   `lines.txt` und Captions an die geprüften Fakten anpassen.
   **events.frankfurt:** nie zweimal hintereinander dieselbe Adresse (Carl, 30.12.2026). `plan` sortiert schon so; wer Events von Hand
   tauscht, achtet selbst darauf – sonst bricht `render` ab. Andere Anbieter brauchen `address` (Straße + Hausnummer) in extern.json.
6. `python3 -m efa.run render --account $ACCOUNT --format $FORMAT` (**events.frankfurt: im Hintergrund starten** und auf das Ende warten –
   die 3D-Kamerafahrt braucht 5–20 min, länger als ein normaler Befehl laufen darf; nicht abbrechen. Steht „WARNUNG: 3D-Reel
   fehlgeschlagen“ im Log: einmal mit `--reuse-voice` neu bauen, klappt es wieder nicht, das normale Kurz-Reel ablegen und melden.) (GEMINI_API_KEY muss in der Umgebung gesetzt sein;
   fehlt er: abbrechen und melden – nie mit `--silent` (nur für Tests) ablegen oder posten).
   `voice/voice_check.txt` gegen `lines.txt`, die Thumbnails und 3–4 Standbilder aus `reel.mp4` (ffmpeg) prüfen.
   Bei Fehlern korrigieren und neu rendern (`--reuse-voice`, wenn nur der Schnitt falsch ist).
7. `out/$ACCOUNT/$FORMAT/NOTES.md` schreiben: Eventliste mit Quelle und Link (Louco bzw. Anbieter), Abweichungen aus der Recherche,
   Bildquellen, Ergebnis der Prüfungen.
8. `python3 -m efa.run archive --account $ACCOUNT --format $FORMAT` → gibt den Ablageordner aus.
   Bei events.frankfurt entsteht dabei auch `trial_kit.tar` (für die 2 Trial-Versionen, baut und postet GitHub) – mit committen.
9. Nur diesen Ordner committen:
   `git add accounts/$ACCOUNT/posts/$FORMAT/<start> && git commit -m "$ACCOUNT: Posts $FORMAT <start>" && git push origin main`
   (bei Netzwerkfehlern bis zu 4× mit Wartezeit wiederholen; bei Konflikt vorher `git pull --rebase`).
   Vor dem Commit mit `git status` prüfen, dass nichts außerhalb dieses Ordners geändert ist.
10. Posten übernimmt GitHub: Der Push aus Schritt 9 startet den Workflow „Reels automatisch posten“, der das Reel mit dem
    Token aus dem GitHub-Secret veröffentlicht (nur wenn `account.json` → `instagram.autopost` "reel" enthält, 5–11 Uhr Berlin)
    und `posted.json` in den Post-Ordner schreibt. Deshalb **nur committen, wenn alle Prüfungen aus Schritt 6 bestanden sind**;
    sonst nichts committen und den Grund melden. Selbst nicht posten.
11. Zusammenfassen: Account, Ordner, Events, gepostet ja/nein (Media-IDs), offene Punkte.

## Top-5-Liste (events.frankfurt, Mo + Do bauen, Di + Fr posten)

Für die geplante Claude-Aufgabe „events.frankfurt – Top 5“ (Mo und Do 09:23 Europe/Berlin). Posttag = nächster Tag (Di bzw. Fr).
Regeln: CLAUDE.md „Top-5-Listen“. Gepostet wird automatisch am Posttag 5–11 Uhr (`tools/autopost.py` wartet bei `top5` auf `start` = heute).

1. `git checkout main && git pull --rebase origin main`, `bash setup.sh`. Fehlt GEMINI_API_KEY: abbrechen und melden.
2. Thema wählen: Reihenfolge in `spots/themen.json` → `reihenfolge`; nimm das erste Thema, das in den letzten 8 Wochen
   nicht in `accounts/events.frankfurt/posts/top5/*/spots.json` vorkam. Gibt es `spots/<slug>.json` schon, aktualisieren statt neu.
3. Recherche (5 Spots, ganzjährig oder mindestens bis 4 Wochen nach Posttag geöffnet, keine Ketten, max. 1 Spot je Gastro-Gruppe):
   - Fakten nur von der offiziellen Website/Speisekarte (Datum der Karte in `quelle`), keine erfundenen Superlative.
   - Je Spot genau 3 `vorteile` in der Reihenfolge `was` · `warum` (passt zum Thema) · `kosten` (konkreter Preis oder „Gratis“);
     `text` = Emoji + 16–24 Zeichen, `sprechen` = höchstens 9 Wörter, Euro ausgeschrieben.
   - Cover (Carl 18.12.2026): idealerweise ein Foto **mit Menschen** (Gäste, Paar, Gruppe – passend zum Thema), am liebsten bei Platz 1.
     Solche Fotos in `fotos` mit `"menschen": true` markieren; das Cover nimmt das erste markierte (sonst prüft Gemini, sonst Platz 1).
   - Fotos: 2 je Spot, nur von der offiziellen Website oder dem Pressebereich des Spots (Carl: „öffentlich verfügbar, wir bewerben
     den Spot“). Verbietet die Seite die Nutzung ausdrücklich (z. B. Impressum „nur privater Gebrauch“), Spot nicht nehmen.
     Gibt es einen Pressebereich mit Bedingungen, Zitat in `foto_freigabe`; verlangt er eine Nennung → `foto_credit` (steht dann in der Caption).
     Kein Google Maps, Tripadvisor, Yelp, Instagram, Stock.
   - Betriebsferien am Posttag prüfen; geschlossene Spots nicht nehmen.
   - Format wie `spots/date-spots.json` (thema, thema_gesprochen, outro, hashtags, recherche, spots[rang 1–5]).
   - `instagram` (optional): Profil des Spots, nur wenn seine Website genau dieses Profil verlinkt; wird markiert.
   - `adresse` immer mit Straße + Hausnummer (3D-Karte, Carl 30.12.2026). Zwei Spots mit derselben Adresse nie auf benachbarte Plätze.
4. Bauen: `python3 -m efa.top5 --spots spots/<slug>.json --out out/events.frankfurt/top5 --date <Posttag>` (out vorher leeren).
   **Im Hintergrund starten** und warten: 3D-Kamerafahrt von Spot zu Spot, 5–20 min. Im Log prüfen: „Überblick zeigt 5 von 5 Orten“, kein „KEIN ORT“,
   keine „WARNUNG“ (sonst Adresse korrigieren bzw. Koordinaten in `efa/map3d/venues.json` eintragen und neu bauen; gleiche Sätze → Stimme wird wiederverwendet).
   Prüfen: Länge ≤ 60 s, lines.txt = Skript, 4 Frames ansehen (Spot 5, Spot 1, Outro), Cover `thumb_reel.png`.
5. Ablegen: `python3 -m efa.top5 --spots spots/<slug>.json --out out/events.frankfurt/top5 --archive`
   (legt auch `trial_kit.tar` für die 2 Trial-Versionen ab – mit committen, Rest macht GitHub).
6. `spots/<slug>.json` und `accounts/events.frankfurt/posts/top5/<Posttag>/` committen, direkt auf main pushen. Nicht selbst posten.
7. Kurz zusammenfassen: Thema, Spots mit Quellen, Foto-Freigaben, Länge, offene Punkte.

## Ersatz-Listen 069studentlife (ruhige Tage)

Neue Liste = `spots/069studentlife/<nr>-<thema>.json` (Vorlage `01-museen-gratis.json`, Felder wie Top-5-Liste). Themen für Studi-Budget, nie Spots oder Texte aus den Listen von
events.frankfurt. Preis bzw. freien Eintritt auf der eigenen Seite jedes Spots prüfen (Sammelseiten wie museumsufer.de widersprechen ihr teils), `foto_credit` immer, `gueltig_bis` setzen,
wenn etwas ausläuft. Prüfen ohne Stimme: `python3 -m efa.top5 --account 069studentlife --spots <datei> --out out/069studentlife/top5 --silent`. Was als Nächstes käme: `python3 -m efa.ersatz --account 069studentlife --date <tag>`.

## Tägliche Recherche (alle Accounts, Tages-Reels)

Für die geplante Claude-Aufgabe „Tägliche Recherche“ (05:21 Europe/Berlin). Der GitHub-Workflow „Tages-Reels (alle Accounts)“
baut danach für jeden Account „Heute“ (06:41) und „Morgen“ (12:23) und liest `extern/<handle>/<YYYY-MM-DD>.json`.

1. `git checkout main && git pull --rebase origin main`, `bash setup.sh`. efa/extern.py (Pflichtfelder) und Schritt 3a oben lesen.
2. Für jeden Account (events.frankfurt, frankfurtforgirls, 069studentlife, 069millenials) und für HEUTE und MORGEN (Europe/Berlin):
   a. Auftrag holen: `python3 -m efa.extern --brief --account <handle> --format heute|morgen --date <heute>`.
   b. Im Web nach dem Auftrag suchen: Zielgruppe zuerst, Pflichtquellen vergleichen, nur popularity ≥ 7 mit Beleg,
      nur verfügbare Tickets, auf der offiziellen Seite geprüft, echtes Pressefoto, `spoken` für schwierige Namen. Nichts erfinden.
      Ein Event darf in mehreren Accounts stehen, wenn es zur jeweiligen Zielgruppe passt.
   c. Als `out/<handle>/<format>/extern.json` ablegen und prüfen: `python3 -m efa.extern --account <handle> --format <format> --date <heute>`
      – „Filter“, „in Louco vorhanden“ oder „Foto nicht ladbar“ weglassen und ersetzen, bis genug verwendbar sind.
   d. Nach `extern/<handle>/<datum>.json` schreiben (Datum = Tag des Events; leere Liste [], wenn wirklich nichts passt).
      Gibt es die Datei schon, nicht überschreiben, aber ergänzen, wenn zu wenige verwendbar sind.
   e. Nur events.frankfurt: `python3 -m efa.tags --account events.frankfurt --format heute|morgen --date <heute>` zeigt die Events (Louco und andere) ohne
      Instagram-Profil. Offizielle Profile der Künstler suchen (Regeln wie Schritt 3b oben) und dauerhaft in `extern/kuenstler.json` eintragen (name, instagram, quelle). Nie raten.
   f. 069studentlife, frankfurtforgirls, 069millenials: Schritt c prüft auch das Publikum (`efa/publikum.py`: „falsches Publikum“, „zu alt“, „zu uninteressant“ → ersetzen).
      Louco hat für diese Zielgruppen an vielen Tagen nur 0–2 passende Events – dann entsprechend mehr andere suchen, sonst fällt das Reel aus. Ganz am Ende
      `python3 -m efa.publikum --save` (legt die Schätzungen in `extern/publikum.json` ab, damit Recherche und Reel-Bau gleich urteilen). Offensichtlich falsche Werte dort korrigieren.
3. Nur `extern/` committen und direkt auf main pushen. Nichts bauen, nichts posten.
4. Kurz zusammenfassen: je Account und Tag aufgenommene Events (Quelle, Beleg), verworfene mit Grund, was die Pflichtquellen lieferten.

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
   - Fakten gegen Louco prüfen (Datum, Uhrzeit, Preis, Ort; bei anderen Anbietern gegen deren offizielle Seite). Abweichungen in `research.notes` notieren und melden.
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
