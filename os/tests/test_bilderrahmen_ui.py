"""Tests fuer das Fenster des Bilderrahmens. Ohne GTK."""

import sys
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import bilderrahmen
from lucavis_ui import bilderrahmen as fenster


class FensterTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.titel(), "Lucavis-Bilderrahmen 13.0")

    def test_hinweis_kommt_aus_dem_kern(self):
        cfg = bilderrahmen.Konfiguration()
        self.assertEqual(fenster.hinweis_zeilen(cfg), bilderrahmen.hinweis(cfg))
        self.assertIn("kein Bildordner", "\n".join(fenster.hinweis_zeilen(cfg)))

    def test_uhr_an_und_aus(self):
        cfg = bilderrahmen.Konfiguration()
        self.assertEqual(len(fenster.uhr(cfg, 1765000000.0)), 5)
        self.assertEqual(fenster.uhr(cfg.with_(uhr=False), 1765000000.0), "")

    def test_run_ohne_gtk(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            with mock.patch("sys.stderr"):
                self.assertEqual(fenster.run(), 2)

    def test_import_ist_geschuetzt(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("import gi", text)
        self.assertIn("return 2", text)

    def test_vollbild_und_eingabe(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for teil in ("fullscreen", "key-press-event", "button-press-event",
                     "motion-notify-event", "scroll-event", "Gtk.main_quit"):
            self.assertIn(teil, text)

    def test_ueberblenden_und_acht_sekunden(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("UEBERBLEND_SEKUNDEN", text)
        self.assertIn("set_opacity", text)
        self.assertIn("BILD_SEKUNDEN", text)
        self.assertGreaterEqual(bilderrahmen.BILD_SEKUNDEN, 8)

    def test_nutzt_den_kern(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for aufruf in ("bilderrahmen.bilder", "bilderrahmen.naechstes_bild",
                       "bilderrahmen.hinweis", "bilderrahmen.uhr_text"):
            self.assertIn(aufruf, text)

    def test_kein_netz_und_kein_schreiben(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        for verboten in ("urllib", "requests", "socket", "write_bytes", "unlink", "rename"):
            self.assertNotIn(verboten, text)


if __name__ == "__main__":
    unittest.main()
