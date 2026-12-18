"""Befehlszeile fuer EVE: fragen, Status, Einstellungen, Schluessel, Kuerzel."""

from __future__ import annotations

import argparse
import getpass
import json
import sys

from lucavis_core import eve, model, profil


def _key_lesen() -> str:
    if sys.stdin is not None and not sys.stdin.isatty():
        return sys.stdin.readline().strip()
    try:
        return getpass.getpass("Key fuer EVE (wird nicht angezeigt): ").strip()
    except (EOFError, KeyboardInterrupt):
        return ""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="lucavis-eve",
        description="EVE, der Assistent von Lucavis. Standard: Ollama auf diesem Rechner.",
    )
    p.add_argument("--frage", metavar="TEXT", help="Frage stellen und Fenster oeffnen")
    p.add_argument("--toggle", action="store_true", help="EVE oeffnen oder nach vorn holen")
    p.add_argument("--fenster", action="store_true", help="Fenster oeffnen (Standard)")
    p.add_argument("--status", action="store_true", help="Modell und Endpoint pruefen")
    p.add_argument("--json", action="store_true", help="Ausgabe als JSON")
    p.add_argument("--endpoint", metavar="URL", help="Endpoint setzen")
    p.add_argument("--modell", metavar="NAME", help="Modell setzen")
    p.add_argument("--art", choices=list(eve.ARTEN), help="ollama oder openai")
    p.add_argument("--key-setzen", action="store_true", help="Key im Schluesselbund ablegen")
    p.add_argument("--key-loeschen", action="store_true", help="Key aus dem Schluesselbund loeschen")
    p.add_argument("--kurzbefehl-setzen", action="store_true",
                   help="Ctrl+Alt+A in XFCE eintragen")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    args = p.parse_args(argv)

    if args.version:
        print(f"lucavis-eve {model.EVE_VERSION}")
        return 0

    cfg = eve.load()
    erlaubt, sperr_hinweis = eve.profil_erlaubt(profil.load().profile)

    if args.status:
        lage = eve.lage(cfg)
        if args.json:
            print(json.dumps({
                **cfg.to_dict(),
                "erreichbar": lage.erreichbar,
                "modell_da": lage.modell_da,
                "fehler": lage.fehler,
                "hinweis": lage.hinweis,
                "key": eve.schluessel_status(),
                "kurzbefehl": eve.kurzbefehl_lesen()[0],
            }, ensure_ascii=False, indent=2))
        else:
            print(eve.kurz_stand(cfg, lage))
            print(eve.schluessel_status())
            wert, fehler = eve.kurzbefehl_lesen()
            print(f"Kuerzel {eve.KURZBEFEHL}: {wert or fehler}")
        return 0

    if not erlaubt:
        print(sperr_hinweis, file=sys.stderr)
        return 1

    geaendert = False
    if args.endpoint:
        cfg = cfg.with_(endpoint=eve.normalisiere_endpoint(args.endpoint))
        geaendert = True
    if args.modell:
        cfg = cfg.with_(modell=eve.normalisiere_modell(args.modell))
        geaendert = True
    if args.art:
        cfg = cfg.with_(art=eve.normalisiere_art(args.art, cfg.endpoint))
        geaendert = True
    if geaendert:
        ziel = eve.save(cfg)
        print(f"Gespeichert: {ziel}")
        print(f"Endpoint {cfg.endpoint}, Modell {cfg.modell}, Art {cfg.art}.")

    if args.key_setzen:
        ok, text = eve.schluessel_setzen(_key_lesen())
        print(text)
        if not ok:
            return 1

    if args.key_loeschen:
        ok, text = eve.schluessel_loeschen()
        print(text)
        if not ok:
            return 1

    if args.kurzbefehl_setzen:
        ok, text = eve.kurzbefehl_setzen()
        print(text)
        if not ok:
            return 1

    if geaendert or args.key_setzen or args.key_loeschen or args.kurzbefehl_setzen:
        return 0

    from lucavis_ui import eve as fenster

    return fenster.run(frage=args.frage or "", toggle=args.toggle or not args.frage)


if __name__ == "__main__":
    raise SystemExit(main())
