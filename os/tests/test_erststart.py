"""Tests fuer den Erststart-Assistenten, ohne Bildschirm."""

import json
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import config, erststart, model


class SchrittTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_start_ist_willkommen(self):
        self.assertEqual(self.ass.step, "willkommen")
        self.assertTrue(self.ass.is_first)
        self.assertFalse(self.ass.is_last)

    def test_weiter_und_zurueck(self):
        self.assertTrue(self.ass.next())
        self.assertEqual(self.ass.step, "name")
        self.assertTrue(self.ass.back())
        self.assertEqual(self.ass.step, "willkommen")
        self.assertFalse(self.ass.back())

    def test_ende(self):
        for _ in range(len(erststart.STEPS) - 1):
            self.ass.next()
        self.assertEqual(self.ass.step, "fertig")
        self.assertTrue(self.ass.is_last)
        self.assertFalse(self.ass.next())

    def test_besuchte_schritte(self):
        self.ass.next()
        self.ass.next()
        self.ass.back()
        self.assertEqual(self.ass.visited, ["willkommen", "name", "sprache"])

    def test_go_to_unbekannt(self):
        self.assertFalse(self.ass.go_to("gibtsnicht"))
        self.assertTrue(self.ass.go_to("quest"))
        self.assertEqual(self.ass.step, "quest")


class NameTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_normaler_name(self):
        antwort = self.ass.set_name("Testperson")
        self.assertTrue(antwort.ok)
        self.assertEqual(antwort.wert, "Testperson")
        self.assertEqual(antwort.meldung, "")
        self.assertEqual(self.ass.draft.name, "Testperson")

    def test_leerer_name_nutzt_standard_und_sagt_es(self):
        antwort = self.ass.set_name("  ")
        self.assertTrue(antwort.ok)
        self.assertEqual(antwort.wert, model.NAME_FALLBACK)
        self.assertIn("Leerer Name", antwort.meldung)

    def test_langer_name_wird_gekuerzt_und_gemeldet(self):
        antwort = self.ass.set_name("x" * 60)
        self.assertTrue(antwort.ok)
        self.assertEqual(len(str(antwort.wert)), model.NAME_MAX_LENGTH)
        self.assertIn("gekuerzt", antwort.meldung)


class SprachTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_gueltige_sprache(self):
        antwort = self.ass.set_language("en")
        self.assertTrue(antwort.ok)
        self.assertEqual(self.ass.draft.language, "en")

    def test_ungueltige_sprache_bleibt_deutsch(self):
        antwort = self.ass.set_language("fr")
        self.assertFalse(antwort.ok)
        self.assertEqual(antwort.wert, model.DEFAULT_LANGUAGE)
        self.assertEqual(self.ass.draft.language, model.DEFAULT_LANGUAGE)
        self.assertIn("unbekannt", antwort.meldung)


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_theme_setzen(self):
        antwort = self.ass.set_theme("lucavis-hell")
        self.assertTrue(antwort.ok)
        self.assertEqual(self.ass.draft.theme, "lucavis-hell")

    def test_unbekanntes_theme(self):
        antwort = self.ass.set_theme("neon")
        self.assertFalse(antwort.ok)
        self.assertEqual(self.ass.draft.theme, model.DEFAULT_THEME)


class BrowserTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_firefox_waehlen(self):
        antwort = self.ass.set_browser("firefox")
        self.assertTrue(antwort.ok)
        self.assertEqual(self.ass.draft.browser, "firefox")

    def test_unbekannter_browser(self):
        antwort = self.ass.set_browser("lynx")
        self.assertFalse(antwort.ok)
        self.assertEqual(self.ass.draft.browser, model.DEFAULT_BROWSER)


class QuestTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_an_aus(self):
        self.assertTrue(self.ass.set_quest("aus").ok)
        self.assertFalse(self.ass.draft.quest_enabled)
        self.assertTrue(self.ass.set_quest("an").ok)
        self.assertTrue(self.ass.draft.quest_enabled)

    def test_echter_bool(self):
        self.assertTrue(self.ass.set_quest(False).ok)
        self.assertFalse(self.ass.draft.quest_enabled)

    def test_unklarer_wert(self):
        antwort = self.ass.set_quest("vielleicht")
        self.assertFalse(antwort.ok)
        self.assertTrue(self.ass.draft.quest_enabled)
        self.assertIn("unklar", antwort.meldung)


