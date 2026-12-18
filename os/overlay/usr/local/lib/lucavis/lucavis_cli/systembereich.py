"""Befehlszeile fuer den Systembereich (WLAN, Lautstaerke, Benachrichtigungen)."""

from __future__ import annotations

import argparse
import os
import sys

from lucavis_core import systembereich as kern

MODI = ("wlan", "lautstaerke", "benachrichtigungen")


def main(argv: list[str] | None = None) -> int:
    taster = argparse.ArgumentParser(description="Lucavis-Systembereich")
    taster.add_argument("modus", choices=MODI)
    taster.add_argument("--text", action="store_true", help="nur Status ausgeben")
    taster.add_argument("--setzen", type=int, help="Lautstaerke auf Prozent setzen")
    taster.add_argument("--still", choices=("an", "aus"), help="Benachrichtigungen still schalten")
    args = taster.parse_args(argv)

    if args.setzen is not None:
        erfolg, meldung = kern.lautstaerke_setzen(args.setzen)
        print(meldung)
        return 0 if erfolg else 1
    if args.still is not None:
        erfolg, meldung = kern.dnd_setzen(args.still == "an")
        print(meldung)
        return 0 if erfolg else 1
    if args.text:
        print(kern.text_status(args.modus))
        return 0
    if not os.environ.get("DISPLAY"):
        print(kern.text_status(args.modus))
        return 0
    from lucavis_ui.systembereich import run

    return run(args.modus)


if __name__ == "__main__":
    raise SystemExit(main())
