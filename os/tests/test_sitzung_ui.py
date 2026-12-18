"""Tests fuer das Fenster der Sitzung. Ohne GTK."""

import sys
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import sitzung
from lucavis_ui import sitzung as fenster

JETZT = 1765000000.0


class FensterTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.titel(), "Lucavis-Sitzung 11.0")

    def test_zeilen_zeigen_programme(self):
        z, _ = sitzung.merken(
            sitzung.Zustand(),
            [sitzung.Programm("thunar", "Dateien")],
            "arbeit",
            JETZT,
        )
        text = "\n".join(fenster.zeilen(z, "arbeit"))
        self.assertIn("thunar — Dateien", text)
        self.assertNotIn("Feierabend", text)

    def test_zeilen_zeigen_hinweis(self):
        z = sitzung.Zustand(profile={"arbeit": (sitzung.Programm("thunar"),)}, offen=False)
        text = "\n".join(fenster.zeilen(z, "arbeit"))
        self.assertIn("Letzte Sitzung wiederherstellen", text)

    def test_run_ohne_gtk(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            with mock.patch("sys.stderr"):
                self.assertEqual(fenster.run("arbeit"), 2)

    def test_import_ist_geschuetzt(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("import gi", text)
        self.assertIn("return 2", text)

    def test_fenster_hat_die_knoepfe(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for teil in ("Offene Fenster jetzt merken", "Letzte Sitzung wiederherstellen",
                     "Vergessen", "Schliessen"):
            self.assertIn(teil, text)

    def test_melden_ohne_notify_send(self):
        with mock.patch("subprocess.Popen", side_effect=OSError("fehlt")):
            fenster._melden("Test")  # darf nicht werfen

    def test_fenster_nutzt_kern(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for aufruf in ("sitzung.merken", "sitzung.wiederherstellen", "sitzung.vergessen",
                       "sitzung.fenster_lesen", "sitzung.starten"):
            self.assertIn(aufruf, text)


if __name__ == "__main__":
    unittest.main()
