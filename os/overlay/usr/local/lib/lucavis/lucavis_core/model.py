"""Feste Werte und Pruefungen fuer Lucavis.

Diese Datei ist die einzige Stelle, die Versionen, Themes, Sprachen und
Standardprogramme kennt. Sie importiert kein GTK, damit die Entscheidungen
ohne Bildschirm testbar bleiben.
"""

from __future__ import annotations

from dataclasses import dataclass

APP_VERSION = "1.4"
RUHE_VERSION = "1.0"
PRUEFBERICHT_VERSION = "1.0"
MEDIEN_VERSION = "1.0"
TAGESPLAN_VERSION = "1.0"
SUCHE_VERSION = "1.0"
SCHNELL_VERSION = "1.2"
AKTUALISIERUNG_VERSION = "1.0"
ZETTEL_VERSION = "1.0"
FOKUS_VERSION = "1.0"
KLANGRAUM_VERSION = "1.0"
EVE_VERSION = "10.0"
SITZUNG_VERSION = "11.0"
ABLAGE_VERSION = "12.0"
BILDERRAHMEN_VERSION = "13.0"
EVE_EINRICHTEN_VERSION = "1.0"
ZWISCHENABLAGE_VERSION = "1.0"
KREATIV_VERSION = "1.0"
EVE_MODELL = "llama3.1:8b"
EVE_ENDPOINT = "http://localhost:11434"
LIVE_USERNAME = "lucavis"
LUCAVIS_VERSION = "1.0"
# Runde des Bau-Sets (nicht die Lucavis-Version). Der Bericht liest sie hier.
LUCAVIS_RUNDE = 28
LUCAVIS_CODENAME = "Lucavis"
BUILD_ID = "2026-12-09"

NAME_FALLBACK = "Gast"
NAME_MAX_LENGTH = 40

QUEST_NAME = "Quest"
# Offizielle Adresse der Web-App (quest.app/de/download, geprueft am 9.12.2026).
QUEST_URL_DEFAULT = "https://web.quest.app/?lang=de"
QUEST_URL_ENV = "LUCAVIS_QUEST_URL"

# Offizielle Wege zum Linux-Paket. Alle am 9.12.2026 abgerufen und geprueft.
QUEST_DEB_URL = "https://quest.app/api/download?platform=linux&format=deb&lang=de"
QUEST_ARCHIVE_URL = "https://packages.quest.app/linux/"
QUEST_APT_SOURCES_URL = "https://packages.quest.app/linux/install/quest.sources"
QUEST_REPO_KEY_URL = "https://packages.quest.app/linux/keys/quest.asc"
QUEST_KEY_FINGERPRINT = "608169BD011970FB902E2DEC0593D4AF3D1AC96E"
QUEST_PACKAGE = "quest"
QUEST_NATIVE_BIN = "quest"
QUEST_NATIVE_PATHS: tuple[str, ...] = ("/usr/bin/quest", "/opt/Quest/quest")
QUEST_NATIVE_DESKTOP = "me.steenfatt.quest.desktop"
QUEST_PAYLOAD_DIR = "/usr/local/share/lucavis/pakete"
QUEST_INSTALL_SCRIPT = "quest-installieren.sh"
QUEST_LOGIN_HINT = (
    "Quest ist eine Web-App. Fuer Quest ist eine Anmeldung noetig. "
    "Ohne Linux-Paket laeuft Quest in einem Browserfenster (Web-App), "
    "mit installiertem Paket im eigenen Quest-Fenster."
)

PROFILES: tuple[tuple[str, str], ...] = (
    ("arbeit", "Arbeitsplatz"),
    ("feierabend", "Feierabend"),
)
PROFILE_KEYS: tuple[str, ...] = tuple(key for key, _ in PROFILES)
PROFILE_LABELS: dict[str, str] = dict(PROFILES)
PROFILE_DEFAULT = "feierabend"
ARBEIT_HELLIGKEIT = 1.0
FEIERABEND_HELLIGKEIT = 0.8


@dataclass(frozen=True)
class Theme:
    key: str
    label: str
    gtk_theme: str
    icon_theme: str
    variant: str


THEMES: tuple[Theme, ...] = (
    Theme("lucavis-dunkel", "Lucavis Dunkel", "Lucavis-Dunkel", "Lucavis", "dark"),
    Theme("lucavis-hell", "Lucavis Hell", "Lucavis-Hell", "Lucavis", "light"),
)
THEME_KEYS: tuple[str, ...] = tuple(t.key for t in THEMES)
DEFAULT_THEME = "lucavis-dunkel"

LANGUAGES: tuple[tuple[str, str], ...] = (("de", "Deutsch"), ("en", "English"))
LANGUAGE_CODES: tuple[str, ...] = tuple(code for code, _ in LANGUAGES)
DEFAULT_LANGUAGE = "de"

BROWSERS: tuple[tuple[str, str], ...] = (
    ("lucavis", "Lucavis Browser"),
    ("firefox", "Firefox (Platzhalter)"),
)
BROWSER_KEYS: tuple[str, ...] = tuple(key for key, _ in BROWSERS)
DEFAULT_BROWSER = "lucavis"

BROWSER_DESKTOP: dict[str, str] = {
    "lucavis": "lucavis-browser.desktop",
    "firefox": "firefox-esr.desktop",
}

MIME_TYPES: tuple[str, ...] = (
    "x-scheme-handler/http",
    "x-scheme-handler/https",
    "text/html",
)

SITZUNG_HINWEIS = (    "Lucavis merkt sich beim Abmelden die offenen Fenster und oeffnet sie beim "
    "naechsten Anmelden wieder, je nach Profil. Nach einem Absturz fragt es "
    "erst, bevor es etwas oeffnet."
)

