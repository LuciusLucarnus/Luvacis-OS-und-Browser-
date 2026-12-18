"""Tests fuer die Befehlszeile von lucavis-fokus."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import fokus as cli
from lucavis_core import fokus, profil

from test_fokus import T0, System


def lauf(argv, heim):
    """Ruft main() mit Stub-Runner und festen Pfaden auf."""
    with mock.patch.dict(os.environ, {"HOME": str(heim)}), \
            mock.patch.object(cli, "runner", return_value=System()), \
            mock.patch.object(cli.time, "time", return_value=T0), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-fokus 1.0", aus.getvalue())


class StatusTest(unittest.TestCase):
    def test_ohne_sitzung(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Fokus: aus.", aus)

    def test_startet_in_feierabend_nicht(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="feierabend"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, _aus, fehler = lauf(["--kurz"], tmp)
            self.assertEqual(code, 1)
            self.assertIn("Feierabend", fehler)
            self.assertFalse((Path(tmp) / ".local/state/lucavis/fokus.json").exists())

    def test_start_im_arbeitsplatz(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="arbeit"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                code, aus, _ = lauf(["--tief"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("Sitzung: Tief, 50 Minuten", aus)
            zustand = fokus.load(Path(tmp) / ".local/state/lucavis/fokus.json")
            self.assertEqual(zustand.dauer, 50)
            self.assertTrue(fokus.laeuft(zustand))


class StatistikTest(unittest.TestCase):
    def test_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = fokus.Zustand(tage=(fokus.Tag("2026-12-09", 50, 2, 25),))
            fokus.save(z, Path(tmp) / ".local/state/lucavis/fokus.json")
            code, aus, _ = lauf(["--statistik"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("2026-12-09", aus)
        self.assertIn("50 Minuten", aus)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = fokus.Zustand(tage=(fokus.Tag("2026-12-09", 50, 2, 25),))
            fokus.save(z, Path(tmp) / ".local/state/lucavis/fokus.json")
            code, aus, _ = lauf(["--statistik", "7", "--json"], tmp)
        self.assertEqual(code, 0)
        daten = json.loads(aus)
        self.assertEqual(daten["tage"][0]["minuten"], 50)

    def test_hoechstens_vierzehn(self):
        with tempfile.TemporaryDirectory() as tmp:
            tage = tuple(fokus.Tag(f"2026-11-{n:02d}", 5, 1, 5) for n in range(1, 21))
            fokus.save(fokus.Zustand(tage=tage), Path(tmp) / ".local/state/lucavis/fokus.json")
            code, aus, _ = lauf(["--statistik", "99", "--json"], tmp)
        self.assertEqual(len(json.loads(aus)["tage"]), 14)


class BeendenTest(unittest.TestCase):
    def test_aus_ohne_sitzung(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--aus"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("keine Sitzung", aus)

    def test_aus_nach_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            profil.save(profil.Zustand(profile="arbeit"), Path(tmp) / "p.json")
            with mock.patch.dict(os.environ, {"LUCAVIS_PROFIL": str(Path(tmp) / "p.json")}):
                lauf(["--kurz"], tmp)
                code, aus, _ = lauf(["--aus"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("Statistik", aus)
            self.assertFalse(fokus.load(Path(tmp) / ".local/state/lucavis/fokus.json").start)

    def test_wiederherstellen(self):
        with tempfile.TemporaryDirectory() as tmp:
            system = System()
            z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
            fokus.save(z, Path(tmp) / ".local/state/lucavis/fokus.json")
            code, aus, _ = lauf(["--wiederherstellen"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Wiederherstellen", aus)


if __name__ == "__main__":
    unittest.main()
