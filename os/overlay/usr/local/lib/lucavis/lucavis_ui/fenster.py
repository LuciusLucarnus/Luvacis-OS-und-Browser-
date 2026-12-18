"""Aufruf von Fenster-Zurueck: Hotkey, Liste und der Hintergrund-Beobachter.

Kein GTK: Der Hotkey ``Super+Shift+T`` startet das Programm, das Programm
meldet eine Zeile auf stdout. Die Beobachtung laeuft als eigener Prozess
``lucavis-fenster-zurueck --beobachten``.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from lucavis_core import fenster as kern
from lucavis_core import fenster_positionen as orte
from lucavis_core import model

TASTE = "Super+Shift+T"


def titel() -> str:
    return f"Fenster-Zurueck {kern.VERSION}"


def fusszeile() -> str:
    return f"{TASTE} holt das zuletzt geschlossene Fenster zurueck."


# --------------------------------------------------------------------------
# Beobachter im Hintergrund
# --------------------------------------------------------------------------


def _pid_pfad() -> Path:
    heim = Path(os.environ.get("HOME") or "~").expanduser()
    return heim / ".local" / "state" / "lucavis" / "fenster-beobachter.pid"


def beobachter_laeuft() -> bool:
    """Laeuft schon ein Beobachter? Prueft die gemerkte Prozessnummer."""
    try:
        roh = _pid_pfad().read_text(encoding="utf-8").strip()
        nummer = int(roh)
    except (OSError, ValueError):
        return False
    if nummer <= 1:
        return False
    try:
        os.kill(nummer, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _starter_pfad() -> Path:
    """Wo liegt der Starter? Im ISO unter /usr/local/bin, im Test daneben."""
    for kandidat in (Path("/usr/local/bin/lucavis-fenster-zurueck"), Path(sys.argv[0]).resolve()):
        if kandidat.is_file():
            return kandidat
    return Path("/usr/local/bin/lucavis-fenster-zurueck")


def beobachter_starten() -> bool:
    """Startet den Beobachter, wenn er nicht laeuft. Gibt True, wenn er laeuft."""
    if beobachter_laeuft():
        return True
    pfad = _starter_pfad()
    if not pfad.is_file():
        return False
    try:
        prozess = subprocess.Popen(
            [sys.executable, str(pfad), "--beobachten"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except (OSError, ValueError):
        return False
    # Ein sofort gestorbener Start (fehlendes Modul) darf keine Prozessnummer
    # hinterlassen, sonst glaubt der naechste Aufruf an einen Beobachter.
    time.sleep(0.2)
    if prozess.poll() is not None:
        return False
    try:
        ziel = _pid_pfad()
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(str(prozess.pid), encoding="utf-8")
    except OSError:
        return True
    return True


# --------------------------------------------------------------------------
# Aufruf
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-fenster-zurueck",
        description="Holt das zuletzt geschlossene Fenster zurueck.",
    )
    parser.add_argument("--index", type=int, default=0, help="Welcher Eintrag (0 = neuester)")
    parser.add_argument("--beobachten", action="store_true", help="Im Hintergrund Fenster beobachten")
    parser.add_argument("--positionen", action="store_true", help="Gemerkte Fensterpositionen zeigen")
    parser.add_argument(
        "--zurueck-position",
        action="store_true",
        help="Offene Fenster auf ihre vorherige Position setzen",
    )
    parser.add_argument("--liste", action="store_true", help="Geschlossene Fenster auflisten")
    parser.add_argument("--leeren", action="store_true", help="Liste loeschen")
    parser.add_argument("--sekunden", type=float, default=kern.POLL_SEKUNDEN, help="Abstand der Runden")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def beobachte(sekunden: float = kern.POLL_SEKUNDEN, einmal: bool = False) -> int:
    """Beobachtet, bis der Prozess endet. Mit ``einmal`` nur eine Runde."""
    # Zwei Aufgaben in einer Runde: geschlossene Fenster merken (Runde 24) und
    # jede Position mitschreiben (Runde 26). Ohne den zweiten Teil blieb die
    # Liste leer, und Fenster-Zurueck sagte "keine liste".
    beobachter = kern.Beobachter()
    stellen = orte.PositionsBeobachter(jetzt=time.time)
    if einmal:
        beobachter.runde()
        stellen.runde()
        return 0
    try:
        while True:
            for eintrag in beobachter.runde():
                print(f"GESCHLOSSEN titel={kern.titel_fuer(eintrag)} klasse={eintrag.klasse}")
                sys.stdout.flush()
            for position in stellen.runde():
                print(position.beschreibung("neu"))
                sys.stdout.flush()
            time.sleep(max(0.2, sekunden))
    except KeyboardInterrupt:
        return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(titel())
        return 0

    if args.beobachten:
        return beobachte(args.sekunden)

    if args.leeren:
        kern.geschlossene_schreiben([])
        print("FENSTER-ZURUECK liste=leer")
        return 0

    if args.positionen:
        gemerkt = orte.lesen()
        if not gemerkt:
            print("FENSTER-POSITION liste=leer")
            return 1
        for kennung, verlauf in sorted(gemerkt.items()):
            print(verlauf[0].beschreibung(f"verlauf={len(verlauf)}"))
        return 0

    if args.zurueck_position:
        ergebnis = orte.zurueck_setzen()
        if not ergebnis:
            print("FENSTER-POSITION nein grund=keine bewegung")
            return 1
        for zeile in orte.zeilen(ergebnis):
            print(zeile)
        return 0 if all(erfolg for _position, erfolg in ergebnis) else 1

    if args.liste:
        liste = kern.geschlossene_lesen()
        if not liste:
            print("FENSTER-ZURUECK liste=leer")
            return 1
        for nummer, eintrag in enumerate(liste):
            print(f"{nummer}: {kern.beschreibung(eintrag)}")
        return 0

    # Der Beobachter laeuft am besten ab dem Sitzungsstart. Ist er nicht da,
    # startet ihn der erste Hotkey nach; frueher Gesehenes fehlt dann.
    if not beobachter_laeuft():
        beobachter_starten()

    erfolg, meldung = kern.zurueckholen(args.index)
    print(meldung)
    return 0 if erfolg else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
