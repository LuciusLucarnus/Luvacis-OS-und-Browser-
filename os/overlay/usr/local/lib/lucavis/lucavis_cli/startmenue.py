"""Befehlszeile fuer das Lucavis-Startmenue (Runde 29)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from lucavis_core import startmenue as kern


def _ordner(argumente: list[str] | None) -> list[Path] | None:
    if not argumente:
        return None
    return [Path(p) for p in argumente]


def main(argv: list[str] | None = None) -> int:
    taster = argparse.ArgumentParser(description="Lucavis-Startmenue")
    taster.add_argument("--liste", action="store_true", help="Programmnamen ausgeben")
    taster.add_argument("--json", action="store_true", help="Menuedaten als JSON")
    taster.add_argument("--suche", metavar="BEGRIFF", help="lokal suchen und Namen ausgeben")
    taster.add_argument("--ordner", action="append", help="anderer Programmordner (fuer Tests)")
    taster.add_argument("--start", metavar="ID", help="Programm starten (z. B. lucavis-dateien.desktop)")
    args = taster.parse_args(argv)
    ordner = _ordner(args.ordner)

    if args.json:
        print(kern.als_json(ordner))
        return 0
    if args.suche is not None:
        for programm in kern.suchen(ordner, args.suche):
            print(f"{programm.name} ({programm.id})")
        return 0
    if args.liste:
        for programm in kern.programme(ordner):
            print(programm.name)
        return 0
    if args.start:
        alle = kern.sammeln(ordner)
        if args.start not in alle:
            print(f"FEHLER: unbekanntes Programm: {args.start}", file=sys.stderr)
            return 2
        erfolg, meldung = kern.starten(alle[args.start])
        print(meldung)
        return 0 if erfolg else 1

    if not os.environ.get("DISPLAY"):
        print("Kein Bildschirm (DISPLAY fehlt). Ohne Fenster: lucavis-startmenue --liste", file=sys.stderr)
        return 2
    from lucavis_ui.startmenue import run

    return run(ordner=ordner)


if __name__ == "__main__":
    raise SystemExit(main())
