"""Start von Quest als Web-App in einem eigenen Browserfenster."""

from __future__ import annotations

import argparse
import os
import sys

from lucavis_core import config, model, quest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-quest",
        description="Oeffnet Quest als Web-App. Quest braucht eine Anmeldung.",
    )
    parser.add_argument("--print-command", action="store_true",
                        help="nur den Startbefehl ausgeben, nichts starten")
    parser.add_argument("--url", default=None, help="andere Adresse als in der Konfiguration")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = config.load()
    url = model.normalize_url(args.url or cfg.quest_url)

    if not cfg.quest_enabled and not args.print_command:
        print("Quest ist in den Lucavis-Einstellungen ausgeschaltet.")
        return 1

    befehl = quest.launcher_for(url, cfg.browser)

    if args.print_command:
        print(" ".join(befehl.argv) if befehl.argv else befehl.hinweis)
        return 0 if befehl.argv else 1

    if not befehl.argv:
        print(befehl.hinweis, file=sys.stderr)
        return 1

    print(befehl.hinweis)
    os.execvp(befehl.argv[0], befehl.argv)
    return 127


if __name__ == "__main__":
    sys.exit(main())
