"""Profil wechseln: Arbeitsplatz oder Feierabend. Ein Aufruf, ein Klick."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time

from lucavis_core import config, effects, model, profil


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-profil",
        description="Lucavis-Profil wechseln: Arbeitsplatz oder Feierabend.",
    )
    parser.add_argument("--status", action="store_true", help="Profil als Text ausgeben")
    parser.add_argument("--json", action="store_true", help="Profil als JSON ausgeben")
    parser.add_argument("--toggle", action="store_true", help="Profil umschalten")
    parser.add_argument("--set", dest="setzen", default=None,
                        help="Profil setzen: arbeit oder feierabend")
    parser.add_argument("--anwenden", action="store_true",
                        help="gespeichertes Profil anwenden, ohne es zu aendern")
    parser.add_argument("--version", action="store_true")
    return parser


def _melden(text: str) -> None:
    """Kurze Meldung im Panel. Ohne notify-send nur auf der Konsole."""
    if shutil.which("notify-send") is None:
        return
    try:
        subprocess.run(
            ["notify-send", "--app-name=Lucavis", "Lucavis", text],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(f"Profil: {profil.label(profil.load().profile)}")
        return 0

    zustand = profil.load()
    cfg = config.load()

    if args.json:
        daten = zustand.to_dict()
        daten["label"] = profil.label(zustand.profile)
        print(json.dumps(daten, indent=2, ensure_ascii=False))
        return 0

    if args.status or (not args.toggle and not args.setzen and not args.anwenden):
        for zeile in profil.summary(zustand):
            print(zeile)
        return 0

    if args.anwenden:
        effects.apply(profil.effects_for(zustand, cfg), config.home_dir())
        print(f"Profil angewendet: {profil.label(zustand.profile)}")
        return 0

    if args.setzen is not None:
        neu, meldung = profil.set_profile(zustand, args.setzen, time.time())
    else:
        neu, meldung = profil.toggle(zustand, time.time())

    profil.save(neu)
    effects.apply(profil.effects_for(neu, cfg), config.home_dir())
    print(meldung)
    _melden(meldung)
    return 0


if __name__ == "__main__":
    sys.exit(main())
