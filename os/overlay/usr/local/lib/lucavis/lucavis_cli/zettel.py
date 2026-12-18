"""Start der Notizzettel: Fenster, Text oder neue Zettel."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import model, zettel


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-zettel",
        description="Notizzettel: kleine Zettel auf dem Bildschirm. Nur lokal.",
    )
    parser.add_argument("--neu", action="store_true", help="einen neuen Zettel anlegen")
    parser.add_argument("--zeigen", metavar="ID", default=None, help="einen Zettel nach vorn holen")
    parser.add_argument("--text", action="store_true", help="alle Zettel als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="alle Zettel als JSON ausgeben")
    parser.add_argument("--autostart", action="store_true", help="beim Anmelden starten (intern)")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Notizzettel: {model.ZETTEL_VERSION}")
        print(f"Zustandsdatei: {zettel.state_path()}")
        return 0

    brett = zettel.load()

    if args.text:
        for zeile in zettel.summary(brett):
            print(zeile)
        return 0

    if args.json:
        print(json.dumps(brett.to_dict(), indent=2, ensure_ascii=False))
        return 0

    if args.neu:
        neu, neuer, meldung = zettel.anlegen(brett)
        if neuer is None:
            print(meldung, file=sys.stderr)
            return 1
        zettel.save(neu)
        print(meldung)
        print(f"Zettel {neuer.id} liegt in {zettel.state_path()}")
        return 0

    if args.zeigen is not None and zettel.holen(brett, args.zeigen) is None:
        print(f"Zettel '{args.zeigen}' gibt es nicht.", file=sys.stderr)
        return 1

    from lucavis_ui import zettel as ui

    return ui.run(
        zeigen=args.zeigen,
        autostart=args.autostart,
        neu=not args.autostart and args.zeigen is None,
    )


if __name__ == "__main__":
    sys.exit(main())
