"""Einstellungen. Gemeinsame Regeln stehen hier, alles Account-spezifische in accounts/<handle>/account.json.

Jeder Lauf muss zuerst load(<handle>) aufrufen; vorher sind die Account-Werte leer.
"""
import json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = pathlib.Path(__file__).parent / "assets"     # gemeinsam: Schriften, Whoosh, Symbolbilder
ACCOUNTS = ROOT / "accounts"

# Quelle
LOUCO_API = "https://api.louco.app/api/v1"
PLACEHOLDER_MD5 = {"7893f19bc54b8b31d4bc71a3b51df510"}
PLACEHOLDER_URL_PARTS = ("event_default_image",)

# Keine U18-/Kinder-Events, keine Pakete (gilt für alle Accounts)
EXCLUDE_WORDS = ("kinder", "kids", "kid ", "familie", "family", "schüler", "schueler", "jugend", "ü14", "ü16", "u16",
                 "u18", "package", "dauerkarte", "saisonkarte", "season ticket", "gutschein", "abonnement", " abo ", "abiparty", "abi-party", "abschlussparty", "teenie", "baby", "krabbel", "for kids", "für kinder")

EXCLUDE_WORDS += ("spieltagsschal", "fanschal", "premium lounge", "vip-paket", "vip paket", "hospitality", "bastelaktion",
                  "für die ganze familie", "zauberstäbe für hexen")
EXCLUDE_CATEGORIES = {"Kinder", "Familie"}
EXCLUDE_DESC_WORDS = ("für kinder", "schulklassen", "grundschul", "klassenstufe", "kinderhörbuch", "kinderbuchpreis", "familienvorstellung")   # auch in der Beschreibung
EXCLUDE_VENUES = ("bernhard-grzimek-allee 1",)   # Theaterhaus Frankfurt (Kinder- und Jugendtheater)   # Louco-Kategorien, egal ob Haupt- oder Unterkategorie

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

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
WEEKDAYS_LONG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
MAX_MULTI_DAYS = 45   # länger laufende „Events“ (Saisonpakete u. ä.) ausschließen
FORMAT_N = {"monat": 8, "woche": 8, "wochenende": 7, "heute": 6, "morgen": 6, "girlsnight": 3, "feierabend": 5, "studipartys": 5}
FORMAT_LABEL = {"monat": "Monatsübersicht", "woche": "Wochenplan", "wochenende": "Wochenende", "heute": "Heute in Frankfurt", "morgen": "Morgen in Frankfurt",
                "girlsnight": "Girls Night der Woche", "feierabend": "Feierabend-Tipps", "studipartys": "Studipartys der Woche"}

# Account-Werte (von load() gesetzt)
ACCOUNT = ACCOUNT_DIR = ACCOUNT_ASSETS = None
ACCOUNT_CFG = {}
HANDLE = HANDLE_SPOKEN = CITY = CITY_ID = ENV_SUFFIX = None
CITY_MATCH = ()
RED = WHITE = CREAM = INK = None
TTS_VOICE = "Puck"
TTS_TEMPO, TTS_STYLE = 1.0, ""
HASHTAGS, HASHTAGS_FORMAT, PRONOUNCE, VENUE_BONUS, CATEGORY_BONUS = "", {}, {}, {}, {}
FORMATS = {}


def accounts():
    return sorted(p.name for p in ACCOUNTS.iterdir() if (p / "account.json").exists()) if ACCOUNTS.exists() else []


def load(name, need_assets=True):
    """Account laden. Bricht ab, wenn es ihn nicht gibt, damit nie still ein falscher Account benutzt wird."""
    d = ACCOUNTS / (name or "")
    if not name or not (d / "account.json").exists():
        raise SystemExit(f"Unbekannter Account {name!r}. Vorhanden: {', '.join(accounts()) or '–'}")
    a = json.loads((d / "account.json").read_text(encoding="utf8"))
    col = a["colors"]
    g = globals()
    g.update(ACCOUNT=name, ACCOUNT_CFG=a, ACCOUNT_DIR=d, ACCOUNT_ASSETS=d / ".assets",
             HANDLE=a["handle"], HANDLE_SPOKEN=a["handle_spoken"], CITY=a["city"], CITY_ID=a["louco_city_id"],
             CITY_MATCH=tuple(x.lower() for x in a.get("city_match") or [a["city"]]),
             ENV_SUFFIX=a.get("env_suffix") or re.sub(r"[^A-Z0-9]", "_", name.upper()),
             RED=col["primary"], WHITE=col["white"], CREAM=col["cream"], INK=col["ink"],
             TTS_VOICE=a.get("tts_voice", "Puck"), TTS_TEMPO=float(a.get("tts_tempo", 1.0)), TTS_STYLE=a.get("tts_style", ""), HASHTAGS=a["hashtags"], HASHTAGS_FORMAT=a["hashtags_format"],
             PRONOUNCE=a.get("pronounce", {}), VENUE_BONUS=a.get("venue_bonus", {}), CATEGORY_BONUS=a.get("category_bonus", {}))
    g["FORMATS"] = {  # Farbe des Formats: Hintergrund, Text, Akzent
        "monat": dict(bg=RED, fg=WHITE, acc=CREAM, label=FORMAT_LABEL["monat"], n=FORMAT_N["monat"]),
        "woche": dict(bg=CREAM, fg=INK, acc=RED, label=FORMAT_LABEL["woche"], n=FORMAT_N["woche"]),
        "wochenende": dict(bg=INK, fg=CREAM, acc=RED, label=FORMAT_LABEL["wochenende"], n=FORMAT_N["wochenende"]),
        "heute": dict(bg=RED, fg=WHITE, acc=CREAM, label=FORMAT_LABEL["heute"], n=FORMAT_N["heute"]),
        "morgen": dict(bg=INK, fg=CREAM, acc=RED, label=FORMAT_LABEL["morgen"], n=FORMAT_N["morgen"]),
    }
    if need_assets is None:                     # Logo-Datei braucht nur der efa-Generator (events.frankfurt)
        need_assets = a.get("generator", "efa") == "efa"
    if need_assets and not (ACCOUNT_ASSETS / "logo_white.png").exists():
        raise SystemExit(f"Logo für {name} fehlt – zuerst `bash setup.sh` ausführen.")
    return a


def posts_dir(fmt, start):
    """Ablageort der fertigen Posts – immer im Ordner des Accounts."""
    return ACCOUNT_DIR / "posts" / fmt / str(start)


def check_plan(p):
    """Verhindert, dass ein Plan eines anderen Accounts weiterverarbeitet wird."""
    if p.get("account") != ACCOUNT:
        raise SystemExit(f"plan.json gehört zu Account {p.get('account')!r}, geladen ist {ACCOUNT!r}. Abbruch.")
