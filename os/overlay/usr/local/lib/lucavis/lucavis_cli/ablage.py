"""Befehlszeile der Ablage: oeffnen, ablegen, zeigen, an EVE geben."""

from __future__ import annotations

import argparse
import sys
import time

from lucavis_core import ablage, model, profil


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lucavis-ablage",
        description="Ablage: Dateien und Text kurz ablegen. Nur fuer die Sitzung.",
    )
    p.add_argument("dateien", nargs="*", help="Dateien beim Oeffnen gleich ablegen")
    p.add_argument("--hinzufuegen", action="append", default=[], metavar="PFAD",
                   help="Datei ablegen (mehrfach moeglich)")
    p.add_argument("--text", action="append", default=[], metavar="TEXT",
                   help="Text ablegen (mehrfach moeglich)")
    p.add_argument("--liste", action="store_true", help="Eintraege zeigen")
    p.add_argument("--json", action="store_true", help="Eintraege als JSON")
    p.add_argument("--eve", nargs="?", const="", metavar="FRAGE",
                   help="Eintraege an EVE uebergeben, mit optionaler Frage")
    p.add_argument("--entfernen", metavar="KENNUNG", help="einen Eintrag entfernen")
    p.add_argument("--leeren", action="store_true", help="alles leeren")
    p.add_argument("--kurzbefehl-setzen", action="store_true",
                   help="Ctrl+Alt+D in XFCE eintragen")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    return p


def _eintraege() -> list[ablage.Eintrag]:
    """Der Stand des offenen Fensters. Ohne Fenster ist die Ablage leer."""
    if not ablage.fenster_laeuft():
        return []
    return ablage.spiegel_nehmen()


def _auftrag(befehl: str, **felder: object) -> None:
    ablage.anfrage_schreiben(ablage.befehl_bauen(befehl, **felder))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(f"lucavis-ablage {model.ABLAGE_VERSION}")
        print(model.ABLAGE_HINWEIS)
        return 0

    if args.kurzbefehl_setzen:
        ok, text = ablage.kurzbefehl_setzen()
        print(text)
        return 0 if ok else 1

    if args.liste or args.json:
        stand = _eintraege()
        if args.json:
            print(ablage.als_json(stand))
        else:
            print("\n".join(ablage.zeilen(stand)))
        return 0

    name = ablage.profil_erlaubt(profil.load().profile)
    erlaubt, hinweis = name
    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1

    quellen: list[str] = [*args.dateien, *args.hinzufuegen, *args.text]
    laeuft = ablage.fenster_laeuft()

    if args.leeren:
        if laeuft:
            _auftrag("leeren")
        else:
            ablage.spiegel_entfernen()
        print("Ablage geleert.")
        return 0

    if args.entfernen:
        stand = _eintraege()
        rest, meldung = ablage.entfernen(stand, args.entfernen)
        if laeuft and len(rest) != len(stand):
            _auftrag("entfernen", kennung=args.entfernen)
        print(meldung)
        return 0 if len(rest) != len(stand) else 1

    if args.eve is not None:
        if laeuft:
            _auftrag("eve", frage=args.eve)
            print("An EVE uebergeben. Die Frage kommt im EVE-Fenster an.")
            return 0
        stand, _ = ablage.aufnehmen_viele([], quellen, time.time())
        ok, text = ablage.uebergabe(stand, args.eve, "arbeit")
        print(text)
        return 0 if ok else 1

    if laeuft:
        if quellen:
            _auftrag("hinzufuegen", quellen=quellen)
            print(f"{len(quellen)} Eintrag/Eintraege an die offene Ablage gegeben.")
            return 0
        _auftrag("zeigen")
        print("Die Ablage ist schon offen.")
        return 0

    from lucavis_ui import ablage as fenster

    return fenster.run(start=quellen)


if __name__ == "__main__":
    sys.exit(main())
