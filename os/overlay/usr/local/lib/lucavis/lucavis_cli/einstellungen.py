"""Start der Lucavis-Einstellungen."""

from __future__ import annotations

import argparse
import sys

from lucavis_core import config, einstellungen, model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-einstellungen",
        description="Lucavis-Einstellungen: Theme, Browser, Quest, Version.",
    )
    parser.add_argument("--version", action="store_true", help="nur die Version ausgeben")
    parser.add_argument("--status", action="store_true", help="Konfiguration ausgeben")
    parser.add_argument(
        "--zettel-autostart",
        metavar="AN|AUS",
        default=None,
        help="Notizzettel beim Anmelden starten (an) oder nicht (aus)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        return 0

    if args.zettel_autostart is not None:
        ergebnis = einstellungen.set_zettel_autostart(args.zettel_autostart)
        print(ergebnis.meldung)
        return 0 if ergebnis.ok else 1

    if args.status:
        for zeile in einstellungen.version_info(config.load()):
            print(zeile)
        return 0

    from lucavis_ui import einstellungen as ui_einstellungen

    return ui_einstellungen.run()


if __name__ == "__main__":
    sys.exit(main())
