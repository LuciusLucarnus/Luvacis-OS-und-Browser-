#!/usr/bin/env python3
"""Prueft Bilder aus dem Boot-Test: Farben zaehlen und ein Urteil geben.

Runde 27: Der Beweis fuer den Hintergrund ist ein VNC-Abzug, den der Lauf
selbst bewertet. Die Regel:

    mehr als 2 Farben  und  die haeufigste Farbe nicht schwarz  ->  ok

Zwei Modi:

    --datei bild.ppm   liest ein P6-PPM (so schreibt vnc-bild.py)
    --png bild.png     liest nur den Kopf eines PNG (Breite, Hoehe, Groesse)

Ausgabe auf stdout, je eine Zeile:

    HINTERGRUND-BILD farben=1234 dominant=12,34,56 anteil=41.5% urteil=ok
    PNG-BILD breite=1280 hoehe=800 bytes=54321

Exit 0 bei Erfolg, 1 bei Urteil "nein", 2 bei fehlenden Angaben.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

SCHWARZ_GRENZE = 24
# Mehr als 2 Farben: 2 bedeutet einfarbig plus eine Kante, das ist kein Bild.
FARBEN_MINIMUM = 3
# Runde 28: Der Hintergrund muss spuerbar Flaeche haben. Ein Fenster auf
# schwarzem Grund belegt nur rund 11 %; darum zaehlt erst ab 10 % Flaeche.
BUNT_MINIMUM = 10.0


def ppm_farben(daten: bytes) -> tuple[int, dict[bytes, int]] | None:
    """Zaehlt die Farben eines P6-PPM."""
    if not daten.startswith(b"P6"):
        return None
    ende = daten.find(b"\n255\n")
    if ende < 0:
        return None
    pixel = daten[ende + 5 :]
    anzahl = len(pixel) // 3
    if anzahl <= 0:
        return None
    zaehler: dict[bytes, int] = {}
    for i in range(0, anzahl * 3, 3):
        farbe = pixel[i : i + 3]
        zaehler[farbe] = zaehler.get(farbe, 0) + 1
    return anzahl, zaehler


def urteil_zeile(zaehler: dict[bytes, int], anzahl: int) -> tuple[str, bool]:
    """Die Zeile fuer das Protokoll und ob das Urteil ok ist."""
    farben = len(zaehler)
    bestes, menge = max(zaehler.items(), key=lambda paar: paar[1])
    rot, gruen, blau = bestes[0], bestes[1], bestes[2]
    anteil = 100.0 * menge / anzahl
    schwarz = max(rot, gruen, blau) <= SCHWARZ_GRENZE
    # Flaeche, die nicht schwarz ist: das ist der sichtbare Hintergrund.
    bunt = 100.0 * sum(
        menge_farbe
        for farbe, menge_farbe in zaehler.items()
        if max(farbe) > SCHWARZ_GRENZE
    ) / anzahl
    if farben < FARBEN_MINIMUM:
        ok, grund = False, f"nur {farben} Farben"
    elif schwarz:
        ok, grund = False, "haeufigste Farbe ist schwarz"
    elif bunt < BUNT_MINIMUM:
        ok, grund = False, f"nur {bunt:.1f}% nicht schwarz"
    else:
        ok, grund = True, "bunt"
    zeile = (
        f"HINTERGRUND-BILD farben={farben} dominant={rot},{gruen},{blau} "
        f"anteil={anteil:.1f}% bunt={bunt:.1f}% "
        f"urteil={'ok' if ok else 'nein'} grund={grund}"
    )
    return zeile, ok


def png_masse(daten: bytes) -> tuple[int, int] | None:
    """Breite und Hoehe aus dem IHDR-Block eines PNG."""
    if not daten.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if len(daten) < 24 or daten[12:16] != b"IHDR":
        return None
    breite, hoehe = struct.unpack(">II", daten[16:24])
    return breite, hoehe


def main() -> int:
    taster = argparse.ArgumentParser(description="Bild aus dem Boot-Test pruefen")
    gruppe = taster.add_mutually_exclusive_group(required=True)
    gruppe.add_argument("--datei", help="PPM (P6) mit dem Abzug")
    gruppe.add_argument("--png", help="PNG, dessen Kopf geprueft wird")
    args = taster.parse_args()

    if args.png:
        pfad = Path(args.png)
        if not pfad.is_file():
            print(f"FEHLER: {pfad} fehlt", file=sys.stderr)
            return 2
        daten = pfad.read_bytes()
        masse = png_masse(daten)
        if masse is None:
            print(f"FEHLER: {pfad} ist kein PNG", file=sys.stderr)
            return 2
        print(f"PNG-BILD breite={masse[0]} hoehe={masse[1]} bytes={len(daten)}")
        return 0

    pfad = Path(args.datei)
    if not pfad.is_file():
        print(f"FEHLER: {pfad} fehlt", file=sys.stderr)
        return 2
    ergebnis = ppm_farben(pfad.read_bytes())
    if ergebnis is None:
        print(f"FEHLER: {pfad} ist kein P6-PPM", file=sys.stderr)
        return 2
    anzahl, zaehler = ergebnis
    zeile, ok = urteil_zeile(zaehler, anzahl)
    print(zeile)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
