"""Start der Ruhe-Ecke: Fenster, Status oder eine WAV-Datei zum Pruefen."""

from __future__ import annotations

import argparse
import json
import sys
import time

from lucavis_core import model, ruhe, ruhe_audio


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-ruhe-ecke",
        description="Ruhe-Ecke: Timer, Umgebungsklaenge und Fokus. Ohne Netzwerk.",
    )
    parser.add_argument("--status", action="store_true", help="Zustand als JSON ausgeben")
    parser.add_argument("--text", action="store_true", help="Zustand als Text ausgeben")
    parser.add_argument("--write-sound", metavar="DATEI", default=None,
                        help="den gewaehlten Klang als WAV schreiben und beenden")
    parser.add_argument("--aufgabe", metavar="TEXT", default=None,
                        help="Aufgabe als Titel setzen und den Timer starten")
    parser.add_argument("--minuten", type=int, default=None,
                        help="Minuten fuer den Timer (Standard: gespeicherter Wert)")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        return 0

    zustand = ruhe.load()
    jetzt = time.time()
    hinweis = ""
    if args.aufgabe is not None:
        zustand, _ = ruhe.set_titel(zustand, args.aufgabe)
        zustand, hinweis = ruhe.start_timer(zustand, jetzt, args.minuten)
        ruhe.save(zustand)
        if not (args.status or args.text):
            print(hinweis)
            hinweis = ""
    zustand, weiter = ruhe.resume_after_restart(zustand, jetzt)
    hinweis = f"{hinweis} {weiter}".strip()

    if args.status:
        daten = zustand.to_dict()
        daten["restzeit"] = ruhe.format_remaining(ruhe.remaining_seconds(zustand, jetzt))
        daten["aufgabe"] = zustand.titel
        daten["hinweis"] = hinweis
        print(json.dumps(daten, indent=2, ensure_ascii=False))
        return 0

    if args.text:
        if hinweis:
            print(hinweis)
        for zeile in ruhe.summary(zustand, jetzt):
            print(zeile)
        return 0

    if args.write_sound:
        pfad = ruhe_audio.write_wav(args.write_sound, zustand.sound)
        print(f"{ruhe.sound_label(zustand.sound)} als WAV geschrieben: {pfad} "
              f"({pfad.stat().st_size} Bytes)")
        return 0

    from lucavis_ui import ruhe as ui_ruhe

    return ui_ruhe.run()


if __name__ == "__main__":
    sys.exit(main())
