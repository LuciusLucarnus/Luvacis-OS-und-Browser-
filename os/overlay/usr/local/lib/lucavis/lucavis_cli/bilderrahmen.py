"""Befehlszeile des Bilderrahmens: Ordner, Ruhezeit, Uhr, Warten, Start."""

from __future__ import annotations

import argparse
import sys
import time

from lucavis_core import bilderrahmen, model, profil

POLL_SEKUNDEN = 5


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lucavis-bilderrahmen",
        description="Bilderrahmen: eigene Fotos nach einer Ruhezeit. Nur lesen, ohne Netz.",
    )
    p.add_argument("--start", action="store_true", help="den Rahmen jetzt zeigen")
    p.add_argument("--warten", action="store_true",
                   help="auf die Ruhezeit warten und dann starten (Autostart)")
    p.add_argument("--ordner", metavar="PFAD", help="Bildordner setzen")
    p.add_argument("--ruhe", metavar="MINUTEN", help="Ruhezeit in Minuten (1 bis 120)")
    p.add_argument("--uhr", metavar="AN|AUS", help="Uhrzeit in der Ecke an oder aus")
    p.add_argument("--status", action="store_true", help="Einstellungen und Bilder zeigen")
    p.add_argument("--json", action="store_true", help="Einstellungen als JSON")
    p.add_argument("--version", action="store_true", help="Version zeigen")
    return p


def starten(cfg: bilderrahmen.Konfiguration) -> int:
    from lucavis_ui import bilderrahmen as fenster

    return fenster.run(cfg)


def warten(
    cfg: bilderrahmen.Konfiguration,
    run=None,
    schlaf=None,
    start=None,
    max_runden: int | None = None,
    jetzt=None,
) -> int:
    """Wartet auf die Ruhezeit und startet den Rahmen. Fuer Tests offen."""
    pausieren = schlaf or time.sleep
    beginne = start or starten
    runden = 0
    while max_runden is None or runden < max_runden:
        runden += 1
        idle = bilderrahmen.idle_sekunden(run)
        if idle is not None and bilderrahmen.ruhe_erreicht(idle, cfg.ruhe_minuten):
            erlaubt, _hinweis = bilderrahmen.start_erlaubt(
                cfg,
                profil.load().profile,
                fokus=bilderrahmen.fokus_aktiv(),
                vollbild=bilderrahmen.vollbild_aktiv(run),
            )
            if erlaubt:
                beginne(cfg)
        pausieren(POLL_SEKUNDEN)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(f"lucavis-bilderrahmen {model.BILDERRAHMEN_VERSION}")
        print(model.BILDERRAHMEN_HINWEIS)
        return 0

    cfg = bilderrahmen.load()

    if args.ordner is not None:
        cfg, text = bilderrahmen.ordner_setzen(cfg, args.ordner)
        print(text)
        if text.startswith("Kein Ordner"):
            return 1
        bilderrahmen.save(cfg)

    if args.ruhe is not None:
        cfg, text = bilderrahmen.ruhe_setzen(cfg, args.ruhe)
        print(text)
        bilderrahmen.save(cfg)

    if args.uhr is not None:
        cfg, text = bilderrahmen.uhr_setzen(cfg, args.uhr)
        print(text)
        if text.startswith("Die Uhr"):
            return 1
        bilderrahmen.save(cfg)

    if args.status:
        print("\n".join(bilderrahmen.status_text(cfg)))
        return 0

    if args.json:
        print(bilderrahmen.als_json(cfg))
        return 0

    geaendert = any(wert is not None for wert in (args.ordner, args.ruhe, args.uhr))
    if geaendert and not (args.start or args.warten):
        return 0

    if args.warten:
        return warten(cfg)

    erlaubt, hinweis = bilderrahmen.profil_erlaubt(profil.load().profile)
    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1
    if bilderrahmen.fokus_aktiv():
        print(bilderrahmen.FOKUS_HINWEIS, file=sys.stderr)
        return 1
    if bilderrahmen.vollbild_aktiv():
        print(bilderrahmen.VOLLBILD_HINWEIS, file=sys.stderr)
        return 1

    return starten(cfg)


if __name__ == "__main__":
    sys.exit(main())
