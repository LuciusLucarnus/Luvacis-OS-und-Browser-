#!/usr/bin/env python3
"""Liest ein XWD-Bild (xwd -root) und schreibt ein PPM.

Nur Standardbibliothek. XWD ist das Format, das `xwd -root` aus dem X-Server
zieht: 25 Felder zu 4 Byte (gross), dann der Fenstername, dann die Farbtabelle,
dann die Pixel. Fuer den Test in Runde 25 zaehlt nur: Wie viele Farben hat das,
was X selbst sieht?

Ausgabe auf stdout:

    XWD-BILD breite=1280 hoehe=800 tiefe=24 farben=3 datei=rot.ppm dominant=255,0,0

Exit 0 bei Erfolg, 2 bei fehlender Datei oder falschem Kopf, 3 bei einem
Pixelformat, das hier nicht vorkommt.
"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path


class XwdFehler(ValueError):
    """Kopf oder Pixel passen nicht zum erwarteten XWD."""


def kopf_lesen(daten: bytes) -> dict[str, int]:
    if len(daten) < 100:
        raise XwdFehler("Datei ist kuerzer als ein XWD-Kopf")
    felder = struct.unpack(">25I", daten[:100])
    namen = [
        "header_size", "file_version", "pixmap_format", "pixmap_depth",
        "pixmap_width", "pixmap_height", "xoffset", "byte_order",
        "bitmap_unit", "bitmap_bit_order", "bitmap_pad", "bits_per_pixel",
        "bytes_per_line", "visual_class", "red_mask", "green_mask",
        "blue_mask", "bits_per_rgb", "colormap_entries", "ncolors",
        "window_width", "window_height", "window_x", "window_y",
        "window_bdrwidth",
    ]
    return dict(zip(namen, felder))


def _kanal(wert: int, maske: int) -> int:
    if not maske:
        return 0
    versatz = (maske & -maske).bit_length() - 1
    breite = maske.bit_length() - versatz
    roh = (wert & maske) >> versatz
    return roh * 255 // ((1 << breite) - 1)


def bild_lesen(pfad: Path) -> tuple[int, int, int, bytearray]:
    """Gibt Breite, Hoehe, Tiefe und RGB-Bytes zurueck."""
    daten = pfad.read_bytes()
    kopf = kopf_lesen(daten)
    breite = kopf["pixmap_width"]
    hoehe = kopf["pixmap_height"]
    if breite <= 0 or hoehe <= 0:
        raise XwdFehler(f"Groesse ist leer: {breite}x{hoehe}")
    if kopf["pixmap_format"] != 2:
        raise XwdFehler("kein ZPixmap (nur ZPixmap wird gelesen)")
    tiefe = kopf["pixmap_depth"]
    bpp = kopf["bits_per_pixel"]
    schritt = kopf["bytes_per_line"]
    if bpp not in (24, 32):
        raise XwdFehler(f"{bpp} Bit je Pixel wird nicht unterstuetzt")
    versatz = kopf["header_size"] + 12 * kopf["ncolors"]
    if versatz + schritt * hoehe > len(daten):
        raise XwdFehler("Pixeldaten sind kuerzer als der Kopf verspricht")
    klein = kopf["byte_order"] == 0
    # Rot/Gruen/Blau aus den Masken; fehlen sie, gilt Blau/Gruen/Rot.
    rot_m, gruen_m, blau_m = kopf["red_mask"], kopf["green_mask"], kopf["blue_mask"]
    if not (rot_m or gruen_m or blau_m):
        rot_m, gruen_m, blau_m = 0xFF0000, 0xFF00, 0xFF
    rgb = bytearray()
    order = "little" if klein else "big"
    for y in range(hoehe):
        start = versatz + y * schritt
        zeile = daten[start : start + breite * (bpp // 8)]
        for i in range(0, len(zeile) - (bpp // 8) + 1, bpp // 8):
            wert = int.from_bytes(zeile[i : i + bpp // 8], order)
            rgb += bytes(
                (_kanal(wert, rot_m), _kanal(wert, gruen_m), _kanal(wert, blau_m))
            )
    return breite, hoehe, tiefe, rgb


def main() -> int:
    taster = argparse.ArgumentParser(description="XWD als PPM")
    taster.add_argument("--xwd", required=True, help="Datei aus xwd -root")
    taster.add_argument("--ausgabe", required=True, help="Ziel-PPM")
    args = taster.parse_args()
    pfad = Path(args.xwd)
    if not pfad.is_file():
        print(f"FEHLER: {pfad} fehlt", file=sys.stderr)
        return 2
    try:
        breite, hoehe, tiefe, rgb = bild_lesen(pfad)
    except (XwdFehler, struct.error) as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 3
    ziel = Path(args.ausgabe)
    farben: dict[bytes, int] = {}
    for i in range(0, len(rgb), 3):
        pixel = bytes(rgb[i : i + 3])
        farben[pixel] = farben.get(pixel, 0) + 1
    kopf = f"P6\n{breite} {hoehe}\n255\n".encode("ascii")
    ziel.write_bytes(kopf + bytes(rgb))
    haeufigstes = max(farben, key=lambda p: farben[p]) if farben else b""
    print(
        f"XWD-BILD breite={breite} hoehe={hoehe} tiefe={tiefe} farben={len(farben)} "
        f"datei={args.ausgabe} dominant={','.join(str(b) for b in haeufigstes)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
