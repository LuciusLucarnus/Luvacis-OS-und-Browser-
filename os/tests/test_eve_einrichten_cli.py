"""Tests fuer die Befehlszeile von lucavis-eve-einrichten. Kein echtes Modell."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import eve_einrichten as cli
from lucavis_core import eve, profil

import test_eve_einrichten as hilfen


def lauf(argv, heim, profil_name="arbeit"):
    umgebung = {"HOME": str(heim)}
    ziel = Path(heim) / "profil.json"
    profil.save(profil.Zustand(profile=profil_name), ziel)
    umgebung["LUCAVIS_PROFIL"] = str(ziel)
    with unittest.mock.patch.dict(os.environ, umgebung), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-eve-einrichten 1.0", aus.getvalue())

    def test_befehl(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--befehl"]), 0)
        self.assertIn("curl -fsSL ollama.com/install.sh | sh", aus.getvalue())
        self.assertIn("ollama serve", aus.getvalue())


class PruefenTest(unittest.TestCase):
    def test_ohne_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            ziel.write_text(
                "[eve]\nversion = 1\n"
                f"endpoint = http://127.0.0.1:{hilfen.freier_port()}\n"
                "modell = llama3.1:8b\nart = ollama\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"LUCAVIS_EVE_CONFIG": str(ziel)}):
                code, aus, _ = lauf(["--pruefen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Ollama antwortet nicht", aus)
        self.assertIn("ollama.com/install.sh", aus)

    def test_json_ohne_modell(self):
        with hilfen.Server(["qwen2.5:7b"]) as server, tempfile.TemporaryDirectory() as tmp:
            konfig = Path(tmp) / "eve.conf"
            konfig.write_text(
                "[eve]\nversion = 1\n"
                f"endpoint = {server.adresse}\nmodell = llama3.1:8b\nart = ollama\n",
                encoding="utf-8")
            with unittest.mock.patch.dict(os.environ, {"LUCAVIS_EVE_CONFIG": str(konfig)}):
                code, aus, _ = lauf(["--pruefen", "--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertEqual(daten["schritt"], "modell")
        self.assertTrue(daten["erreichbar"])
        self.assertFalse(daten["modell_da"])
        self.assertIn("qwen2.5:7b", daten["modelle"])
        self.assertFalse(daten["ollama_da"])

    def test_json_mit_modell(self):
        with hilfen.Server(["llama3.1:8b"]) as server, tempfile.TemporaryDirectory() as tmp:
            konfig = Path(tmp) / "eve.conf"
            konfig.write_text(
                "[eve]\nversion = 1\n"
                f"endpoint = {server.adresse}\nmodell = llama3.1:8b\nart = ollama\n",
                encoding="utf-8")
            with unittest.mock.patch.dict(os.environ, {"LUCAVIS_EVE_CONFIG": str(konfig)}):
                code, aus, _ = lauf(["--pruefen", "--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertEqual(daten["schritt"], "fertig")
        self.assertTrue(daten["empfohlen_da"])


class ProfilTest(unittest.TestCase):
    def test_feierabend_ohne_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf(["--einrichten"], tmp, "feierabend")
        self.assertEqual(code, 1)
        self.assertIn("Feierabend", fehler)

    def test_pruefen_geht_auch_im_feierabend(self):
        with hilfen.Server([]) as server, tempfile.TemporaryDirectory() as tmp:
            konfig = Path(tmp) / "eve.conf"
            konfig.write_text(
                "[eve]\nversion = 1\nendpoint = %s\nmodell = llama3.1:8b\nart = ollama\n"
                % server.adresse, encoding="utf-8")
            with unittest.mock.patch.dict(os.environ, {"LUCAVIS_EVE_CONFIG": str(konfig)}):
                code, _, _ = lauf(["--pruefen"], tmp, "feierabend")
        self.assertEqual(code, 0)


class OhneGtkTest(unittest.TestCase):
    def test_fenster_ohne_gtk(self):
        with hilfen.Server([]) as server, tempfile.TemporaryDirectory() as tmp:
            konfig = Path(tmp) / "eve.conf"
            konfig.write_text(
                "[eve]\nversion = 1\nendpoint = %s\nmodell = llama3.1:8b\nart = ollama\n"
                % server.adresse, encoding="utf-8")
            with unittest.mock.patch.dict(os.environ, {"LUCAVIS_EVE_CONFIG": str(konfig)}):
                code, _, fehler = lauf(["--einrichten"], tmp)
        self.assertEqual(code, 2)
        self.assertIn("GTK 3 ist nicht verfuegbar", fehler)
        self.assertIn("--pruefen", fehler)


if __name__ == "__main__":
    unittest.main()
