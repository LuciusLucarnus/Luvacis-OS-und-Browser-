"""Tests fuer bilder-aus-log.py (Runde 26).

Der Workflow schreibt die Beweisbilder als Base64 ins Job-Protokoll. Dieses
Programm holt sie heraus. Geprueft werden ein sauberer Block, zwei Bloecke,
ein abgebrochener Block und ein Protokoll ohne Bilder.
"""

from __future__ import annotations

import base64
import importlib.util
import io
import contextlib
import tempfile
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
SKRIPT = WURZEL / "scripts" / "bilder-aus-log.py"

PNG = b"\x89PNG\r\n\x1a\n" + b"Lucavis-Beweis" * 4


def modul():
    spec = importlib.util.spec_from_file_location("bilder_aus_log", SKRIPT)
    geladen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(geladen)
    return geladen


class AusTextTest(unittest.TestCase):
    def setUp(self):
        self.m = modul()

    def block(self, name: str, daten: bytes) -> str:
        roh = base64.b64encode(daten).decode()
        return (
            f"2026-12-10T12:00:00Z BILD-BASE64 beginn name={name} bytes={len(daten)}\n"
            f"{roh}\n"
            f"BILD-BASE64 ende name={name}\n"
        )

    def test_ein_block(self):
        text = "vorher\n" + self.block("bios-fb-rot", PNG) + "nachher\n"
        bilder = self.m.bilder_aus_text(text)
        self.assertEqual(len(bilder), 1)
        self.assertEqual(bilder[0][0], "bios-fb-rot")
        self.assertEqual(bilder[0][1], PNG)

    def test_zwei_bloecke_bleiben_getrennt(self):
        text = self.block("eins", PNG) + self.block("zwei", PNG + b"x")
        bilder = self.m.bilder_aus_text(text)
        self.assertEqual([name for name, _ in bilder], ["eins", "zwei"])

    def test_abgebrochener_block_wird_verworfen(self):
        text = "BILD-BASE64 beginn name=halb bytes=99\naaaa\n"
        self.assertEqual(self.m.bilder_aus_text(text), [])

    def test_ohne_bilder(self):
        self.assertEqual(self.m.bilder_aus_text("nur Text\n"), [])

    def test_zeitstempel_vor_den_zeilen(self):
        roh = base64.b64encode(PNG).decode()
        text = (
            "2026-12-10T12:00:00.1234567Z BILD-BASE64 beginn name=mit-zeit bytes=40\n"
            f"2026-12-10T12:00:00.1234568Z {roh}\n"
            "2026-12-10T12:00:00.1234569Z BILD-BASE64 ende name=mit-zeit\n"
        )
        bilder = self.m.bilder_aus_text(text)
        self.assertEqual(len(bilder), 1)
        self.assertEqual(bilder[0][0], "mit-zeit")
        self.assertEqual(bilder[0][1], PNG)


class AufrufTest(unittest.TestCase):
    def setUp(self):
        self.m = modul()
        self.tmp = tempfile.TemporaryDirectory()
        self.ordner = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_schreibt_png(self):
        log = self.ordner / "log.txt"
        log.write_text(
            "BILD-BASE64 beginn name=test bytes=40\n"
            + base64.b64encode(PNG).decode()
            + "\nBILD-BASE64 ende name=test\n",
            encoding="utf-8",
        )
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            code = self.m.main(["--log", str(log), "--ordner", str(self.ordner / "belege")])
        self.assertEqual(code, 0)
        ziel = self.ordner / "belege" / "test.png"
        self.assertTrue(ziel.is_file())
        self.assertEqual(ziel.read_bytes(), PNG)
        self.assertIn("BILD name=test", puffer.getvalue())

    def test_protokoll_ohne_bilder_ergibt_code_1(self):
        log = self.ordner / "leer.txt"
        log.write_text("nichts\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.m.main(["--log", str(log), "--ordner", str(self.ordner)]), 1)

    def test_fehlendes_protokoll_ergibt_code_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(
                self.m.main(["--log", str(self.ordner / "weg.txt"), "--ordner", str(self.ordner)]),
                2,
            )


if __name__ == "__main__":
    unittest.main()
