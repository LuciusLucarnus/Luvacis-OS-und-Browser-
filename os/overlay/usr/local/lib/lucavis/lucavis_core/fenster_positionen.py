"""Fensterpositionen: der Beobachter merkt sich, wo jedes Fenster stand.

Runde 25 zeigte den Fehler: ``lucavis-fenster-zurueck`` sagte ``keine liste``,
weil niemand die Liste fuellte. Runde 26 fuellt sie: ein Beobachter laeuft mit
der Sitzung und schreibt zu jeder Kennung die Positionen mit Zeitpunkt.

Gespeichert wird je Fensterkennung eine kurze Geschichte (hoechstens
``MAX_VERLAUF`` Eintraege, neuester zuerst). Damit laesst sich ein Fenster auf
die Position zuruecksetzen, die es vor der letzten Bewegung hatte.

Alles hier ist reine Logik: kein X, kein GTK, kein Netz. Tests geben ``run``
selbst hinein.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

VERSION = "1.0"

MAX_VERLAUF = 5
POLL_SEKUNDEN = 2.0

Runner = Callable[[Sequence[str]], tuple[int, str]]
Jetzt = Callable[[], float]


@dataclass(frozen=True)
class Position:
    """Wo ein Fenster zu einem Zeitpunkt stand."""

    kennung: str
    x: int
    y: int
    breite: int
    hoehe: int
    zeit: float = 0.0

    @property
    def gueltig(self) -> bool:
        return bool(self.kennung) and self.breite > 0 and self.hoehe > 0

    def to_dict(self) -> dict[str, object]:
        return {
            "kennung": self.kennung,
            "x": self.x,
            "y": self.y,
            "breite": self.breite,
            "hoehe": self.hoehe,
            "zeit": self.zeit,
        }

    @classmethod
    def from_dict(cls, roh: object) -> "Position | None":
        if not isinstance(roh, dict):
            return None
        kennung = str(roh.get("kennung") or "").strip()
        if not kennung:
            return None

        def zahl(name: str) -> int:
            try:
                return int(roh.get(name, 0) or 0)
            except (TypeError, ValueError):
                return 0

        try:
            zeit = float(roh.get("zeit", 0.0) or 0.0)
        except (TypeError, ValueError):
            zeit = 0.0
        return cls(
            kennung=kennung,
            x=zahl("x"),
            y=zahl("y"),
            breite=zahl("breite"),
            hoehe=zahl("hoehe"),
            zeit=zeit,
        )

    def beschreibung(self, zustand: str = "") -> str:
        kopf = "FENSTER-POSITION" + (f" {zustand}" if zustand else "")
        return (
            f"{kopf} kennung={self.kennung} x={self.x} y={self.y} "
            f"breite={self.breite} hoehe={self.hoehe}"
        )


def positionen_pfad(heim: str | Path | None = None) -> Path:
    basis = Path(heim) if heim else Path(os.environ.get("HOME") or "~").expanduser()
    return basis / ".local" / "state" / "lucavis" / "fenster-positionen.json"


def lesen(heim: str | Path | None = None) -> dict[str, list[Position]]:
    """Alle gemerkten Positionen je Kennung, neueste zuerst. Kaputt: leer."""
    try:
        daten = json.loads(positionen_pfad(heim).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if isinstance(daten, dict):
        daten = daten.get("fenster")
    if not isinstance(daten, list):
        return {}
    ergebnis: dict[str, list[Position]] = {}
    for roh in daten:
        eintrag = Position.from_dict(roh)
        if eintrag is None or not eintrag.gueltig:
            continue
        ergebnis.setdefault(eintrag.kennung, []).append(eintrag)
    return ergebnis


def schreiben(
    daten: dict[str, list[Position]],
    heim: str | Path | None = None,
) -> dict[str, list[Position]]:
    """Schreibt hoechstens ``MAX_VERLAUF`` Eintraege je Kennung."""
    flach: list[Position] = []
    for kennung, eintraege in sorted(daten.items()):
        flach.extend(list(eintraege)[:MAX_VERLAUF])
    ziel = positionen_pfad(heim)
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(
            json.dumps(
                {"fenster": [eintrag.to_dict() for eintrag in flach]},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        return daten
    return daten


def _gleich(a: Position, b: Position) -> bool:
    return (a.x, a.y, a.breite, a.hoehe) == (b.x, b.y, b.breite, b.hoehe)


class PositionsBeobachter:
    """Schreibt jede neue Fensterposition in die Datei.

    Eine Position zaehlt nur, wenn sie sich von der letzten unterscheidet.
    Sonst waechst die Geschichte bei jedem Durchlauf ohne Grund.
    """

    def __init__(self, heim: str | Path | None = None, jetzt: Jetzt = time.time) -> None:
        self.heim = heim
        self.jetzt = jetzt
        self.daten: dict[str, list[Position]] = lesen(heim)

    def schritt(self, fenster: Iterable[object]) -> list[Position]:
        """Neue Positionen aus einer Runde Fenster (mit .kennung/.x/...)."""
        neu: list[Position] = []
        zeit = self.jetzt()
        for eintrag in fenster:
            kennung = str(getattr(eintrag, "kennung", "") or "").strip()
            if not kennung:
                continue
            position = Position(
                kennung=kennung,
                x=int(getattr(eintrag, "x", 0) or 0),
                y=int(getattr(eintrag, "y", 0) or 0),
                breite=int(getattr(eintrag, "breite", 0) or 0),
                hoehe=int(getattr(eintrag, "hoehe", 0) or 0),
                zeit=zeit,
            )
            if not position.gueltig:
                continue
            verlauf = self.daten.setdefault(kennung, [])
            if verlauf and _gleich(verlauf[0], position):
                continue
            verlauf.insert(0, position)
            del verlauf[MAX_VERLAUF:]
            neu.append(position)
        return neu

    def runde(self, run: Runner | None = None) -> list[Position]:
        """Lesen, vergleichen, schreiben. Gibt die neuen Positionen zurueck."""
        from . import fenster as kern

        neu = self.schritt(kern.fenster_lesen(run))
        if neu:
            schreiben(self.daten, self.heim)
        return neu


def vorherige(kennung: str, heim: str | Path | None = None) -> Position | None:
    """Die Position vor der letzten Bewegung, sonst None."""
    verlauf = lesen(heim).get(str(kennung).strip(), [])
    if len(verlauf) < 2:
        return None
    return verlauf[1]


def zurueck_setzen(
    run: Runner | None = None,
    heim: str | Path | None = None,
    nur: str | None = None,
) -> list[tuple[Position, bool]]:
    """Setzt offene Fenster auf ihre vorherige Position.

    Gibt je Fenster ``(Position, erfolgreich)`` zurueck. Ohne ``xdotool``
    schlaegt das Setzen fehl, die Position steht aber trotzdem im Ergebnis.
    """
    from . import fenster as kern

    ausfuehren = run or kern._run_standard  # noqa: SLF001 -- gleicher Aufrufweg
    offen = {eintrag.kennung for eintrag in kern.fenster_lesen(ausfuehren)}
    ergebnis: list[tuple[Position, bool]] = []
    for kennung, verlauf in sorted(lesen(heim).items()):
        if nur is not None and kennung != nur:
            continue
        if kennung not in offen or len(verlauf) < 2:
            continue
        ziel = verlauf[1]
        code_groesse, _ = ausfuehren(
            ["xdotool", "windowsize", kennung, str(ziel.breite), str(ziel.hoehe)]
        )
        code_ort, _ = ausfuehren(["xdotool", "windowmove", kennung, str(ziel.x), str(ziel.y)])
        ergebnis.append((ziel, code_groesse == 0 and code_ort == 0))
    return ergebnis


def zeilen(ergebnis: Sequence[tuple[Position, bool]]) -> list[str]:
    """Meldungen fuer die Kommandozeile."""
    ausgabe: list[str] = []
    for position, erfolg in ergebnis:
        ausgabe.append(position.beschreibung("ok" if erfolg else "nein"))
    return ausgabe
