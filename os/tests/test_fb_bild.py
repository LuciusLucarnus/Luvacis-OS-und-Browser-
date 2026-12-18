"""Tests fuer os/scripts/fb-bild.py (Runde 24).

Der Abzug kommt aus der VM: rohe Bytes von /dev/fb0 plus eine Datei mit
virtual_size und bits_per_pixel. Hier wird geprueft, was das Programm daraus
macht -- Groesse, Farben und die Fehlerfaelle.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKRIPT = Path(__file__).resolve().parent.parent / "scripts" / "fb-bild.py"


def roh_bauen(breite: int, hoehe: int, tiefe: int, farben: list[tuple[int, int, int]]) -> bytes:
    """Baut einen Rohpuffer; die Farben werden der Reihe nach gefuellt."""
    schritt = tiefe // 8
    daten = bytearray()
    for i in range(breite * hoehe):
        rot, gruen, blau = farben[i % len(farben)]
        if schritt == 3:
            daten += bytes((blau, gruen, rot))
        else:
            daten += bytes((blau, gruen, rot, 255))
    return bytes(daten)


class FbBildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ordner = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, roh: bytes, info: str, ziel: str = "aus.ppm") -> subprocess.CompletedProcess:
        roh_pfad = self.ordner / "fb.raw"
        roh_pfad.write_bytes(roh)
        info_pfad = self.ordner / "fb.info"
        info_pfad.write_text(info, encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(SKRIPT),
                "--roh",
                str(roh_pfad),
                "--info",
                str(info_pfad),
                "--ausgabe",
                str(self.ordner / ziel),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_32_bit_schreibt_ppm_mit_groesse(self):
        roh = roh_bauen(4, 2, 32, [(255, 0, 0), (0, 255, 0)])
        ergebnis = self.lauf(roh, "name=bochsdrmfb\nvirtual_size=4,2\nbits_per_pixel=32\n")
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("breite=4", ergebnis.stdout)
        self.assertIn("hoehe=2", ergebnis.stdout)
        self.assertIn("name=bochsdrmfb", ergebnis.stdout)
        self.assertIn("datei=", ergebnis.stdout)

    def test_zaehlt_die_farben(self):
        roh = roh_bauen(3, 1, 32, [(10, 20, 30), (40, 50, 60), (70, 80, 90)])
        ergebnis = self.lauf(roh, "virtual_size=3,1\nbits_per_pixel=32\n")
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=3", ergebnis.stdout)

    def test_schwarzer_framebuffer_hat_eine_farbe(self):
        roh = roh_bauen(8, 4, 32, [(0, 0, 0)])
        ergebnis = self.lauf(roh, "virtual_size=8,4\nbits_per_pixel=32\n")
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=1", ergebnis.stdout)

    def test_24_bit_geht_auch(self):
        roh = roh_bauen(2, 2, 24, [(1, 2, 3), (4, 5, 6)])
        ergebnis = self.lauf(roh, "virtual_size=2,2\nbits_per_pixel=24\n")
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("bpp=24", ergebnis.stdout)

    def test_ppm_hat_die_richtigen_pixel(self):
        roh = roh_bauen(1, 1, 32, [(200, 100, 50)])
        self.lauf(roh, "virtual_size=1,1\nbits_per_pixel=32\n")
        daten = (self.ordner / "aus.ppm").read_bytes()
        self.assertTrue(daten.startswith(b"P6\n1 1\n255\n"))
        self.assertEqual(daten[-3:], bytes((200, 100, 50)))

    def test_abzug_zu_kurz_ist_ein_fehler(self):
        ergebnis = self.lauf(b"\x00" * 10, "virtual_size=1280,800\nbits_per_pixel=32\n")
        self.assertEqual(ergebnis.returncode, 4)
        self.assertIn("zu kurz", ergebnis.stderr)

    def test_16_bit_wird_abgelehnt(self):
        ergebnis = self.lauf(b"\x00" * 100, "virtual_size=8,8\nbits_per_pixel=16\n")
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("16", ergebnis.stderr)

    def test_ohne_groesse_ist_ein_fehler(self):
        ergebnis = self.lauf(b"\x00" * 100, "name=unbekannt\n")
        self.assertEqual(ergebnis.returncode, 2)

    def test_mit_angaben_statt_info(self):
        roh_pfad = self.ordner / "fb.raw"
        roh_pfad.write_bytes(roh_bauen(2, 1, 32, [(9, 9, 9)]))
        ergebnis = subprocess.run(
            [
                sys.executable,
                str(SKRIPT),
                "--roh",
                str(roh_pfad),
                "--breite",
                "2",
                "--hoehe",
                "1",
                "--tiefe",
                "32",
                "--ausgabe",
                str(self.ordner / "b.ppm"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("farben=1", ergebnis.stdout)

    def test_fehlende_rohdatei(self):
        ergebnis = subprocess.run(
            [sys.executable, str(SKRIPT), "--roh", str(self.ordner / "fehlt.raw"),
             "--breite", "2", "--hoehe", "1", "--tiefe", "32",
             "--ausgabe", str(self.ordner / "c.ppm")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 2)


if __name__ == "__main__":
    unittest.main()


class DominanteFarbeTest(unittest.TestCase):
    """Runde 26: der Abzug muss sagen, welche Farbe wirklich ueberwiegt."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ordner = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, roh: bytes, info: str) -> subprocess.CompletedProcess:
        (self.ordner / "fb.raw").write_bytes(roh)
        (self.ordner / "fb.info").write_text(info, encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                str(SKRIPT),
                "--roh",
                str(self.ordner / "fb.raw"),
                "--info",
                str(self.ordner / "fb.info"),
                "--ausgabe",
                str(self.ordner / "aus.ppm"),
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_rotes_bild_wird_als_rot_gemeldet(self):
        roh = roh_bauen(16, 16, 32, [(255, 0, 0)])
        ergebnis = self.lauf(roh, "name=rot\nvirtual_size=16,16\nbits_per_pixel=32\n")
        self.assertEqual(ergebnis.returncode, 0)
        self.assertIn("FB-FARBE dominant=255,0,0 anteil=100.0%", ergebnis.stdout)

    def test_schwarzes_bild_bleibt_schwarz(self):
        roh = roh_bauen(8, 8, 32, [(0, 0, 0)])
        ergebnis = self.lauf(roh, "name=schwarz\nvirtual_size=8,8\nbits_per_pixel=32\n")
        self.assertIn("dominant=0,0,0", ergebnis.stdout)
