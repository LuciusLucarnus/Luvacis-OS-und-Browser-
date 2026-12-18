"""Zwischenablage-Verlauf: die letzten 20 kopierten Texte, ohne GTK.

Warum eine eigene Datei und nicht :mod:`lucavis_core.zwischenablage`?
Das ist der grosse Verlauf mit Pins, Bildern und EVE. Hier geht es nur um
Text, um 20 Eintraege und um eine Taste (``Super+V``). Beides liegt getrennt,
damit das Fenster der alten Zwischenablage unveraendert bleibt.

Regeln:

* Hoechstens 20 Eintraege, neueste zuerst. Ein doppelter Text wandert nach
  oben, statt doppelt zu erscheinen.
* Jeder Eintrag hat einen Zeitstempel und eine Vorschau (erste Zeile,
  hoechstens 60 Zeichen).
* Nicht gemerkt werden: leere Ausgaben, Bilder (PNG-Magic), Texte ueber
  100 KB und Geheimes (siehe :func:`speichernswert`).
* Alles bleibt auf dem Rechner, kein Netz. Die Zwischenablage selbst kommt
  ueber ``xclip``, sonst ``xsel``.

Die Passwort-Heuristik steht in :func:`speichernswert` und ist absichtlich
einfach: Wer ein Passwortfeld kopiert, hat meist genau ein Wort ohne
Leerzeichen zwischen 6 und 64 Zeichen. Ein normaler Satz oder ein Pfad hat
Leerzeichen und bleibt damit erhalten. Sicherer waere der Hinweis des
Programms (mehrere Programme setzen ihn); den liest hier niemand, weil
``xclip -o -t TARGETS`` ihn nur mitteilt, wenn das Programm ihn setzt.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

GRUPPE = "Zwischenablage"
VERSION = "1.0"

MAX_EINTRAEGE = 20
MAX_TEXT = 100_000
VORSCHAU_ZEICHEN = 60
MIN_PASSWORT = 6
MAX_PASSWORT = 64

TASTE = "Super+V"
BEFEHL = "lucavis-zwischenablage-verlauf"
STATE_RELPATH = ".local/state/lucavis/zwischenablage-verlauf.json"

PNG_MAGIC = b"\x89PNG"

# Fensterklassen, aus denen nie gemerkt wird.
AUSSCHLUSS_KLASSEN: tuple[str, ...] = (
    "keepass",
    "bitwarden",
    "1password",
    "enpass",
    "seahorse",
    "gnome-keyring",
    "password",
    "passwort",
)

Runner = Callable[[Sequence[str], str | None], tuple[int, str]]


# --------------------------------------------------------------------------
# Zwischenablage lesen und setzen
# --------------------------------------------------------------------------


def _run_standard(cmd: Sequence[str], eingabe: str | None = None) -> tuple[int, str]:
    try:
        ergebnis = subprocess.run(
            list(cmd), input=eingabe, check=False, capture_output=True, text=True
        )
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def werkzeug(run: Runner | None = None) -> str:
    """Welches Werkzeug liest die Zwischenablage: 'xclip', 'xsel' oder ''."""
    ausfuehren = run or _run_standard
    for name, probe in (("xclip", ["xclip", "-version"]), ("xsel", ["xsel", "--version"])):
        code, _ = ausfuehren(probe, None)
        if code != 127:
            return name
    return ""


def holen(run: Runner | None = None) -> str:
    """Text aus der Zwischenablage. Leer, wenn es kein Werkzeug gibt."""
    ausfuehren = run or _run_standard
    if werkzeug(ausfuehren) == "xclip":
        code, ausgabe = ausfuehren(["xclip", "-selection", "clipboard", "-o"], None)
        return ausgabe if code == 0 else ""
    code, ausgabe = ausfuehren(["xsel", "--clipboard", "--output"], None)
    return ausgabe if code == 0 else ""


def setzen(text: str, run: Runner | None = None) -> tuple[bool, str]:
    """Legt den Text wieder in die Zwischenablage."""
    ausfuehren = run or _run_standard
    art = werkzeug(ausfuehren)
    if art == "xclip":
        befehl: list[str] = ["xclip", "-selection", "clipboard", "-i"]
    elif art == "xsel":
        befehl = ["xsel", "--clipboard", "--input"]
    else:
        return False, "VERLAUF nein grund=kein werkzeug"
    code, _ = ausfuehren(befehl, text)
    if code != 0:
        return False, f"VERLAUF nein grund={art} scheitert"
    return True, "VERLAUF ok gesetzt"


# --------------------------------------------------------------------------
# Was wird gemerkt?
# --------------------------------------------------------------------------


def ist_passwortklasse(fenster: str | None) -> bool:
    wert = (fenster or "").strip().lower()
    return bool(wert) and any(teil in wert for teil in AUSSCHLUSS_KLASSEN)


def ist_bild(text: str) -> bool:
    """Bilder kommen als PNG-Bytes. Ein Text beginnt nie mit dem Magic."""
    try:
        roh = text.encode("latin-1", "replace") if text.isascii() is False else text.encode("utf-8")
    except (UnicodeEncodeError, AttributeError):
        return False
    return roh.startswith(PNG_MAGIC)


def sieht_wie_passwort_aus(text: str, passwortfeld: bool = False) -> bool:
    """Heuristik: ein Wort ohne Leerzeichen, 6..64 Zeichen, aus einem Passwortfeld.

    Ohne ``passwortfeld`` wird nichts vermutet; dann gilt nur die
    Klassenliste in :func:`ist_passwortklasse`.
    """
    if not passwortfeld:
        return False
    roh = text.strip()
    if not roh:
        return False
    if any(zeichen.isspace() for zeichen in roh):
        return False
    return MIN_PASSWORT <= len(roh) <= MAX_PASSWORT


def speichernswert(
    text: object,
    fenster: str | None = None,
    passwortfeld: bool = False,
) -> tuple[bool, str]:
    """Entscheidet, ob ein Text in den Verlauf darf.

    Nein bei: leerem Text, Bildern (PNG-Magic), mehr als 100.000 Zeichen,
    einem Passwortfeld-Fenster (Klassenliste) und der Passwort-Heuristik
    (ein Wort, 6..64 Zeichen, aus einem gemeldeten Passwortfeld).
    """
    if text is None:
        return False, "grund=leer"
    roh = str(text)
    if not roh.strip():
        return False, "grund=leer"
    if ist_bild(roh):
        return False, "grund=bild"
    if len(roh) > MAX_TEXT:
        return False, "grund=zu lang"
    if ist_passwortklasse(fenster):
        return False, "grund=passwort"
    if sieht_wie_passwort_aus(roh, passwortfeld):
        return False, "grund=passwort"
    return True, "ok"


def vorschau(text: str) -> str:
    """Erste Zeile, hoechstens 60 Zeichen, ohne doppelte Leerzeichen."""
    erste = ""
    for zeile in str(text or "").splitlines():
        if zeile.strip():
            erste = " ".join(zeile.split())
            break
    if len(erste) > VORSCHAU_ZEICHEN:
        return erste[:VORSCHAU_ZEICHEN] + "..."
    return erste


# --------------------------------------------------------------------------
# Der Verlauf
# --------------------------------------------------------------------------


@dataclass
class Eintrag:
    text: str
    zeit: float = 0.0
    vorschau: str = ""

    def to_dict(self) -> dict[str, object]:
        return {"text": self.text, "zeit": self.zeit, "vorschau": self.vorschau or vorschau(self.text)}

    @classmethod
    def from_dict(cls, daten: object) -> "Eintrag | None":
        if not isinstance(daten, dict):
            return None
        text = daten.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        zeit = daten.get("zeit")
        return cls(
            text=text,
            zeit=float(zeit) if isinstance(zeit, (int, float)) else 0.0,
            vorschau=vorschau(text),
        )


def pfad(heim: str | Path | None = None) -> Path:
    basis = Path(heim) if heim else Path(os.environ.get("HOME") or "~").expanduser()
    return basis / STATE_RELPATH


def lesen(heim: str | Path | None = None) -> list[Eintrag]:
    """Der gespeicherte Verlauf. Fehlt die Datei oder ist sie kaputt: leer."""
    try:
        daten = json.loads(pfad(heim).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(daten, dict):
        return []
    roh = daten.get("eintraege")
    if not isinstance(roh, list):
        return []
    ergebnis: list[Eintrag] = []
    for teil in roh:
        eintrag = Eintrag.from_dict(teil)
        if eintrag is not None:
            ergebnis.append(eintrag)
        if len(ergebnis) >= MAX_EINTRAEGE:
            break
    return ergebnis


def schreiben(eintraege: Sequence[Eintrag], heim: str | Path | None = None) -> bool:
    ziel = pfad(heim)
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(
            json.dumps(
                {"version": 1, "eintraege": [e.to_dict() for e in eintraege[:MAX_EINTRAEGE]]},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        return False
    return True


def merken(
    text: object,
    heim: str | Path | None = None,
    fenster: str | None = None,
    passwortfeld: bool = False,
    jetzt: float | None = None,
) -> tuple[bool, str]:
    """Legt einen Text oben ab. Doppelte wandern nach oben, nicht doppelt hinein."""
    wert, grund = speichernswert(text, fenster, passwortfeld)
    if not wert:
        return False, grund
    roh = str(text)
    liste = [e for e in lesen(heim) if e.text != roh]
    liste.insert(0, Eintrag(text=roh, zeit=jetzt if jetzt is not None else time.time(), vorschau=vorschau(roh)))
    liste = liste[:MAX_EINTRAEGE]
    if not schreiben(liste, heim):
        return False, "grund=schreiben scheitert"
    return True, f"ok eintraege={len(liste)}"


def leeren(heim: str | Path | None = None) -> bool:
    try:
        pfad(heim).unlink()
    except FileNotFoundError:
        return False
    except OSError:
        return False
    return True


def eintrag_setzen(index: int, heim: str | Path | None = None, run: Runner | None = None) -> tuple[bool, str]:
    """Setzt den Eintrag an ``index`` wieder in die Zwischenablage."""
    liste = lesen(heim)
    if not liste:
        return False, "VERLAUF nein grund=keine liste"
    if index < 0 or index >= len(liste):
        return False, "VERLAUF nein grund=kein eintrag"
    ok, meldung = setzen(liste[index].text, run)
    if not ok:
        return False, meldung
    return True, f"VERLAUF ok gesetzt eintraege={len(liste)}"


# --------------------------------------------------------------------------
# Beobachter
# --------------------------------------------------------------------------


class Beobachter:
    """Liest die Zwischenablage und merkt nur, was sich geaendert hat."""

    def __init__(self, heim: str | Path | None = None, run: Runner | None = None) -> None:
        self.heim = heim
        self.run = run
        self.letzter = ""

    def runde(self, text: str | None = None, fenster: str | None = None) -> Eintrag | None:
        aktuell = holen(self.run) if text is None else text
        if not aktuell.strip():
            return None
        if aktuell == self.letzter:
            return None
        self.letzter = aktuell
        wert, _grund = merken(aktuell, self.heim, fenster)
        if not wert:
            return None
        return Eintrag(text=aktuell, zeit=time.time(), vorschau=vorschau(aktuell))


# --------------------------------------------------------------------------
# Anbindung an die Schnell-Suche
# --------------------------------------------------------------------------


def als_eintrag(eintrag: Eintrag, nummer: int) -> object:
    """Macht aus einem Verlaufseintrag einen Eintrag der Schnell-Suche."""
    from . import suche as kern

    return kern.Eintrag(
        GRUPPE,
        eintrag.vorschau or vorschau(eintrag.text),
        "Zwischenablage",
        "verlauf",
        (BEFEHL, "--setzen-index", str(nummer)),
        "",
        suchtext=f"zwischenablage kopiert {eintrag.text[:200]}",
    )


def eintraege(heim: str | Path | None = None) -> list[object]:
    return [als_eintrag(eintrag, nummer) for nummer, eintrag in enumerate(lesen(heim))]


def taste_aktion(name: str | None) -> str:
    """Was eine Taste im Verlaufsfenster tut."""
    if name in ("Escape", "Esc"):
        return "schliessen"
    if name in ("Down", "KP_Down"):
        return "weiter"
    if name in ("Up", "KP_Up"):
        return "zurueck"
    if name in ("Return", "KP_Enter", "ISO_Enter"):
        return "einsetzen"
    return ""
