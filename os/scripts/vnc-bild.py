#!/usr/bin/env python3
"""Holt ein Bild vom QEMU-Bildschirm ueber VNC, ohne Zusatzpakete.

Warum: `screendump` am QEMU-Monitor liefert bei diesem Test seit Runde 10 nur
schwarze Bilder. Der VNC-Kanal zeigt dieselbe Flaeche, laesst sich aber
Stueck fuer Stueck abholen. Dieses Werkzeug spricht RFB 3.3, 3.7 und 3.8,
waehlt Security type None, fordert 32 Bit Farbe an, nimmt nur Raw-Bilder und
schreibt ein PPM (P6).

Aufruf:

    python3 vnc-bild.py --host 127.0.0.1 --port 5901 --ausgabe bild.ppm --sekunden 30

Ausgabe auf stdout, genau eine Zeile:

    VNC-BILD breite=1280 hoehe=800 farben=1234 datei=/tmp/bild.ppm

Exit: 0 Bild da, 3 Timeout oder Verbindung verweigert, 1 Protokollfehler,
4 der Server verlangt eine Anmeldung, 2 Aufruffehler.
"""

from __future__ import annotations

import argparse
import socket
import struct
import sys
import time
from pathlib import Path

MAX_FARBEN = 1 << 16
STANDARD_SEKUNDEN = 30


class AuthNoetig(Exception):
    """Der Server verlangt VNC-Authentifizierung (Security type 2)."""


class ProtokollFehler(Exception):
    """Der Server antwortet nicht so, wie RFB es verlangt."""


def _lesen(verbindung: socket.socket, anzahl: int) -> bytes:
    """Liest genau `anzahl` Bytes. Wirft ProtokollFehler bei Verbindungsende."""
    teile = bytearray()
    while len(teile) < anzahl:
        stueck = verbindung.recv(anzahl - len(teile))
        if not stueck:
            raise ProtokollFehler(
                f"Verbindung endet nach {len(teile)} von {anzahl} Bytes"
            )
        teile += stueck
    return bytes(teile)


def _version_waehlen(roh: bytes) -> int:
    """Liest 'RFB 003.008\\n' und gibt 33, 37 oder 38 zurueck."""
    text = roh.decode("ascii", "replace").strip()
    if not text.startswith("RFB "):
        raise ProtokollFehler(f"kein RFB-Gruss: {text!r}")
    try:
        haupt, neben = text[4:].split(".", 1)
        nummer = int(haupt) * 100 + int(neben)
    except (ValueError, IndexError) as fehler:
        raise ProtokollFehler(f"unlesbare Version: {text!r}") from fehler
    for moeglich in (38, 37, 33):
        if nummer >= moeglich:
            return moeglich
    raise ProtokollFehler(f"zu alte VNC-Version: {text!r}")


def _grund_lesen(verbindung: socket.socket) -> str:
    """Liest die Fehlermeldung, die der Server bei Security type 0 schickt."""
    laenge = struct.unpack(">I", _lesen(verbindung, 4))[0]
    if laenge > 4096:
        return "(sehr lange Meldung)"
    return _lesen(verbindung, laenge).decode("latin-1", "replace")


def _anmelden(verbindung: socket.socket) -> None:
    """Handshake bis zum Ende von ServerInit."""
    version = _version_waehlen(_lesen(verbindung, 12))
    verbindung.sendall(f"RFB 003.00{8 if version == 38 else 7 if version == 37 else 3}\n".encode("ascii"))
    if version == 33:
        typ = struct.unpack(">I", _lesen(verbindung, 4))[0]
        if typ == 0:
            raise ProtokollFehler(f"Server lehnt ab: {_grund_lesen(verbindung)}")
        if typ != 1:
            raise AuthNoetig(f"Security type {typ} (z. B. VNC-Passwort) wird nicht unterstuetzt")
    else:
        anzahl = _lesen(verbindung, 1)[0]
        if anzahl == 0:
            raise ProtokollFehler(f"Server lehnt ab: {_grund_lesen(verbindung)}")
        typen = list(_lesen(verbindung, anzahl))
        if 1 in typen:
            verbindung.sendall(bytes([1]))
        elif 2 in typen:
            raise AuthNoetig("Server verlangt VNC-Passwort (Security type 2)")
        else:
            raise ProtokollFehler(f"kein unterstuetzter Security type: {typen}")
        ergebnis = struct.unpack(">I", _lesen(verbindung, 4))[0]
        if ergebnis != 0:
            if ergebnis == 1:
                raise ProtokollFehler(f"Anmeldung abgelehnt: {_grund_lesen(verbindung)}")
            raise ProtokollFehler(f"Anmeldung fehlgeschlagen (Code {ergebnis})")
    verbindung.sendall(bytes([1]))  # ClientInit: shared
    breite, hoehe = struct.unpack(">HH", _lesen(verbindung, 4))
    _lesen(verbindung, 16)  # Pixelformat des Servers; wir setzen unser eigenes
    namenslaenge = struct.unpack(">I", _lesen(verbindung, 4))[0]
    if namenslaenge:
        _lesen(verbindung, min(namenslaenge, 4096))
    if breite == 0 or hoehe == 0:
        raise ProtokollFehler(f"Server meldet leeres Bild ({breite}x{hoehe})")
    _pixelformat_setzen(verbindung)
    _encodings_setzen(verbindung)
    _bild_anfordern(verbindung, breite, hoehe)
    return breite, hoehe


