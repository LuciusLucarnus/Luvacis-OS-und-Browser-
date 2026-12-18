#!/usr/bin/env python3
"""Wandelt einen rohen Framebuffer-Abzug aus dem Gast in ein PPM.

Der Boot-Test holt mit dd einen Abzug von /dev/fb0 aus der VM und dazu die
Zeilen aus /sys/class/graphics/fb0 (Name, virtual_size, bits_per_pixel). Hier
entsteht daraus ein Bild, dessen Farben der Test zaehlen kann.

Nur Standardbibliothek. Ausgabe auf stdout:

    FB-BILD breite=1280 hoehe=800 bpp=32 farben=1234 datei=bios-fb.ppm

Exit 0 bei Erfolg, 2 bei fehlenden Angaben, 3 bei nicht unterstuetzter Tiefe,
4 bei zu kurzem Abzug.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def info_lesen(pfad: Path) -> dict[str, str]:
    """Liest die Datei fb.info (Zeilen schluessel=wert)."""
    werte: dict[str, str] = {}
    for zeile in pfad.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in zeile:
            schluessel, wert = zeile.split("=", 1)
            werte[schluessel.strip()] = wert.strip()
    return werte


def masse(info: dict[str, str]) -> tuple[int, int, int]:
    """Breite, Hoehe und Tiefe aus fb.info. Wirft ValueError bei Unsinn."""
    roh = info.get("virtual_size", "")
    teile = roh.replace("x", ",").split(",")
    if len(teile) < 2:
        raise ValueError(f"virtual_size fehlt oder ist falsch: {roh!r}")
    breite, hoehe = int(teile[0]), int(teile[1])
    tiefe = int(info.get("bits_per_pixel", "0") or 0)
    if breite <= 0 or hoehe <= 0:
        raise ValueError(f"Groesse ist leer: {breite}x{hoehe}")
    return breite, hoehe, tiefe


def ppm_schreiben(
    roh: bytes, breite: int, hoehe: int, tiefe: int, ziel: Path
) -> int:
    """Schreibt ein P6-PPM und gibt die Zahl der verschiedenen Farben zurueck.

    Unterstuetzt werden 32 und 24 Bit (Blau/Gruen/Rot/Alpha in dieser
    Reihenfolge, wie der Linux-Framebuffer sie ablegt). 16 Bit und Textmodus
    werden nicht geraten, sondern abgelehnt.
    """
    if tiefe not in (24, 32):
        raise ValueError(f"Tiefe {tiefe} Bit wird nicht unterstuetzt")
    schritt = tiefe // 8
    noetig = breite * hoehe * schritt
    if len(roh) < noetig:
        raise ValueError(f"Abzug zu kurz: {len(roh)} Bytes, {noetig} noetig")
    kopf = f"P6\n{breite} {hoehe}\n255\n".encode("ascii")
    farben: set[bytes] = set()
    zeilen = bytearray()
    # Der Linux-Framebuffer legt die Bytes als Blau, Gruen, Rot (und Alpha)
    # ab. PPM will Rot, Gruen, Blau -- sonst sind Rot und Blau vertauscht.
    for i in range(0, noetig, schritt):
        pixel = bytes((roh[i + 2], roh[i + 1], roh[i]))
        farben.add(pixel)
        zeilen += pixel
    ziel.write_bytes(kopf + bytes(zeilen))
    return len(farben)


def haeufigste_farbe(ppm: Path) -> tuple[tuple[int, int, int], float] | None:
    """Die haeufigste Farbe eines P6-PPM und ihr Anteil in Prozent."""
    try:
        daten = ppm.read_bytes()
    except OSError:
        return None
    kopf_ende = daten.find(b"\n255\n")
    if kopf_ende < 0:
        return None
    pixel = daten[kopf_ende + 5 :]
    anzahl = len(pixel) // 3
    if anzahl <= 0:
        return None
    zaehler: dict[bytes, int] = {}
    for i in range(0, anzahl * 3, 3):
        farbe = pixel[i : i + 3]
        zaehler[farbe] = zaehler.get(farbe, 0) + 1
    bestes, menge = max(zaehler.items(), key=lambda paar: paar[1])
    return (bestes[0], bestes[1], bestes[2]), 100.0 * menge / anzahl


def main() -> int:
    taster = argparse.ArgumentParser(description="Framebuffer-Abzug als PPM")
    taster.add_argument("--roh", required=True, help="Abzug von /dev/fb0")
    taster.add_argument("--info", help="Datei mit virtual_size und bits_per_pixel")
    taster.add_argument("--breite", type=int, help="statt --info")
    taster.add_argument("--hoehe", type=int, help="statt --info")
    taster.add_argument("--tiefe", type=int, help="statt --info")
    taster.add_argument("--ausgabe", required=True, help="Ziel-PPM")
    args = taster.parse_args()

    info: dict[str, str] = {}
    if args.info:
        pfad = Path(args.info)
        if not pfad.is_file():
            print(f"FEHLER: {pfad} fehlt", file=sys.stderr)
            return 2
        info = info_lesen(pfad)
    if args.breite and args.hoehe and args.tiefe:
        breite, hoehe, tiefe = args.breite, args.hoehe, args.tiefe
    else:
        try:
            breite, hoehe, tiefe = masse(info)
        except (ValueError, KeyError) as fehler:
            print(f"FEHLER: {fehler}", file=sys.stderr)
            return 2

    roh_pfad = Path(args.roh)
    if not roh_pfad.is_file():
        print(f"FEHLER: {roh_pfad} fehlt", file=sys.stderr)
        return 2
    roh = roh_pfad.read_bytes()
    try:
        farben = ppm_schreiben(roh, breite, hoehe, tiefe, Path(args.ausgabe))
    except ValueError as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 4 if "zu kurz" in str(fehler) else 3
    print(
        f"FB-BILD breite={breite} hoehe={hoehe} bpp={tiefe} farben={farben} "
        f"name={info.get('name', 'unbekannt')} datei={args.ausgabe}"
    )
    # Runde 26: die haeufigste Farbe und ihr Anteil. So steht im Protokoll,
    # ob der Abzug wirklich rot ist und nicht nur "irgendwie zwei Farben" hat.
    haeufig = haeufigste_farbe(Path(args.ausgabe))
    if haeufig is not None:
        (rot, gruen, blau), anteil = haeufig
        print(f"FB-FARBE dominant={rot},{gruen},{blau} anteil={anteil:.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
