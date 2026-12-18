"""Befehlszeile fuer lucavis-eve-einrichten: pruefen, einrichten, Befehl zeigen."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import eve, eve_einrichten, model, profil


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lucavis-eve-einrichten",
        description="EVE einrichten: Ollama pruefen, Modell holen, Key setzen.",
    )
    p.add_argument("--pruefen", action="store_true", help="nur pruefen, nichts aendern")
    p.add_argument("--json", action="store_true", help="Ausgabe als JSON")
    p.add_argument("--befehl", action="store_true", help="Installationsbefehl zeigen")
    p.add_argument("--einrichten", action="store_true", help="Fenster oeffnen (Standard)")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    args = p.parse_args(argv)

    if args.version:
        print(f"lucavis-eve-einrichten {model.EVE_EINRICHTEN_VERSION}")
        return 0

    if args.befehl:
        print(eve_einrichten.befehl_kopieren())
        print(eve_einrichten.start_befehl())
        return 0

    cfg = eve.load()

    if args.pruefen:
        zustand = eve_einrichten.zustand(cfg)
        if args.json:
            print(json.dumps({
                **zustand.als_dict(),
                "ollama_da": eve_einrichten.ollama_da(),
                "key": eve_einrichten.key_status(),
            }, ensure_ascii=False, indent=2))
        else:
            for zeile in zustand.als_text():
                print(zeile)
        return 0

    erlaubt, sperr_hinweis = eve_einrichten.profil_ok(profil.load().profile)
    if not erlaubt:
        print(sperr_hinweis, file=sys.stderr)
        return 1

    from lucavis_ui import eve_einrichten as fenster

    return fenster.run()


if __name__ == "__main__":
    raise SystemExit(main())
