"""Tests fuer die Befehlszeile von lucavis-eve. Kein Netz, kein GTK."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import eve as cli
from lucavis_core import eve, profil


def lauf(argv, heim, eingabe=None):
    """Standard ist Arbeitsplatz, sonst waere EVE wie gewuenscht gesperrt."""
    umgebung = {"HOME": str(heim)}
    if "LUCAVIS_PROFIL" not in os.environ:
        ziel = Path(heim) / "profil.json"
        profil.save(profil.Zustand(profile="arbeit"), ziel)
        umgebung["LUCAVIS_PROFIL"] = str(ziel)
    with mock.patch.dict(os.environ, umgebung), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        if eingabe is None:
            code = cli.main(argv)
        else:
            with mock.patch("sys.stdin", io.StringIO(eingabe)):
                code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-eve 10.0", aus.getvalue())


class StatusTest(unittest.TestCase):
    def test_json(self):
        lage = eve.Lage(erreichbar=True, modell_da=True)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.lage", return_value=lage), \
                    mock.patch("lucavis_cli.eve.eve.schluessel_status", return_value="Key: keiner."):
                code, aus, _ = lauf(["--status", "--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertTrue(daten["modell_da"])
        self.assertEqual(daten["modell"], "llama3.1:8b")
        self.assertEqual(daten["endpoint"], "http://localhost:11434")

    def test_text(self):
        lage = eve.Lage(erreichbar=False, fehler="x")
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.lage", return_value=lage), \
                    mock.patch("lucavis_cli.eve.eve.schluessel_status", return_value="Key: keiner."), \
                    mock.patch("lucavis_cli.eve.eve.kurzbefehl_lesen", return_value=("", "nicht gesetzt")):
                code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("nicht erreichbar", aus)
        self.assertIn("Ctrl+Alt+A", aus)


class KonfigurationTest(unittest.TestCase):
    def test_endpoint_und_modell(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--endpoint", "http://192.168.1.9:11434",
                                 "--modell", "qwen2.5:7b"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("Gespeichert", aus)
            cfg = eve.load(Path(tmp) / ".config/lucavis/eve.conf")
            self.assertEqual(cfg.endpoint, "http://192.168.1.9:11434")
            self.assertEqual(cfg.modell, "qwen2.5:7b")

    def test_art_openai(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf(["--endpoint", "https://api.example.com/v1", "--art", "openai"], tmp)
            cfg = eve.load(Path(tmp) / ".config/lucavis/eve.conf")
            self.assertEqual(cfg.art, "openai")
            self.assertEqual(cfg.endpoint, "https://api.example.com/v1")

    def test_ungueltiger_endpoint_bleibt_standard(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf(["--endpoint", "ftp://boese"], tmp)
            cfg = eve.load(Path(tmp) / ".config/lucavis/eve.conf")
            self.assertEqual(cfg.endpoint, eve.ENDPOINT_STANDARD)


class SchluesselTest(unittest.TestCase):
    def test_key_setzen_von_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.schluessel_setzen",
                            return_value=(True, "Key im Schluesselbund gespeichert.")) as setzen:
                code, aus, _ = lauf(["--key-setzen"], tmp, eingabe="sk-test\n")
        self.assertEqual(code, 0)
        self.assertIn("Schluesselbund", aus)
        self.assertEqual(setzen.call_args[0][0], "sk-test")

    def test_key_setzen_scheitert(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.schluessel_setzen",
                            return_value=(False, "secret-tool fehlt")):
                code, _, _ = lauf(["--key-setzen"], tmp, eingabe="sk\n")
        self.assertEqual(code, 1)

    def test_key_loeschen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.schluessel_loeschen",
                            return_value=(True, "Key geloescht.")):
                code, aus, _ = lauf(["--key-loeschen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("geloescht", aus)


class KuerzelTest(unittest.TestCase):
    def test_kurzbefehl_setzen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.kurzbefehl_setzen",
                            return_value=(True, "Ctrl+Alt+A oeffnet EVE.")):
                code, aus, _ = lauf(["--kurzbefehl-setzen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Ctrl+Alt+A", aus)

    def test_kurzbefehl_scheitert(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.eve.eve.kurzbefehl_setzen",
                            return_value=(False, "xfconf fehlt")):
                code, _, _ = lauf(["--kurzbefehl-setzen"], tmp)
        self.assertEqual(code, 1)


class ProfilTest(unittest.TestCase):
    def test_feierabend_sperrt_die_frage(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="feierabend"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, _, fehler = lauf(["--frage", "Hallo"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("Feierabend", fehler)

    def test_feierabend_sperrt_die_einstellungen(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="feierabend"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, _, fehler = lauf(["--endpoint", "http://x:1"], tmp)
            self.assertEqual(code, 1)
            self.assertIn("gesperrt", fehler)
            self.assertFalse((Path(tmp) / ".config/lucavis/eve.conf").exists())

    def test_status_geht_auch_im_feierabend(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="feierabend"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}), \
                    mock.patch("lucavis_cli.eve.eve.lage", return_value=eve.Lage()), \
                    mock.patch("lucavis_cli.eve.eve.schluessel_status", return_value="Key: keiner."), \
                    mock.patch("lucavis_cli.eve.eve.kurzbefehl_lesen", return_value=("", "x")):
                code, _, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)


class FensterTest(unittest.TestCase):
    def test_frage_startet_das_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_ui.eve.run", return_value=0) as start:
                code, _, _ = lauf(["--frage", "Was ist Lucavis?"], tmp)
        self.assertEqual(code, 0)
        self.assertEqual(start.call_args.kwargs.get("frage"), "Was ist Lucavis?")

    def test_ohne_frage_oeffnet_toggle(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_ui.eve.run", return_value=0) as start:
                code, _, _ = lauf([], tmp)
        self.assertEqual(code, 0)
        self.assertTrue(start.call_args.kwargs.get("toggle"))


if __name__ == "__main__":
    unittest.main()
