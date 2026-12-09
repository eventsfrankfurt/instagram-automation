# Übergabe an eine neue Claude-Code-Sitzung (Stand 09.12.2026, ca. 12 Uhr)

Für Claude: Diese Datei listet, was im Repo schon da ist, was du prüfen musst und was noch offen ist.
Lies zuerst `CLAUDE.md` (Regeln und Einrichtung) und `RUNBOOK.md` (Abläufe). Was dort steht, gilt. Hier steht nur die Übergabe.
Arbeite die Prüfliste von oben nach unten ab und melde Carl danach kurz: was da ist, was fehlt, was du von ihm brauchst.

---

## 1. Prüfliste

### 1.1 Repo
- [ ] `git checkout main && git pull --rebase origin main`
- [ ] `main` enthält mindestens Commit `06cbf1a` „Reel-Cover: Farbband unten …“ (`git log --oneline | grep 06cbf1a`).
- [ ] `git status` ist sauber. Das Arbeitsverzeichnis `out/` ist absichtlich nicht im Repo.

### 1.2 Umgebung
- [ ] `bash setup.sh` läuft durch: Python-Pakete, Playwright/Chromium, ffmpeg, Schriften per `python3 -m efa.bootstrap_assets`.
- [ ] Die Schriften für die neuen Cover und Link-Seiten sind vorhanden:
  - in `efa/assets/fonts/`: `archivo-black-latin-400-normal`, `space-grotesk-latin-700-normal`, `fraunces-latin-600-italic`, `dm-sans-latin-700-normal`, `anton-latin-400-normal`, `space-mono-latin-700-normal` (jeweils `.woff2`)
  - in `efa/gens/studi/fonts/`: `unbounded-latin-900-normal`, `manrope-latin-800-normal`
- [ ] `GEMINI_API_KEY` ist gesetzt (`echo ${GEMINI_API_KEY:+ja}`). Ohne Schlüssel gibt es keine Stimme. Dann nur `--silent` zum Testen und nie ablegen.
      Die Sitzung sollte in der Claude-Umgebung „GEMINI_API_KEY“ laufen (siehe CLAUDE.md, Offen 4).
- [ ] `gh` ist angemeldet: `gh api repos/eventsfrankfurt/instagram-automation -q .full_name`.
- [ ] Instagram-Tokens sind hier **nicht** nötig: gepostet wird nur über GitHub Actions (Secrets `IG_TOKEN_*`). Tokens nie ausgeben.

### 1.3 Funktioniert der Code?
- [ ] Selbsttest wie auf GitHub: `gh api "repos/eventsfrankfurt/instagram-automation/actions/workflows/selftest.yml/runs?per_page=1" -q '.workflow_runs[0].conclusion'` liefert `success`.
- [ ] Auswahl stichprobenartig prüfen: `python3 -m efa.auswahl --account frankfurtforgirls --format heute --date <heute>`
- [ ] Recherche-Auftrag erzeugen: `python3 -m efa.extern --brief --account 069studentlife --format morgen --date <heute>`
- [ ] Cover-Test ohne Stimme: `python3 -m efa.run plan|enrich|render --account events.frankfurt --format heute --silent` (die drei Schritte nacheinander), dann `out/events.frankfurt/heute/thumb_reel.png` ansehen.
      Erwartet: Foto oben, Farbband unten, großes „HEUTE / IN FRANKFURT“, kein @ und kein „Reel“-Schild.

### 1.4 GitHub-Workflows (alle in `.github/workflows/`)
- [ ] „Tages-Reels (alle Accounts)“ `daily-reels.yml`: Matrix über alle vier Accounts, Heute 05:41 UTC, Morgen 11:23 UTC.
      Achtung: Ein zweiter manueller Start mit demselben Format bricht einen noch wartenden ersten ab (gemeinsame `concurrency`-Gruppe).
      Mehrere Accounts nacheinander erst starten, wenn der vorige läuft, oder `account` leer lassen.
