"""Startmenue-Daten fuer LucavisOS (Runde 29). Kein GTK in diesem Modul.

Das Startmenue ist windows-nah, aber ohne die Nachteile: keine Werbung,
keine Empfehlungen, keine Tipps, keine Cloud, kein Konto. Es zeigt nur die
Programme, die wirklich auf diesem Rechner installiert sind: angeheftete
Programme und die alphabetische Liste, dazu eine lokale Suche.

Die Logik ist hier, das Fenster in lucavis_ui.startmenue. Alle Wege sind
testbar, ohne ein Fenster zu oeffnen.
"""

from __future__ import annotations

import configparser
import json
import os
import shlex
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

PINNED_IDS: tuple[str, ...] = (
    "lucavis-dateien.desktop",
    "lucavis-terminal.desktop",
    "lucavis-tagesplan.desktop",
    "lucavis-eve.desktop",
    "lucavis-einstellungen.desktop",
)

# Knoepfe unten im Startmenue. Kein Konto, keine Anmeldung.
LEISTE: tuple[tuple[str, str], ...] = (
    ("lucavis-einstellungen.desktop", "Einstellungen"),
    ("lucavis-profil-wechseln.desktop", "Profil"),
    ("lucavis-aktualisieren.desktop", "Aktualisieren"),
)

Popen = Callable[..., object]


@dataclass(frozen=True)
class Programm:
    """Ein Eintrag aus einer .desktop-Datei."""

    id: str
    name: str
    comment: str
    icon: str
    exec: str
    terminal: bool = False
    categories: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()


def standard_ordner(home: Path | None = None) -> tuple[Path, ...]:
    """Wo die .desktop-Dateien liegen: System zuerst, Nutzer zuletzt."""
    haus = home if home is not None else Path.home()
    ordner = [Path("/usr/share/applications"), Path("/usr/local/share/applications")]
    daten = os.environ.get("XDG_DATA_DIRS", "")
    if daten:
        for eintrag in daten.split(":"):
            if eintrag:
                ordner.append(Path(eintrag) / "applications")
    ordner.append(haus / ".local/share/applications")
    return tuple(dict.fromkeys(ordner))


def _wahr(wert: str | None) -> bool:
    return (wert or "").strip().lower() in ("1", "true", "yes")


def _liste(wert: str | None) -> tuple[str, ...]:
    if not wert:
        return ()
    return tuple(teil.strip() for teil in wert.replace(",", ";").split(";") if teil.strip())


def _lesen(pfad: Path) -> Programm | None:
    """Liest eine .desktop-Datei. Gibt None zurueck, wenn sie nicht ins Menue gehoert."""
    try:
        text = pfad.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    # Manche Dateien haben doppelte Schluessel; strict=False erlaubt das.
    parser = configparser.ConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        parser.read_string(text)
    except configparser.Error:
        return None
    if not parser.has_section("Desktop Entry"):
        return None
    e = parser["Desktop Entry"]
    if e.get("Type", "Application").strip() != "Application":
        return None
    if _wahr(e.get("Hidden")) or _wahr(e.get("NoDisplay")):
        return None
    exec_zeile = (e.get("Exec") or "").strip()
    name = (e.get("Name") or "").strip()
    if not exec_zeile or not name:
        return None
    # Nur fuer XFCE sichtbare Eintraege.
    nur = _liste(e.get("OnlyShowIn"))
    if nur and "XFCE" not in nur:
        return None
    nicht = _liste(e.get("NotShowIn"))
    if "XFCE" in nicht:
        return None
    icon = (e.get("Icon") or "lucavis-dateien").strip()
    return Programm(
        id=pfad.name,
        name=name,
        comment=(e.get("Comment") or "").strip(),
        icon=icon,
        exec=exec_zeile,
        terminal=_wahr(e.get("Terminal")),
        categories=_liste(e.get("Categories")),
        keywords=_liste(e.get("Keywords")),
    )


def sammeln(ordner: Iterable[Path | str] | None = None) -> dict[str, Programm]:
    """Alle sichtbaren Programme, nach Dateiname. Spaetere Ordner gewinnen."""
    if ordner is None:
        ordner = standard_ordner()
    ergebnis: dict[str, Programm] = {}
    for eintrag in ordner:
        pfad = Path(eintrag).expanduser()
        if not pfad.is_dir():
            continue
        for datei in sorted(pfad.glob("*.desktop")):
            programm = _lesen(datei)
            if programm is not None:
                ergebnis[datei.name] = programm
            else:
                # Eine ausgeblendete Nutzerdatei verdeckt den Systemeintrag.
                ergebnis.pop(datei.name, None)
    return ergebnis


def programme(ordner: Iterable[Path | str] | None = None) -> list[Programm]:
    """Alphabetische Liste aller Programme."""
    return sorted(sammeln(ordner).values(), key=lambda p: p.name.casefold())


def angeheftet(
    ordner: Iterable[Path | str] | None = None,
    ids: Sequence[str] = PINNED_IDS,
) -> list[Programm]:
    """Die angehefteten Programme in fester Reihenfolge, nur wenn vorhanden."""
    alle = sammeln(ordner)
    return [alle[kennung] for kennung in ids if kennung in alle]


def suchen(
    ordner: Iterable[Path | str] | None = None,
    frage: str = "",
) -> list[Programm]:
    """Lokale Suche ueber Name, Beschreibung, Stichworte und Kategorien.

    Eine leere Frage gibt die ganze alphabetische Liste. Es gibt keine
    Vorschlaege von aussen, keine Werbung und keine Web-Treffer.
    """
    alle = programme(ordner)
    woerter = frage.casefold().split()
    if not woerter:
        return alle
    treffer = []
    for programm in alle:
        heuhaufen = " ".join(
            (
                programm.name,
                programm.comment,
                " ".join(programm.keywords),
                " ".join(programm.categories),
                programm.id,
            )
        ).casefold()
        if all(wort in heuhaufen for wort in woerter):
            treffer.append(programm)
    return treffer


def startbefehl(programm: Programm) -> list[str]:
    """Baut aus Exec eine Befehlsliste und entfernt Platzhalter wie %U."""
    teile = shlex.split(programm.exec)
    befehl = [teil for teil in teile if not (teil.startswith("%") and len(teil) <= 3)]
    if not befehl:
        befehl = [programm.exec.split()[0]]
    return befehl


def befehl_starten(befehl: Sequence[str], popen: Popen = subprocess.Popen) -> tuple[bool, str]:
    """Startet einen Befehl ohne Shell. Gibt (ok, Meldung) zurueck."""
    if not befehl:
        return False, "Kein Befehl angegeben."
    try:
        popen(list(befehl), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
              start_new_session=True)
    except (OSError, ValueError) as fehler:
        return False, f"Start ist gescheitert: {fehler}"
    return True, f"Gestartet: {befehl[0]}"


def starten(programm: Programm, popen: Popen = subprocess.Popen) -> tuple[bool, str]:
    return befehl_starten(startbefehl(programm), popen=popen)


def als_json(
    ordner: Iterable[Path | str] | None = None,
) -> str:
    """Die Menuedaten als JSON (fuer Tests und Pruefungen)."""
    daten = {
        "angeheftet": [asdict(p) for p in angeheftet(ordner)],
        "programme": [asdict(p) for p in programme(ordner)],
    }
    return json.dumps(daten, ensure_ascii=False, indent=2)
