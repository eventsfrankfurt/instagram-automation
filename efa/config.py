"""Feste Einstellungen für events.frankfurt."""
import pathlib

ASSETS = pathlib.Path(__file__).parent / "assets"

# Quelle
LOUCO_API = "https://api.louco.app/api/v1"
CITY_ID = 8060  # Frankfurt am Main
PLACEHOLDER_MD5 = {"7893f19bc54b8b31d4bc71a3b51df510"}
PLACEHOLDER_URL_PARTS = ("event_default_image",)

# Festes Design
RED, WHITE, CREAM, INK = "#E1251B", "#FFFFFF", "#F4F1EA", "#1C1C1E"
HANDLE = "events.frankfurt"
FORMATS = {
    # Farbe des Formats: Hintergrund, Text, Akzent
    "monat": dict(bg=RED, fg=WHITE, acc=CREAM, label="Monatsübersicht", n=8),
    "woche": dict(bg=CREAM, fg=INK, acc=RED, label="Wochenplan", n=8),
    "wochenende": dict(bg=INK, fg=CREAM, acc=RED, label="Wochenende", n=7),
}

# Keine U18-/Kinder-Events (Regel aus lead-recherche-regeln.md)
EXCLUDE_WORDS = ("kinder", "kids", "kid ", "familie", "family", "schüler", "schueler", "jugend", "ü14", "ü16", "u16",
                 "u18", "package", "dauerkarte", "saisonkarte", "season ticket", "gutschein", "abonnement", " abo ", "abiparty", "abi-party", "abschlussparty", "teenie", "baby", "krabbel", "for kids", "für kinder")

# Symbolbilder, wenn kein echtes Foto der Location vorhanden ist
STOCK = {
    "Konzerte & Festivals": "crowd.jpg",
    "Kultur & Shows": "theater.jpg",
    "Comedy": "comedy.jpg",
    "Party": "party.jpg",
    "Freizeitaktivitäten": "candles.jpg",
    "default": "crowd.jpg",
}

# Stimme (Gemini)
TTS_MODEL = "gemini-2.5-flash-preview-tts"
TTS_FALLBACK_MODELS = ("gemini-3.1-flash-tts-preview", "gemini-3.8-flash-lite-tts")
TTS_VOICE = "Puck"

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
WEEKDAYS_LONG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

# Kleine Bonuspunkte für bekannte Locations und Kategorien der Zielgruppe (22–38)
VENUE_BONUS = {"festhalle": 4, "jahrhunderthalle": 3, "batschkapp": 4, "alte oper": 3, "eissporthalle": 3, "gibson": 4, "zoom": 4,
               "das bett": 4, "nachtleben": 4, "mousonturm": 3, "brotfabrik": 3, "romanfabrik": 2, "tanzhaus west": 4,
               "robert johnson": 4, "king kamehameha": 4, "römerberg": 3, "cityalm": 3, "dreikönigskeller": 2, "elfer": 2}
CATEGORY_BONUS = {"Konzerte & Festivals": 3, "Party": 3, "Comedy": 2, "Comedy-Shows": 2, "Sport": 1}
MAX_MULTI_DAYS = 45   # länger laufende „Events“ (Saisonpakete u. ä.) ausschließen
