"""Tests fuer die Befehlszeile von lucavis-klangraum."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import klangraum as cli
from lucavis_core import klangraum, profil

T0 = datetime(2026, 12, 9, 20, 0).timestamp()


def lauf(argv, heim):
    with mock.patch.dict(os.environ, {"HOME": str(heim)}), \
            mock.patch.object(cli.time, "time", return_value=T0), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-klangraum 1.0", aus.getvalue())


class StatusTest(unittest.TestCase):
    def test_leerer_stand(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Keine Spur an", aus)
        self.assertIn("Einschlaf-Timer: aus", aus)

    def test_ohne_optionen_zeigt_stand(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf([], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Preset", aus)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            klangraum.save(
                klangraum.Zustand(pegel={"regen": 30}),
                Path(tmp) / ".local/state/lucavis/klangraum.json",
            )
            code, aus, _ = lauf(["--status", "--json"], tmp)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(aus)["pegel"]["regen"], 30)


class BearbeitenTest(unittest.TestCase):
    def test_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--preset", "regen-stadt"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("Regen ueber der Stadt", aus)
            zustand = klangraum.load(Path(tmp) / ".local/state/lucavis/klangraum.json")
            self.assertEqual(klangraum.pegel(zustand, "regen"), 60)

    def test_pegel_und_mix(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(
                ["--pegel", "kamin=40", "--pegel", "nacht=20", "--mix-speichern"], tmp
            )
            self.assertEqual(code, 0)
            self.assertIn("gespeichert", aus)
            zustand = klangraum.load(Path(tmp) / ".local/state/lucavis/klangraum.json")
            self.assertEqual(zustand.eigener_mix["kamin"], 40)

    def test_pegel_format_fehler(self):
        with tempfile.TemporaryDirectory() as tmp:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as fehler:
                    cli.main(["--pegel", "kamin-laut"])
            self.assertEqual(fehler.exception.code, 2)

    def test_timer(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--timer", "15"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("15 Minuten", aus)
            zustand = klangraum.load(Path(tmp) / ".local/state/lucavis/klangraum.json")
            self.assertEqual(zustand.timer_minuten, 15)

    def test_unbekannte_zeit(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--timer", "7"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Unbekannte Zeit", aus)

    def test_timer_aus(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf(["--timer", "30"], tmp)
            code, aus, _ = lauf(["--timer", "aus"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Timer aus", aus)

    def test_mix_laden(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf(["--pegel", "zug=25", "--mix-speichern"], tmp)
            code, aus, _ = lauf(["--preset", "eigener"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Eigener Mix", aus)


class ProfilTest(unittest.TestCase):
    def test_im_arbeitsplatz_gesperrt(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="arbeit"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, aus, fehler = lauf(["--preset", "kamin-buch"], tmp)
            self.assertEqual(code, 1)
            self.assertIn("Arbeitsplatz", fehler)
            self.assertFalse((Path(tmp) / ".local/state/lucavis/klangraum.json").exists())

    def test_status_geht_auch_im_arbeitsplatz(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="arbeit"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("ausgeblendet", aus)


if __name__ == "__main__":
    unittest.main()
