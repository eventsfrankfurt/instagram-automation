# CLAUDE.md – Stand der Instagram-Automatisierung (04.12.2026)

Dieses Repo baut und postet Event-Übersichten (Karussell + Reel) für mehrere Instagram-Accounts aus Events der
Louco-App (Frankfurt). Abläufe für Läufe stehen in `RUNBOOK.md`; diese Datei hält fest, was gilt und was eingerichtet ist.

## Accounts

| Instagram | IG-User-ID | Zielgruppe | Stand |
|---|---|---|---|
| events.frankfurt | 17841456557485017 | alle, Hauptaccount | Generator `efa` (Reel + Karussell) |
| frankfurtforgirls | 17841429130844105 | junge Frauen ≈18–30 (Partys, Ladies Nights, Frauen-Rabatte) | Generator `girls` (efa/gens/girls.py) |
| 069studentlife | 17841463637452254 | Studierende | Generator `studi` (efa/gens/studi, Papercut) |
| 069millenials | 17841451011299166 | Millennials (Claim „keiner feiert wie millennials“) | Generator `millenials` (efa/gens/millenials.py) |

Die Accounts sollen unabhängig voneinander wirken: eigene Namen, Profilbilder, Schriften, Farben, Stimmen.
Nie Inhalte, Captions oder Bilder eines Accounts in einem anderen verwenden.

## Meta-App und Instagram API

- App „Events Frankfurt“, App-ID 1506118301437702, Modus **In Entwicklung** (reicht für eigene Accounts, keine App-Review).
  Business-Portfolio der App: „Events Frankfurt“ (4439723832959400); einzelne Accounts liegen teils in eigenen Portfolios.
- **Instagram API with Unified Login** (Instagram Login gibt es für neue Apps nicht mehr). Konfiguration
  „Instagram API (Unified Login)“, ID 1874865693689322, Systemnutzer-Token, **läuft nie ab**.
- Host: **`https://graph.facebook.com/v25.0`** (nicht graph.instagram.com), Endpunkte mit der IG-User-ID, nicht `/me`.
  Reels: resumable Upload über `rupload.facebook.com`, Header `Authorization: OAuth <token>`.
- Berechtigungen in der Konfiguration (Stand 03.12.): ads_management, ads_read, instagram_basic, instagram_content_publish,
  instagram_manage_comments, instagram_manage_contents, instagram_manage_engagement, instagram_manage_insights,
  instagram_manage_messages, instagram_manage_upcoming_events; im Anwendungsfall zusätzlich Instagram Public Content Access
  (Hashtag-Suche) und Human Agent.
- Limit: 100 per API veröffentlichte Posts je Account in 24 h (laut `content_publishing_limit`), Karussell = 1.

### Tokens (geheim)

Je Account ein Token, nur als **GitHub-Actions-Secret** (Repo-Secret) bzw. Umgebungsvariable – nie in Dateien, Logs, Commits oder Chat:

| Account | Secret / Variable |
|---|---|
| events.frankfurt | `IG_TOKEN_EVENTSFRANKFURT` |
| frankfurtforgirls | `IG_TOKEN_FRANKFURTFORGIRLS` |
| 069studentlife | `IG_TOKEN_069STUDENTLIFE` |
| 069millenials | `IG_TOKEN_069MILLENIALS` |

Zuordnung Handle → User-ID → Secret-Name: `accounts/instagram_accounts.json`.
Für Claude-Läufe in der Cloud müssen dieselben Namen als Umgebungsvariablen der Claude-Code-Umgebung gesetzt sein
(GitHub-Secrets sind dort nicht sichtbar). Alternativ `token_via_proxy: true` (Netzwerk-Secret für graph.facebook.com
und rupload.facebook.com) – geht nur für einen Account pro Umgebung.

**Achtung:** Die Tokens vom 03.12. wurden vor dem Hinzufügen von instagram_manage_insights & Co. erzeugt. Erst nach dem
Neu-Erzeugen (Dashboard → Anwendungsfall → API setup with Unified login → Token generieren) gehen Statistiken.

## Reel-Pipeline (alle Accounts)

`efa.run plan → enrich → (Recherche) → render → archive` für jeden Account. `plan` holt Louco-Events (+ geprüfte andere aus `extern.json`) und wendet den
Account-Filter an; `render` nimmt den Generator aus `account.json` → `generator`:
- `efa` (events.frankfurt): efa/reel.py + Karussell-Slides (Karussell pausiert, wird nur abgelegt).
- `studi`, `girls`, `millenials`: efa/gens/… – nur Reel + Titelbild + Caption (alle Formate inkl. Heute/Morgen/Woche). Sprechtexte/Captions aus `efa/texte.py`.
  Gemeinsamer Unterbau efa/gens/common.py: Szenenlängen aus den Sprach-Schnipseln, Bilder per `window.seek(t)`,
  Ton-Mix (Stimme + Effekte aus efa/assets_sfx, geduckt, −14 LUFS).