ABLAGE_HINWEIS = (
    "Die Ablage ist ein kurzer Zwischenstop fuer Dateien und Text. "
    "Sie liegt nur im Fenster: nach dem Abmelden ist sie leer."
)

BILDERRAHMEN_HINWEIS = (
    "Der Bilderrahmen zeigt eigene Fotos nach einer Ruhezeit. Er liest nur: "
    "kein Netz, keine Cloud, keine Aenderung an den Bildern. Jede Eingabe "
    "beendet ihn."
)

EVE_HINWEIS = (
    "EVE laeuft auf diesem Rechner. Standard ist Ollama mit llama3.1:8b. "
    "Ohne erreichbares Modell sagt EVE klar, was fehlt."
)

FOKUS_HINWEIS = (
    "Der Fokus-Modus schaltet Benachrichtigungen, Ton, Bildschirmschoner und "
    "Dock ab. Beim Beenden kommt alles genau so zurueck, wie es war."
)
KLANGRAUM_HINWEIS = (    "Sechs ruhige Spuren, im Programm erzeugt. Kein Netz, keine Dateien. "
    "Der Einschlaf-Timer blendet den Klang sanft aus."
)

RUHE_HINWEIS = (
    "Der Timer blendet am Ende das Fenster und den Bildschirm sanft aus. "
    "Drei Umgebungsklaenge kommen aus dem Programm selbst: kein Netzwerk."
)

QUEST_DESKTOP_ID = "lucavis-quest.desktop"
RUHE_DESKTOP_ID = "lucavis-ruhe-ecke.desktop"
MEDIEN_DESKTOP_ID = "lucavis-medien-ecke.desktop"
TAGESPLAN_DESKTOP_ID = "lucavis-tagesplan.desktop"
SUCHE_DESKTOP_ID = "lucavis-suche.desktop"
AKTUALISIERUNG_DESKTOP_ID = "lucavis-aktualisieren.desktop"
ZETTEL_DESKTOP_ID = "lucavis-zettel.desktop"
FOKUS_DESKTOP_ID = "lucavis-fokus.desktop"
KLANGRAUM_DESKTOP_ID = "lucavis-klangraum.desktop"
EVE_DESKTOP_ID = "lucavis-eve.desktop"
SITZUNG_DESKTOP_ID = "lucavis-sitzung.desktop"
ABLAGE_DESKTOP_ID = "lucavis-ablage.desktop"
BILDERRAHMEN_DESKTOP_ID = "lucavis-bilderrahmen.desktop"
ZWISCHENABLAGE_DESKTOP_ID = "lucavis-zwischenablage.desktop"
KREATIV_DESKTOP_ID = "lucavis-kreativ.desktop"
PRUEFBERICHT_DESKTOP_ID = "lucavis-pruefbericht.desktop"
EINSTELLUNGEN_DESKTOP_ID = "lucavis-einstellungen.desktop"
ERSTSTART_DESKTOP_ID = "lucavis-erststart.desktop"


def theme(key: str) -> Theme:
    """Theme-Objekt zu einem Schluessel. Unbekannt gibt das Standard-Theme."""
    for eintrag in THEMES:
        if eintrag.key == key:
            return eintrag
    return THEMES[0]


def theme_label(key: str) -> str:
    return theme(key).label


def browser_desktop(key: str) -> str:
    return BROWSER_DESKTOP.get(key, BROWSER_DESKTOP[DEFAULT_BROWSER])


def language_label(code: str) -> str:
    for schluessel, label in LANGUAGES:
        if schluessel == code:
            return label
    return LANGUAGES[0][1]


def normalize_name(raw: object) -> str:
    """Namen putzen: Leerraum zusammenfassen, Steuerzeichen entfernen, begrenzen."""
    if raw is None:
        return NAME_FALLBACK
    text = " ".join(str(raw).split())
    text = "".join(zeichen for zeichen in text if zeichen.isprintable())
    text = text.strip()
    if not text:
        return NAME_FALLBACK
    kurz = text[:NAME_MAX_LENGTH].strip()
    return kurz or NAME_FALLBACK


def normalize_language(raw: object) -> str | None:
    """Sprachcode oder None, wenn der Code unbekannt ist."""
    if isinstance(raw, str):
        code = raw.strip().lower()
        if code in LANGUAGE_CODES:
            return code
    return None


def normalize_theme(raw: object) -> str | None:
    if isinstance(raw, str):
        schluessel = raw.strip().lower()
        if schluessel in THEME_KEYS:
            return schluessel
    return None


def normalize_browser(raw: object) -> str | None:
    if isinstance(raw, str):
        schluessel = raw.strip().lower()
        if schluessel in BROWSER_KEYS:
            return schluessel
    return None


def normalize_url(raw: object, fallback: str = QUEST_URL_DEFAULT) -> str:
    """Nur http und https sind erlaubt. Alles andere gibt den Standardwert."""
    if isinstance(raw, str):
        url = raw.strip()
        if url.startswith(("http://", "https://")) and len(url) > len("https://"):
            return url
    return fallback


def normalize_bool(raw: object) -> bool | None:
    """Bool aus echtem Bool, Zahl oder Text. None heisst: nicht verstanden."""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int) and raw in (0, 1):
        return bool(raw)
    if isinstance(raw, str):
        wert = raw.strip().lower()
        if wert in ("an", "ein", "true", "ja", "yes", "1", "on"):
            return True
        if wert in ("aus", "false", "nein", "no", "0", "off"):
            return False
    return None


def version_line() -> str:
    return f"Lucavis {LUCAVIS_VERSION} ({LUCAVIS_CODENAME}), Einstellungen {APP_VERSION}, Build {BUILD_ID}"
