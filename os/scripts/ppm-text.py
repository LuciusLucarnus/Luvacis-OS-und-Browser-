#!/usr/bin/env python3
"""Zeigt ein PPM-Bild als Text, damit ein Bild auch ohne Artefakt lesbar ist.

Der Artefakt-Upload auf GitHub ist in Runde 25 voll ("Artifact storage quota
has been hit"). Darum schreibt der Boot-Test zusaetzlich eine grobe
Textfassung des Bildes ins Job-Protokoll. Helle Flaechen werden zu dichten
Zeichen, dunkle zu Punkten.

Nur Standardbibliothek. Liest P6 (Binaer-PPM) mit maxval 255.
"""

from __future__ import annotations

import argparse
import sys

RAMP = " .:-=+*#%@"


def lies_ppm(daten: bytes) -> tuple[int, int, bytes]:
    """Gibt (breite, hoehe, rgb) zurueck. Wirft ValueError bei falschem Aufbau."""
    if not daten.startswith(b"P6"):
        raise ValueError("kein P6-PPM")
    position = 2
    werte: list[int] = []
    while len(werte) < 3:
        while position < len(daten) and daten[position : position + 1].isspace():
            position += 1
        if position < len(daten) and daten[position : position + 1] == b"#":
            while position < len(daten) and daten[position : position + 1] != b"\n":
                position += 1
            continue
        start = position
        while position < len(daten) and daten[position : position + 1].isdigit():
            position += 1
        if start == position:
            raise ValueError("Kopf unlesbar")
        werte.append(int(daten[start:position]))
    if daten[position : position + 1] != b"\n":
        if daten[position : position + 2] == b"\r\n":
            position += 1
        else:
            raise ValueError("Kopf ohne Zeilenende")
    breite, hoehe, maxval = werte
    if maxval != 255:
        raise ValueError(f"maxval {maxval} wird nicht unterstuetzt")
    rgb = daten[position + 1 :]
    if len(rgb) < breite * hoehe * 3:
        raise ValueError("zu wenige Bilddaten")
    return breite, hoehe, rgb


def als_text(breite: int, hoehe: int, rgb: bytes, spalten: int, zeilen: int) -> list[str]:
    """Mittelt Bloecke und gibt je Block ein Zeichen zurueck."""
    spalten = max(1, spalten)
    zeilen = max(1, zeilen)
    schritt_x = max(1, breite // spalten)
    schritt_y = max(1, hoehe // zeilen)
    ausgabe: list[str] = []
    for zy in range(zeilen):
        y0 = zy * schritt_y
        y1 = min(hoehe, y0 + schritt_y)
        if y0 >= hoehe:
            break
        zeile: list[str] = []
        for zx in range(spalten):
            x0 = zx * schritt_x
            x1 = min(breite, x0 + schritt_x)
            if x0 >= breite:
                break
            summe = 0
            anzahl = 0
            for y in range(y0, y1):
                basis = y * breite * 3
                for x in range(x0, x1):
                    i = basis + x * 3
                    summe += (rgb[i] * 299 + rgb[i + 1] * 587 + rgb[i + 2] * 114) // 1000
                    anzahl += 1
            hell = summe // anzahl if anzahl else 0
            zeile.append(RAMP[min(len(RAMP) - 1, hell * len(RAMP) // 256)])
        ausgabe.append("".join(zeile).rstrip())
    return ausgabe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PPM als Text ausgeben.")
    parser.add_argument("--datei", required=True, help="PPM-Datei (P6)")
    parser.add_argument("--breite", type=int, default=48, help="Spalten")
    parser.add_argument("--hoehe", type=int, default=18, help="Zeilen")
    args = parser.parse_args(argv)
    try:
        with open(args.datei, "rb") as datei:
            daten = datei.read()
        breite, hoehe, rgb = lies_ppm(daten)
    except (OSError, ValueError) as fehler:
        print(f"KEIN-TEXT {args.datei}: {fehler}", file=sys.stderr)
        return 1
    for zeile in als_text(breite, hoehe, rgb, args.breite, args.hoehe):
        print(zeile)
    return 0


if __name__ == "__main__":
    sys.exit(main())