def _pixelformat_setzen(verbindung: socket.socket) -> None:
    # 32 Bit, 24 tief, little-endian, TrueColor, 8 Bit je Kanal, Schichten 16/8/0.
    paket = struct.pack(
        ">BxxxBBBBHHHBBBxxx",
        0, 32, 24, 0, 1, 255, 255, 255, 16, 8, 0,
    )
    verbindung.sendall(paket)


def _encodings_setzen(verbindung: socket.socket) -> None:
    verbindung.sendall(struct.pack(">BxHi", 2, 1, 0))


def _bild_anfordern(verbindung: socket.socket, breite: int, hoehe: int) -> None:
    verbindung.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, breite, hoehe))


def _bild_lesen(verbindung: socket.socket, breite: int, hoehe: int) -> bytearray:
    """Liest Meldungen, bis ein FramebufferUpdate mit Raw-Rechtecken kommt."""
    bild = bytearray(breite * hoehe * 3)
    while True:
        typ = _lesen(verbindung, 1)[0]
        if typ == 1:  # SetColourMapEntries: nicht gebraucht, aber lesen
            _lesen(verbindung, 3)
            anzahl = struct.unpack(">H", _lesen(verbindung, 2))[0]
            _lesen(verbindung, 6 * anzahl)
            continue
        if typ == 2:  # Bell
            continue
        if typ == 3:  # ServerCutText
            _lesen(verbindung, 3)
            laenge = struct.unpack(">I", _lesen(verbindung, 4))[0]
            _lesen(verbindung, laenge)
            continue
        if typ != 0:
            raise ProtokollFehler(f"unbekannte Server-Meldung {typ}")
        _lesen(verbindung, 1)
        anzahl = struct.unpack(">H", _lesen(verbindung, 2))[0]
        for _ in range(anzahl):
            x, y, w, h = struct.unpack(">HHHH", _lesen(verbindung, 8))
            encoding = struct.unpack(">i", _lesen(verbindung, 4))[0]
            if encoding != 0:
                raise ProtokollFehler(
                    f"Server schickt encoding {encoding}; nur Raw (0) wird gelesen"
                )
            roh = _lesen(verbindung, w * h * 4)
            for zeile in range(h):
                ziel = ((y + zeile) * breite + x) * 3
                quelle = zeile * w * 4
                for spalte in range(w):
                    wert = int.from_bytes(
                        roh[quelle + spalte * 4: quelle + spalte * 4 + 4], "little"
                    )
                    bild[ziel + spalte * 3] = (wert >> 16) & 0xFF
                    bild[ziel + spalte * 3 + 1] = (wert >> 8) & 0xFF
                    bild[ziel + spalte * 3 + 2] = wert & 0xFF
        return bild


def farben_zaehlen(bild: bytes) -> int:
    """Zahl der verschiedenen RGB-Werte, hoechstens MAX_FARBEN."""
    gesehen: set[bytes] = set()
    for stelle in range(0, len(bild) - 2, 3):
        gesehen.add(bytes(bild[stelle: stelle + 3]))
        if len(gesehen) >= MAX_FARBEN:
            break
    return len(gesehen)


def ppm_schreiben(datei: Path, breite: int, hoehe: int, bild: bytes) -> None:
    datei.parent.mkdir(parents=True, exist_ok=True)
    kopf = f"P6\n{breite} {hoehe}\n255\n".encode("ascii")
    datei.write_bytes(kopf + bytes(bild))


def bild_holen(host: str, port: int, sekunden: int, datei: Path) -> tuple[int, int, int]:
    """Holt ein Bild und schreibt es. Gibt Breite, Hoehe, Farben zurueck."""
    with socket.create_connection((host, port), timeout=sekunden) as verbindung:
        verbindung.settimeout(sekunden)
        breite, hoehe = _anmelden(verbindung)
        bild = _bild_lesen(verbindung, breite, hoehe)
    farben = farben_zaehlen(bild)
    ppm_schreiben(datei, breite, hoehe, bild)
    return breite, hoehe, farben


def main(argv: list[str] | None = None) -> int:
    zerleger = argparse.ArgumentParser(
        description="Holt ein Bild von einem VNC-Server und schreibt ein PPM."
    )
    zerleger.add_argument("--host", default="127.0.0.1")
    zerleger.add_argument("--port", type=int, default=5901)
    zerleger.add_argument("--ausgabe", required=True)
    zerleger.add_argument("--sekunden", type=int, default=STANDARD_SEKUNDEN)
    args = zerleger.parse_args(argv)
    if args.sekunden <= 0:
        print("FEHLER: --sekunden muss groesser als 0 sein.", file=sys.stderr)
        return 2
    if not 1 <= args.port <= 65535:
        print("FEHLER: --port muss zwischen 1 und 65535 liegen.", file=sys.stderr)
        return 2
    datei = Path(args.ausgabe)
    anfang = time.monotonic()
    try:
        breite, hoehe, farben = bild_holen(args.host, args.port, args.sekunden, datei)
    except AuthNoetig as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 4
    except (socket.timeout, TimeoutError):
        print(
            f"FEHLER: kein Bild in {args.sekunden} s von {args.host}:{args.port}",
            file=sys.stderr,
        )
        return 3
    except (ConnectionRefusedError, ConnectionResetError, OSError) as fehler:
        print(
            f"FEHLER: keine Verbindung zu {args.host}:{args.port}: {fehler}",
            file=sys.stderr,
        )
        return 3
    except ProtokollFehler as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 1
    dauer = time.monotonic() - anfang
    print(
        f"VNC-BILD breite={breite} hoehe={hoehe} farben={farben} "
        f"datei={datei} sekunden={dauer:.1f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
