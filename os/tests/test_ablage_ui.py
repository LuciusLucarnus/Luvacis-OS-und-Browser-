"""Tests fuer das Fenster der Ablage. Ohne GTK."""

import sys
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import ablage
from lucavis_ui import ablage as fenster

JETZT = 1765000000.0


class FensterTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.titel(), "Lucavis-Ablage 12.0")

    def test_zeilen_kommen_aus_dem_kern(self):
        stand = [ablage.eintrag_fuer("Hallo", JETZT)]
        self.assertEqual(fenster.zeilen(stand), ablage.zeilen(stand))

    def test_felder_mit_marken(self):
        fehlt = ablage.Eintrag("datei:/x/weg", "weg.txt", ablage.ART_DATEI, "", fehlt=True)
        self.assertEqual(fenster.felder(fehlt)[3], "Quelle fehlt")
        gross = ablage.Eintrag("datei:/x/g.iso", "g.iso", ablage.ART_VERWEIS,
                               "", 200, gross=True)
        self.assertEqual(fenster.felder(gross)[3], "nur Verweis")
        text = ablage.eintrag_fuer("Hallo", JETZT)
        self.assertEqual(fenster.felder(text)[1], "Text")
        self.assertEqual(fenster.felder(text)[3], "")

    def test_run_ohne_gtk(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            with mock.patch("sys.stderr"):
                self.assertEqual(fenster.run(), 2)

    def test_import_ist_geschuetzt(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("import gi", text)
        self.assertIn("return 2", text)

    def test_knoepfe_und_aktionen(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for teil in ("Oeffnen", "Zeigen", "Kopieren", "Entfernen", "Leeren",
                     "EVE zu diesen Dateien fragen", "Quelle fehlt"):
            self.assertIn(teil, text)

    def test_fenster_nutzt_kern(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for aufruf in ("ablage.aufnehmen_viele", "ablage.entfernen", "ablage.leeren",
                       "ablage.uebergabe", "ablage.spiegel_schreiben", "ablage.bild_pfad"):
            self.assertIn(aufruf, text)

    def test_melden_ohne_notify_send(self):
        with mock.patch("subprocess.Popen", side_effect=OSError("fehlt")):
            fenster._melden("Test")  # darf nicht werfen

    def test_spiegel_wird_beim_ende_geloescht(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("spiegel_entfernen", text)
        self.assertIn("ablage.lock_pfad", text)


if __name__ == "__main__":
    unittest.main()
