"""Tests fuer die Kommandozeilen-Pfade der Apps."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import einstellungen as cli_einstellungen
from lucavis_cli import erststart as cli_erststart
from lucavis_cli import medien as cli_medien
from lucavis_cli import profil as cli_profil
from lucavis_cli import pruefbericht as cli_pruefbericht
from lucavis_cli import quest as cli_quest
from lucavis_cli import ruhe as cli_ruhe
from lucavis_core import config, model, ruhe_audio


class ErststartCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.pfad = self.heim / "config.json"
        self.env = mock.patch.dict(
            os.environ, {"HOME": str(self.heim), "LUCAVIS_CONFIG": str(self.pfad)}
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def _run(self, argumente):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_erststart.main(argumente)
        return code, ausgabe.getvalue()

    def test_non_interactive_schreibt_alles(self):
        code, ausgabe = self._run(
            ["--non-interactive", "--name", "Testperson", "--theme", "lucavis-hell", "--browser", "firefox"]
        )
        self.assertEqual(code, 0)
        self.assertIn("Schritt name: Testperson", ausgabe)
        self.assertIn("Schritt fertig: angezeigt", ausgabe)
        cfg = config.load(self.pfad)
        self.assertTrue(cfg.first_run_done)
        self.assertEqual(cfg.theme, "lucavis-hell")
        self.assertTrue((self.heim / ".config/gtk-3.0/settings.ini").is_file())

    def test_status_ist_json(self):
        code, ausgabe = self._run(["--status"])
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertFalse(daten["first_run_done"])
        self.assertEqual(daten["config_path"], str(self.pfad))


class EinstellungenCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = mock.patch.dict(
            os.environ,
            {"HOME": self.tmp.name, "LUCAVIS_CONFIG": str(Path(self.tmp.name) / "config.json")},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_version(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_einstellungen.main(["--version"])
        self.assertEqual(code, 0)
        self.assertIn(model.version_line(), ausgabe.getvalue())

    def test_status_zeigt_version(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            cli_einstellungen.main(["--status"])
        text = ausgabe.getvalue()
        self.assertIn("Einstellungen 1.4", text)
        self.assertIn("Quest", text)


class QuestCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "config.json"
        self.env = mock.patch.dict(
            os.environ, {"HOME": self.tmp.name, "LUCAVIS_CONFIG": str(self.pfad)}
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_print_command_zeigt_app_fenster(self):
        with mock.patch("lucavis_core.quest.available_browsers", return_value=["lucavis-browser"]), \
                mock.patch("lucavis_core.quest.native_available", return_value=False):
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                code = cli_quest.main(["--print-command"])
        self.assertEqual(code, 0)
        self.assertIn("--app=https://web.quest.app/?lang=de", ausgabe.getvalue())

    def test_print_command_nutzt_das_paket(self):
        with mock.patch("lucavis_core.quest.native_available", return_value=True), \
                mock.patch("lucavis_core.quest.native_command", return_value=["/opt/Quest/quest"]):
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                code = cli_quest.main(["--print-command"])
        self.assertEqual(code, 0)
        self.assertEqual(ausgabe.getvalue().strip(), "/opt/Quest/quest")

    def test_ohne_browser_klarer_hinweis(self):
        with mock.patch("lucavis_core.quest.available_browsers", return_value=[]), \
                mock.patch("lucavis_core.quest.native_available", return_value=False):
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                code = cli_quest.main(["--print-command"])
        self.assertEqual(code, 1)
        self.assertIn("Kein Browser und kein Quest-Paket", ausgabe.getvalue())

    def test_quest_aus(self):
        config.save(config.Config(quest_enabled=False), self.pfad)
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_quest.main([])
        self.assertEqual(code, 1)
        self.assertIn("ausgeschaltet", ausgabe.getvalue())


class RuheCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "ruhe.json"
        self.env = mock.patch.dict(os.environ, {"LUCAVIS_RUHE_STATE": str(self.pfad)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_status_ist_json(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_ruhe.main(["--status"])
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe.getvalue())
        self.assertEqual(daten["minutes"], 25)
        self.assertEqual(daten["sound"], "regen")
        self.assertIn("restzeit", daten)

    def test_text_ausgabe(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            cli_ruhe.main(["--text"])
        self.assertIn("Nicht stoeren", ausgabe.getvalue())

    def test_wav_schreiben(self):
        ziel = Path(self.tmp.name) / "regen.wav"
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_ruhe.main(["--write-sound", str(ziel)])
        self.assertEqual(code, 0)
        self.assertEqual(ziel.read_bytes()[:4], b"RIFF")
        self.assertIn("Bytes", ausgabe.getvalue())

    def test_version(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            cli_ruhe.main(["--version"])
        self.assertIn("Einstellungen 1.4", ausgabe.getvalue())


class ProfilCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.pfad = self.heim / "profil.json"
        self.env = mock.patch.dict(
            os.environ,
            {
                "HOME": str(self.heim),
                "LUCAVIS_PROFIL": str(self.pfad),
                "LUCAVIS_CONFIG": str(self.heim / "config.json"),
            },
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_status_zeigt_standard(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_profil.main(["--status"])
        self.assertEqual(code, 0)
        self.assertIn("Profil: Feierabend", ausgabe.getvalue())

    def test_json(self):
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            cli_profil.main(["--json"])
        daten = json.loads(ausgabe.getvalue())
        self.assertEqual(daten["profile"], "feierabend")
        self.assertEqual(daten["label"], "Feierabend")

    def test_toggle_schreibt_und_aendert(self):
        with mock.patch("lucavis_cli.profil._melden", return_value=None):
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                code = cli_profil.main(["--toggle"])
        self.assertEqual(code, 0)
        self.assertIn("Arbeitsplatz", ausgabe.getvalue())
        self.assertTrue(self.pfad.is_file())
        self.assertIn('"arbeit"', self.pfad.read_text(encoding="utf-8"))
        self.assertTrue((self.heim / ".local/share/applications/lucavis-ruhe-ecke.desktop").is_file())

    def test_setzen(self):
        with mock.patch("lucavis_cli.profil._melden", return_value=None):
            ausgabe = io.StringIO()
            with redirect_stdout(ausgabe):
                cli_profil.main(["--set", "arbeit"])
        self.assertIn("Arbeitsplatz", ausgabe.getvalue())

    def test_anwenden_aendert_das_profil_nicht(self):
        with mock.patch("lucavis_cli.profil._melden", return_value=None):
            with redirect_stdout(io.StringIO()):
                cli_profil.main(["--set", "arbeit"])
        ausgabe = io.StringIO()
        with redirect_stdout(ausgabe):
            code = cli_profil.main(["--anwenden"])
        self.assertEqual(code, 0)
        self.assertIn("Profil angewendet: Arbeitsplatz", ausgabe.getvalue())
        self.assertIn('"arbeit"', self.pfad.read_text(encoding="utf-8"))


class PruefberichtCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.pfad = self.heim / "pruefbericht.json"
        self.env = mock.patch.dict(
            os.environ,
            {"HOME": str(self.heim), "LUCAVIS_PRUEFBERICHT": str(self.pfad),
             "LUCAVIS_CONFIG": str(self.heim / "config.json")},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def _run(self, argumente):
        ausgabe = io.StringIO()
        fehler = io.StringIO()
        with redirect_stdout(ausgabe), redirect_stderr(fehler):
            code = cli_pruefbericht.main(argumente)
        return code, ausgabe.getvalue()

    def test_json_gibt_elf_punkte(self):
        code, text = self._run(["--json"])
        self.assertEqual(code, 0)
        daten = json.loads(text)
        self.assertEqual(len(daten["punkte"]), 11)
        self.assertIn(daten["status"], ("gruen", "gelb", "rot"))
        self.assertTrue(self.pfad.is_file())

    def test_text_hat_ampel_und_speichert(self):
        code, text = self._run(["--text"])
        self.assertEqual(code, 0)
        self.assertIn("Pruefbericht:", text)
        self.assertIn("[gruen]", text)
        self.assertTrue(self.pfad.is_file())
        gespeichert = json.loads(self.pfad.read_text(encoding="utf-8"))
        self.assertEqual(len(gespeichert["text"]), len(text.strip().splitlines()))

    def test_nur_speichern(self):
        code, text = self._run(["--speichern"])
        self.assertEqual(code, 0)
        self.assertIn("Gespeichert:", text)
        self.assertTrue(self.pfad.is_file())

    def test_autostart_schreibt_einmal(self):
        code, text = self._run(["--autostart"])
        self.assertEqual(code, 0)
        self.assertIn("geschrieben", text)
        erster = self.pfad.read_text(encoding="utf-8")
        code2, text2 = self._run(["--autostart"])
        self.assertEqual(code2, 0)
        self.assertEqual(text2, "")
        self.assertEqual(self.pfad.read_text(encoding="utf-8"), erster)

    def test_version(self):
        code, text = self._run(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("Pruefbericht: 1.0", text)


class MedienCliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.ordner = self.heim / "Musik"
        self.ordner.mkdir()
        self.wav = ruhe_audio.write_wav(self.ordner / "regen.wav", "regen", seconds=2)
        (self.ordner / "notiz.txt").write_text("kein Medium", encoding="utf-8")
        self.pfad = self.heim / "medien.json"
        self.env = mock.patch.dict(
            os.environ,
            {"HOME": str(self.heim), "LUCAVIS_MEDIEN": str(self.pfad),
             "LUCAVIS_CONFIG": str(self.heim / "config.json")},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def _run(self, argumente):
        ausgabe = io.StringIO()
        fehler = io.StringIO()
        with redirect_stdout(ausgabe), redirect_stderr(fehler):
            code = cli_medien.main(argumente)
        return code, ausgabe.getvalue()

    def test_text_zeigt_den_titel(self):
        code, text = self._run(["--ordner", str(self.ordner), "--text"])
        self.assertEqual(code, 0)
        self.assertIn("Titel: regen", text)
        self.assertIn("Anzahl: 1", text)
        self.assertIn("Lautstaerke: 60", text)

    def test_json_hat_die_liste(self):
        code, text = self._run(["--ordner", str(self.ordner), "--json"])
        self.assertEqual(code, 0)
        daten = json.loads(text)
        self.assertEqual(len(daten["liste"]["titel"]), 1)
        self.assertEqual(daten["liste"]["titel"][0]["art"], "musik")
        self.assertIn("zustand", daten)

    def test_dauer_einer_wav(self):
        code, text = self._run(["--dauer", str(self.wav)])
        self.assertEqual(code, 0)
        self.assertIn("00:02", text)

    def test_dauer_fehlende_datei(self):
        code, _ = self._run(["--dauer", str(self.heim / "weg.wav")])
        self.assertEqual(code, 1)

    def test_dauer_unbekanntes_format(self):
        datei = self.heim / "video.mp4"
        datei.write_bytes(b"nichts")
        code, text = self._run(["--dauer", str(datei)])
        self.assertEqual(code, 1)
        self.assertIn("nicht lesbar", text)

    def test_version(self):
        code, text = self._run(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("Medien-Ecke: 1.0", text)
        self.assertIn("parole", text)


if __name__ == "__main__":
    unittest.main()
