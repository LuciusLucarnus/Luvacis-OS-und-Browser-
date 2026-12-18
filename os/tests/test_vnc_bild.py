"""Tests fuer vnc-bild.py: Handshake, Raw-Bild, Timeout, Passwort, Aufruf.

Der Test bringt seinen eigenen kleinen RFB-Server mit. Er laeuft nur auf
127.0.0.1 und beendet sich mit dem Test; nichts geht ins Netz.
"""

from __future__ import annotations

import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent.parent / "scripts" / "vnc-bild.py"
PYTHON = sys.executable


def _lesen(verbindung: socket.socket, anzahl: int) -> bytes:
    teile = bytearray()
    while len(teile) < anzahl:
        stueck = verbindung.recv(anzahl - len(teile))
        if not stueck:
            raise ConnectionError("Verbindung zu frueh beendet")
        teile += stueck
    return bytes(teile)


def _muster(breite: int, hoehe: int) -> bytes:
    """Vier Farben als Schachbrett, little-endian BGRX."""
    farben = ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255))
    roh = bytearray()
    for zeile in range(hoehe):
        for spalte in range(breite):
            r, g, b = farben[(zeile // 2 + spalte // 2) % len(farben)]
            roh += struct.pack("<I", (r << 16) | (g << 8) | b)
    return bytes(roh)


class MiniServer:
    """RFB 3.8 ohne Anmeldung, ein Bild, dann Ende."""

    def __init__(self, breite: int = 8, hoehe: int = 6, security: tuple[int, ...] = (1,)):
        self.breite = breite
        self.hoehe = hoehe
        self.security = security
        self.fehler: list[str] = []
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._laufen, daemon=True)

    def starten(self) -> "MiniServer":
        self.thread.start()
        return self

    def schliessen(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass

    def _laufen(self) -> None:
        try:
            verbindung, _ = self.sock.accept()
        except OSError:
            return
        try:
            verbindung.settimeout(5)
            verbindung.sendall(b"RFB 003.008\n")
            _lesen(verbindung, 12)
            verbindung.sendall(bytes([len(self.security)]) + bytes(self.security))
            if 1 not in self.security:
                return  # Auth verlangt: der Client bricht selbst ab
            _lesen(verbindung, 1)
            verbindung.sendall(struct.pack(">I", 0))
            _lesen(verbindung, 1)  # ClientInit
            name = b"Mini"
            verbindung.sendall(
                struct.pack(">HH", self.breite, self.hoehe)
                + struct.pack(">BBBBHHHBBBxxx", 32, 24, 0, 1, 255, 255, 255, 16, 8, 0)
                + struct.pack(">I", len(name))
                + name
            )
            self._befehle_lesen(verbindung)
            verbindung.sendall(
                struct.pack(">BxH", 0, 1)
                + struct.pack(">HHHHi", 0, 0, self.breite, self.hoehe, 0)
                + _muster(self.breite, self.hoehe)
            )
        except (OSError, ConnectionError, struct.error) as fehler:
            self.fehler.append(str(fehler))
        finally:
            try:
                verbindung.close()
            except OSError:
                pass

    def _befehle_lesen(self, verbindung: socket.socket) -> None:
        while True:
            typ = _lesen(verbindung, 1)[0]
            if typ == 0:  # SetPixelFormat
                _lesen(verbindung, 19)
            elif typ == 2:  # SetEncodings
                _lesen(verbindung, 1)
                anzahl = struct.unpack(">H", _lesen(verbindung, 2))[0]
                _lesen(verbindung, 4 * anzahl)
            elif typ == 3:  # FramebufferUpdateRequest
                _lesen(verbindung, 9)
                return
            else:
                raise ConnectionError(f"unerwarteter Befehl {typ}")


def _freier_port() -> int:
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


def _aufruf(port: int, datei: Path, sekunden: int = 5) -> subprocess.CompletedProcess:
    return subprocess.run(
        [PYTHON, str(SKRIPT), "--host", "127.0.0.1", "--port", str(port),
         "--ausgabe", str(datei), "--sekunden", str(sekunden)],
        capture_output=True, text=True, timeout=30, check=False,
    )


class BildHolenTest(unittest.TestCase):
    def test_bild_kommt_an(self):
        server = MiniServer().starten()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                datei = Path(tmp) / "bild.ppm"
                ergebnis = _aufruf(server.port, datei)
                self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
                zeile = ergebnis.stdout.strip()
                self.assertTrue(zeile.startswith("VNC-BILD breite=8 hoehe=6"), zeile)
                self.assertIn("farben=4", zeile)
                rohdaten = datei.read_bytes()
                self.assertTrue(rohdaten.startswith(b"P6\n8 6\n255\n"))
                self.assertEqual(len(rohdaten), len(b"P6\n8 6\n255\n") + 8 * 6 * 3)
                self.assertIn(b"farben=", zeile.encode())
        finally:
            server.schliessen()

    def test_kein_server_ist_schnell_und_klar(self):
        with tempfile.TemporaryDirectory() as tmp:
            ergebnis = _aufruf(_freier_port(), Path(tmp) / "bild.ppm", sekunden=1)
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stderr)
        self.assertIn("keine Verbindung", ergebnis.stderr)

    def test_passwort_wird_abgelehnt(self):
        server = MiniServer(security=(2,)).starten()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                ergebnis = _aufruf(server.port, Path(tmp) / "bild.ppm", sekunden=5)
            self.assertEqual(ergebnis.returncode, 4, ergebnis.stderr)
            self.assertIn("VNC-Passwort", ergebnis.stderr)
        finally:
            server.schliessen()

    def test_falsche_argumente(self):
        ergebnis = subprocess.run(
            [PYTHON, str(SKRIPT), "--port", "keine-zahl", "--ausgabe", "/tmp/x.ppm"],
            capture_output=True, text=True, timeout=30, check=False,
        )
        self.assertEqual(ergebnis.returncode, 2)

    def test_sekunden_null_ist_aufruffehler(self):
        with tempfile.TemporaryDirectory() as tmp:
            ergebnis = _aufruf(_freier_port(), Path(tmp) / "bild.ppm", sekunden=0)
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("--sekunden", ergebnis.stderr)


if __name__ == "__main__":
    unittest.main()
