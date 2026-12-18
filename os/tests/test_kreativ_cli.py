"""Tests fuer lucavis-kreativ und lucavis-artcraft. Ohne Netz, ohne GTK."""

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
from lucavis_cli import kreativ as cli
from lucavis_core import kreativ


def lauf(argv, umgebung=None):
    werte = dict(os.environ)
    if umgebung:
        werte.update(umgebung)
    with mock.patch.dict(os.environ, werte), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        code, aus, _ = lauf(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("lucavis-kreativ 1.0", aus)
        self.assertIn("0.20.9", aus)


class LesenTest(unittest.TestCase):
    def test_status_ohne_launcher(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], {"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertEqual(code, 0)
        self.assertIn("Launcher: fehlt", aus)
        self.assertIn("397 MB", aus)

    def test_liste_nennt_alle_sechzehn(self):
        code, aus, _ = lauf(["--liste"])
        self.assertEqual(code, 0)
        for name in ("PhotoCraft", "VectorCraft", "FilmCraft", "LightCraft", "PdfCraft",
                     "EffectCraft", "AniCraft", "DesignCraft", "FigCraft", "TextureCraft",
                     "MaterialCraft", "SoundCraft", "WordCraft", "DeckCraft", "CADCraft",
                     "GridCraft"):
            self.assertIn(name, aus)
        self.assertIn("140 MB", aus)
        self.assertIn("nicht dabei", aus)

    def test_json(self):
        code, aus, _ = lauf(["--json"])
        self.assertEqual(code, 0)
        daten = json.loads(aus)
        self.assertEqual(len(daten["apps"]), 16)
        self.assertEqual(daten["launcher"]["sha256"], kreativ.LAUNCHER_SHA256)

    def test_studio(self):
        code, aus, _ = lauf(["--studio"])
        self.assertEqual(code, 0)
        self.assertIn("app.getartcraft.com", aus)
        self.assertIn("Cloud", aus)


class LauncherTest(unittest.TestCase):
    def test_pruefen_ohne_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--pruefen"], {"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertEqual(code, 1)
        self.assertIn("nicht im Image", aus)

    def test_launcher_mit_stub(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"x")
            import hashlib

            wert = hashlib.sha256(b"x").hexdigest()
            with mock.patch.object(kreativ, "LAUNCHER_SHA256", wert), \
                    mock.patch.object(cli.kreativ, "launcher_starten",
                                      return_value=(True, "ArtCraft Launcher gestartet.")):
                code, aus, _ = lauf(["--launcher"], {"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertEqual(code, 0)
        self.assertIn("gestartet", aus)

    def test_artcraft_befehl(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.launcher_main(["--version"]), 0)
            self.assertIn("Launcher 0.20.9", aus.getvalue())
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.launcher_main(["--pfad"]), 0)
            self.assertIn("artcraft-launcher.AppImage", aus.getvalue())


class InstallierenTest(unittest.TestCase):
    def test_ohne_ja_zeigt_groesse_und_endet_1(self):
        code, aus, fehler = lauf(["--installieren", "photocraft"])
        self.assertEqual(code, 1)
        self.assertIn("140 MB", fehler)
        self.assertIn("ohne dein Ja", fehler)

    def test_alle(self):
        code, _, fehler = lauf(["--installieren", "alle"])
        self.assertEqual(code, 1)
        self.assertIn("397 MB", fehler)

    def test_mit_ja_und_stub(self):
        with mock.patch.object(cli.kreativ, "installieren",
                               return_value=(True, "Fertig.")):
            code, aus, _ = lauf(["--installieren", "filmcraft", "--ja"])
        self.assertEqual(code, 0)
        self.assertIn("Fertig", aus)


if __name__ == "__main__":
    unittest.main()
