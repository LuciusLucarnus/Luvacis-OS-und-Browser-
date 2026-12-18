"""Befehlszeile fuer die Kreativ-Seite und den ArtCraft Launcher."""

from __future__ import annotations

import argparse
import json
import sys

from lucavis_core import kreativ, model

WAEHLBAR = {"alle": None, "photocraft": ["photocraft"], "vectorcraft": ["vectorcraft"],
            "filmcraft": ["filmcraft"]}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucavis-kreativ",
        description="Kreativ: ArtCraft Launcher, Katalog und Installation. Nur lokal.",
    )
    parser.add_argument("--liste", action="store_true", help="alle Apps als Text")
    parser.add_argument("--json", action="store_true", help="alles als JSON")
    parser.add_argument("--status", action="store_true", help="Launcher und Groessen")
    parser.add_argument("--studio", action="store_true", help="ArtCraft Studio: warum nicht dabei")
    parser.add_argument("--launcher", action="store_true", help="ArtCraft Launcher starten")
    parser.add_argument("--installieren", metavar="APP", choices=sorted(WAEHLBAR),
                        help="Kreativ-Apps installieren: photocraft, vectorcraft, filmcraft, alle")
    parser.add_argument("--ja", action="store_true", help="den Download wirklich starten")
    parser.add_argument("--pruefen", action="store_true", help="Launcher und Pruefsumme pruefen")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(f"lucavis-kreativ {model.KREATIV_VERSION}")
        print(f"ArtCraft Launcher {kreativ.LAUNCHER_VERSION}, {kreativ.mb(kreativ.LAUNCHER_BYTES)}")
        return 0

    if args.status:
        print(kreativ.kurzfassung())
        print(f"Gesamt mitgeliefert: {kreativ.mb(kreativ.LAUNCHER_BYTES)} "
              f"(nur der Launcher).")
        return 0

    if args.liste or args.json:
        if args.json:
            print(json.dumps(kreativ.als_dict(), ensure_ascii=False, indent=2))
            return 0
        for gruppe, apps in kreativ.gruppen().items():
            print(f"{gruppe}:")
            for app in apps:
                marke = "mitgeliefert" if app.mitgeliefert else "ueber Launcher"
                print(f"  {app.name:12s} {app.macht}")
                print(f"  {'':12s} {app.groesse_text()} ({marke})")
        print()
        print(kreativ.studio_eintrag()["grund"])
        return 0

    if args.studio:
        eintrag = kreativ.studio_eintrag()
        print(f"{eintrag['name']}: {eintrag['url']}")
        print(f"Quellcode: {eintrag['quelle']}")
        print(eintrag["grund"])
        return 0

    if args.launcher:
        ok, text = kreativ.launcher_starten()
        print(text, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    if args.pruefen:
        ok, text = kreativ.launcher_geprueft()
        print(text)
        print(f"Pfad: {kreativ.launcher_pfad()}")
        return 0 if ok else 1

    if args.installieren:
        schluessel = WAEHLBAR[args.installieren]
        apps = kreativ.empfohlene() if schluessel is None else [
            kreativ.NACH_SLUG[s] for s in schluessel]
        ok, text = kreativ.installieren(apps, ja=args.ja)
        print(text, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1

    from lucavis_ui import kreativ as fenster

    return fenster.run()


def launcher_main(argv: list[str] | None = None) -> int:
    """Der kleine Befehl hinter dem Menueeintrag 'ArtCraft Launcher'."""
    parser = argparse.ArgumentParser(prog="lucavis-artcraft",
                                     description="ArtCraft Launcher aus dem Lucavis-Image.")
    parser.add_argument("--start", action="store_true", help="Launcher starten (Standard)")
    parser.add_argument("--pruefen", action="store_true", help="Datei und Pruefsumme pruefen")
    parser.add_argument("--pfad", action="store_true", help="den Pfad zeigen")
    parser.add_argument("--version", action="store_true", help="Version zeigen")
    args = parser.parse_args(argv)

    if args.version:
        print(f"lucavis-artcraft 1.0, Launcher {kreativ.LAUNCHER_VERSION}")
        return 0
    if args.pfad:
        print(kreativ.launcher_pfad())
        return 0
    if args.pruefen:
        ok, text = kreativ.launcher_geprueft()
        print(text)
        return 0 if ok else 1
    ok, text = kreativ.launcher_starten()
    print(text, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
