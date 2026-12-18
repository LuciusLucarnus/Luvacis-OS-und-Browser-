"""Befehlszeile fuer den Klangraum: Presets, Pegel, Mix, Timer, Stand."""

from __future__ import annotations

import argparse
import json
import sys
import time

from lucavis_core import klangraum, model, profil

HINWEIS_ARBEIT = (
    "Der Klangraum ist im Arbeitsplatz ausgeblendet. "
    "Wechsle zum Feierabend, dann ist er da."
)


def _profil_erlaubt() -> bool:
    return not profil.is_arbeit(profil.load().profile)


def _pegel_paar(text: str) -> tuple[str, int]:
    if "=" not in text:
        raise argparse.ArgumentTypeError("Pegel braucht die Form spur=0..100")
    spur, wert = text.split("=", 1)
    try:
        zahl = int(wert)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{wert}' ist keine Zahl") from None
    return spur.strip().lower(), zahl


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lucavis-klangraum",
        description="Ruhige Klaenge, im Programm erzeugt. Ohne Netz, ohne Dateien.",
    )
    p.add_argument("--preset", metavar="NAME",
                   choices=sorted(klangraum.PRESET_KEYS) + ["eigener"],
                   help="Preset anwenden")
    p.add_argument("--pegel", metavar="SPUR=WERT", action="append", type=_pegel_paar,
                   help="eine Spur setzen, 0 bis 100; mehrfach erlaubt")
    p.add_argument("--mix-speichern", action="store_true", help="aktuellen Mix sichern")
    p.add_argument("--mix-laden", action="store_true", help="eigenen Mix laden")
    p.add_argument("--timer", metavar="MINUTEN", help="Einschlaf-Timer: 5, 15, 30, 60 oder aus")
    p.add_argument("--status", action="store_true", help="Stand zeigen")
    p.add_argument("--json", action="store_true", help="Stand als JSON")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    args = p.parse_args(argv)

    if args.version:
        print(f"lucavis-klangraum {model.KLANGRAUM_VERSION}")
        return 0

    zustand = klangraum.load()
    jetzt = time.time()

    if args.status or not any(
        (args.preset, args.pegel, args.mix_speichern, args.mix_laden, args.timer)
    ):
        if args.json:
            print(json.dumps(zustand.to_dict(), ensure_ascii=False, indent=2))
        else:
            print("\n".join(klangraum.text(zustand, jetzt)))
            if not _profil_erlaubt():
                print(HINWEIS_ARBEIT)
        return 0

    if not _profil_erlaubt():
        print(HINWEIS_ARBEIT, file=sys.stderr)
        return 1

    meldungen: list[str] = []
    if args.preset:
        if args.preset == klangraum.EIGENER_MIX:
            zustand, meldung = klangraum.mix_laden(zustand)
        else:
            zustand, meldung = klangraum.preset_anwenden(zustand, args.preset)
        meldungen.append(meldung)
    for spur, wert in args.pegel or []:
        zustand, meldung = klangraum.set_pegel(zustand, spur, wert)
        meldungen.append(meldung)
    if args.mix_speichern:
        zustand, meldung = klangraum.mix_speichern(zustand)
        meldungen.append(meldung)
    if args.mix_laden and not args.preset:
        zustand, meldung = klangraum.mix_laden(zustand)
        meldungen.append(meldung)
    if args.timer is not None:
        zustand, meldung = klangraum.timer_setzen(zustand, args.timer, jetzt)
        meldungen.append(meldung)

    klangraum.save(zustand)
    print("\n".join(meldungen))
    print("\n".join(klangraum.text(zustand, jetzt)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