- **Hooks** (Carl, 10.12.2026): `efa/hooks.py` → `POOL` je Account, zufällig gewählt für heute/morgen/woche/wochenende (andere Formate: alte `LIB`). Ganzer erster Satz inkl. Überleitung („Hier kommen {n} Ideen.“). „Abend“ nur, wenn alle Events ab 17 Uhr sind, sonst „Tag“ bzw. ohne. Quelle der Texte: Canvas „Reel-Stile – alle Accounts“ (Sprechertexte). Jede Pool-ID ab teaser1 … hart5 hat ihre eigene Hook-Szene (`efa/gens/hookfx.py`: Pixel-Raster, Shuffle, Chat, Entweder-oder, Stopp, Falsch-Stempel, Suche, Schick das an) im Stil des Accounts; im Bild stehen genau die gesprochenen Sätze, jeder erscheint, wenn er gesprochen wird. hook1/2/5 und `lib` nutzen den normalen Hook des Generators. Version B (neue Karten/Outros) wird nicht übernommen (Carl, 10.12.2026).
- **Kurz-Reel events.frankfurt** (Carl, 14.12.2026, Test „für die nächste Zeit“, alle Formate): Grund: Ø Wiedergabe nur 3–7 s bei 37–54 s langen Reels (Statistik 14.12.). `account.json` → `short_formats` (heute, morgen, woche, wochenende, monat) → `efa/short.py`: **alle ausgewählten Events** wie bisher (6–8 je Format; die Begrenzung auf 3 hat Carl am 16.12.2026 zurückgenommen), **kein Intro-Bild und kein Hook-Satz** – gesprochen wird nur „Heute in Frankfurt!“ (Morgen / Diese Woche / Dieses Wochenende / Im <Monat>), das erste Event ist ab Sekunde 0 zu sehen. Kopfzeile „HEUTE · IN FRANKFURT · Datum“ steht die ganze Zeit oben. Event-Zeilen nur Zeit + Titel (Ort im Bild), Outro „Mehr Events und Tickets: Link in der Bio!“. Stimme normales Tempo, „zügig, locker, nicht gehetzt“, 0,35 s Pause je Satz, Event-Zeile min. 3,2 s (Carl 14.12.: +15 % war „doch zu schnell“), Musik wie vorher, **Drop auf Sekunde 0**. ≈ 16–17 s. Kein Teaser/„Must See“ mehr. Altes Reel: `short_formats` leeren.
- **GESETZ ab 31.12.2026 (Carl, 30.12.2026): JEDES Reel von events.frankfurt ist die 3D-Kamerafahrt** – Heute, Morgen, Woche, Wochenende, Monat, Top 5 und alle Trial-Versionen. Nur die anderen drei Accounts behalten ihre eigenen Designs (kein 3D). `account.json` → `map3d_formats` nie kürzen (der Selbsttest prüft es). Jedes Event braucht eine Adresse: Louco liefert sie, bei anderen Anbietern `address` in extern.json, bei Top 5 `adresse`.
- **Nie zweimal hintereinander dieselbe Adresse** (Carl, 30.12.2026, events.frankfurt inkl. Trials und Top 5): kommt eine Adresse zweimal vor, liegt immer ein Event mit anderer Adresse dazwischen. `efa.run plan` und `efa/trial.py` sortieren automatisch (`flug.spread`; gleicher Name, gleiche Straße + Nummer oder ≤ 80 m = dieselbe Adresse), `render` bricht ab, wenn jemand die Reihenfolge von Hand falsch ändert; bei Top 5 dann Plätze tauschen.
- **3D-Kamerafahrt, Technik** (Carl, 29.12.2026): `efa/map3d` baut das Kurz-Reel als Flug durch ein 3D-Frankfurt (142.000 amtliche LoD2-Gebäude, Main, Straßen; blaue Stunde). Je Event leuchtet die Location rot, ein Strich führt vom Dach zur gerahmten Karte mit Event-Bild, Zeit, Titel; Schild mit Location-Name am Gebäude, Kopfzeile bleibt oben. **Einstieg (Carl, 29.12.2026):** ≈ 2,5 s Stadt von oben mit großem Titel, an den Locations schlagen nacheinander Lichtstrahlen mit Pin ein (im Takt, `music.bpm` 115), dann Sturzflug zum ersten Event – dort liegt der Drop (gilt nur für 3D; das normale Kurz-Reel startet weiter mit Event 1). Gleiche Sprachzeilen/Musik wie das Kurz-Reel. **Silvester (Carl, 29.12.2026):** steht in der Kopfzeile „Silvester“ (31.12.), baut dasselbe Reel automatisch bei Nacht mit Feuerwerk (`efa/map3d/feuerwerk.py`: Raketen über der Stadt, Spiegelung im Main, eigener Ton, Jahreszahl aus Funken im Schlussbild). **Karte immer gleich, am Anfang immer alle Pins (Carl, 30.12.2026):** nur markierte Häuser, Pins und Kamerafahrt dürfen sich je Video ändern. **Pins stehen immer senkrecht, nie schräg** (Carl, 30.12.2026). Test: `efa.run render … --map3d`; Formate: `account.json` → `map3d_formats`. **Top 5 in 3D:** Pins mit Platznummer, Karte mit Rang-Kreis, Fotos, Name, Stadtteil und den drei Punkten (erscheinen beim Sprechen), am Gebäude die Adresse; der Drop von `music_top5` (`bpm` 164) liegt auf dem ersten Spot. Auf GitHub ≈ 10–20 min (Chrome mit Mesa), in Claude-Läufen im Hintergrund bauen. Klappt 3D nicht oder dauert es über 35 min, baut `efa.run` automatisch das normale Kurz-Reel bzw. das bisherige Top-5-Layout (Post fällt nie aus). Koordinaten kommen aus Louco (`geo`), sonst `efa/map3d/venues.json`, sonst OSM-Suche nach Adresse, dann Name. Nennung „© OpenStreetMap“ im Outro ist Lizenzpflicht. Details: `efa/map3d/README.md`.
- **Top-5-Listen events.frankfurt** (Carl, 15.–17.12.2026): `python3 -m efa.top5 --spots spots/<thema>.json --out DIR --date <Posttag> [--archive]`, Ablage `posts/top5/<datum>/`. Themen z. B. Date-Spots, Italiener, mit Freunden raus, Gratis, Cafés. **Eigenes Cover** (Carl 18.12.2026, `efa/cover.html_top5`): Themenfoto randlos über die ganze Fläche, Logo groß oben, „TOP 5“ (5 im roten Kreis), Thema groß, rote Pille „in Frankfurt“; Foto **idealerweise mit Menschen** (`fotos[].menschen: true`, sonst Gemini-Prüfung, sonst Platz 1). Countdown Platz 5 → 1, seit 31.12.2026 als 3D-Kamerafahrt (Layout v2 nur noch als Ersatz: unscharfer Foto-Hintergrund, Karte, roter Rang-Kreis, Chips), **keine Bildquelle im Bild**. **Je Spot genau 3 Punkte, für jedes Thema:** Was ist das? · Warum passt es zum Thema? (Date: Atmosphäre, Italiener: Küche, Freunde: Gruppe/Spaß, Gratis: was umsonst ist, Café: Kaffee/Kuchen/Arbeiten) · Was kostet das? Chips etwa gleich lang (16–24 Zeichen), gesprochene Sätze **höchstens 9 Wörter** (`build()` bricht sonst ab). Nur Fakten mit Quelle; **Fotos nur von der offiziellen Website/Pressebereich des Spots** (kein Google Maps, Tripadvisor, Instagram, Stock). Uploads **Di und Fr** morgens: Claude-Aufgabe „events.frankfurt – Top 5“ baut Mo + Do 09:23 (RUNBOOK „Top-5-Liste“, Themen-Reihenfolge `spots/themen.json`), `tools/autopost.py` postet `top5` erst am Posttag (`start` = heute, bis 72 h nach Commit). Carl kann bei Spots nicht nachfragen: Spots, deren Website die Nutzung ausdrücklich verbietet, nicht nehmen; verlangt ein Pressebereich eine Nennung → `foto_credit` in der Caption (nicht im Bild). **Eigene Musik nur für Top-5** (Carl, 17.12.2026): „Stylish Vlog Event Lo-Fi“ (Infraction), `account.json` → `music_top5` (Ausschnitt ab 2:05, Drop 2:09 = Sekunde 4 der Datei) – Drop in 3D auf dem ersten Spot; alle anderen Reels behalten `music`.
- **Trial Reels events.frankfurt** (Carl, 30.12.2026): zu **jedem** geplanten Reel (Heute, Morgen, Woche, Wochenende, Monat, Top 5) zusätzlich **2 Trial-Versionen** – gleiche Events, gleiche Stimme, **andere Reihenfolge**, anderes erstes Event und anderes Titelbild (1:1-Kopien bekommen keine Aufrufe). Das normale Reel bleibt unverändert und geht immer zuerst online. Trials nur für Nicht-Follower: **keine Story**, keine automatische Freigabe (`MANUAL`, nur von Hand in der App). `account.json` → `trials: 2` (0 = aus). Ablauf: `archive` legt `trial_kit.tar` (Stimme, Fotos) in den Post-Ordner → „Reels automatisch posten“ startet danach den Workflow **„Trial Reels“** (`trial-reels.yml`, `tools/trials.py`, `efa/trial.py`) → `trial_1.json`/`trial_2.json` im Post-Ordner. Top 5: Plätze behalten ihre Nummer, Version 1 läuft 1→5, Version 2 startet mit Platz 3. **Trials gehen nur per `video_url`** (öffentliche Adresse: temporäres GitHub-Release, danach gelöscht); beim direkten Datei-Upload (resumable) nimmt Instagram `trial_params` an, postet aber ein normales Reel (Test 30.12.). Erkennung: `is_shared_to_feed` false = Trial; bei true stoppen alle weiteren Trials, bis `"geprueft": true` in der trial_<n>.json steht. Erst ab 200 Followern; „Heute“ nur bis 17 Uhr. Test ohne Posten: Workflow „Trial Reels“ mit `ordner`. Weitere Versionen von Hand nachlegen (nur auf Carls Wunsch): `ordner` + `extra` = `3,4` – postet, auch nach 17 Uhr. In der Meta-App war nichts zu ändern.
- **Künstler markieren** (Carl, 30.12.2026, für mehr Reichweite; nur events.frankfurt, `account.json` → `tag_kuenstler`): Comedians, Sänger, Bands, DJs, Shows
  und Teams stehen mit @profil hinter dem Titel in der Caption und sind im Reel und in der Story markiert (sie bekommen eine Nachricht und können teilen).
  Profile kommen nur aus `extern/kuenstler.json` (pflegt die tägliche Recherche) oder extern.json (`instagram` + `instagram_quelle`), **nie geraten**: nur eintragen, wenn die offizielle Website,
  der Veranstalter oder die Location genau dieses Profil verlinkt; bei Zweifel (zwei Profile, Namensvetter, andere Produktion desselben Stücks) weglassen.
  Tribute-Shows markieren nie das Original. Vor dem Posten prüft `efa/instagram.py` jedes Profil bei Instagram und wirft falsche raus; lehnt Instagram eine
  Markierung ab, geht der Post ohne sie online. Trial-Versionen markieren niemanden (sonst 3 Nachrichten je Reel). Prüfen: `python3 -m efa.tags --account events.frankfurt --format <format> --date <tag>`.
