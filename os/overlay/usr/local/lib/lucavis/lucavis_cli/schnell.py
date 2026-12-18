"""Start der Schnell-Suche: Fenster, Text, JSON oder nur eine Rechnung."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import model, schnell


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-schnell-suche",
        description="Schnell-Suche: Programme, Dateien, Einstellungen, Rechnungen.",
    )
    parser.add_argument("frage", nargs="?", default=None, help="Suchtext (ohne: Fenster oeffnen)")
    parser.add_argument("--text", action="store_true", help="Treffer als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="Treffer als JSON ausgeben")
    parser.add_argument("--rechnen", default=None, help="Nur rechnen, z. B. '12*8'")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Schnell-Suche: {model.SCHNELL_VERSION}")
        return 0

    if args.rechnen is not None:
        wert = schnell.rechne(args.rechnen)
        if wert is None:
            print(f"Keine Rechnung: {args.rechnen}")
            return 1
        print(f"{' '.join(args.rechnen.split())} = {schnell.zahl_text(wert)}")
        return 0

    if args.text or args.json:
        ergebnis = schnell.schnell_suche(args.frage or "")
        if args.json:
            print(json.dumps(ergebnis.to_dict(), indent=2, ensure_ascii=False))
        else:
            for zeile in ergebnis.als_text():
                print(zeile)
        return 0

    from lucavis_ui import schnell as ui

    return ui.run(args.frage, sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
