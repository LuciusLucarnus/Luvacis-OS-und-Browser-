"""Tests fuer die Befehlszeile von lucavis-sitzung."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import sitzung as cli
from lucavis_core import sitzung

JETZT = 1765000000.0
FENSTER = (
    sitzung.Programm("thunar", "Dateien", "Thunar.Thunar"),
    sitzung.Programm("lucavis-eve", "EVE", "lucavis-eve"),
)


def lauf(argv, heim):
    with mock.patch.dict(os.environ, {"HOME": str(heim)}), \
            mock.patch.object(cli.time, "time", return_value=JETZT), \
            redirect_stdout(io.StringIO()) as aus, redirect_stderr(io.StringIO()) as fehler:
        code = cli.main(argv)
    return code, aus.getvalue(), fehler.getvalue()


def zustandsdatei(heim):
    return Path(heim) / ".local/state/lucavis/sitzung.json"


class VersionTest(unittest.TestCase):
    def test_version(self):
        with redirect_stdout(io.StringIO()) as aus:
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertIn("lucavis-sitzung 11.0", aus.getvalue())


class MerkenTest(unittest.TestCase):
    def test_merken_speichert(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.sitzung.sitzung.fenster_lesen", return_value=FENSTER):
                code, aus, _ = lauf(["--merken", "--profil", "arbeit"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("2 Programm", aus)
            z = sitzung.load(zustandsdatei(tmp))
            self.assertEqual([p.befehl for p in z.profile["arbeit"]], ["thunar", "lucavis-eve"])
            self.assertTrue(z.offen)

    def test_merken_ohne_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_cli.sitzung.sitzung.fenster_lesen", return_value=()):
                code, aus, _ = lauf(["--merken", "--profil", "feierabend"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("0 Programm", aus)
            self.assertEqual(sitzung.load(zustandsdatei(tmp)).profile["feierabend"], ())


class ListeTest(unittest.TestCase):
    def test_liste(self):
        with tempfile.TemporaryDirectory() as tmp:
            z, _ = sitzung.merken(sitzung.Zustand(), FENSTER, "arbeit", JETZT)
            sitzung.save(z, zustandsdatei(tmp))
            code, aus, _ = lauf(["--liste"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Arbeitsplatz: 2 Programm", aus)
        self.assertIn("thunar", aus)

    def test_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            z, _ = sitzung.merken(sitzung.Zustand(), FENSTER, "arbeit", JETZT)
            sitzung.save(z, zustandsdatei(tmp))
            code, aus, _ = lauf(["--json"], tmp)
        daten = json.loads(aus)
        self.assertEqual(code, 0)
        self.assertEqual(daten["profile"]["arbeit"][0]["befehl"], "thunar")
        self.assertTrue(daten["automatisch"])

    def test_json_nur_ein_profil(self):
        with tempfile.TemporaryDirectory() as tmp:
            z, _ = sitzung.merken(sitzung.Zustand(), FENSTER, "arbeit", JETZT)
            sitzung.save(z, zustandsdatei(tmp))
            code, aus, _ = lauf(["--json", "--profil", "feierabend"], tmp)
        self.assertEqual(list(json.loads(aus)["profile"]), ["feierabend"])


class WiederherstellenTest(unittest.TestCase):
    def test_ohne_saubere_sitzung_automatisch_nichts(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = sitzung.Zustand(profile={"arbeit": FENSTER}, offen=False)
            sitzung.save(z, zustandsdatei(tmp))
            with mock.patch("lucavis_core.sitzung.starten") as starten:
                code, aus, _ = lauf(["--wiederherstellen", "--automatisch"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Keine sauber gemerkte Sitzung", aus)
        starten.assert_not_called()

    def test_nach_merken_automatisch(self):
        with tempfile.TemporaryDirectory() as tmp:
            z, _ = sitzung.merken(sitzung.Zustand(), FENSTER, "arbeit", JETZT)
            sitzung.save(z, zustandsdatei(tmp))
            with mock.patch("lucavis_core.sitzung.starten",
                            return_value=(2, [])) as starten, \
                    mock.patch("lucavis_core.sitzung.shutil.which", return_value="/usr/bin/x"):
                code, aus, _ = lauf(["--wiederherstellen", "--automatisch",
                                     "--profil", "arbeit"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("2 Fenster wiederhergestellt", aus)
        self.assertEqual(len(starten.call_args[0][0]), 2)

    def test_profil_trennt(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = sitzung.Zustand(profile={"arbeit": FENSTER,
                                         "feierabend": (sitzung.Programm("lucavis-klangraum"),)})
            sitzung.save(z, zustandsdatei(tmp))
            with mock.patch("lucavis_core.sitzung.starten", return_value=(1, [])) as starten, \
                    mock.patch("lucavis_core.sitzung.shutil.which", return_value="/usr/bin/x"):
                code, aus, _ = lauf(["--wiederherstellen", "--profil", "feierabend"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("1 Fenster wiederhergestellt", aus)
        self.assertEqual([p.befehl for p in starten.call_args[0][0]], ["lucavis-klangraum"])

    def test_fehlendes_programm_uebersprungen(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = sitzung.Zustand(profile={"arbeit": (sitzung.Programm("gibt-es-nicht"),)})
            sitzung.save(z, zustandsdatei(tmp))
            with mock.patch("lucavis_core.sitzung.starten", return_value=(0, [])), \
                    mock.patch("lucavis_core.sitzung.shutil.which", return_value=None):
                code, aus, _ = lauf(["--wiederherstellen", "--profil", "arbeit"], tmp)
        self.assertEqual(code, 0)
        self.assertIn("Keine Fenster wiederhergestellt", aus)
        self.assertIn("gibt-es-nicht", aus)


class VergessenTest(unittest.TestCase):
    def test_vergessen(self):
        with tempfile.TemporaryDirectory() as tmp:
            z, _ = sitzung.merken(sitzung.Zustand(), FENSTER, "arbeit", JETZT)
            sitzung.save(z, zustandsdatei(tmp))
            code, aus, _ = lauf(["--vergessen"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("geloescht", aus)
            self.assertEqual(sitzung.load(zustandsdatei(tmp)).profile, {})


class GrenzeTest(unittest.TestCase):
    def test_max_setzt_grenze(self):
        with tempfile.TemporaryDirectory() as tmp:
            z = sitzung.Zustand(profile={"arbeit": tuple(
                sitzung.Programm(f"p{n}") for n in range(8))})
            sitzung.save(z, zustandsdatei(tmp))
            code, aus, _ = lauf(["--max", "3"], tmp)
            self.assertEqual(code, 0)
            self.assertIn("3 Programme", aus)
            neu = sitzung.load(zustandsdatei(tmp))
            self.assertEqual(neu.max_programme, 3)
            self.assertEqual(len(neu.profile["arbeit"]), 3)

    def test_max_klemmt(self):
        with tempfile.TemporaryDirectory() as tmp:
            lauf(["--max", "99"], tmp)
            self.assertEqual(sitzung.load(zustandsdatei(tmp)).max_programme, 50)


class FensterTest(unittest.TestCase):
    def test_ohne_optionen_oeffnet_das_fenster(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch("lucavis_ui.sitzung.run", return_value=0) as start:
                code, _, _ = lauf([], tmp)
        self.assertEqual(code, 0)
        self.assertTrue(start.called)


if __name__ == "__main__":
    unittest.main()
