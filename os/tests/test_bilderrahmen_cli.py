"""Tests fuer die Befehlszeile des Bilderrahmens."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import bilderrahmen as cli
from lucavis_core import bilderrahmen

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


def lauf(argv, heim, profile="feierabend"):
    with mock.patch.dict(os.environ, {"HOME": str(heim)}), \
            mock.patch("lucavis_cli.bilderrahmen.profil.load",
                       return_value=type("P", (), {"profile": profile})()), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


class VersionTest(unittest.TestCase):
    def test_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--version"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("lucavis-bilderrahmen 13.0", aus)
        self.assertIn("kein Netz", aus)


class EinstellenTest(unittest.TestCase):
    def test_ordner_setzen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp) / "fotos"
            ordner.mkdir()
            code, aus, _ = lauf(["--ordner", str(ordner)], tmp)
            gespeichert = bilderrahmen.load(env={"HOME": tmp})
        self.assertEqual(code, 0)
        self.assertIn("Bildordner", aus)
        self.assertEqual(gespeichert.ordner, str(ordner))

    def test_ordner_fehlt(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--ordner", str(Path(tmp) / "weg")], tmp)
        self.assertEqual(code, 1)
        self.assertIn("Kein Ordner", aus)

    def test_ruhe_und_uhr(self):
        with tempfile.TemporaryDirectory() as tmp:
            code_ruhe, aus_ruhe, _ = lauf(["--ruhe", "12"], tmp)
            code_uhr, aus_uhr, _ = lauf(["--uhr", "aus"], tmp)
            cfg = bilderrahmen.load(env={"HOME": tmp})
        self.assertEqual((code_ruhe, code_uhr), (0, 0))
        self.assertIn("12 Minuten", aus_ruhe)
        self.assertIn("aus", aus_uhr)
        self.assertEqual(cfg.ruhe_minuten, 12)
        self.assertFalse(cfg.uhr)

    def test_uhr_unbekannt(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--uhr", "vielleicht"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("an oder aus", aus)

    def test_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--status"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Ruhezeit: 5 Minuten", aus)
        self.assertIn("Uhr: an", aus)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, aus, _ = lauf(["--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertEqual(daten["ruhe_minuten"], 5)
        self.assertEqual(daten["bild_sekunden"], 8)


class StartTest(unittest.TestCase):
    def test_arbeitsplatz_gesperrt(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, fehler = lauf(["--start"], tmp, profile="arbeit")
        self.assertEqual(code, 1)
        self.assertIn("Feierabend", fehler)

    def test_fokus_sperrt(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.fokus_aktiv",
                            return_value=True):
                code, _, fehler = lauf(["--start"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("Fokus", fehler)

    def test_vollbild_sperrt(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.vollbild_aktiv",
                            return_value=True):
                code, _, fehler = lauf(["--start"], tmp)
        self.assertEqual(code, 1)
        self.assertIn("Vollbild", fehler)

    def test_leerer_ordner_zeigt_den_hinweis(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.bilderrahmen.starten", return_value=0) as start:
                code, _, _ = lauf(["--start"], tmp)
        self.assertEqual(code, 0)
        self.assertTrue(start.called)

    def test_mit_bildern_startet(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp) / "fotos"
            ordner.mkdir()
            (ordner / "a.png").write_bytes(PNG)
            bilderrahmen.save(bilderrahmen.Konfiguration(ordner=str(ordner)),
                              path=Path(tmp) / bilderrahmen.KONFIG_RELPATH)
            with mock.patch("lucavis_cli.bilderrahmen.starten", return_value=0) as start:
                code, _, _ = lauf(["--start"], tmp)
        self.assertEqual(code, 0)
        self.assertTrue(start.called)


class WartenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ordner = Path(self.tmp.name) / "fotos"
        self.ordner.mkdir()
        (self.ordner / "a.png").write_bytes(PNG)
        self.cfg = bilderrahmen.Konfiguration(ordner=str(self.ordner))

    def test_unter_der_ruhezeit_passiert_nichts(self):
        gestartet = []
        with mock.patch("lucavis_cli.bilderrahmen.profil.load",
                        return_value=type("P", (), {"profile": "feierabend"})()):
            code = cli.warten(self.cfg, run=lambda cmd: (0, "1000"), schlaf=lambda s: None,
                              start=gestartet.append, max_runden=3)
        self.assertEqual(code, 0)
        self.assertEqual(gestartet, [])

    def test_nach_der_ruhezeit_startet_er(self):
        gestartet = []
        with mock.patch("lucavis_cli.bilderrahmen.profil.load",
                        return_value=type("P", (), {"profile": "feierabend"})()), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.fokus_aktiv",
                           return_value=False), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.vollbild_aktiv",
                           return_value=False):
            code = cli.warten(self.cfg, run=lambda cmd: (0, "400000"),
                              schlaf=lambda s: None, start=gestartet.append, max_runden=2)
        self.assertEqual(code, 0)
        self.assertEqual(len(gestartet), 2)
        self.assertEqual(gestartet[0], self.cfg)

    def test_vollbild_haelt_ihn_auf(self):
        gestartet = []
        with mock.patch("lucavis_cli.bilderrahmen.profil.load",
                        return_value=type("P", (), {"profile": "feierabend"})()), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.fokus_aktiv",
                           return_value=False), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.vollbild_aktiv",
                           return_value=True):
            cli.warten(self.cfg, run=lambda cmd: (0, "400000"), schlaf=lambda s: None,
                       start=gestartet.append, max_runden=2)
        self.assertEqual(gestartet, [])

    def test_fokus_haelt_ihn_auf(self):
        gestartet = []
        with mock.patch("lucavis_cli.bilderrahmen.profil.load",
                        return_value=type("P", (), {"profile": "feierabend"})()), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.fokus_aktiv",
                           return_value=True), \
                mock.patch("lucavis_cli.bilderrahmen.bilderrahmen.vollbild_aktiv",
                           return_value=False):
            cli.warten(self.cfg, run=lambda cmd: (0, "400000"), schlaf=lambda s: None,
                       start=gestartet.append, max_runden=2)
        self.assertEqual(gestartet, [])


if __name__ == "__main__":
    unittest.main()