- **Ersatz-Reel an ruhigen Tagen, 069studentlife** (Carl, 01.01.2027): Fällt „Heute“ aus (unter 3 passende Events), baut der Workflow „Tages-Reels“ stattdessen eine zeitlose
  Top-5-Liste im Papercut-Stil (`efa/ersatz.py`, `efa/gens/studi/top5.py`), Ablage `posts/top5/<datum>/`. Höchstens 2 je Woche, 2 Tage Abstand, nicht Mo/Do, kein Thema zweimal in 8 Wochen
  (`account.json` → `ersatz`). Mindestzahl 3, 20 € und Publikumsregel bleiben. Listen: `spots/069studentlife/*.json`, der Reihe nach dem Dateinamen; ohne frische Liste fällt der Tag aus.
  Ohne Musik, kein 3D; `foto_credit` ist Pflicht (steht auf der Karte und in der Caption). Fotos: wie bei Top 5, Seiten mit „nur privater Gebrauch“ nicht nehmen.
  Außerdem übernehmen „Heute“/„Morgen“ die geprüften Events anderer Anbieter aus dem eigenen Wochen-/Wochenend-Reel (höchstens 3 Tage alt, `funde_wiederverwenden`).
- **CTA „Link in Bio“** (Carl, 10.12.2026): am Ende jedes Reels gesprochen (Outro-Satz in `efa/run.py` bzw. `texte.OUTRO`) und im Outro-Bild (Pill/Stempel/Streifen je Stil).
- Stimme: `tts_voice`, `tts_tempo` (Studi 1.1), `tts_style` (Sprech-Anweisung, Girls/Millennials) in `account.json`.
- **Musik** (Carl, 09.12.2026): events.frankfurt nutzt „Upbeat Funk Retro Vlog“ von Infraction (`assets_music/infraction_upbeat_funk_retro_vlog.mp3`, erste 110 s der 5-Titel-Datei), `account.json` → `music` {file, volume 0.304 (Carl 14.12.: 20 % leiser), **drop 17.0**}. **Sekunde 17 im Song fällt immer genau auf das erste Event** (`efa/gens/common.add_music`): ist das Intro/der Hook kürzer, startet der Song mittendrin; ist es länger als 17 s, setzt der Song entsprechend später ein. Andere Accounts erst nach Carls OK (Musik hängt bisher nur am efa-Generator). Ohne `music` laufen Reels ohne Musik.
- Test ohne Stimme: `render --silent` (stumme Schnipsel) – nur zum Prüfen, nie ablegen oder posten.
- Studi-Sticker (Carls Bögen, efa/gens/studi/st und lib) und Musik (`assets_music/`) liegen seit 21.12.2026 im **privaten Repo `eventsfrankfurt/instagram-assets`** (Lizenz: nicht weitergeben; dieses Repo ist öffentlich). `setup.sh` holt sie an dieselben Pfade – in Actions mit Secret `ASSETS_TOKEN` (Fine-grained Token, nur Lesen), in Claude-Sitzungen über den Git-Proxy (Repo muss der Sitzung hinzugefügt sein). Neue Musik/Sticker nur dort ablegen. Schriften für alle per `python3 -m efa.bootstrap_assets`.

