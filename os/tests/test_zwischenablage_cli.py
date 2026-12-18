"""Tests fuer lucavis-zwischenablage: Lesen, Aendern, Profil, Dienst."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import zwischenablage as cli
from lucavis_core import zwischenablage as zw


def lauf(argv, heim, profil_name="arbeit"):
    umgebung = {"HOME": str(heim)}
    with mock.patch.dict(os.environ, umgebung), \
            mock.patch("lucavis_cli.zwischenablage.profil.load",
                       return_value=type("P", (), {"profile": profil_name})()), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


def pfad(heim) -> Path:
    return Path(heim) / ".local/state/lucavis/zwischenablage.json"


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-zwischenablage 1.0", aus.getvalue())
        self.assertIn("Ctrl+Alt+V", aus.getvalue())


class LesenTest(unittest.TestCase):
    def test_leerer_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Eintraege: 0 von 30", aus)

    def test_liste(self):
        with tempfile.TemporaryDirectory() as tmp:
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="a", text="Erster Eintrag"))
            zw.speichern(verlauf, pfad(tmp))
            code, aus, _ = lauf(["--liste"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Erster Eintrag", aus)

    def test_leere_liste_sagt_es(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--liste"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("leer", aus)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="a", text="Text"))
            zw.speichern(verlauf, pfad(tmp))
            code, aus, _ = lauf(["--json"], tmp)
        self.assertEqual(code, 0)
        daten = json.loads(aus)
        self.assertEqual(daten["anzahl"], 1)
        self.assertEqual(daten["arten"]["text"], 1)


class BearbeitenTest(unittest.TestCase):
    def test_pinnen_und_entfernen(self):
        with tempfile.TemporaryDirectory() as tmp:
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="a", text="eins"))
            verlauf.hinzufuegen(zw.Eintrag(id="b", text="zwei"))
            zw.speichern(verlauf, pfad(tmp))
            code, aus, _ = lauf(["--pinnen", "a"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("Angepinnt", aus)
            self.assertTrue(zw.laden(pfad(tmp)).finde("a").angepinnt)
            code, _, _ = lauf(["--entfernen", "b"], tmp)
            self.assertEqual(code, 0)
            self.assertIsNone(zw.laden(pfad(tmp)).finde("b"))

    def test_unbekannte_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf(["--entfernen", "gibtsnicht"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("nicht", fehler)

    def test_leeren(self):
        with tempfile.TemporaryDirectory() as tmp:
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="a", text="eins"))
            zw.speichern(verlauf, pfad(tmp))
            code, aus, _ = lauf(["--leeren"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("geloescht", aus)

    def test_kopieren_setzt_die_zwischenablage(self):
        with tempfile.TemporaryDirectory() as tmp:
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="a", text="zurueck damit"))
            zw.speichern(verlauf, pfad(tmp))
            gesetzt = {}
            with mock.patch.object(cli.zw, "text_kopieren",
                                   side_effect=lambda t, run=None: (gesetzt.setdefault("t", t) or True, "ok")):
                code, _, _ = lauf(["--kopieren", "a"], tmp)
        self.assertEqual(code, 0)
        self.assertEqual(gesetzt["t"], "zurueck damit")

    def test_aufnehmen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(cli.zw, "aufnehmen", return_value=(True, "Text gemerkt.")):
                code, aus, _ = lauf(["--aufnehmen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("gemerkt", aus)


class ProfilTest(unittest.TestCase):
    def test_feierabend_sperrt_das_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf([], tmp, profil_name="feierabend")
        self.assertEqual(code, 1)
        self.assertIn("Arbeitsplatz", fehler)

    def test_feierabend_sperrt_auch_das_aufnehmen(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf(["--aufnehmen"], tmp, profil_name="feierabend")
        self.assertEqual(code, 1)
        self.assertIn("Arbeitsplatz", fehler)

    def test_feierabend_erlaubt_das_lesen(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], tmp, profil_name="feierabend")
        self.assertEqual(code, 0)
        self.assertIn("Eintraege", aus)

    def test_feierabend_sperrt_den_dienst(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, _ = lauf(["--dienst"], tmp, profil_name="feierabend")
        self.assertEqual(code, 1)


class DienstTest(unittest.TestCase):
    def test_dienst_schreibt_und_endet(self):
        with tempfile.TemporaryDirectory() as tmp:
            runden = []

            def aufnehmen(verlauf, run=None, klasse=None):
                runden.append(1)
                verlauf.hinzufuegen(zw.Eintrag(id=f"e{len(runden)}", text=f"Kopie {len(runden)}"))
                return True, "gemerkt"

            with mock.patch.dict(os.environ, {"HOME": tmp}), \
                    mock.patch.object(cli.zw, "aufnehmen", side_effect=aufnehmen), \
                    mock.patch.object(cli.zw, "speichern", wraps=zw.speichern):
                code = cli.dienst(intervall=0, dauer=0.05)
            self.assertEqual(code, 0)
            self.assertGreaterEqual(len(runden), 1)


if __name__ == "__main__":
    unittest.main()
