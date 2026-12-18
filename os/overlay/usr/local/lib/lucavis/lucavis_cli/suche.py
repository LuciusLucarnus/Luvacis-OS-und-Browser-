"""Start der Lucavis-Suche: Fenster, Text oder JSON."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import model, suche


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-suche",
        description="Lucavis-Suche: Programme, Einstellungen, Aufgaben, Dateien, Aktionen.",
    )
    parser.add_argument("frage", nargs="?", default=None, help="Suchtext (ohne: Fenster oeffnen)")
    parser.add_argument("--text", action="store_true", help="Treffer als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="Treffer als JSON mit Begruendung")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Suche: {model.SUCHE_VERSION}")
        return 0

    if args.text or args.json:
        ergebnis = suche.suche(args.frage or "")
        if args.json:
            print(json.dumps(ergebnis.to_dict(), indent=2, ensure_ascii=False))
        else:
            for zeile in ergebnis.als_text():
                print(zeile)
        return 0

    from lucavis_ui import suche as ui

    return ui.run(args.frage)


if __name__ == "__main__":
    sys.exit(main())
