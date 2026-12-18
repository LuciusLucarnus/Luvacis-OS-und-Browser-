"""Befehlszeile fuer den Zwischenablage-Verlauf: Fenster, Liste, Dienst."""

from __future__ import annotations

import argparse
import json
import sys
import time

from lucavis_core import model, profil, zwischenablage as zw


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-zwischenablage",
        description="Zwischenablage-Verlauf: die letzten 30 Kopien. Nur im Arbeitsplatz.",
    )
    parser.add_argument("--liste", action="store_true", help="Eintraege als Text")
    parser.add_argument("--json", action="store_true", help="Eintraege als JSON")
    parser.add_argument("--status", action="store_true", help="nur die Zahlen")
    parser.add_argument("--aufnehmen", action="store_true",
                        help="die Zwischenablage jetzt einmal lesen")
    parser.add_argument("--dienst", action="store_true", help="im Hintergrund mitschreiben")
    parser.add_argument("--kopieren", metavar="ID", help="Eintrag in die Zwischenablage legen")
    parser.add_argument("--entfernen", metavar="ID", help="Eintrag entfernen")
    parser.add_argument("--pinnen", metavar="ID", help="Pin umschalten")
    parser.add_argument("--leeren", action="store_true", help="alles loeschen")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(f"lucavis-zwischenablage {model.ZWISCHENABLAGE_VERSION}")
        print(f"Zustandsdatei: {zw.state_path()}")
        print(f"Kuerzel: {zw.KURZBEFEHL}")
        return 0

    verlauf = zw.laden()

    if args.status:
        daten = verlauf.als_dict()
        print(f"Eintraege: {daten['anzahl']} von {zw.MAX_EINTRAEGE}")
        print(f"Pins: {daten['pins']}")
        print(f"Text: {daten['arten'][zw.ART_TEXT]}   Bild: {daten['arten'][zw.ART_BILD]}")
        return 0

    if args.liste or args.json:
        if args.json:
            print(json.dumps(verlauf.als_dict(), ensure_ascii=False, indent=2))
            return 0
        for nummer, eintrag in enumerate(verlauf.sortiert(), start=1):
            pin = "*" if eintrag.angepinnt else " "
            print(f"{nummer:2d}{pin} {eintrag.titel()}")
            print(f"     {eintrag.vorschau()}")
        if not verlauf.eintraege:
            print("Der Verlauf ist leer.")
        return 0

    erlaubt, hinweis = zw.profil_erlaubt(profil.load().profile)
    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1

    if args.aufnehmen:
        ok, text = zw.aufnehmen(verlauf)
        if ok:
            zw.speichern(verlauf)
        print(text)
        return 0 if ok else 1

    if args.kopieren:
        eintrag = verlauf.finde(args.kopieren)
        if eintrag is None:
            print("Diesen Eintrag gibt es nicht.", file=sys.stderr)
            return 1
        if eintrag.art != zw.ART_TEXT:
            print("Bilder lassen sich hier nicht zurueckkopieren.", file=sys.stderr)
            return 1
        ok, text = zw.text_kopieren(eintrag.als_text())
        print(text)
        return 0 if ok else 1

    if args.entfernen:
        ok, text = verlauf.entfernen(args.entfernen)
        if ok:
            zw.speichern(verlauf)
        print(text, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    if args.pinnen:
        ok, text = verlauf.pinnen(args.pinnen)
        if ok:
            zw.speichern(verlauf)
        print(text, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    if args.leeren:
        ok, text = verlauf.leeren()
        zw.speichern(verlauf)
        print(text)
        return 0 if ok else 1

    if args.dienst:
        if not erlaubt:
            print(hinweis, file=sys.stderr)
            return 1
        return dienst()

    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1

    from lucavis_ui import zwischenablage as fenster

    return fenster.run()


def dienst(intervall: float = 1.0, dauer: float | None = None) -> int:
    """Liest die Zwischenablage im Hintergrund. Endet mit SIGINT/SIGTERM."""
    verlauf = zw.laden()
    start = time.monotonic()
    try:
        while True:
            geaendert, _ = zw.aufnehmen(verlauf)
            if geaendert:
                zw.speichern(verlauf)
            if dauer is not None and time.monotonic() - start >= dauer:
                return 0
            time.sleep(intervall)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