## Hooks (Aufhänger der ersten 1–2 Sekunden)

`efa/hooks.py` wählt je Lauf einen Hook – gesprochen am Anfang von Zeile 1 und sofort (≈0,1 s) groß im Bild:
events.frankfurt Intro-Titel · 069studentlife roter Streifen · frankfurtforgirls Zeile über dem Titel · 069millenials Kritzelei.
Datenhooks nur aus Fakten des Plans (günstigster Preis, Gratis-Events, Partys, Comedy, Tribute/Nostalgie);
sonst Format-Hooks. Rotation nach Kalenderwoche (gerade Woche: Datenhook, wenn vorhanden). Keine erfundene Knappheit,
keine Markennamen. Gewählter Hook steht in plan.json → `hook` und in der ersten Caption-Zeile; im Lauf prüfen und bei
Bedarf ändern (dann lines.txt Zeile 1 und Caption mit anpassen).

## Werkzeuge

- `efa/instagram.py` – posten pro Account (`check`, `reel`, `carousel`, `auto`). Liest `user_id`/`token_env` aus
  `account.json` → `instagram` oder aus `accounts/instagram_accounts.json`. Prüft vor jedem Post, dass die User-ID zum Handle gehört.
- `tools/igapi.py` – kleiner API-Client (Token wird in Fehlermeldungen geschwärzt).
- `tools/ig_check.py` + Workflow **„Instagram-Verbindung prüfen“** (`.github/workflows/instagram-check.yml`, manuell oder bei
  Änderungen an den Tools): prüft Token, Handle, Posting-Limit, Statistik-Zugriff, Rechte. Postet nichts.
  Ergebnis ohne Tokens in `status/instagram_check.json`.
- `tools/ig_insights.py` + Workflow **„Instagram-Statistiken“** (täglich 04:17 UTC): Account-Werte der letzten 7 Tage und
  Werte je Post (views, reach, saved, shares, likes, comments, total_interactions, bei Reels Watchtime) nach
  `insights/<handle>/<datum>.json` und `latest.json`, dazu `demografie` (Alter/Geschlecht der Follower und der Aktiven, erst ab 100 Followern). Postet nichts.
- `tools/ig_upload_test.py` + Workflow **„Instagram-Upload-Test“** (manuell, Eingaben Handle + Videopfad): lädt ein Reel als
  Container hoch, wartet auf FINISHED, ruft **nie** `media_publish` auf. Ergebnis in `status/upload_test.json`.
  Erfolgreich am 03.12. und 04.12.2026 mit events.frankfurt. Ohne Videoangabe erzeugt der Workflow ein frisches Testvideo –
  Instagram lehnt eine schon einmal hochgeladene Datei mit „ProcessingFailedError“ ab (für echte Reels egal, die sind neu).
- **Upload-Fix (Test 04.12.2026):** Reels > ~30 s scheiterten beim Datei-Upload mit „ProcessingFailedError“ – Ursache war die
  Kodierung, nicht die Länge. Jedes Reel bekommt deshalb zum Schluss `efa/gens/common.ig_export` (Instagram-Empfehlung:
  H.264 Main 4.0, 3,5 Mbit/s konstant, GOP 2 s, yuv420p TV-Bereich, AAC 128k/44,1 kHz, ohne ICC-Farbprofil). Damit ging das
  57-s-Studi-Reel in 41 s durch. Alles läuft über GitHub/Instagram, kein externer Speicher nötig.
