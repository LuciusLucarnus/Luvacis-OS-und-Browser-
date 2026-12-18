"""Start der Lucavis-Aktualisierung: Fenster, Pruefung, Installation, Bau."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import aktualisierung, model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-aktualisieren",
        description=(
            "Lucavis-Aktualisierung: Quellen pruefen (ohne root) und nach "
            "Bestaetigung installieren (mit pkexec oder sudo)."
        ),
    )
    parser.add_argument("--pruefen", action="store_true", help="nur pruefen, nichts installieren")
    parser.add_argument("--installieren", action="store_true", help="Aktualisierungen installieren")
    parser.add_argument(
        "--bestaetigen",
        action="store_true",
        help="die Installation ausdruecklich bestaetigen (ohne sie passiert nichts)",
    )
    parser.add_argument("--bau", action="store_true", help="neues ISO im Terminal bauen")
    parser.add_argument("--bausatz", default=None, help="Pfad des Bau-Sets")
    parser.add_argument("--json", action="store_true", help="Ergebnis als JSON ausgeben")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def _pruefung_text(pruefung: aktualisierung.Pruefung) -> list[str]:
    zeilen = [pruefung.hinweis or "Geprueft."]
    zeilen.append(f"Quellen: {', '.join(pruefung.quellen) or 'keine'}")
    for paket in pruefung.pakete[:20]:
        alt = f"{paket.alt} -> " if paket.alt else ""
        zeilen.append(f"  {paket.name}: {alt}{paket.neu} ({paket.quelle})")
    if len(pruefung.pakete) > 20:
        zeilen.append(f"  ... und {len(pruefung.pakete) - 20} weitere")
    return zeilen


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Aktualisierung: {model.AKTUALISIERUNG_VERSION}")
        print(f"Zustandsdatei: {aktualisierung.state_path()}")
        return 0

    if args.bau:
        info = aktualisierung.system_info(bausatz=args.bausatz)
        ok, meldung = aktualisierung.bau_starten(info.bausatz or None)
        print(meldung)
        return 0 if ok else 1

    if args.installieren:
        pruefung = aktualisierung.pruefen()
        if not pruefung.ok:
            print(pruefung.hinweis, file=sys.stderr)
            return 1
        if not args.bestaetigen:
            print(pruefung.hinweis)
            print("Nichts installiert. Fuer die Installation: --bestaetigen")
            return 2
        lauf = aktualisierung.installieren(pruefung, bestaetigt=True)
        stand = aktualisierung.lauf_speichern(lauf)
        if args.json:
            daten = {
                "lauf": lauf.to_dict(),
                "pruefung": pruefung.to_dict(),
                "stand": stand.to_dict(),
            }
            print(json.dumps(daten, indent=2, ensure_ascii=False))
        else:
            print(lauf.hinweis)
            print(aktualisierung.kurz_stand(stand))
        return 0 if lauf.ok else 1

    if args.pruefen:
        pruefung = aktualisierung.pruefen()
        stand = aktualisierung.lauf_speichern(
            aktualisierung.Lauf(
                art=aktualisierung.PRUEFEN,
                zeit=pruefung.zeit,
                ok=pruefung.ok,
                anzahl=pruefung.anzahl,
                hinweis=pruefung.hinweis,
                pakete=tuple(paket.name for paket in pruefung.pakete),
            )
        )
        if args.json:
            daten = {
                "pruefung": pruefung.to_dict(),
                "stand": stand.to_dict(),
                "system": aktualisierung.system_info().to_dict(),
            }
            print(json.dumps(daten, indent=2, ensure_ascii=False))
        else:
            for zeile in _pruefung_text(pruefung):
                print(zeile)
            print(aktualisierung.kurz_stand(stand))
        return 0 if pruefung.ok else 1

    from lucavis_ui import aktualisierung as ui

    return ui.run()


if __name__ == "__main__":
    sys.exit(main())
