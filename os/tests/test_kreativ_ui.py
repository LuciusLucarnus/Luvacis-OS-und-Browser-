"""Tests fuer die Kreativ-Seite. Ohne GTK."""

from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import kreativ
from lucavis_ui import kreativ as fenster

QUELLE = Path(fenster.__file__)


class SeiteTest(unittest.TestCase):
    def test_titel_hat_version(self):
        self.assertEqual(fenster.fenster_titel(), "Kreativ 1.0")

    def test_kopf_verspricht_lokales_arbeiten(self):
        text = fenster.kopf_text()
        self.assertIn("auf diesem Rechner", text)
        self.assertIn("keine Messdaten", text)

    def test_launcher_text_ohne_datei(self):
        with tempfile_dir() as tmp:
            with mock.patch.dict("os.environ", {"LUCAVIS_ARTCRAFT_DIR": tmp}):
                text = fenster.launcher_text()
        self.assertIn("nicht im Image", text)

    def test_launcher_text_mit_datei(self):
        with tempfile_dir() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"x")
            import hashlib

            with mock.patch.object(kreativ, "LAUNCHER_SHA256",
                                   hashlib.sha256(b"x").hexdigest()), \
                    mock.patch.dict("os.environ", {"LUCAVIS_ARTCRAFT_DIR": tmp}):
                text = fenster.launcher_text()
        self.assertIn("ist dabei", text)
        self.assertIn("24,1 MB", text)

    def test_gruppen_zeilen_decken_alle_apps(self):
        gruppen = fenster.gruppen_zeilen()
        self.assertEqual(sum(len(zeilen) for _, zeilen in gruppen), 16)
        self.assertIn("Bild und Film", [name for name, _ in gruppen])

    def test_app_zeile_nennt_groesse_und_herkunft(self):
        text = fenster.app_zeile(kreativ.NACH_SLUG["photocraft"])
        self.assertIn("PhotoCraft", text)
        self.assertIn("140 MB", text)
        self.assertIn("mitgeliefert", text)
        ohne = fenster.app_zeile(kreativ.NACH_SLUG["gridcraft"])
        self.assertIn("ueber den Launcher", ohne)

    def test_plan_zeigt_groesse(self):
        self.assertIn("140 MB", " ".join(fenster.plan_zeilen()))
        summe = fenster.plan_summe()
        self.assertIn("397 MB", summe)
        self.assertIn("Netz", summe)

    def test_studio_text_nennt_url(self):
        self.assertIn(kreativ.STUDIO_URL, fenster.studio_text())
        self.assertIn("Cloud", fenster.studio_text())


class StartTest(unittest.TestCase):
    def test_ohne_gtk_exit_2(self):
        with mock.patch.dict(sys.modules, {"gi": None}):
            self.assertEqual(fenster.run(), 2)


class RuhigTest(unittest.TestCase):
    def test_keine_web_ressourcen(self):
        quelle = QUELLE.read_text(encoding="utf-8")
        for verboten in ("urllib", "requests", "socket", "webkit",
                         "http://", "https://raw.", "subprocess"):
            self.assertNotIn(verboten, quelle.lower())

    def test_quelle_ist_parsebar(self):
        ast.parse(QUELLE.read_text(encoding="utf-8"))

    def test_browser_nur_auf_klick(self):
        quelle = QUELLE.read_text(encoding="utf-8")
        self.assertIn("webbrowser.open", quelle)
        # Der Import steht in der Funktion, nicht oben.
        self.assertNotIn("\nimport webbrowser", quelle)

    def test_keine_uhr_und_kein_netz_im_kern(self):
        text = (QUELLE.parent.parent / "lucavis_core/kreativ.py").read_text(encoding="utf-8")
        for verboten in ("urllib", "requests", "socket", "time.time", "datetime"):
            self.assertNotIn(verboten, text)


class tempfile_dir:
    def __enter__(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        return self._tmp.name

    def __exit__(self, *_a):
        self._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