- Workflow **„Reel bauen“** (`.github/workflows/reel-build.yml`, manuell: account, format, date, upload_test): baut ein Reel
  komplett auf GitHub (Louco → Stimme mit Secret → Render) und testet den Upload ohne Veröffentlichen; Reel als Download-Artefakt.

## Regeln (gelten für alle Läufe)

- **Karussells pausiert** (Carl, 04.12.2026): vorerst nur Reels bauen und hochladen. Karussell-Slides nicht weiterentwickeln,
  bis Carl sie wieder freigibt.

- **Automatisch posten, morgens** (Carl, 07.12.2026): `autopost: ["reel", "story"]` für alle Accounts. Der Workflow
  **„Reels automatisch posten“** (`.github/workflows/autopost.yml`, `tools/autopost.py`) veröffentlicht jedes neue Reel aus
  `accounts/<handle>/posts/…` direkt nach dem Push des Laufs (Token aus dem GitHub-Secret), nur 5–11 Uhr Berlin und nur Posts
  der letzten 24 h; Nachzügler-Lauf täglich 08:47 UTC. Danach dasselbe Video als **Story**. Cover = Titelbild als erstes
  Einzelbild im Video (`with_cover`, weil cover_url eine öffentliche URL bräuchte); Standort Frankfurt am Main
  (`instagram.location_id` 336281007247939, bei Ablehnung ohne Standort). Ergebnis in `posted.json` im Post-Ordner. Ein Lauf darf deshalb nur
  committen, wenn alle Prüfungen bestanden sind. Abschalten: `autopost: []` im account.json.
- **Nie doppelt posten** (Carl, 31.12.2026): Am 31.12. liefen zwei Posting-Läufe direkt hintereinander; der zweite kannte die posted.json des ersten
  nicht und postete die Heute-Reels von drei Accounts ein zweites Mal. Seitdem drei Sperren: (1) `autopost.yml` lädt den neuesten Stand von main,
  (2) `tools/autopost.py` liest direkt vor jedem Post die posted.json von GitHub, (3) `efa/instagram.online` fragt Instagram, ob die Caption in den
  letzten 48 h schon gepostet wurde (gilt auch für Trials). Ist das nicht prüfbar, wird nicht gepostet. Der Selbsttest stellt den Fall nach.
- **Quellen-Mix (Carl, 08.12.2026, alle Accounts und Formate): jedes Reel 6–8 Events, davon IMMER 30–50 % Louco, den Rest mit den beliebtesten Events anderer Anbieter auffüllen**
  (Recherche im Lauf → `extern.json`, `efa/extern.py`; `select.pick`: erst ≥ 30 % Louco, dann Louco ≤ 50 %, andere den Rest;
  nur wenn andere fehlen, füllt Louco auf; `filter.louco_min_share` 0,3 / `filter.louco_share` 0,5). Formate dürfen nicht an
  zu wenig Louco-Events scheitern – dann mehr beliebte Events recherchieren. Andere Anbieter **nur mit sehr
  beliebten Events** (`popularity` ≥ 7 mit Beleg), damit sie Engagement bringen. Recherche vergleicht **immer** Eventbrite, Luma, Eventim, Reservix, rausgegangen.de, Fever,
  frankfurt-tipp.de und die Instagram-Accounts „Frankfurt Lieblingsort“ und „Leben wie Gott in Frankfurt“ und nimmt die beliebtesten (Carl, 08.12.2026); Fakten immer auf der offiziellen Seite prüfen. **Louco hat immer Vorrang:**
  steht ein Event in Louco und woanders, wird die Louco-Version gezeigt. Keine U18-/Kinder-/Familien-Events, keine Pakete/Gutscheine.
- Jede Event-Karte mit echtem Foto (Louco-Event-Bild, Location-Foto, Plakat/Pressebild mit Quelle). Sticker/Grafik-Elemente
  nie als Foto-Ersatz. Symbolbild nur als letzte Option und gekennzeichnet.
- Ausschnitte/Sticker sauber (keine Reste, nichts abgeschnitten, nie über Text). Keine fremden Markenartikel als Sticker.
- Captions ohne Louco-Werbung, bis Phase 2 („run by Louco“) startet.
- **Reel-Cover (Carl, 09.12.2026), alle Accounts:** wie das alte events.frankfurt-Titelbild, aber Farbband **unten** (Foto oben 1080 x 1240 randlos, Band ab y 1240, Text bis y 1680 im Profilraster), Schrift groß (passt sich der Breite an), **ohne @handle und ohne „Reel“-Schild**; Farben wechseln je Format wie vorher (z. B. Heute Rot, Morgen/Wochenende dunkel, Woche Creme). **Nie dasselbe Bild zweimal als Cover**: Inhalts-Hash in plan.json → `cover.photo_sha`, geprüft über alle Posts aller Accounts. `efa/cover.py`, überschreibt `thumb_reel.png` nach dem Rendern. Waren alle Fotos eines Posts schon Cover, nimmt es das am längsten nicht genutzte (`cover.reused`) – **nie** das alte Titelbild mit Band oben/„Reel“-Schild (Fehler am 16.12.2026 bei 3 Events).
- **Titelbilder (Reel-Cover/Hook): das Foto nimmt mindestens die Hälfte der Fläche ein** (≥ 1.036.800 px² von 1080 x 1920; Carl, 04.12.2026).
  events.frankfurt: Foto 1080 x 970 randlos (`efa/design.thumb_reel`); 069studentlife: Polaroid 1010 x 1180 (`hook_big` in studi.py);
  frankfurtforgirls: Bogen 1000 x 1190; 069millenials: Schnappschuss 1020 x 1120.

## Event-Auswahl je Account