- [ ] „Reels automatisch posten“ `autopost.yml` (versucht den Upload bis zu 3×), „Link-Seite aktualisieren“ `linkpage.yml` (baut alle vier Seiten), „Selbsttest“ `selftest.yml`.
- [ ] Die letzten Läufe von `daily-reels.yml` und `autopost.yml` ansehen: Sind die Reels von heute gepostet? Im Post-Ordner steht dann `posted.json`.

### 1.5 Geplante Aufgaben (Claude)
Mit `list_triggers` prüfen. Anweisungen lassen sich **nur aus der Sitzung ändern, in die die Aufgabe postet**:
- Recherche und events.frankfurt: `session_01KNQumzgqfox7MMQCs2gwjJ`
- frankfurtforgirls, 069studentlife, 069millenials: `session_01KNQumwTpkpeg7xGCvw7fNs` („Instagram – geplante Läufe“)

- [ ] **Recherche-Aufgabe** `trig_01BZHQy1hZJ5r35GUB3RfNX1` (täglich 05:21 Berlin): Die Anweisung muss **alle vier Accounts** abdecken und auf RUNBOOK
      „Tägliche Recherche (alle Accounts, Tages-Reels)“ verweisen. Stand 08.12.: deckt nur events.frankfurt ab. **Offen**, Text siehe 2.2.
- [ ] **frankfurtforgirls – Woche** (montags 07:53 Berlin) existiert. Stand 09.12.: **fehlt noch**, Text siehe 2.3.
- [ ] Die übrigen Account-Aufgaben enthalten den Satz zum Quellen-Mix (30–50 % Louco). Am 08.12. geprüft: ja.

### 1.6 Artefakte (gehören Carls Konto, nicht einer Sitzung)
- [ ] Design-Canvas „Reel-Designs – alle Accounts“: https://claude.ai/artifact/BL9QPUaDsivRDGBJH5jyfu (slug `53a7b268-7102-48cb-9362-8c4e837453c0`), Artboard „Reel-Cover neu“ mit acht Mustern.
- [ ] Content-Zentrale: https://claude.ai/artifact/4y3sGbiAfpqaQ3HEJJsdqY (slug `201ed571-f6c5-4740-8f7e-964193ffb2cf`).

### 1.7 Link-in-Bio-Seiten (GitHub Pages) liefern alle 200
- [ ] https://eventsfrankfurt.github.io/ · /frankfurtforgirls/ · /069studentlife/ · /069millenials/

---

## 2. Offene Aufgaben

### 2.1 Neuer Song (Carl, 09.12.2026)
- Song: „Upbeat Event Travel“ von Infraction (No Copyright Music), https://www.youtube.com/watch?v=SrY7LBvrY4g
- **Die mp3 fehlt noch.** Carl lädt sie hoch. Aus YouTube nicht herunterladen.
- Lizenz prüfen: Verlangt Infraction eine Nennung in der Caption? Dann automatisch an die Caption anhängen.
- Einbauen: Datei nach `assets_music/`, in `accounts/events.frankfurt/account.json` → `"music": {"file": "assets_music/<datei>.mp3", "volume": 0.38, "drop": 10.0}`.
  Bedeutung: Sekunde 0:10 im Song fällt auf das erste Event, davor läuft der Song als Intro (`efa/gens/common.add_music`).
- Bisher hängt Musik nur am efa-Generator (`efa/run.py`, vor `ig_export`). Für die anderen Accounts erst nach Carls OK einbauen.
- Danach **ein Beispiel-Reel** (Heute, events.frankfurt) mit Stimme bauen, z. B. Workflow „Reel bauen“ oder „Tages-Reels“ mit `post=false`, und Carl schicken, bevor es live geht.

