"""Tests fuer die Konfigurationsdatei."""

import json
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import config, model


class LadenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.pfad = self.heim / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_fehlende_datei_gibt_standard(self):
        cfg = config.load(self.pfad)
        self.assertEqual(cfg.theme, model.DEFAULT_THEME)
        self.assertEqual(cfg.language, model.DEFAULT_LANGUAGE)
        self.assertEqual(cfg.browser, model.DEFAULT_BROWSER)
        self.assertFalse(cfg.first_run_done)
        self.assertTrue(cfg.quest_enabled)

    def test_kaputtes_json_gibt_standard(self):
        self.pfad.write_text("{das ist kein json", encoding="utf-8")
        self.assertEqual(config.load(self.pfad).theme, model.DEFAULT_THEME)

    def test_liste_statt_objekt_gibt_standard(self):
        self.pfad.write_text("[]", encoding="utf-8")
        self.assertEqual(config.load(self.pfad).name, model.NAME_FALLBACK)

    def test_unbekannte_werte_fallen_zurueck(self):
        self.pfad.write_text(
            json.dumps({"theme": "glitzer", "language": "xx", "browser": "lynx"}),
            encoding="utf-8",
        )
        cfg = config.load(self.pfad)
        self.assertEqual(cfg.theme, model.DEFAULT_THEME)
        self.assertEqual(cfg.language, model.DEFAULT_LANGUAGE)
        self.assertEqual(cfg.browser, model.DEFAULT_BROWSER)

    def test_falsche_typen_fallen_zurueck(self):
        self.pfad.write_text(
            json.dumps(
                {
                    "theme": 7,
                    "name": ["Anna"],
                    "quest_enabled": "ja",
                    "first_run_done": 1,
                    "quest_url": "javascript:alert(1)",
                }
            ),
            encoding="utf-8",
        )
        cfg = config.load(self.pfad)
        self.assertEqual(cfg.theme, model.DEFAULT_THEME)
        self.assertEqual(cfg.name, model.NAME_FALLBACK)
        self.assertTrue(cfg.quest_enabled)
        self.assertFalse(cfg.first_run_done)
        self.assertEqual(cfg.quest_url, model.QUEST_URL_DEFAULT)

    def test_richtige_datei_wird_gelesen(self):
        self.pfad.write_text(
            json.dumps(
                {
                    "name": "Testperson",
                    "language": "en",
                    "theme": "lucavis-hell",
                    "browser": "firefox",
                    "quest_enabled": False,
                    "first_run_done": True,
                }
            ),
            encoding="utf-8",
        )
        cfg = config.load(self.pfad)
        self.assertEqual(cfg.name, "Testperson")
        self.assertEqual(cfg.language, "en")
        self.assertEqual(cfg.theme, "lucavis-hell")
        self.assertEqual(cfg.browser, "firefox")
        self.assertFalse(cfg.quest_enabled)
        self.assertTrue(cfg.first_run_done)


class SpeichernTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_und_laden(self):
        pfad = self.heim / "unter" / "ordner" / "config.json"
        cfg = config.Config(name="Testperson", theme="lucavis-hell", quest_enabled=False)
        zurueck = config.save(cfg, pfad)
        self.assertEqual(zurueck, pfad)
        self.assertTrue(pfad.is_file())
        geladen = config.load(pfad)
        self.assertEqual(geladen, cfg)

    def test_datei_ist_lesbares_json(self):
        pfad = self.heim / "config.json"
        config.save(config.Config(), pfad)
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        self.assertEqual(daten["version"], config.CONFIG_VERSION)
        self.assertIn("quest_url", daten)

    def test_pfad_aus_umgebung(self):
        ziel = self.heim / "anders.json"
        self.assertEqual(
            config.config_path(env={"HOME": str(self.heim), "LUCAVIS_CONFIG": str(ziel)}),
            ziel,
        )

    def test_standardpfad_unter_home(self):
        self.assertEqual(
            config.config_path(env={"HOME": str(self.heim)}),
            self.heim / ".config/lucavis/config.json",
        )

    def test_env_hat_vorrang_vor_argument_nicht(self):
        ziel = self.heim / "argument.json"
        self.assertEqual(
            config.config_path(ziel, env={"HOME": str(self.heim), "LUCAVIS_CONFIG": "/x/y"}),
            ziel,
        )

    def test_with_aendert_nur_ein_feld(self):
        cfg = config.Config(name="Testperson")
        neu = cfg.with_(theme="lucavis-hell")
        self.assertEqual(neu.name, "Testperson")
        self.assertEqual(neu.theme, "lucavis-hell")
        self.assertNotEqual(cfg, neu)


if __name__ == "__main__":
    unittest.main()