Regeln stehen in `accounts/<handle>/account.json` → `filter` (allgemein) und `filter.formats.<format>` (überschreibt).
Prüfen ohne zu bauen: `python3 -m efa.auswahl --account <handle> --format <format> --date <Posttag>` (zeigt Auswahl,
Ausschlüsse mit Grund, und ob das Format ausfällt). `efa.run plan` bricht bei zu wenig Events mit „fällt aus“ ab.
Recherche-Auftrag je Zielgruppe: `account.json` → `research` {audience, focus, avoid, sources_extra}, ausgegeben von `python3 -m efa.extern --brief --account <handle> --format <format> --date <tag>`; `python3 -m efa.extern …` (ohne --brief) zeigt auch, welche anderen Events der Account-Filter verwirft.
Weitere Regel-Schlüssel: `min_account_score` (mindestens ein Zielgruppen-Signal), `title_keyword_bonus` (nur Titel, gegen
Zufallstreffer in Beschreibungen), `exclude_venues`, `allow_multi: false`.

**Publikum geht vor (Carl, 01.01.2027; 069studentlife, frankfurtforgirls, 069millenials):** Ein Event kommt nur ins Reel, wenn die Zielgruppe wirklich hingeht – gratis oder billig
allein reicht nicht. `efa/publikum.py` schätzt je Event (Louco und andere) Altersanteile, Frauenanteil und Reiz 0–10 je Zielgruppe (Gemini, verankert an gemessenen Werten je Sparte:
Relevanzmonitor Kultur 2023, Clubcommission 2019; fällt Gemini aus, gilt die Statistik je Sparte). Schwellen in `account.json` → `filter.audience`: Studi/Girls ≥ 35 % unter 30,
Millennials ≥ 30 % zwischen 30 und 44, alle ≤ 20 % über 60 und Reiz ≥ 6, Girls dazu ≥ 45 % Frauen. Das sind Schätzungen, Besucherdaten je Event gibt es nicht öffentlich
(Test: 48 von Hand beurteilte Events, ≈ 90 % richtig). Passen weniger Louco-Events als die 30 %, füllen andere Anbieter auf; reicht auch das nicht, fällt das Format aus.
Prüfen: `python3 -m efa.publikum --account <handle> --format <format> --date <tag>` bzw. `efa.auswahl`; im Plan steht es je Event unter `publikum`. Zwischenspeicher `extern/publikum.json`:
nur die tägliche Recherche schreibt ihn (`python3 -m efa.publikum --save`), falsche Schätzung dort von Hand korrigieren. events.frankfurt hat keine Publikumsgrenze (spricht alle an).
Rückblick Dezember: nur 53 % (Studi), 36 % (Girls), 61 % (Millennials) der gezeigten Events passten zur Zielgruppe.

Für alle (config.py, gilt auch für andere Anbieter): nur Frankfurt, keine Kinder-/Familien-Events (Kategorien Kinder/Familie, „ab N Jahren“ < 16
in Titel oder Beschreibung, „für Kinder“, Theaterhaus/Bernhard-Grzimek-Allee 1), keine Pakete/Dauerkarten/Gutscheine/Fanschals/
Premium-Lounges, keine Saison-„Events“ > 45 Tage. Louco ordnet Partys fast nie der Kategorie „Party“ zu → Partys über Stichwörter.

| Account | Formate (Anzahl, Mindestzahl) | Regeln |
|---|---|---|
| events.frankfurt | Monat 8, Woche 8, **Wochenende 8**, **Heute 6, Morgen 6** (je min 3) | keine Zusatzregeln; je Reel 30–50 % Louco, Rest Top-Events anderer Anbieter |

**Zielgruppen-Regeln (Carl, 08.12.2026):** Punkte nach Demografie-Recherche (Sozialerhebung DSW; Eventbrite TRNDS 2025, Fourth Spaces, Social Study 2026, Soft Clubbing), **keine Genre-Trennung** zwischen Accounts (keine Genre-Ausschlüsse/-Boni), **keine Uhrzeitgrenzen** wie bei events.frankfurt (nur Wochentage als Zeitraum der Formate), 069millenials ohne Preisgrenze. Punkte sortieren nur noch; Pflicht-Stichwörter nur bei Studi-Monat, Studipartys und Girls Night.

| 069studentlife | Woche 6 (min 4), Wochenende 6 (min 3), **Heute 6, Morgen 6** (min 3), Monat 8 (min 4), Studipartys 6 (min 3) | bis 20 € (Preis muss bekannt sein; Ø 61–65 €/Monat Freizeitbudget laut Sozialerhebung), gratis +6; Uni/Campus/AStA-Stichwörter +8; Mitmach-Formate (Workshop, Quiz, Run Club, Silent Disco, Flohmarkt, Karaoke) +3–4; raus: Dinner/Gala/Ü30+. Monat: nur mit Studi-Stichwort (bis 25 €). Studipartys: Party-Stichwort, Mi–Sa |
| frankfurtforgirls | Woche 6, Wochenende 6, **Heute 6, Morgen 6** (je min 3), Monat 8 (min 5), Girls Night 6 (min 2) | **junge Frauen (≈18–30)**: Ladies Night/Mädelsabend/Frauen-Rabatt +14, Mitmach-Formate (Workshops, Food, Run Club, Vintage/Kleidertausch, Day Party, Silent Disco) +4–6, Brunch/Rooftop/Drag +4, Party-Wörter im Titel +8; raus: Ü30+, Herrenabend, Dinner/Gala, Saalbau. Girls Night: Mi–Sa, eintägig, nur Party/Ladies Night/Karaoke/Rooftop |
| 069millenials | Woche 8 (min 5), Wochenende 7 (min 4), **Heute 6, Morgen 6** (min 3), Monat 8 (min 5), Feierabend 6 (min 3) | keine Preisgrenze; Bonus 90er/2000er/Throwback/Tribute/Revival/Ü30 (Nostalgie-Partys +19 %), Karaoke/Quiz, Afterwork, Early Bird, Tasting, Mitmach-Formate; raus nur Senioren/Ü60 und Saalbau. Feierabend: Mo–Do |

