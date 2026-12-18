"""Start des Erststarts: mit GTK oder ohne Bildschirm."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import config, effects, erststart, model


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-erststart",
        description="Lucavis erststart: Name, Sprache, Theme, Standardbrowser und Quest.",
    )
    parser.add_argument("--non-interactive", action="store_true",
                        help="alle Schritte ohne Bildschirm durchlaufen")
    parser.add_argument("--name", default=None)
    parser.add_argument("--sprache", default=None)
    parser.add_argument("--theme", default=None)
    parser.add_argument("--browser", default=None)
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--quest", dest="quest", action="store_true", default=None)
    gruppe.add_argument("--no-quest", dest="quest", action="store_false")
    parser.add_argument("--force", action="store_true",
                        help="auch starten, wenn der Erststart schon erledigt ist")
    parser.add_argument("--status", action="store_true",
                        help="nur den Zustand der Konfiguration ausgeben")
    return parser


def status() -> dict[str, object]:
    cfg = config.load()
    return {
        "first_run_done": cfg.first_run_done,
        "name": cfg.name,
        "language": cfg.language,
        "theme": cfg.theme,
        "browser": cfg.browser,
        "quest_enabled": cfg.quest_enabled,
        "quest_url": cfg.quest_url,
        "config_path": str(config.config_path()),
    }


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.status:
        print(json.dumps(status(), indent=2, ensure_ascii=False))
        return 0

    if args.non_interactive:
        werte = {
            "name": args.name,
            "sprache": args.sprache,
            "theme": args.theme,
            "browser": args.browser,
            "quest": args.quest,
        }
        cfg, protokoll = erststart.run_noninteractive(werte)
        for zeile in protokoll:
            print(zeile)
        effects.apply(effects.full_effects(cfg), config.home_dir())
        print(f"Lucavis {model.LUCAVIS_VERSION}: Erststart ohne Bildschirm fertig.")
        return 0

    from lucavis_ui import erststart as ui_erststart

    return ui_erststart.run(["--force"] if args.force else [])


if __name__ == "__main__":
    sys.exit(main())
