"""Tests fuer den Fensteraufbau von EVE. Ohne GTK, ohne Netz."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import eve
from lucavis_ui import eve as fenster


class TitelTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.titel(), "Lucavis-EVE 10.0")

    def test_verlauf_zeilen(self):
        verlauf = (eve.Nachricht("user", "Hallo"), eve.Nachricht("assistant", "Servus"))
        self.assertEqual(fenster.verlauf_zeilen(verlauf), ["Du: Hallo", "EVE: Servus"])

    def test_leerer_verlauf(self):
        self.assertEqual(fenster.verlauf_zeilen(()), [])

    def test_verlauf_wird_begrenzt(self):
        verlauf = tuple(eve.Nachricht("user", str(n)) for n in range(fenster.MAX_ANZEIGE + 10))
        self.assertEqual(len(fenster.verlauf_zeilen(verlauf)), fenster.MAX_ANZEIGE)

    def test_kontext_zeilen(self):
        zeilen = fenster.kontext_zeilen("Hallo", ["/tmp/a.txt"], "getippt")
        self.assertIn("Zwischenablage: 5 Zeichen", zeilen[0])
        self.assertIn("Datei: /tmp/a.txt", zeilen[1])
        self.assertIn("Text: 7 Zeichen", zeilen[2])

    def test_ohne_kontext(self):
        self.assertEqual(fenster.kontext_zeilen(), [])

    def test_fehler_text(self):
        text = fenster._fehler_text("HTTP 500", "ollama serve")
        self.assertIn("EVE konnte nicht antworten", text)
        self.assertIn("HTTP 500", text)
        self.assertIn("ollama serve", text)


class SperreTest(unittest.TestCase):
    def test_sperre_frei_und_besetzt(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "eve.lock"
            datei, lage = fenster._sperre(pfad)
            self.assertEqual(lage, "frei")
            self.assertIsNotNone(datei)
            zweite, lage2 = fenster._sperre(pfad)
            self.assertEqual(lage2, "besetzt")
            self.assertIsNone(zweite)
            datei.close()

    def test_sperre_nach_freigabe(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "eve.lock"
            datei, _ = fenster._sperre(pfad)
            datei.close()
            zweite, lage = fenster._sperre(pfad)
            self.assertEqual(lage, "frei")
            zweite.close()


class AufbauTest(unittest.TestCase):
    def test_run_ohne_gtk(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            with mock.patch("sys.stderr"):
                self.assertEqual(fenster.run(), 2)

    def test_import_gi_ist_geschuetzt(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("try:", text)
        self.assertIn("import gi", text)
        self.assertIn("return 2", text)

    def test_fenster_hat_die_wichtigen_knoepfe(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for teil in ("Senden", "Zwischenablage einfuegen", "Datei waehlen",
                     "Verlauf loeschen", "Einstellungen", "Kontext loeschen"):
            self.assertIn(teil, text)

    def test_fenster_nimmt_dateien_an(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("drag_dest_set", text)
        self.assertIn("text/uri-list", text)

    def test_fenster_zeigt_ollama_hinweis(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("als_text()", text)
        self.assertIn("banner", text)

    def test_fenster_zeigt_profil_hinweis(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("profil_erlaubt", text)

    def test_key_wird_nur_gesetzt_nie_angezeigt(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("set_visibility(not geheim)", text)
        self.assertIn("schluessel_setzen", text)

    def test_suche_startet_eve_mit_frage(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("anfrage_nehmen", text)
        self.assertIn("eve.TOGGLE_TEXT", text)


if __name__ == "__main__":
    unittest.main()