## Stimmen (Gemini TTS, `GEMINI_API_KEY`)

| Account | Stimme | Tempo |
|---|---|---|
| events.frankfurt | Puck | normal |
| 069studentlife | Leda | +10 % (ffmpeg `atempo=1.1`) |
| frankfurtforgirls | Sulafat | normal |
| 069millenials | Laomedeia | normal |

Ton (Carl, 04.12.): locker, nur leichte Kommentare, nichts Zwanghaftes. frankfurtforgirls nicht ständig „Girls/Girlsss“,
CTA „Markier deine Mädels“. 069millenials den Claim „keiner feiert wie millennials“ nicht in Reels/Captions wiederholen (nur Bio),
CTA „Markier deine Freunde“. Steht je Account in `account.json` → `tone`.

Hörproben: Workflow **„Stimmproben“** (`tools/voice_samples.py`, Secret `GEMINI_API_KEY`) → `status/voice_samples/<handle>/`.

Ganzer Text in einem Durchgang erzeugen, per Spracherkennung in Szenen schneiden, Schnittstellen prüfen.
Schwierige Namen in Lautschrift ins Skript („Frankfurt U-A-S“, „Ndanane Perkussion Kollektiv“).

## 069studentlife

- Formate: **Woche** und **Wochenende** auf Studi-Budget (≈ bis 20 €, gratis bevorzugt); **Monat** nur mit echten
  Studi-Events (Uni/AStA/Fachschaft/Campus) und **Studipartys der Woche** nur, wenn Louco genug Partys hat – sonst ausfallen lassen.
- Design „Papercut“: Creme #F7F0E7 mit Korn, Tinte #1C1C1E, Rot #D7261E, Textmarker-Gelb #F4E04D; Unbounded 900/800,
  Manrope 800/700, Permanent Marker. Polaroid-Fotos mit Klebeband, gelber Preis-Sticker, Erpresserbrief-Titel,
  Tage-Streifen (MO–SO bzw. FR SA SO). Sticker aus Carls Bögen (ohne Sachsenhausen-Schild, ohne Markenartikel).
- Generator im Repo: efa/gens/studi (engine.py = Szenen, __init__.py = plan.json → Szenen, Sticker je Event-Art).
  Erste Posts (Woche 7.–13.12., Wochenende 4.–6.12.) liegen in der Content-Zentrale.

## Reel-Designs (Entwürfe 04.12.2026)

Übersicht aller Accounts und Formate: Design-Canvas https://claude.ai/artifact/BL9QPUaDsivRDGBJH5jyfu.
- frankfurtforgirls „Soft Editorial“: Creme #F6EFE6, Mokka #3B2A24, Rosé #F2C6CF, Bordeaux #7A2E3A; Fraunces + DM Sans;
  Bogen-Fotos, Magazin-Kopfzeile, Rund-Siegel „ausgehen in frankfurt“. Vorlage `accounts/frankfurtforgirls/design/entwurf.py`.
- 069millenials „Indie Sleaze“: Schwarz #0B0B0B, Off-White #EDEDE6, Neon-Orange #FF5A1F; Anton, Space Mono, Rock Salt;
  Blitzlicht-Schnappschuss mit Digicam-Datum, „● REC“, Edding-Kritzeleien. Vorlage `accounts/069millenials/design/entwurf.py`.
- 069studentlife: Monat (Monatsname, „NUR STUDI-EVENTS“, ohne Tage-Streifen) und Studipartys („PARTYS“, „DER WOCHE“) als
  studi.py-Specs in `accounts/069studentlife/design/`.
- Reel-Sicherheitszone: Inhalt zwischen y≈220 und ≈1500, rechts 120 px frei; Titelbild im Profilraster 3:4 (y 240–1680).
- Fonts per `npm i @fontsource/<name>`; Frames rendern mit `accounts/render_entwurf.py <ordner>`. Noch statisch, Animation/Stimme folgen.

## Geplante Läufe (Claude, Europe/Berlin)

Jeder Lauf: RUNBOOK „Geplanter Lauf“, legt den Post in `accounts/<handle>/posts/<format>/<start>/` ab und pusht auf main.
Gepostet wird danach automatisch per Workflow „Reels automatisch posten“. Läufe ziehen **main**.

**Arbeitsweise (Carl, 04.12.2026): Änderungen direkt auf `main` committen und pushen – keine Pull Requests, kein manuelles
Mergen.** Absicherung: Workflow **„Selbsttest“** (`.github/workflows/selftest.yml`) läuft bei jeder Code-Änderung auf main
(kompilieren, Konfigurationen laden, Louco-Auswahl + Hook für jeden Account und jedes Format, ohne Bauen/Posten).
Schlägt er fehl, vor dem nächsten geplanten Lauf beheben.