### 2.2 Recherche-Aufgabe umstellen (in `session_01KNQumzgqfox7MMQCs2gwjJ`)
Neue Anweisung:
```
Tägliche Recherche für die Tages-Reels aller vier Accounts (events.frankfurt, frankfurtforgirls, 069studentlife, 069millenials). Im Repo eventsfrankfurt/instagram-automation `git checkout main && git pull --rebase origin main`, dann RUNBOOK.md Abschnitt „Tägliche Recherche (alle Accounts, Tages-Reels)“ exakt befolgen: je Account für HEUTE und MORGEN den Auftrag mit `python3 -m efa.extern --brief --account <handle> --format heute|morgen --date <heute>` holen, nach der Zielgruppe recherchieren, prüfen und nach extern/<handle>/<datum>.json schreiben. Nur extern/ committen und auf main pushen; nichts bauen, nichts posten. Am Ende kurz zusammenfassen.
```
Solange das fehlt, bekommen die drei anderen Accounts nur Louco-Events. Die Tages-Reels von 069studentlife fallen dann oft aus.

### 2.3 Wochen-Aufgabe für frankfurtforgirls anlegen (in `session_01KNQumwTpkpeg7xGCvw7fNs`)
Die Aufgabe „frankfurtforgirls – Wochenende (Donnerstag)“ kopieren, auf `CRON_TZ=Europe/Berlin 53 7 * * 1` stellen und im Text `wochenende` überall durch `woche` ersetzen
(„laufende Woche Mo–So“). Danach in CLAUDE.md beim Montag „(Aufgabe noch anzulegen)“ streichen.

### 2.4 Kleinere Punkte (wenn Carl will)
- Cover: Plakate und Logos (z. B. Vereinswappen) beim Cover-Foto überspringen und echte Fotos bevorzugen (`efa/cover.py` → `pick_photo`). Carl hat es angeboten bekommen, aber noch nicht entschieden.
- Link-Seiten liegen alle unter `eventsfrankfurt.github.io`. Für unabhängig wirkende Accounts wären eigene Domains nötig.
- Gemini-Kontingent beobachten: jetzt bis zu 8 Tages-Reels pro Tag plus Wochenformate.

---

## 3. Was in diesem Chat entschieden wurde (steht auch in CLAUDE.md)
- 08.12. Zielgruppen-Filter nach Demografie-Recherche: keine Genre-Trennung, keine Uhrzeitgrenzen, 069millenials ohne Preisgrenze.
- 08.12. Alle Accounts haben die Formate Heute, Morgen, Woche, Wochenende und Monat. Die Sonderformate (Girls Night, Studipartys, Feierabend) bleiben.
- 08.12. Recherche je Zielgruppe: `account.json` → `research` und `python3 -m efa.extern --brief`.
- 08.12. Eigene Link-in-Bio-Seite je Account (`tools/linkpage.py` → `THEMES`).
- 08.12. Justice-Song entfernt. 09.12. neuer Song soll kommen (2.1).
- 09.12. Reel-Cover: Foto oben, schmales Farbband unten, große Schrift, ohne @ und „Reel“-Schild, Farben je Format, **nie dasselbe Foto zweimal** (`efa/cover.py`).
- Behobene Fehler vom 08.12.:
  - `spoken` doppelt in `select.normalize`
  - `archive` ohne Karussell-Caption
  - `git add extern/<handle>` nur, wenn der Ordner existiert
  - Louco-API wiederholt bei 429/5xx
  - autopost wiederholt bei „container is not in the status to upload“

## 4. Was nur im alten Chat lag und hier fehlt
- Hochgeladene Dateien:
  - Screenshots: nicht nötig.
  - Justice-mp3: absichtlich entfernt.
  - `Sound_Bibliothek.zip`: die 16 genutzten Effekte sind schon in `efa/assets_sfx/`, den Rest bei Bedarf neu hochladen lassen.
- Testausgaben in `out/`: Wegwerf-Zwischenstände, nicht nötig.
- Die Verbindung zu Carls Rechner (Browser in der Desktop-App), z. B. für Meta-Logins: in der neuen Sitzung bei Bedarf neu verbinden.
