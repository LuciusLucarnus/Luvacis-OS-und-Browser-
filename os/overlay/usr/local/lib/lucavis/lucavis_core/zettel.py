"""Notizzettel: kleine Zettel, die auf dem Bildschirm bleiben. Kein GTK.

Das Brett liegt lokal in ``~/.local/state/lucavis/zettel.json``. Jeder Zettel
hat Text, Position, Groesse, Farbe und die Marke „angeheftet“ (immer im
Vordergrund). Das Fenster liegt in ``lucavis_ui.zettel``.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping

STATE_RELPATH = ".local/state/lucavis/zettel.json"
STATE_ENV = "LUCAVIS_ZETTEL"
STATE_VERSION = 1

MAX_ZETTEL = 40
MAX_TEXT = 4000
MIN_BREITE = 180
MIN_HOEHE = 120
MAX_BREITE = 1000
MAX_HOEHE = 800
STANDARD_BREITE = 260
STANDARD_HOEHE = 200
STANDARD_X = 120
STANDARD_Y = 120
ABSTAND = 26

FARBEN: tuple[tuple[str, str, str], ...] = (
    ("gelb", "Gelb", "#fff3a3"),
    ("blau", "Blau", "#cfe8ff"),
    ("gruen", "Gruen", "#d6f5d6"),
    ("rosa", "Rosa", "#ffd9e8"),
    ("weiss", "Weiss", "#ffffff"),
)
FARBE_KEYS: tuple[str, ...] = tuple(key for key, _, _ in FARBEN)
FARBE_STANDARD = "gelb"
FARBE_LABELS: dict[str, str] = {key: label for key, label, _ in FARBEN}
FARBE_WERTE: dict[str, str] = {key: wert for key, _, wert in FARBEN}

AUTOSTART_RELPATH = ".config/autostart/lucavis-zettel.desktop"
ANFRAGE_RELPATH = ".local/state/lucavis/zettel-anzeigen"
NEU_TOKEN = "neu"
KURZBEFEHL_PRAEFIX = "/commands/custom/<Primary><Alt>"
KURZBEFEHL_MAX = 9

AUTOSTART_INHALT = """[Desktop Entry]
Type=Application
Name=Notizzettel
Comment=Kleine Zettel auf dem Bildschirm. Nur lokal.
Exec=lucavis-zettel --autostart
Icon=lucavis-zettel
Terminal=false
X-GNOME-Autostart-enabled=true
"""


@dataclass(frozen=True)
class Zettel:
    id: str
    text: str = ""
    x: int = STANDARD_X
    y: int = STANDARD_Y
    breite: int = STANDARD_BREITE
    hoehe: int = STANDARD_HOEHE
    farbe: str = FARBE_STANDARD
    angeheftet: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "text": self.text,
            "x": self.x,
            "y": self.y,
            "breite": self.breite,
            "hoehe": self.hoehe,
            "farbe": self.farbe,
            "angeheftet": self.angeheftet,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Zettel | None":
        if not isinstance(data, dict):
            return None
        kennung = data.get("id")
        if not isinstance(kennung, str) or not kennung.strip():
            return None
        return cls(
            id=kennung.strip(),
            text=text_putzen(data.get("text")),
            x=zahl(data.get("x"), STANDARD_X, 0, 20000),
            y=zahl(data.get("y"), STANDARD_Y, 0, 20000),
            breite=zahl(data.get("breite"), STANDARD_BREITE, MIN_BREITE, MAX_BREITE),
            hoehe=zahl(data.get("hoehe"), STANDARD_HOEHE, MIN_HOEHE, MAX_HOEHE),
            farbe=data.get("farbe") if data.get("farbe") in FARBE_KEYS else FARBE_STANDARD,
            angeheftet=bool(data.get("angeheftet")) if isinstance(data.get("angeheftet"), bool) else False,
        )


@dataclass(frozen=True)
class Brett:
    version: int = STATE_VERSION
    naechste_nummer: int = 1
    zettel: tuple[Zettel, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "naechste_nummer": self.naechste_nummer,
            "zettel": [zettel.to_dict() for zettel in self.zettel],
        }

    @classmethod
    def from_dict(cls, data: object) -> "Brett":
        if not isinstance(data, dict):
            return cls()
        roh = data.get("zettel")
        if not isinstance(roh, list):
            return cls()
        gesehen: dict[str, Zettel] = {}
        for eintrag in roh:
            zettel = Zettel.from_dict(eintrag)
            if zettel is not None and zettel.id not in gesehen:
                gesehen[zettel.id] = zettel
        nummer = data.get("naechste_nummer")
        naechste = nummer if isinstance(nummer, int) and nummer > 0 else 1
        brett = cls(naechste_nummer=naechste, zettel=tuple(gesehen.values()))
        return replace(brett, naechste_nummer=max(brett.naechste_nummer, hoechste_nummer(brett) + 1))


def zahl(wert: object, standard: int, unten: int, oben: int) -> int:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return standard
    return max(unten, min(int(wert), oben))


def text_putzen(raw: object) -> str:
    if raw is None:
        return ""
    text = str(raw).replace("\r\n", "\n").replace("\r", "\n")
    return text[:MAX_TEXT]


def hoechste_nummer(brett: Brett) -> int:
    hoechste = 0
    for zettel in brett.zettel:
        if zettel.id.startswith("z") and zettel.id[1:].isdigit():
            hoechste = max(hoechste, int(zettel.id[1:]))
    return hoechste


def holen(brett: Brett, kennung: str) -> Zettel | None:
    for zettel in brett.zettel:
        if zettel.id == kennung:
            return zettel
    return None


def _ersetzen(brett: Brett, neu: Zettel) -> Brett:
    zettel = tuple(neu if alt.id == neu.id else alt for alt in brett.zettel)
    return replace(brett, zettel=zettel)


def anlegen(
    brett: Brett,
    x: int | None = None,
    y: int | None = None,
    text: str = "",
) -> tuple[Brett, Zettel | None, str]:
    """Neuer Zettel. Bei 40 Zetteln kommt keiner dazu."""
    if len(brett.zettel) >= MAX_ZETTEL:
        return brett, None, f"Mehr als {MAX_ZETTEL} Zettel gehen nicht. Loesche zuerst einen."
    nummer = max(brett.naechste_nummer, hoechste_nummer(brett) + 1)
    versatz = (nummer - 1) % 8 * ABSTAND
    neu = Zettel(
        id=f"z{nummer}",
        text=text_putzen(text),
        x=zahl(x, STANDARD_X + versatz, 0, 20000),
        y=zahl(y, STANDARD_Y + versatz, 0, 20000),
    )
    return (
        replace(brett, naechste_nummer=nummer + 1, zettel=brett.zettel + (neu,)),
        neu,
        f"Zettel {nummer} angelegt.",
    )


def text_setzen(brett: Brett, kennung: str, text: object) -> tuple[Brett, str]:
    zettel = holen(brett, kennung)
    if zettel is None:
        return brett, "Diesen Zettel gibt es nicht."
    geputzt = text_putzen(text)
    if geputzt == zettel.text:
        return brett, "Der Text ist unveraendert."
    return _ersetzen(brett, replace(zettel, text=geputzt)), "Text gespeichert."


def bewegen(brett: Brett, kennung: str, x: object, y: object) -> tuple[Brett, str]:
    zettel = holen(brett, kennung)
    if zettel is None:
        return brett, "Diesen Zettel gibt es nicht."
    neu_x = zahl(x, zettel.x, 0, 20000)
    neu_y = zahl(y, zettel.y, 0, 20000)
    if (neu_x, neu_y) == (zettel.x, zettel.y):
        return brett, "Die Position ist unveraendert."
    return (
        _ersetzen(brett, replace(zettel, x=neu_x, y=neu_y)),
        f"Zettel verschoben auf {neu_x}, {neu_y}.",
    )


def groesse(brett: Brett, kennung: str, breite: object, hoehe: object) -> tuple[Brett, str]:
    zettel = holen(brett, kennung)
    if zettel is None:
        return brett, "Diesen Zettel gibt es nicht."
    neu_breite = zahl(breite, zettel.breite, MIN_BREITE, MAX_BREITE)
    neu_hoehe = zahl(hoehe, zettel.hoehe, MIN_HOEHE, MAX_HOEHE)
    if (neu_breite, neu_hoehe) == (zettel.breite, zettel.hoehe):
        return brett, "Die Groesse ist unveraendert."
    return (
        _ersetzen(brett, replace(zettel, breite=neu_breite, hoehe=neu_hoehe)),
        f"Zettel ist jetzt {neu_breite} x {neu_hoehe}.",
    )


def anheften(brett: Brett, kennung: str, an: bool | None = None) -> tuple[Brett, str]:
    zettel = holen(brett, kennung)
    if zettel is None:
        return brett, "Diesen Zettel gibt es nicht."
    wert = (not zettel.angeheftet) if an is None else bool(an)
    stand = "angeheftet" if wert else "geloest"
    return _ersetzen(brett, replace(zettel, angeheftet=wert)), f"Zettel {stand}."


def farbe_setzen(brett: Brett, kennung: str, farbe: object) -> tuple[Brett, str]:
    zettel = holen(brett, kennung)
    if zettel is None:
        return brett, "Diesen Zettel gibt es nicht."
    if not isinstance(farbe, str) or farbe.strip().lower() not in FARBE_KEYS:
        return brett, f"Farbe '{farbe}' gibt es nicht. Erlaubt: {', '.join(FARBE_KEYS)}."
    wert = farbe.strip().lower()
    if wert == zettel.farbe:
        return brett, f"Der Zettel ist schon {FARBE_LABELS[wert]}."
    return (
        _ersetzen(brett, replace(zettel, farbe=wert)),
        f"Farbe: {FARBE_LABELS[wert]}.",
    )


def loeschen(brett: Brett, kennung: str) -> tuple[Brett, str]:
    if holen(brett, kennung) is None:
        return brett, "Diesen Zettel gibt es nicht."
    rest = tuple(zettel for zettel in brett.zettel if zettel.id != kennung)
    return replace(brett, zettel=rest), "Zettel geloescht."


def sichtbare(brett: Brett) -> tuple[Zettel, ...]:
    """Zettel in der Reihenfolge der Nummer: z2 kommt vor z10."""
    return tuple(sorted(brett.zettel, key=lambda zettel: (hoechste_nummer_teil(zettel.id), zettel.id)))


def hoechste_nummer_teil(kennung: str) -> int:
    return int(kennung[1:]) if kennung.startswith("z") and kennung[1:].isdigit() else 0


def angeheftete(brett: Brett) -> tuple[Zettel, ...]:
    return tuple(zettel for zettel in brett.zettel if zettel.angeheftet)


def kurzschlussel(brett: Brett, kennung: str) -> tuple[str, str] | None:
    """xfconf-Pfad und Befehl fuer einen Zettel: Strg+Alt+1 bis Strg+Alt+9."""
    nummer = 0
    for stelle, zettel in enumerate(sichtbare(brett), start=1):
        if zettel.id == kennung:
            nummer = stelle
            break
    if not nummer or nummer > KURZBEFEHL_MAX:
        return None
    return (f"{KURZBEFEHL_PRAEFIX}{nummer}", f"lucavis-zettel --zeigen {kennung}")


def zeigen_befehl(kennung: str) -> list[str]:
    return ["lucavis-zettel", "--zeigen", kennung]


def anfrage_pfad(
    path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / ANFRAGE_RELPATH


def anfrage_schreiben(
    kennung: str,
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Bittet den laufenden Zettel-Prozess, diesen Zettel nach vorn zu holen."""
    ziel = anfrage_pfad(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(kennung.strip() + "\n", encoding="utf-8")
    return ziel


def anfrage_lesen(
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    loeschen: bool = True,
) -> str | None:
    ziel = anfrage_pfad(path, env)
    try:
        kennung = ziel.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if loeschen:
        try:
            ziel.unlink()
        except OSError:
            pass
    return kennung or None


def autostart_pfad(
    path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / AUTOSTART_RELPATH


def autostart_an(
    path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> bool:
    datei = autostart_pfad(path, env)
    try:
        text = datei.read_text(encoding="utf-8")
    except OSError:
        return False
    return "Hidden=true" not in text


def set_autostart(
    an: bool,
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    """An schreibt den Eintrag, Aus setzt Hidden=true."""
    datei = autostart_pfad(path, env)
    datei.parent.mkdir(parents=True, exist_ok=True)
    if an:
        datei.write_text(AUTOSTART_INHALT, encoding="utf-8")
    else:
        datei.write_text(
            "[Desktop Entry]\nType=Application\nName=Notizzettel\nHidden=true\n",
            encoding="utf-8",
        )
    return datei


# --------------------------------------------------------------------------
# Speichern
# --------------------------------------------------------------------------


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Brett:
    ziel = state_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Brett()
    except OSError:
        return Brett()
    try:
        return Brett.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Brett()


def save(
    brett: Brett, path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(brett.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".zettel-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp, ziel)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return ziel


def summary(brett: Brett) -> list[str]:
    zeilen = [f"Zettel: {len(brett.zettel)}"]
    for nummer, zettel in enumerate(sichtbare(brett), start=1):
        marke = " angeheftet" if zettel.angeheftet else ""
        ort = f"{zettel.x},{zettel.y} {zettel.breite}x{zettel.hoehe}"
        kurz = " ".join(zettel.text.split())[:40] or "(leer)"
        zeilen.append(f"  {nummer}. {zettel.id}: {kurz} — {FARBE_LABELS[zettel.farbe]}, {ort}{marke}")
    return zeilen