| Tag | Uhrzeit | Lauf |
|---|---|---|
| Mo | 06:17 · 07:13 · 07:37 · 07:53 · 08:07 · 08:31 | events.frankfurt Woche · 069studentlife Woche · 069studentlife Studipartys · frankfurtforgirls Woche · 069millenials Woche · 069millenials Feierabend |
| Mi | 07:19 | frankfurtforgirls Girls Night |
| Do | 06:23 · 07:11 · 07:41 · 08:13 | events.frankfurt Wochenende · 069studentlife Wochenende · frankfurtforgirls Wochenende · 069millenials Wochenende |
| Mo + Do | 09:23 | events.frankfurt Top 5 (Posttag Di bzw. Fr) |
| 27. | 06:41 · 07:17 · 07:43 · 08:19 | Monat: events.frankfurt · 069studentlife · frankfurtforgirls · 069millenials |
| täglich | 06:41 · 12:23 (Winterzeit, UTC 05:41/11:23) | **Heute** · **Morgen** für **alle vier Accounts** (Carl, 08.12.2026) – als GitHub-Workflow „Tages-Reels (alle Accounts)“ (`.github/workflows/daily-reels.yml`, Matrix, je 2 parallel), nicht als Claude-Lauf; Louco + beliebte Events anderer Anbieter aus `extern/<handle>/<datum>.json` (schreibt die geplante Claude-Aufgabe „Tägliche Recherche“ täglich 05:21 nach RUNBOOK „Tägliche Recherche (alle Accounts)“, Auftrag je Zielgruppe per `python3 -m efa.extern --brief`; Fallback im Workflow: Gemini + Google-Suche `tools/extern_research.py` – geht mit dem Gratis-Schlüssel nicht (429); fehlt die Datei → nur Louco), mit automatischer Prüfung `tools/qa_check.py` (Länge, ≥ 3 Events, keine Symbolbilder, Stimme = Skript; sonst kein Post); gepostet wird Heute 5–11 Uhr, Morgen 11–21 Uhr (`tools/autopost.py` → `WINDOWS`) |

## Content-Zentrale (Freigabe-Seite)

Artefakt https://claude.ai/artifact/4y3sGbiAfpqaQ3HEJJsdqY (slug 201ed571-f6c5-4740-8f7e-964193ffb2cf):
Netz der Stationen + Posts je Lauf mit Freigabe-Häkchen. Datenbank `approvals/<run-id>` → `{events: {<event-id>: true|false}}`.

## Offen

0. **GitHub Actions gesperrt seit 18.12.2026** („recent account payments have failed or your spending limit needs to be increased“) – Carl muss unter github.com → Settings → Billing & plans prüfen. Privates Repo: Gratis-Kontingent (Free ≈ 2.000 Min., 500 MB). Sparmaßnahmen 21.12.: Artefakte nur bei Test-Läufen, Link-Seite 3× täglich, Selbsttest bricht ältere Läufe ab.

1. Tokens mit den neuen Rechten neu erzeugen und Secrets aktualisieren, dann Workflow „Instagram-Verbindung prüfen“ starten.
2. Öffentlicher Speicher für Karussell-Bilder (Karussells pausiert) – für Reels nicht nötig.
3. Optional: Freigabe aus der Content-Zentrale vor das automatische Posten schalten (seit 07.12. postet der Workflow ohne Freigabe).
4. Erledigt 07.12.: Alle geplanten Läufe laufen in der Claude-Umgebung „GEMINI_API_KEY“ (env_012KeZdCcFU3NsVrWozptkhT), dort ist der
   Schlüssel gesetzt. GitHub-Secrets sind in Claude-Sitzungen nicht sichtbar; neue geplante Aufgaben immer in dieser Umgebung anlegen
   (nicht in der Cowork-Umgebung – dort fehlt der Schlüssel, Läufe brechen ab).
   Geplante Aufgaben feuern in feste Sitzungen mit Repo als Quelle (Aufgaben mit „neuer Sitzung je Lauf“ bekommen kein Repo):
   events.frankfurt → session_01KNQumzgqfox7MMQCs2gwjJ, 069studentlife/069millenials/frankfurtforgirls →
   session_01KNQumwTpkpeg7xGCvw7fNs („Instagram – geplante Läufe“). Läufe zur selben Zeit laufen dort nacheinander.
5. Webhooks (Kommentare/DMs in Echtzeit) brauchen eine öffentliche Callback-URL – später.
6. Neue Formate vorgeschlagen (01.01.2027), warten auf Carls OK: Anlass-Reels je Zielgruppe, Girls „Konzerte des Monats“, Millennials „Comedy & Podcasts live“, Studi-Monat „alles unter 20 €“, Top 5 je Zielgruppe.

## Link in Bio (GitHub Pages)

https://eventsfrankfurt.github.io/ (Repo `eventsfrankfurt/eventsfrankfurt.github.io`, öffentlich): Startseite mit Kategorien
(Heute, Morgen, Dieses Wochenende, Diese Woche, Diesen Monat – immer sichtbar, nach Datum aus allen aktuellen Reels) und Event-Listen mit Ticket-/Info-Links, gebaut von `tools/linkpage.py` aus
`accounts/events.frankfurt/posts/…`. Workflow **„Link-Seite aktualisieren“** (`.github/workflows/linkpage.yml`) 3× täglich
(03:11, 06:40, 12:40 UTC; seit 21.12.2026 nicht mehr nach jedem Post-Push, spart Actions-Minuten); veröffentlicht nur mit Secret `PAGES_DEPLOY_KEY` (Deploy-Key mit Schreibrecht auf das
Pages-Repo, eingerichtet 07.12.2026). Heute/Morgen/Woche rechnet die Seite im Browser mit dem aktuellen Datum. **Eigene Seite je Account** (Carl, 08.12.2026) in dessen Farben, Schriften und Logo (`tools/linkpage.py` → `THEMES`): https://eventsfrankfurt.github.io/frankfurtforgirls/, …/069studentlife/, …/069millenials/. **Louco-Events verlinken immer auf die Louco-Seite** (Carl, 07.12.2026: Louco hat höchste Priorität, auch wenn Louco weiter zu einem Ticketshop führt – das sind Affiliate-Links); nur Events anderer Anbieter verlinken direkt. **Top-5-Listen** (Carl, 17.12.2026): eigener Bereich „Top-5-Listen“ unter den Kategorien, je Thema die neueste Liste ab ihrem Posttag (`posts/top5/<datum>/spots.json`), Seite `/top5/<thema>/` mit Foto, Rang, Chips, Adresse und Button zur offiziellen Website.
