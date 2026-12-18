"""Tests fuer os/scripts/xwd-bild.py (Runde 25).

Der Gast zieht mit `xwd -root` das, was X selbst sieht. Hier wird geprueft,
dass der Leser Breite, Hoehe und Farben richtig ausrechnet -- mit einem
selbst gebauten XWD.
"""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent.parent / "scripts" / "xwd-bild.py"


def xwd_bauen(breite: int, hoehe: int, pixel: list[tuple[int, int, int]],
              bpp: int = 32, tiefe: int = 24) -> bytes:
    """Baut ein XWD mit ZPixmap, LSBFirst und BGRX-Pixeln."""
    schritt = breite * (bpp // 8)
    kopf = struct.pack(
        ">25I",
        100,  # header_size (ohne Namen)
        7,  # file_version
        2,  # pixmap_format = ZPixmap
        tiefe,
        breite,
        hoehe,
        0,  # xoffset
        0,  # byte_order = LSBFirst
        32,  # bitmap_unit
        0,  # bitmap_bit_order
        32,  # bitmap_pad
        bpp,
        schritt,
        4,  # visual_class = TrueColor
        0xFF0000,
        0x00FF00,
        0x0000FF,
        8,  # bits_per_rgb
        0,  # colormap_entries
        0,  # ncolors
        breite,
        hoehe,
        0,
        0,
        0,
    )
    daten = bytearray()
    for i in range(breite * hoehe):
        rot, gruen, blau = pixel[i % len(pixel)]
        if bpp == 32:
            daten += bytes((blau, gruen, rot, 0))
        else:
            daten += bytes((blau, gruen, rot))
    return kopf + bytes(daten)


class XwdBildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ordner = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, inhalt: bytes, ziel: str = "aus.ppm") -> subprocess.CompletedProcess:
        pfad = self.ordner / "bild.xwd"
        pfad.write_bytes(inhalt)
        return subprocess.run(
            [
                sys.executable,
                str(SKRIPT),
                "--xwd",
                str(pfad),
                "--ausgabe",
                str(self.ordner / ziel),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_rotes_bild_hat_eine_farbe(self):
        ergebnis = self.lauf(xwd_bauen(6, 4, [(255, 0, 0)]))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=1", ergebnis.stdout)
        self.assertIn("dominant=255,0,0", ergebnis.stdout)

    def test_schwarzes_bild_hat_eine_farbe(self):
        ergebnis = self.lauf(xwd_bauen(4, 3, [(0, 0, 0)]))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=1", ergebnis.stdout)
        self.assertIn("dominant=0,0,0", ergebnis.stdout)

    def test_farben_werden_gezaehlt(self):
        ergebnis = self.lauf(xwd_bauen(2, 2, [(255, 0, 0), (0, 255, 0), (0, 0, 255)]))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=3", ergebnis.stdout)

    def test_groesse_steht_in_der_ausgabe(self):
        ergebnis = self.lauf(xwd_bauen(5, 7, [(1, 2, 3)]))
        self.assertIn("breite=5", ergebnis.stdout)
        self.assertIn("hoehe=7", ergebnis.stdout)

    def test_ppm_hat_kopf_und_pixel(self):
        self.lauf(xwd_bauen(1, 1, [(10, 20, 30)]))
        daten = (self.ordner / "aus.ppm").read_bytes()
        self.assertTrue(daten.startswith(b"P6\n1 1\n255\n"))
        self.assertEqual(daten[-3:], bytes((10, 20, 30)))

    def test_24_bit_geht_auch(self):
        ergebnis = self.lauf(xwd_bauen(3, 1, [(255, 0, 0)], bpp=24))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=1", ergebnis.stdout)

    def test_zu_kurze_daten_sind_ein_fehler(self):
        inhalt = xwd_bauen(4, 4, [(1, 1, 1)])[:150]
        ergebnis = self.lauf(inhalt)
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("FEHLER", ergebnis.stderr)

    def test_16_bit_wird_abgelehnt(self):
        ergebnis = self.lauf(xwd_bauen(2, 2, [(1, 1, 1)], bpp=16, tiefe=16))
        self.assertEqual(ergebnis.returncode, 3)

    def test_fehlende_datei(self):
        ergebnis = subprocess.run(
            [sys.executable, str(SKRIPT), "--xwd", str(self.ordner / "fehlt.xwd"),
             "--ausgabe", str(self.ordner / "x.ppm")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 2)

    def test_kein_zpixmap_wird_abgelehnt(self):
        inhalt = bytearray(xwd_bauen(2, 2, [(1, 1, 1)]))
        struct.pack_into(">I", inhalt, 8, 1)  # pixmap_format = XYPixmap
        ergebnis = self.lauf(bytes(inhalt))
        self.assertEqual(ergebnis.returncode, 3)


if __name__ == "__main__":
    unittest.main()
