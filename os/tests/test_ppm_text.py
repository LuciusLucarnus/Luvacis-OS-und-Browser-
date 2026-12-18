"""Tests fuer ppm-text.py: PPM als Text, damit ein Bild im Log lesbar ist."""

from __future__ import annotations

import io
import contextlib
import importlib.util
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
SKRIPT = WURZEL / "scripts" / "ppm-text.py"


def _modul():
    spec = importlib.util.spec_from_file_location("ppm_text", SKRIPT)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _ppm(breite: int, hoehe: int, farbe: tuple[int, int, int]) -> bytes:
    kopf = f"P6\n{breite} {hoehe}\n255\n".encode()
    return kopf + bytes(farbe) * breite * hoehe


class LeseTest(unittest.TestCase):
    def setUp(self):
        self.modul = _modul()

    def test_kopf_und_daten(self):
        breite, hoehe, rgb = self.modul.lies_ppm(_ppm(4, 3, (255, 255, 255)))
        self.assertEqual((breite, hoehe), (4, 3))
        self.assertEqual(len(rgb), 4 * 3 * 3)

    def test_kommentar_im_kopf(self):
        daten = b"P6\n# gemacht im Test\n2 2\n255\n" + bytes((0, 0, 0)) * 4
        breite, hoehe, _ = self.modul.lies_ppm(daten)
        self.assertEqual((breite, hoehe), (2, 2))

    def test_falsches_format(self):
        with self.assertRaises(ValueError):
            self.modul.lies_ppm(b"P3\n1 1\n255\n0 0 0\n")

    def test_zu_kurze_daten(self):
        with self.assertRaises(ValueError):
            self.modul.lies_ppm(b"P6\n2 2\n255\n" + bytes(3))


class TextTest(unittest.TestCase):
    def setUp(self):
        self.modul = _modul()

    def test_weiss_wird_dichtes_zeichen(self):
        zeilen = self.modul.als_text(8, 8, bytes((255, 255, 255)) * 64, 4, 2)
        self.assertEqual(len(zeilen), 2)
        self.assertTrue(all(zeile and set(zeile) == {"@"} for zeile in zeilen))

    def test_schwarz_wird_punkt(self):
        zeilen = self.modul.als_text(8, 8, bytes(8 * 8 * 3), 4, 2)
        self.assertTrue(all(zeile.strip() == "" for zeile in zeilen))

    def test_rot_ist_hell_genug(self):
        zeilen = self.modul.als_text(4, 4, bytes((255, 0, 0)) * 16, 2, 1)
        self.assertNotEqual(zeilen[0].strip(), "")


class AufrufTest(unittest.TestCase):
    def setUp(self):
        self.modul = _modul()

    def test_aufruf_mit_datei(self):
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner) / "bild.ppm"
            datei.write_bytes(_ppm(16, 16, (255, 0, 0)))
            puffer = io.StringIO()
            with contextlib.redirect_stdout(puffer):
                code = self.modul.main(["--datei", str(datei), "--breite", "6", "--hoehe", "3"])
            self.assertEqual(code, 0)
            self.assertEqual(len(puffer.getvalue().strip().splitlines()), 3)

    def test_fehlende_datei(self):
        puffer = io.StringIO()
        with contextlib.redirect_stderr(puffer):
            code = self.modul.main(["--datei", "/gibt/es/nicht.ppm"])
        self.assertEqual(code, 1)
        self.assertIn("KEIN-TEXT", puffer.getvalue())


if __name__ == "__main__":
    unittest.main()
