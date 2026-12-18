"""Nachtlicht: Bildschirm abends waermer, ohne Compositor.

Runde 28: Die Farbtemperatur senkt ``xrandr --output NAME --gamma r:g:b``.
Das wirkt direkt auf die Grafikkarte, ein Compositor ist nicht noetig. Die
Helligkeit des Bildschirms laesst sich so nicht aendern; dafuer gibt es auf
einem Schreibtisch keinen Weg ohne Compositor.

Reine Logik hier: Stärke zu Gamma, Zeitfenster, Konfiguration.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable, Sequence

VERSION = "1.0"

STAERKE_MAX = 100
STAERKE_STANDARD = 60
VON_STANDARD = "21:00"
BIS_STANDARD = "07:00"

Runner = Callable[[Sequence[str]], tuple[int, str]]


def staerke_begrenzen(wert: object) -> int:
    """Stärke auf 0 bis 100 begrenzen. Unsinn wird zum Standard."""
    try:
        zahl = int(wert)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return STAERKE_STANDARD
    return max(0, min(STAERKE_MAX, zahl))


def gamma_fuer(staerke: int) -> tuple[float, float, float]:
    """Gamma fuer eine Stärke. Rot bleibt, Gruen sinkt leicht, Blau stark."""
    s = staerke_begrenzen(staerke) / STAERKE_MAX
    return (1.0, round(1.0 - 0.20 * s, 3), round(1.0 - 0.45 * s, 3))


def gamma_text(staerke: int) -> str:
    """Der Wert, den xrandr --gamma erwartet: 1.000:0.880:0.730"""
    return ":".join(f"{wert:.3f}" for wert in gamma_fuer(staerke))


def uhrzeit_minuten(text: str) -> int:
    """'21:00' zu 1260. Unsinn ergibt -1."""
    try:
        stunde_text, minute_text = text.strip().split(":", 1)
        stunde, minute = int(stunde_text), int(minute_text)
    except (AttributeError, ValueError):
        return -1
    if not (0 <= stunde <= 23 and 0 <= minute <= 59):
        return -1
    return stunde * 60 + minute


def im_fenster(jetzt: float, von: str = VON_STANDARD, bis: str = BIS_STANDARD) -> bool:
    """Liegt die Uhrzeit im Nachtfenster? Ueber Mitternacht ist erlaubt."""
    start, ende = uhrzeit_minuten(von), uhrzeit_minuten(bis)
    if start < 0 or ende < 0 or start == ende:
        return False
    lokal = time.localtime(jetzt)
    jetzt_minuten = lokal.tm_hour * 60 + lokal.tm_min
    if start < ende:
        return start <= jetzt_minuten < ende
    return jetzt_minuten >= start or jetzt_minuten < ende


@dataclass(frozen=True)
class Nachtlicht:
    """Einstellungen des Nachtlichts."""

    an: bool = False
    staerke: int = STAERKE_STANDARD
    von: str = VON_STANDARD
    bis: str = BIS_STANDARD

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Nachtlicht":
        return replace(self, **changes)

    def beschreibung(self) -> str:
        return (
            f"NACHTLICHT an={'ja' if self.an else 'nein'} staerke={self.staerke} "
            f"von={self.von} bis={self.bis} gamma={gamma_text(self.staerke)}"
        )

    @classmethod
    def from_dict(cls, roh: object) -> "Nachtlicht":
        if not isinstance(roh, dict):
            return cls()

        def zeit(name: str, standard: str) -> str:
            wert = str(roh.get(name) or standard)
            return wert if uhrzeit_minuten(wert) >= 0 else standard

        an = roh.get("an")
        return cls(
            an=an if isinstance(an, bool) else False,
            staerke=staerke_begrenzen(roh.get("staerke", STAERKE_STANDARD)),
            von=zeit("von", VON_STANDARD),
            bis=zeit("bis", BIS_STANDARD),
        )


def pfad(heim: str | Path | None = None) -> Path:
    basis = Path(heim).expanduser() if heim else Path.home()
    return basis / ".config" / "lucavis" / "nachtlicht.json"


def laden(heim: str | Path | None = None) -> Nachtlicht:
    try:
        roh = json.loads(pfad(heim).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Nachtlicht()
    return Nachtlicht.from_dict(roh)


def speichern(einstellung: Nachtlicht, heim: str | Path | None = None) -> Path:
    ziel = pfad(heim)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(
        json.dumps(einstellung.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return ziel


def ausgaenge(run: Runner) -> list[str]:
    """Alle verbundenen Bildschirme aus xrandr --current."""
    code, ausgabe = run(["xrandr", "--current"])
    if code != 0:
        return []
    namen: list[str] = []
    for zeile in ausgabe.splitlines():
        if " connected" not in zeile:
            continue
        name = zeile.split()[0].strip()
        if name:
            namen.append(name)
    return namen


def setzen(run: Runner, ausgang: str, staerke: int) -> tuple[int, str]:
    """Gamma fuer einen Ausgang setzen. Gibt den Exit-Code zurueck."""
    return run(["xrandr", "--output", ausgang, "--gamma", gamma_text(staerke)])


def zuruecksetzen(run: Runner, ausgang: str) -> tuple[int, str]:
    return run(["xrandr", "--output", ausgang, "--gamma", "1.000:1.000:1.000"])


def anwenden(run: Runner, einstellung: Nachtlicht) -> list[str]:
    """Nachtlicht an oder aus. Gibt eine Zeile je Bildschirm zurueck."""
    zeilen: list[str] = []
    for ausgang in ausgaenge(run):
        if einstellung.an:
            code, _ = setzen(run, ausgang, einstellung.staerke)
        else:
            code, _ = zuruecksetzen(run, ausgang)
        zeilen.append(
            f"NACHTLICHT bildschirm={ausgang} "
            f"{'gamma=' + gamma_text(einstellung.staerke) if einstellung.an else 'gamma=normal'} "
            f"ergebnis={'ok' if code == 0 else 'nein'}"
        )
    if not zeilen:
        zeilen.append("NACHTLICHT nein grund=kein bildschirm")
    return zeilen


def jetzt_anwenden(
    run: Runner,
    einstellung: Nachtlicht,
    jetzt: float | None = None,
) -> list[str]:
    """Im Zeitfenster an, sonst aus. Fuer die Wache alle paar Minuten."""
    zeit = time.time() if jetzt is None else jetzt
    gewuenscht = einstellung.an and im_fenster(zeit, einstellung.von, einstellung.bis)
    return anwenden(run, einstellung.with_(an=gewuenscht))
