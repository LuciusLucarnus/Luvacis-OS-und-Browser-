"""Tests fuer das Fenster des Zwischenablage-Verlaufs. Ohne GTK."""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import zwischenablage as zw
from lucavis_ui import zwischenablage as fenster

QUELLE = Path(fenster.__file__)


class TitelTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.fenster_titel(), "Zwischenablage 1.0")

    def test_kopf_zeigt_zahlen(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(zw.Eintrag(id="a", text="eins"))
        text = fenster.kopf_text(verlauf)
        self.assertIn("1 von 30", text)
        self.assertIn("0 angepinnt", text)
        self.assertIn("Tippen filtert", text)

    def test_fuss_nennt_die_tasten(self):
        text = fenster.fuss_text()
        for teil in ("Enter", "Esc", "Ctrl+1..9", "Netz"):
            self.assertIn(teil, text)

    def test_zeilen_folgen_dem_filter(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(zw.Eintrag(id="a", text="Apfel"))
        verlauf.hinzufuegen(zw.Eintrag(id="b", text="Birne"))
        self.assertEqual(fenster.zeilen_text(verlauf), ["1 Birne", "2 Apfel"])
        self.assertEqual(fenster.zeilen_text(verlauf, "bir"), ["1 Birne"])


class BildTest(unittest.TestCase):
    def test_ohne_gtk_ist_das_bild_none(self):
        eintrag = zw.Eintrag(id="b", art=zw.ART_BILD, bild="AAAA")
        self.assertIsNone(fenster.bild_laden(None, eintrag))

    def test_kaputtes_bild_ist_kein_absturz(self):
        eintrag = zw.Eintrag(id="b", art=zw.ART_BILD, bild="nicht base64")
        self.assertIsNone(fenster.bild_laden(object(), eintrag))

    def test_text_eintrag_hat_kein_bild(self):
        self.assertIsNone(fenster.bild_laden(object(), zw.Eintrag(id="t", text="x")))


class StartTest(unittest.TestCase):
    def test_ohne_gtk_und_ohne_profil(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            self.assertEqual(fenster.run(), 2)

    def test_feierabend_ohne_gtk(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            self.assertEqual(fenster.run(), 2)


class RuhigTest(unittest.TestCase):
    def test_quelle_ohne_netz_und_musik(self):
        quelle = QUELLE.read_text(encoding="utf-8").lower()
        for verboten in ("urllib", "requests", "socket", "notify-send", "playsound",
                         "gst", "webbrowser"):
            self.assertNotIn(verboten, quelle)
        self.assertIn("windowposition.center", quelle)

    def test_quelle_ist_parsebar(self):
        ast.parse(QUELLE.read_text(encoding="utf-8"))

    def test_tasten_sind_im_quelltext(self):
        quelle = QUELLE.read_text(encoding="utf-8")
        for teil in ("Escape", "Return", "CONTROL_MASK", "grab_focus"):
            self.assertIn(teil, quelle)

    def test_keine_uhrzeit_im_speicher(self):
        quelle = (Path(fenster.__file__).parent.parent / "lucavis_core/zwischenablage.py")
        text = quelle.read_text(encoding="utf-8")
        for verboten in ("time.time", "datetime", "timestamp"):
            self.assertNotIn(verboten, text)


if __name__ == "__main__":
    unittest.main()
