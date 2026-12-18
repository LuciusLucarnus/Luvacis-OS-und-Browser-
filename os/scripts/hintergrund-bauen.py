#!/usr/bin/env python3
"""Baut das Hintergrundbild von Lucavis als PNG.

Runde 27: Das ISO hatte den Hintergrund als SVG. xfdesktop braucht dafuer
einen SVG-Leser (librsvg). Fehlt der, bleibt der Desktop schwarz. Darum
entsteht das Bild beim Bau als PNG, mit reiner Standardbibliothek. Kein
Pillow, kein ImageMagick, kein Netz.

Das Bild ist 1280x800 Pixel (der Bildschirm des Boot-Tests) und hat drei
Merkmale: einen Farbverlauf von dunklem Blau nach hellem Blau, eine breite
diagonale Bahn in Petrol und einen hellen Ring rechts oben. Dadurch hat der
Abzug viele Farben und eine Mehrheit, die nicht schwarz ist.

Ausgabe auf stdout:

    HINTERGRUND-BILD breite=1280 hoehe=800 farben=4321 bytes=54321 datei=...

Exit 0 bei Erfolg, 2 bei falschen Angaben.
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

BREITE = 1280
HOEHE = 800


def farbe_an(x: int, y: int, breite: int, hoehe: int) -> tuple[int, int, int]:
    """Die Farbe an einer Stelle: Verlauf, diagonale Bahn, Ring."""
    # Verlauf: oben dunkles Marineblau, unten helleres Blau.
    t = y / max(1, hoehe - 1)
    rot = 10 + int(26 * t)
    gruen = 28 + int(48 * t)
    blau = 62 + int(96 * t)

    # Diagonale Bahn: Abstand zur Geraden x = y * breite / hoehe.
    abstand = abs(x - y * breite / hoehe)
    if abstand < 170:
        naehe = 1.0 - abstand / 170.0
        rot = int(rot + 24 * naehe)
        gruen = int(gruen + 96 * naehe)
        blau = int(blau + 92 * naehe)

    # Ring rechts oben: ein heller Kranz um (0.72 * breite, 0.30 * hoehe).
    dx = x - int(0.72 * breite)
    dy = y - int(0.30 * hoehe)
    radius = (dx * dx + dy * dy) ** 0.5
    if 150 <= radius <= 205:
        naehe = 1.0 - abs(radius - 178) / 28.0
        naehe = max(0.0, min(1.0, naehe))
        rot = int(rot + 170 * naehe)
        gruen = int(gruen + 150 * naehe)
        blau = int(blau + 110 * naehe)

    return (
        max(0, min(255, rot)),
        max(0, min(255, gruen)),
        max(0, min(255, blau)),
    )


def bild_bytes(breite: int, hoehe: int) -> tuple[bytes, int]:
    """Die Pixel als RGB-Zeilen, dazu die Zahl der verschiedenen Farben."""
    zeilen = bytearray()
    farben: set[bytes] = set()
    for y in range(hoehe):
        for x in range(breite):
            pixel = bytes(farbe_an(x, y, breite, hoehe))
            farben.add(pixel)
            zeilen += pixel
    return bytes(zeilen), len(farben)


def png_schreiben(breite: int, hoehe: int, pixel: bytes, ziel: Path) -> int:
    """Schreibt ein PNG (8 Bit, RGB) und gibt die Dateigroesse zurueck."""

    def block(art: bytes, daten: bytes) -> bytes:
        return (
            struct.pack(">I", len(daten))
            + art
            + daten
            + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
        )

    kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0)
    # Jede Zeile bekommt ein Filter-Byte 0 (kein Filter).
    schritt = breite * 3
    roh = bytearray()
    for y in range(hoehe):
        roh.append(0)
        roh += pixel[y * schritt : (y + 1) * schritt]
    daten = (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", kopf)
        + block(b"IDAT", zlib.compress(bytes(roh), 9))
        + block(b"IEND", b"")
    )
    ziel.write_bytes(daten)
    return len(daten)


def main() -> int:
    taster = argparse.ArgumentParser(description="Hintergrundbild als PNG bauen")
    taster.add_argument("--ausgabe", required=True, help="Ziel-PNG")
    taster.add_argument("--breite", type=int, default=BREITE)
    taster.add_argument("--hoehe", type=int, default=HOEHE)
    args = taster.parse_args()

    if args.breite <= 0 or args.hoehe <= 0:
        print("FEHLER: Breite und Hoehe muessen groesser als 0 sein.", file=sys.stderr)
        return 2

    pixel, farben = bild_bytes(args.breite, args.hoehe)
    ziel = Path(args.ausgabe)
    if ziel.parent and not ziel.parent.is_dir():
        ziel.parent.mkdir(parents=True, exist_ok=True)
    groesse = png_schreiben(args.breite, args.hoehe, pixel, ziel)
    print(
        f"HINTERGRUND-BILD breite={args.breite} hoehe={args.hoehe} "
        f"farben={farben} bytes={groesse} datei={ziel}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
