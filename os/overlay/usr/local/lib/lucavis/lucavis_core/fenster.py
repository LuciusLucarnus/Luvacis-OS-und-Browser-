"""Fenster-Zurueck: das zuletzt geschlossene Fenster kommt zurueck.

Die Sitzung laeuft ohne Fenstermanager, der EWMH kann (die Marke meldet
``wm=keiner``). Darum gibt es zwei Wege, Fenster zu lesen:

1. ``wmctrl -lGx`` - liefert Kennung, Geometrie, Klasse und Titel in einer
   Zeile. Das ist der bequeme Weg, wenn ein Fenstermanager mit EWMH laeuft.
2. ``xdotool search`` und ``xdotool getwindowgeometry --shell`` - fragt den
   X-Server direkt und geht auch ohne Fenstermanager.

Fehlen beide Werkzeuge, bleibt die Liste leer. Nichts stuerzt ab.

Gemerkt wird je Fenster: Klasse, Titel, Position, Groesse und Zeitpunkt.
Hoechstens zehn Eintraege, der neueste zuerst. Zurueckholen heisst: Programm
starten, auf ein Fenster derselben Klasse warten, dann Position und Groesse
setzen.

Alles hier ist reine Logik, ohne GTK und ohne Netz. Tests geben ``run`` und
``start`` selbst hinein.
"""

from __future__ import annotations

import json
import os
import shlex
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Sequence

VERSION = "1.0"

MAX_GESCHLOSSEN = 10
POLL_SEKUNDEN = 2.0
WARTE_SEKUNDEN = 10.0
SCHLAF_SEKUNDEN = 0.5

GRUPPE = "Geschlossen"
APPLICATIONS = Path("/usr/share/applications")

KEINE_LISTE = "keine liste"
KEIN_EINTRAG = "kein eintrag"
KEIN_PROGRAMM = "kein programm"
KEIN_FENSTER = "kein fenster"

Runner = Callable[[Sequence[str]], tuple[int, str]]
Starter = Callable[[Sequence[str]], object]


# --------------------------------------------------------------------------
# Daten
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Fenster:
    """Ein sichtbares Fenster zu einem Zeitpunkt."""

    kennung: str
    klasse: str
    titel: str
    x: int
    y: int
    breite: int
    hoehe: int

    def als_geschlossen(self, zeit: float | None = None) -> "Geschlossen":
        return Geschlossen(
            klasse=self.klasse,
            titel=self.titel,
            x=self.x,
            y=self.y,
            breite=self.breite,
            hoehe=self.hoehe,
            zeit=time.time() if zeit is None else zeit,
            kennung=self.kennung,
        )


@dataclass(frozen=True)
class Geschlossen:
    """Ein Fenster, das nicht mehr da ist."""

    klasse: str
    titel: str
    x: int = 0
    y: int = 0
    breite: int = 0
    hoehe: int = 0
    zeit: float = 0.0
    kennung: str = ""

    @property
    def hat_geometrie(self) -> bool:
        return self.breite > 0 and self.hoehe > 0

    def to_dict(self) -> dict[str, object]:
        return {
            "klasse": self.klasse,
            "titel": self.titel,
            "x": self.x,
            "y": self.y,
            "breite": self.breite,
            "hoehe": self.hoehe,
            "zeit": self.zeit,
            "kennung": self.kennung,
        }

    @classmethod
    def from_dict(cls, roh: object) -> "Geschlossen | None":
        if not isinstance(roh, dict):
            return None
        klasse = str(roh.get("klasse") or "").strip()
        titel = str(roh.get("titel") or "").strip()
        if not klasse and not titel:
            return None

        def zahl(name: str) -> int:
            wert = roh.get(name, 0)
            try:
                return int(wert)
            except (TypeError, ValueError):
                return 0

        try:
            zeit = float(roh.get("zeit", 0.0) or 0.0)
        except (TypeError, ValueError):
            zeit = 0.0
        return cls(
            klasse=klasse,
            titel=titel,
            x=zahl("x"),
            y=zahl("y"),
            breite=zahl("breite"),
            hoehe=zahl("hoehe"),
            zeit=zeit,
            kennung=str(roh.get("kennung") or ""),
        )


# --------------------------------------------------------------------------
# Speicher
# --------------------------------------------------------------------------


def liste_pfad(heim: str | Path | None = None) -> Path:
    basis = Path(heim) if heim else Path(os.environ.get("HOME") or "~").expanduser()
    return basis / ".local" / "state" / "lucavis" / "fenster.json"


