"""Start der Medien-Ecke: Fenster, Status, Dauer einer Datei."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import medien, model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-medien-ecke",
        description="Medien-Ecke: lokale Musik und Videos. Ohne Netzwerk, ohne Konto.",
    )
    parser.add_argument("--text", action="store_true", help="Status als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="Status als JSON ausgeben")
    parser.add_argument("--ordner", action="append", default=None,
                        help="Ordner oder Datei mitnehmen, mehrfach erlaubt")
    parser.add_argument("--dauer", metavar="DATEI", default=None,
                        help="Laenge einer Datei in Sekunden ausgeben")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Medien-Ecke: {model.MEDIEN_VERSION}")
        print(f"Abspielprogramme: {', '.join(medien.ENGINE_KEYS)}")
        return 0

    if args.dauer is not None:
        from pathlib import Path

        pfad = Path(args.dauer).expanduser()
        if not pfad.is_file():
            print(f"Datei fehlt: {pfad}", file=sys.stderr)
            return 1
        wert = medien.dauer(pfad)
        if wert is None:
            print(f"Dauer nicht lesbar: {pfad.name}")
            return 1
        print(f"{medien.format_dauer(wert)}  ({wert:.1f} Sekunden)  {pfad.name}")
        return 0

    zustand = medien.load()
    liste = medien.Liste(
        titel=tuple(medien.sammeln(args.ordner or [])),
        zufall=zustand.zufall,
        wiederholen=zustand.wiederholen,
        lautstaerke=zustand.lautstaerke,
    )
    liste = medien.reihenfolge_erneuern(liste)
    nummer, position, _ = medien.weiterhoeren(liste, zustand)
    liste = medien.set_index(liste, nummer)

    if args.json:
        daten = {
            "liste": liste.to_dict(),
            "zustand": zustand.to_dict(),
            "weiterhoeren": position,
        }
        print(json.dumps(daten, indent=2, ensure_ascii=False))
        return 0

    if args.text:
        for zeile in medien.summary(liste, zustand):
            print(zeile)
        return 0

    from lucavis_ui import medien as ui

    return ui.run()


if __name__ == "__main__":
    sys.exit(main())
