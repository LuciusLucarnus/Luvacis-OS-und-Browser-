"""Tests fuer die Befehlszeile der Ablage."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import ablage as cli
from lucavis_core import ablage

JETZT = 1765000000.0


def lauf(argv, heim, profile="arbeit"):
    with mock.patch.dict(os.environ, {"HOME": str(heim)}), \
            mock.patch("lucavis_cli.ablage.profil.load",
                       return_value=type("P", (), {"profile": profile})()), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--version"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("lucavis-ablage 12.0", aus)
        self.assertIn("nach dem Abmelden ist sie leer", aus)


class ProfilTest(unittest.TestCase):
    def test_feierabend_exit_eins(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, fehler = lauf(["--text", "Hallo"], tmp, profile="feierabend")
        self.assertEqual(code, 1)
        self.assertIn("Arbeitsplatz", fehler)

    def test_liste_ist_auch_im_feierabend_erlaubt(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = lauf(["--liste"], tmp, profile="feierabend")
        self.assertEqual(code, 0)


class ListeTest(unittest.TestCase):
    def test_leer_ohne_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--liste"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Die Ablage ist leer", aus)
        self.assertIn("Nach dem Abmelden", aus)

    def test_leer_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertEqual(daten["eintraege"], [])

    def test_spiegel_wird_nur_mit_fenster_gezeigt(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "spiegel.json"
            ablage.spiegel_schreiben([ablage.eintrag_fuer("Hallo", JETZT)], pfad)
            with mock.patch("lucavis_cli.ablage.ablage.spiegel_nehmen",
                            return_value=[ablage.eintrag_fuer("Hallo", JETZT)]), \
                    mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=True):
                code, aus, _ = lauf(["--liste"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Hallo", aus)


class AuftragTest(unittest.TestCase):
    def test_hinzufuegen_an_offenes_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=True), \
                    mock.patch("lucavis_cli.ablage.ablage.anfrage_schreiben") as schreiben:
                code, aus, _ = lauf(["--hinzufuegen", "/tmp/a.txt"], tmp)
        auftrag = ablage.befehl_lesen(schreiben.call_args[0][0])
        self.assertEqual(code, 0)
        self.assertEqual(auftrag["befehl"], "hinzufuegen")
        self.assertEqual(auftrag["quellen"], ["/tmp/a.txt"])

    def test_leeren(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=False):
                code, aus, _ = lauf(["--leeren"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("geleert", aus)

    def test_entfernen_unbekannt(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=False):
                code, _, _ = lauf(["--entfernen", "gibt-es-nicht"], tmp)
        self.assertEqual(code, 1)


class EveTest(unittest.TestCase):
    def test_eve_mit_dateien_ohne_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / "notiz.txt"
            datei.write_text("Inhalt", encoding="utf-8")
            with mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=False), \
                    mock.patch("lucavis_core.ablage.uebergabe",
                               return_value=(True, "1 Eintrag an EVE uebergeben.")) as uebergabe:
                code, aus, _ = lauf(["--eve", "Was ist das?", str(datei)], tmp)
        self.assertEqual(code, 0)
        self.assertIn("1 Eintrag", aus)
        self.assertEqual(uebergabe.call_args[0][1], "Was ist das?")

    def test_eve_im_feierabend(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf(["--eve", "Frage"], tmp, profile="feierabend")
        self.assertEqual(code, 1)
        self.assertIn("Arbeitsplatz", fehler)


class KuerzelTest(unittest.TestCase):
    def test_kurzbefehl_setzen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_core.ablage.kurzbefehl_setzen",
                            return_value=(True, "Ctrl+Alt+D oeffnet die Ablage.")):
                code, aus, _ = lauf(["--kurzbefehl-setzen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Ctrl+Alt+D", aus)

    def test_kurzbefehl_gescheitert(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_core.ablage.kurzbefehl_setzen",
                            return_value=(False, "xfconf-query fehlt")):
                code, aus, _ = lauf(["--kurzbefehl-setzen"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("fehlt", aus)


class FensterTest(unittest.TestCase):
    def test_ohne_auftrag_startet_das_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.ablage.ablage.fenster_laeuft", return_value=False), \
                    mock.patch("lucavis_ui.ablage.run", return_value=0) as start:
                code, _, _ = lauf([str(Path(tmp) / "a.txt")], tmp)
        self.assertEqual(code, 0)
        self.assertTrue(start.called)
        self.assertEqual(start.call_args[1]["start"], [str(Path(tmp) / "a.txt")])


if __name__ == "__main__":
    unittest.main()
