"""Lucavis-Pruefbericht: pruefen, anzeigen, speichern."""

from __future__ import annotations

import argparse
import sys

from lucavis_core import model, pruefbericht


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-pruefbericht",
        description="Prueft das laufende Lucavis und zeigt je Punkt gruen, gelb oder rot.",
    )
    parser.add_argument("--json", action="store_true", help="Bericht als JSON ausgeben und speichern")
    parser.add_argument("--text", action="store_true", help="Bericht als Text ausgeben und speichern")
    parser.add_argument("--speichern", action="store_true", help="nur speichern, nichts ausgeben")
    parser.add_argument("--autostart", action="store_true",
                        help="beim ersten Anmelden einmal schreiben, sonst nichts tun")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Pruefbericht: {model.PRUEFBERICHT_VERSION}")
        print(f"Zustandsdatei: {pruefbericht.state_path()}")
        return 0

    if args.autostart:
        pfad, geschrieben = pruefbericht.autostart_schreiben()
        if geschrieben:
            print(f"Pruefbericht geschrieben: {pfad}")
        return 0

    bericht = pruefbericht.pruefen()
    pfad = pruefbericht.speichern(bericht)

    if args.json:
        print(bericht.json_text(), end="")
        print(f"Gespeichert: {pfad}", file=sys.stderr)
        return 0
    if args.text:
        for zeile in bericht.lines():
            print(zeile)
        print(f"Gespeichert: {pfad}", file=sys.stderr)
        return 0
    if args.speichern:
        print(f"Gespeichert: {pfad}")
        return 0

    from lucavis_ui import pruefbericht as ui

    return ui.run()


if __name__ == "__main__":
    sys.exit(main())
