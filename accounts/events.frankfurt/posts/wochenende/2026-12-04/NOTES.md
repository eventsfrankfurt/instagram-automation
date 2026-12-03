# events.frankfurt · wochenende · 4.–6.12.2026

Erzeugt im geplanten Lauf am 3.12.2026 (ohne Slack). Nicht auf Instagram veröffentlicht.

## Events (Reihenfolge wie im Karussell)

1. Weihnachtsmarkt Römerberg – Fr–So, Römerberg, Eintritt frei – https://louco.app/events/frankfurt-christmas-market-romerberg-evnt_nugn7y9oaa (evnt_nugn7y9oaa, Louco-Titel „Frankfurt Christmas Market Römerberg“)
2. Löwen Frankfurt vs. Kölner Haie – Fr 4.12., 19:30, Eissporthalle – https://louco.app/events/lowen-frankfurt-kolner-haie-evnt_b0exp6504w
3. Tim Scherer Trio (Jazz) – Fr 4.12., 20:00, Romanfabrik, ab 6 € – https://louco.app/events/tim-scherer-trio-jazz-evnt_ggrsi8c6ef
4. FSV Frankfurt vs. 1. FSV Mainz 05 II – Sa 5.12., 14:00, BBBank Arena, ab 12 € – https://louco.app/events/fsv-frankfurt-1-fsv-mainz-05-ii-evnt_b1xyz0o3g2
5. Malte Anders: Generation Arschgeweih – Sa 5.12., 20:00, Theater Die Schmiere, ab 19,50 € – https://louco.app/events/malte-anders-generation-arschgeweih-fruher-war-mehr-lavalampe-evnt_b5rbmgbhuw
6. MUST SEE #2: Fancy – One Last Time – So 6.12., 18:00, Das Bett, ab 52,50 € – https://louco.app/events/fancy-one-last-time-evnt_mkktkmwh3d
7. MUST SEE #1: Jam El Mar's Birthday Bash – Fr 4.12., 23:00, Nachtleben, ab 16 € – https://louco.app/events/jam-el-mars-birthday-bash-evnt_s83q0jf4co

Genaue Louco-Links stehen in `plan.json` (`share_url`).

## Änderungen an der automatischen Auswahl

- CHOKED BY GUM + SKAALLÜREN (Elfer) → **Weihnachtsmarkt Römerberg**: höchster Score (29), war nur wegen des Kategorie-Limits
  („Aktivitäten (Indoor & Outdoor)“ ist in Louco eine Sammelkategorie) rausgefallen. Titel eingedeutscht.
- Rajkumari – Nayab Midha (Jahrhunderthalle, Fr) → **Malte Anders** (Sa): die Auto-Auswahl hatte 5 von 7 Events am Freitag.
- Must See: Fancy (Abschiedstour) + Jam El Mar statt Weihnachtsmarkt + Jam El Mar.

## Recherche / Abweichungen

- FSV: Louco-Ort „Richard-Herrmann-Platz 1“ = Stadion am Bornheimer Hang, seit Saison 2026/27 **BBBank Arena** (fsv-frankfurt.de, Ticket-URL) → korrigiert.
  Anstoß 14 Uhr nur aus Louco.
- Weihnachtsmarkt: Louco-Start 26.11., Beschreibung/Presse 23.11.–22.12.2026; Mo–Sa 10–21, So 11–21 Uhr. Für das Wochenende ohne Belang.
- Fancy: 18 Uhr, ab 52,50 € bestätigt (Prinz, regioactive, JamBase, Songkick). Einlass nicht veröffentlicht.
- Löwen: 4.12., 19:30 bestätigt (regioactive).
- Jam El Mar: Datum/Ort bestätigt (mvp.de); Uhrzeit/Preis nur Louco.
- Tim Scherer Trio, Malte Anders: nur Louco-Angaben (Ticketshop reservix.de im Sitzungsnetz gesperrt).

## Bilder

- Alle Events: Louco-Location-Fotos (Credit „Location: …“), keine Künstlerfotos. Das-Bett-Foto zeigt eine Bühne mit nicht erkennbaren Personen (nicht Fancy).
- FSV: kein Location-Foto in Louco → Symbolbild Unsplash (Konzertpublikum, gekennzeichnet). Besseres Stadionbild wäre gut.
- Keine neuen Bilder heruntergeladen (Websites der Veranstalter nicht abrufbar).

## Prüfungen

- **Stimme:** Gemini TTS (gemini-2.5-flash-preview-tts), ein Durchgang, 44 s.
- **Schnitt:** Whisper-Modell konnte nicht geladen werden (Host us.aws.cdn.hf.co gesperrt). Ersatz: Schnitt an Sprechpausen,
  Transkription der Stücke mit Gemini (gemini-3.5-flash-lite), Zuordnung per Textabgleich; Zeile 8/9 von Hand korrigiert.
- **voice_check:** alle 9 Zeilen vollständig und in der richtigen Szene. Erkennungsfehler nur in der Transkription
  („Rühmaberg“, „Malta anders“, „Nachleben“, „Folk Events“); Zeile 6 in Teilstücken gegengeprüft
  („Generation Arschgeweih, Theater Die Schmiere“ gesprochen). „B B Bank Arena“ wird als „BB Bank Arena“ gesprochen.
- **Thumbnails / Karussell:** 9 Slides + 2 Thumbnails geprüft, Texte vollständig, keine Überläufe.
- **Reel:** 1080×1920, 47,9 s; Standbilder bei 3/14/30/37/42 s geprüft (Intro verpixelt mit 2× Must See, Szenen 02/05, #2 Fancy, #1 Jam El Mar).