def geschlossene_lesen(heim: str | Path | None = None) -> list[Geschlossen]:
    """Die gemerkten Fenster, neueste zuerst. Kaputte Datei: leere Liste."""
    try:
        daten = json.loads(liste_pfad(heim).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(daten, dict):
        daten = daten.get("geschlossen")
    if not isinstance(daten, list):
        return []
    ergebnis: list[Geschlossen] = []
    for roh in daten:
        eintrag = Geschlossen.from_dict(roh)
        if eintrag is not None:
            ergebnis.append(eintrag)
        if len(ergebnis) >= MAX_GESCHLOSSEN:
            break
    return ergebnis


def geschlossene_schreiben(
    liste: Sequence[Geschlossen],
    heim: str | Path | None = None,
) -> list[Geschlossen]:
    """Schreibt hoechstens zehn Eintraege. Gibt die geschriebene Liste zurueck."""
    gekuerzt = list(liste)[:MAX_GESCHLOSSEN]
    ziel = liste_pfad(heim)
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(
            json.dumps([eintrag.to_dict() for eintrag in gekuerzt], ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError:
        return gekuerzt
    return gekuerzt


def geschlossene_merken(
    neu: Sequence[Geschlossen],
    heim: str | Path | None = None,
) -> list[Geschlossen]:
    """Neue Eintraege nach vorn, alte bleiben, hoechstens zehn."""
    liste = list(neu) + geschlossene_lesen(heim)
    return geschlossene_schreiben(liste, heim)


# --------------------------------------------------------------------------
# Fenster lesen
# --------------------------------------------------------------------------


def _zahl(text: object) -> int:
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return 0


def _run_standard(cmd: Sequence[str]) -> tuple[int, str]:
    import subprocess

    try:
        ergebnis = subprocess.run(list(cmd), check=False, capture_output=True, text=True)
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def _start_standard(cmd: Sequence[str]) -> object:
    import subprocess

    return subprocess.Popen(
        list(cmd),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def werkzeug(run: Runner | None = None) -> str:
    """Welches Werkzeug liest Fenster? 'wmctrl', 'xdotool' oder ''."""
    ausfuehren = run or _run_standard
    code, _ = ausfuehren(["wmctrl", "-lGx"])
    if code == 0:
        return "wmctrl"
    code, _ = ausfuehren(["xdotool", "version"])
    if code == 0:
        return "xdotool"
    return ""


def _aus_wmctrl(ausgabe: str) -> list[Fenster]:
    fenster: list[Fenster] = []
    for zeile in ausgabe.splitlines():
        # 0x03400007  0 100 200 800 600 host klasse.intern Der Titel
        teile = zeile.split(None, 7)
        if len(teile) < 8:
            continue
        kennung, desktop, x, y, breite, hoehe, _host, rest = teile
        if desktop == "-1":
            continue
        if " " in rest:
            klasse, titel = rest.split(None, 1)
        else:
            klasse, titel = rest, ""
        if not klasse:
            continue
        fenster.append(
            Fenster(
                kennung=kennung,
                klasse=klasse,
                titel=titel.strip(),
                x=_zahl(x),
                y=_zahl(y),
                breite=_zahl(breite),
                hoehe=_zahl(hoehe),
            )
        )
    return fenster


def _feld(ausgabe: str, name: str) -> int:
    for zeile in ausgabe.splitlines():
        if zeile.startswith(name + "="):
            return _zahl(zeile.split("=", 1)[1])
    return 0


def _aus_xdotool(ausfuehren: Runner) -> list[Fenster]:
    code, ausgabe = ausfuehren(["xdotool", "search", "--onlyvisible", "--name", "."])
    if code != 0:
        return []
    fenster: list[Fenster] = []
    for kennung in (ausgabe or "").split():
        code, geometrie = ausfuehren(["xdotool", "getwindowgeometry", "--shell", kennung])
        if code != 0:
            continue
        breite = _feld(geometrie, "WIDTH")
        hoehe = _feld(geometrie, "HEIGHT")
        if breite <= 0 or hoehe <= 0:
            continue
        _code, klasse = ausfuehren(["xdotool", "getwindowclassname", kennung])
        _code, titel = ausfuehren(["xdotool", "getwindowname", kennung])
        fenster.append(
            Fenster(
                kennung=kennung,
                klasse=(klasse or "").strip(),
                titel=(titel or "").strip(),
                x=_feld(geometrie, "X"),
                y=_feld(geometrie, "Y"),
                breite=breite,
                hoehe=hoehe,
            )
        )
    return fenster


def fenster_lesen(run: Runner | None = None) -> list[Fenster]:
    """Alle sichtbaren Fenster mit Geometrie. Ohne Werkzeuge: leere Liste."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(["wmctrl", "-lGx"])
    if code == 0 and (ausgabe or "").strip():
        gelesen = _aus_wmctrl(ausgabe)
        if gelesen:
            return gelesen
    return _aus_xdotool(ausfuehren)


# --------------------------------------------------------------------------
# Beobachten
# --------------------------------------------------------------------------


class Beobachter:
    """Vergleicht zwei Runden und merkt sich, was verschwunden ist.

    Ein Fenster zaehlt erst als geschlossen, wenn es in mindestens zwei
    Runden da war. Sonst wuerde jeder kurze Aufblitzer in der Liste landen.
    """

    def __init__(self) -> None:
        self.aktuell: dict[str, Fenster] = {}
        self.bestaetigt: set[str] = set()

    def schritt(self, fenster: Sequence[Fenster]) -> list[Geschlossen]:
        jetzt = {eintrag.kennung for eintrag in fenster}
        geschlossen: list[Geschlossen] = []
        for kennung, alt in list(self.aktuell.items()):
            if kennung in jetzt:
                continue
            del self.aktuell[kennung]
            if kennung in self.bestaetigt:
                self.bestaetigt.discard(kennung)
                geschlossen.append(alt.als_geschlossen())
        for eintrag in fenster:
            if eintrag.kennung in self.bestaetigt:
                continue
            if eintrag.kennung in self.aktuell:
                self.bestaetigt.add(eintrag.kennung)
            self.aktuell[eintrag.kennung] = eintrag
        return geschlossen

    def runde(self, run: Runner | None = None, heim: str | Path | None = None) -> list[Geschlossen]:
        """Eine Runde: lesen, vergleichen, merken."""
        geschlossen = self.schritt(fenster_lesen(run))
        if geschlossen:
            geschlossene_merken(geschlossen, heim)
        return geschlossen


# --------------------------------------------------------------------------
# Klasse zu Programm
# --------------------------------------------------------------------------


def _exec_aus(inhalt: str) -> list[str]:
    """Das Feld Exec aus einer .desktop-Datei, ohne Platzhalter."""
    for zeile in inhalt.splitlines():
        zeile = zeile.strip()
        if not zeile.startswith("Exec="):
            continue
        roh = zeile[len("Exec="):]
        try:
            teile = shlex.split(roh)
        except ValueError:
            teile = roh.split()
        return [teil for teil in teile if not teil.startswith("%")]
    return []


def _desktop_dateien(ordner: Path) -> list[Path]:
    try:
        return sorted(ordner.glob("*.desktop"))
    except OSError:
        return []


def programm_fuer(
    klasse: object,
    ordner: str | Path | None = None,
) -> list[str]:
    """Klasse zu Befehl ueber die .desktop-Dateien.

    Reihenfolge: ``StartupWMClass`` genau, Dateiname genau, Programmname
    genau. Findet sich nichts, gilt der Klassenname klein geschrieben.
    """
    text = str(klasse or "").strip()
    if not text:
        return []
    gesucht = text.lower()
    basis = Path(ordner) if ordner else APPLICATIONS
    treffer_name: list[str] | None = None
    treffer_programm: list[str] | None = None
    for datei in _desktop_dateien(basis):
        try:
            inhalt = datei.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        befehl = _exec_aus(inhalt)
        if not befehl:
            continue
        startklasse = ""
        for zeile in inhalt.splitlines():
            if zeile.strip().lower().startswith("startupwmclass="):
                startklasse = zeile.split("=", 1)[1].strip().lower()
                break
        if startklasse and startklasse == gesucht:
            return befehl
        if treffer_name is None and datei.stem.lower() == gesucht:
            treffer_name = befehl
        if treffer_programm is None and Path(befehl[0]).name.lower() == gesucht:
            treffer_programm = befehl
    if treffer_name is not None:
        return treffer_name
    if treffer_programm is not None:
        return treffer_programm
    return [gesucht]


# --------------------------------------------------------------------------
# Zurueckholen
# --------------------------------------------------------------------------


def _gleiche_klasse(a: str, b: str) -> bool:
    links = a.strip().lower()
    rechts = b.strip().lower()
    if not links or not rechts:
        return False
    return links == rechts or links.split(".")[-1] == rechts.split(".")[-1]


def _zeile_ok(eintrag: Geschlossen) -> str:
    return (
        f"FENSTER-ZURUECK ok titel={eintrag.titel} klasse={eintrag.klasse} "
        f"x={eintrag.x} y={eintrag.y} breite={eintrag.breite} hoehe={eintrag.hoehe}"
    )


def zurueckholen(
    index: int = 0,
    heim: str | Path | None = None,
    run: Runner | None = None,
    start: Starter | None = None,
    warte: float = WARTE_SEKUNDEN,
    schlafen: Callable[[float], object] = time.sleep,
    jetzt: Callable[[], float] = time.time,
    ordner: str | Path | None = None,
) -> tuple[bool, str]:
    """Holt einen Eintrag zurueck. Gibt (erfolgreich, Meldung) zurueck."""
    ausfuehren = run or _run_standard
    liste = geschlossene_lesen(heim)
    if not liste:
        return False, f"FENSTER-ZURUECK nein grund={KEINE_LISTE}"
    if index < 0 or index >= len(liste):
        return False, f"FENSTER-ZURUECK nein grund={KEIN_EINTRAG}"
    ziel = liste[index]
    befehl = programm_fuer(ziel.klasse, ordner)
    if not befehl:
        return False, f"FENSTER-ZURUECK nein grund={KEIN_PROGRAMM}"
    starten = start or _start_standard
    try:
        starten(befehl)
    except (OSError, ValueError):
        return False, f"FENSTER-ZURUECK nein grund={KEIN_PROGRAMM}"

    offen = _warten_auf_klasse(ziel.klasse, ausfuehren, warte, schlafen, jetzt)
    if offen is None:
        return False, f"FENSTER-ZURUECK nein grund={KEIN_FENSTER}"
    if ziel.hat_geometrie:
        ausfuehren(["xdotool", "windowsize", offen.kennung, str(ziel.breite), str(ziel.hoehe)])
        ausfuehren(["xdotool", "windowmove", offen.kennung, str(ziel.x), str(ziel.y)])
    return True, _zeile_ok(ziel)


def _warten_auf_klasse(
    klasse: str,
    ausfuehren: Runner,
    warte: float,
    schlafen: Callable[[float], object],
    jetzt: Callable[[], float],
) -> Fenster | None:
    frist = jetzt() + max(0.0, warte)
    while True:
        for fenster in fenster_lesen(ausfuehren):
            if _gleiche_klasse(fenster.klasse, klasse):
                return fenster
        if jetzt() >= frist:
            return None
        schlafen(SCHLAF_SEKUNDEN)


# --------------------------------------------------------------------------
# Fuer die Schnell-Suche
# --------------------------------------------------------------------------


def als_eintrag(eintrag: Geschlossen, nummer: int) -> object:
    """Macht aus einem geschlossenen Fenster einen Eintrag der Suche."""
    from . import suche as kern

    untertitel = eintrag.klasse
    if eintrag.hat_geometrie:
        untertitel = f"{eintrag.klasse}, {eintrag.breite}x{eintrag.hoehe}"
    return kern.Eintrag(
        GRUPPE,
        eintrag.titel or eintrag.klasse,
        untertitel,
        "fenster",
        ("lucavis-fenster-zurueck", "--index", str(nummer)),
        "",
        suchtext=f"fenster zurueck geschlossen {eintrag.klasse} {eintrag.titel}",
    )


def eintraege(heim: str | Path | None = None) -> list[object]:
    """Alle gemerkten Fenster als Sucheintraege, neueste zuerst."""
    return [als_eintrag(eintrag, nummer) for nummer, eintrag in enumerate(geschlossene_lesen(heim))]


def titel_fuer(eintrag: Geschlossen) -> str:
    """Anzeigename: Titel, sonst Klasse."""
    return eintrag.titel or eintrag.klasse


def beschreibung(eintrag: Geschlossen) -> str:
    """Eine Zeile fuer die Liste auf der Kommandozeile."""
    ort = f" bei {eintrag.x},{eintrag.y}" if eintrag.hat_geometrie else ""
    return f"{titel_fuer(eintrag)} ({eintrag.klasse}{ort})"


def kopie(eintrag: Geschlossen) -> Geschlossen:
    """Kopie mit denselben Werten. Nur fuer Tests und Aufrufer gedacht."""
    return replace(eintrag)
