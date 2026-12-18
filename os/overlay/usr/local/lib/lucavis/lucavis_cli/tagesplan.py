"""Start des Tagesplans: Fenster, Text oder JSON."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import model, tagesplan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-tagesplan",
        description="Tagesplan: drei Prioritaeten und eine freie Liste. Nur lokal.",
    )
    parser.add_argument("--text", action="store_true", help="den heutigen Plan als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="den heutigen Plan als JSON ausgeben")
    parser.add_argument("--datum", default=None, help="anderer Tag (JJJJ-MM-TT)")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Tagesplan: {model.TAGESPLAN_VERSION}")
        print(f"Zustandsdatei: {tagesplan.state_path()}")
        return 0

    plan = tagesplan.load()
    datum = args.datum or tagesplan.heute()
    if not tagesplan.gueltiges_datum(datum):
        print(f"Datum '{datum}' ist ungueltig. Erwartet: JJJJ-MM-TT.", file=sys.stderr)
        return 1

    if args.json:
        tag = tagesplan.tag_holen(plan, datum)
        daten = {
            "datum": datum,
            "heute": datum == tagesplan.heute(),
            "prioritaeten": [eintrag.to_dict() for eintrag in tagesplan.prioritaeten(tag)],
            "liste": [eintrag.to_dict() for eintrag in tag.liste],
            "start_ansicht_offen": tagesplan.start_ansicht_offen(plan, datum),
        }
        print(json.dumps(daten, indent=2, ensure_ascii=False))
        return 0

    if args.text:
        for zeile in tagesplan.summary(plan, datum):
            print(zeile)
        return 0

    from lucavis_ui import tagesplan as ui

    return ui.run()


if __name__ == "__main__":
    sys.exit(main())
