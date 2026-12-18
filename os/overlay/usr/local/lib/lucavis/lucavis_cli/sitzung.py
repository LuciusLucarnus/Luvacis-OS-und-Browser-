"""Befehlszeile fuer die Sitzung: merken, wiederherstellen, liste, vergessen."""

from __future__ import annotations

import argparse
import time

from lucavis_core import model, profil, sitzung


def _profil(args) -> str:
    if args.profil:
        return sitzung.profil_erlaubt(args.profil)
    return sitzung.profil_erlaubt(profil.load().profile)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lucavis-sitzung",
        description="Offene Fenster merken und beim naechsten Anmelden wieder oeffnen.",
    )
    p.add_argument("--merken", action="store_true", help="offene Fenster jetzt merken")
    p.add_argument("--wiederherstellen", action="store_true", help="gemerkte Fenster oeffnen")
    p.add_argument("--automatisch", action="store_true",
                   help="nur nach einem sauberen Merken oeffnen (fuer den Autostart)")
    p.add_argument("--liste", action="store_true", help="gemerkte Programme zeigen")
    p.add_argument("--json", action="store_true", help="Ausgabe als JSON")
    p.add_argument("--vergessen", action="store_true", help="gemerkte Sitzung loeschen")
    p.add_argument("--max", type=int, metavar="N", help="hoechstens N Programme merken")
    p.add_argument("--profil", choices=["arbeit", "feierabend"], help="Profil fuer diesen Lauf")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    args = p.parse_args(argv)

    if args.version:
        print(f"lucavis-sitzung {model.SITZUNG_VERSION}")
        return 0

    zustand = sitzung.load()
    jetzt = time.time()
    name = _profil(args)

    if args.max is not None:
        zustand, meldung = sitzung.grenze_setzen(zustand, args.max)
        sitzung.save(zustand)
        print(meldung)
        if not (args.merken or args.wiederherstellen or args.liste or args.json
                or args.vergessen):
            return 0

    if args.vergessen:
        zustand, meldung = sitzung.vergessen(zustand)
        sitzung.save(zustand)
        print(meldung)
        return 0

    if args.merken:
        programme = sitzung.fenster_lesen()
        zustand, zeilen = sitzung.merken(zustand, programme, name, jetzt)
        sitzung.save(zustand)
        print("\n".join(zeilen))
        for programm in zustand.profile.get(name, ()):
            print(f"  {programm.befehl}" + (f" — {programm.titel}" if programm.titel else ""))
        return 0

    if args.wiederherstellen:
        if args.automatisch and not sitzung.automatisch(zustand):
            print("Keine sauber gemerkte Sitzung. Nichts geoeffnet.")
            return 0
        zustand, programme, merkmale = sitzung.wiederherstellen(
            zustand, name, jetzt
        )
        sitzung.save(zustand)
        anzahl, fehler = sitzung.starten(programme)
        print(sitzung.hinweis(anzahl))
        for zeile in merkmale + fehler:
            print(f"  {zeile}")
        return 0

    if args.liste or args.json:
        if args.json:
            print(sitzung.als_json(zustand, args.profil))
        else:
            print("\n".join(sitzung.liste(zustand, args.profil)))
        return 0

    from lucavis_ui import sitzung as fenster

    return fenster.run(name)


if __name__ == "__main__":
    raise SystemExit(main())