class DispatchTest(unittest.TestCase):
    def setUp(self):
        self.ass = erststart.Erststart()

    def test_unbekannter_schritt_nimmt_keinen_wert(self):
        antwort = self.ass.set_value("fertig", "x")
        self.assertFalse(antwort.ok)
        self.assertIsNone(antwort.wert)

    def test_jeder_wertschritt_hat_eine_funktion(self):
        for schritt in erststart.VALUE_STEPS:
            self.assertIsInstance(self.ass.set_value(schritt, None), erststart.Antwort)


class ZusammenfassungTest(unittest.TestCase):
    def test_felder(self):
        self.ass = erststart.Erststart()
        self.ass.set_name("Testperson")
        self.ass.set_theme("lucavis-hell")
        self.ass.set_browser("firefox")
        self.ass.set_quest(False)
        text = self.ass.summary()
        self.assertEqual(text["name"], "Testperson")
        self.assertEqual(text["theme"], "Lucavis Hell")
        self.assertEqual(text["browser"], "Firefox (Platzhalter)")
        self.assertEqual(text["quest"], "aus")
        self.assertIn("Lucavis 1.0", text["version"])


class FinishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_finish_schreibt_datei(self):
        ass = erststart.Erststart()
        ass.set_name("Testperson")
        ass.set_theme("lucavis-hell")
        fertig = ass.finish(self.pfad)
        self.assertTrue(fertig.first_run_done)
        daten = json.loads(self.pfad.read_text(encoding="utf-8"))
        self.assertTrue(daten["first_run_done"])
        self.assertEqual(daten["name"], "Testperson")
        self.assertEqual(daten["theme"], "lucavis-hell")

    def test_finish_effects_enthalten_theme_browser_quest(self):
        ass = erststart.Erststart()
        ass.set_theme("lucavis-hell")
        arten = {effekt.kind for effekt in ass.finish_effects(self.pfad)}
        self.assertEqual(arten, {"datei", "xfconf", "mime", "config"})


class OhneBildschirmTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "config.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_alle_schritte_werden_durchlaufen(self):
        _, protokoll = erststart.run_noninteractive(
            {"name": "Testperson", "sprache": "en", "theme": "lucavis-hell", "browser": "firefox", "quest": False},
            self.pfad,
        )
        schritte = [zeile for zeile in protokoll if zeile.startswith("Schritt ")]
        self.assertEqual(len(schritte), len(erststart.STEPS))
        for schritt in erststart.STEPS:
            self.assertTrue(any(zeile.startswith(f"Schritt {schritt}:") for zeile in protokoll), schritt)

    def test_werte_landen_in_der_datei(self):
        cfg, _ = erststart.run_noninteractive(
            {"name": "Testperson", "sprache": "en", "theme": "lucavis-hell", "browser": "firefox", "quest": False},
            self.pfad,
        )
        self.assertTrue(cfg.first_run_done)
        geladen = config.load(self.pfad)
        self.assertEqual(geladen.name, "Testperson")
        self.assertEqual(geladen.language, "en")
        self.assertEqual(geladen.theme, "lucavis-hell")
        self.assertEqual(geladen.browser, "firefox")
        self.assertFalse(geladen.quest_enabled)

    def test_ohne_werte_nimmt_standard(self):
        cfg, _ = erststart.run_noninteractive(None, self.pfad)
        self.assertEqual(cfg.name, model.NAME_FALLBACK)
        self.assertEqual(cfg.language, model.DEFAULT_LANGUAGE)
        self.assertEqual(cfg.theme, model.DEFAULT_THEME)
        self.assertTrue(cfg.quest_enabled)

    def test_ungueltiger_wert_bricht_nicht_ab(self):
        cfg, protokoll = erststart.run_noninteractive({"theme": "neon"}, self.pfad)
        self.assertEqual(cfg.theme, model.DEFAULT_THEME)
        self.assertTrue(any("Hinweis" in zeile for zeile in protokoll))
        self.assertTrue(cfg.first_run_done)

    def test_zweiter_lauf_ueberschreibt(self):
        erststart.run_noninteractive({"name": "Anna"}, self.pfad)
        cfg, _ = erststart.run_noninteractive({"name": "Testperson"}, self.pfad)
        self.assertEqual(cfg.name, "Testperson")
        self.assertTrue(config.load(self.pfad).first_run_done)


if __name__ == "__main__":
    unittest.main()
