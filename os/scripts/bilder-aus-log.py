#!/usr/bin/env python3
"""Holt die Beweisbilder aus einem Job-Protokoll.

Seit Runde 26 laedt der Workflow keine Artefakte mehr hoch (der Speicher bei
GitHub ist voll). Stattdessen steht jedes Beweisbild als Base64 im Protokoll:

    BILD-BASE64 beginn name=bios-fb-rot bytes=12345
    iVBORw0KGgoAAAANSUhEUg...
    BILD-BASE64 ende name=bios-fb-rot

Dieses Programm liest ein solches Protokoll und schreibt die Bilder als PNG in
einen Ordner. Ausgabe je Bild eine Zeile:

    BILD name=bios-fb-rot datei=belege/bios-fb-rot.png bytes=12345

Nur Standardbibliothek.
"""

from __future__ import annotations

import argparse
import base64
import re
import sys
from pathlib import Path

BEGINN = re.compile(r"BILD-BASE64 beginn name=(\S+) bytes=(\d+)")
ENDE = re.compile(r"BILD-BASE64 ende name=(\S+)")
# GitHub stellt jeder Protokollzeile einen Zeitstempel voran. Der gehoert nicht
# in die Base64-Daten.
ZEITSTEMPEL = re.compile(r"^\s*[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z?\s?")


def bilder_aus_text(text: str) -> list[tuple[str, bytes]]:
    """Alle vollstaendigen Bildbloecke als (Name, Bytes), in der Reihenfolge."""
    ergebnis: list[tuple[str, bytes]] = []
    name: str | None = None
    puffer: list[str] = []
    for zeile in text.splitlines():
        zeile = ZEITSTEMPEL.sub("", zeile, count=1)
        treffer = BEGINN.search(zeile)
        if treffer:
            name = treffer.group(1)
            puffer = []
            continue
        ende = ENDE.search(zeile)
        if ende and name is not None and ende.group(1) == name:
            roh = "".join(puffer).strip()
            try:
                daten = base64.b64decode(roh, validate=True)
            except (ValueError, TypeError):
                daten = b""
            if daten:
                ergebnis.append((name, daten))
            name = None
            puffer = []
            continue
        if name is not None:
            puffer.append(zeile.strip())
    return ergebnis


def main(argv: list[str] | None = None) -> int:
    taster = argparse.ArgumentParser(description="Beweisbilder aus einem Protokoll holen")
    taster.add_argument("--log", required=True, help="Job-Protokoll (Text)")
    taster.add_argument("--ordner", required=True, help="Zielordner fuer die PNGs")
    args = taster.parse_args(argv)

    log = Path(args.log)
    if not log.is_file():
        print(f"FEHLER: {log} fehlt", file=sys.stderr)
        return 2
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 2
    bilder = bilder_aus_text(text)
    if not bilder:
        print("BILD keine Bilder im Protokoll")
        return 1
    ziel = Path(args.ordner)
    try:
        ziel.mkdir(parents=True, exist_ok=True)
    except OSError as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 2
    for name, daten in bilder:
        datei = ziel / f"{name}.png"
        try:
            datei.write_bytes(daten)
        except OSError as fehler:
            print(f"FEHLER: {datei}: {fehler}", file=sys.stderr)
            return 2
        print(f"BILD name={name} datei={datei} bytes={len(daten)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
