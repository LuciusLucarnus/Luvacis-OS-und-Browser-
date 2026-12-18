"""Befehlszeile fuer den Fokus-Modus: starten, beenden, Statistik, Abbruch."""

from __future__ import annotations

import argparse
import json
import sys
import time

from lucavis_core import fokus, model, profil


def runner() -> fokus.Runner:
    import subprocess

    def run(cmd: list[str]) -> tuple[int, str]:
        try:
            ergebnis = subprocess.run(cmd, check=False, capture_output=True, text=True)
        except (FileNotFoundError, PermissionError, OSError):
            return 127, "Befehl nicht gefunden"
        return ergebnis.returncode, ergebnis.stdout

    return run


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lucavis-fokus",
        description="Fokus-Modus: Stoerungen aus, Timer, Tagesstatistik. Ohne Netzwerk.",
    )
    p.add_argument("--kurz", action="store_true", help="25 Minuten")
    p.add_argument("--tief", action="store_true", help="50 Minuten")
    p.add_argument("--frei", action="store_true", help="ohne Ende")
    p.add_argument("--aus", action="store_true", help="Sitzung beenden und alte Werte zurueck")
    p.add_argument("--wiederherstellen", action="store_true",
                   help="nach einem Abbruch die alten Werte zurueckholen")
    p.add_argument("--status", action="store_true", help="kurzer Stand")
    p.add_argument("--statistik", nargs="?", type=int, const=fokus.MAX_TAGE, metavar="TAGE",
                   help="Tagesstatistik, hoechstens 14 Tage")
    p.add_argument("--json", action="store_true", help="Ausgabe als JSON")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    args = p.parse_args(argv)

    if args.version:
        print(f"lucavis-fokus {model.FOKUS_VERSION}")
        return 0

    zustand = fokus.load()
    jetzt = time.time()

    if args.statistik is not None:
        if args.json:
            print(fokus.statistik_json(zustand, args.statistik))
        else:
            print("\n".join(fokus.statistik_text(zustand, args.statistik)))
        return 0

    if args.status:
        if args.json:
            print(json.dumps(zustand.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(fokus.kurz_stand(zustand, jetzt))
            if fokus.angebot(zustand):
                print(fokus.angebot(zustand))
        return 0

    if args.wiederherstellen:
        neu, protokoll = fokus.wiederherstellen(zustand, runner(), jetzt)
        fokus.save(neu)
        print("\n".join(protokoll))
        return 0

    if args.aus:
        neu, protokoll = fokus.stop(zustand, runner(), jetzt)
        fokus.save(neu)
        print("\n".join(protokoll))
        return 0

    laenge = None
    for name, flag in (("kurz", args.kurz), ("tief", args.tief), ("frei", args.frei)):
        if flag:
            laenge = name
    if laenge is None:
        print(fokus.kurz_stand(zustand, jetzt) if zustand.start else "Fokus: aus.")
        print("Start: --kurz, --tief oder --frei. Beenden: --aus. Statistik: --statistik")
        return 0

    erlaubt, hinweis = fokus.profil_erlaubt(profil.load().profile)
    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1

    neu, protokoll = fokus.start(zustand, laenge, runner(), jetzt)
    if fokus.laeuft(neu):
        fokus.save(neu)
    print("\n".join(protokoll))
    print(fokus.kurz_stand(neu, jetzt))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
