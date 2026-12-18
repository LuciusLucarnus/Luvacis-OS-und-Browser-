"""Tests fuer die Lucavis-Einstellungen."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import config, effects, einstellungen, model, zettel


def _cfg(**kwargs):
    return config.Config(**kwargs)


class ThemeWechselTest(unittest.TestCase):
    def test_theme_wechsel(self):
        ergebnis = einstellungen.set_theme(_cfg(), "lucavis-hell")
        self.assertTrue(ergebnis.ok)
        self.assertEqual(ergebnis.config.theme, "lucavis-hell")
        arten = [effekt.kind for effekt in ergebnis.effects]
        self.assertEqual(arten.count("xfconf"), 2)
        self.assertEqual(arten.count("datei"), 3)
        self.assertEqual(arten[-1], "config")

    def test_gleiches_theme_schreibt_nur_config(self):
        ergebnis = einstellungen.set_theme(_cfg(theme="lucavis-hell"), "lucavis-hell")
        self.assertEqual([effekt.kind for effekt in ergebnis.effects], ["config"])
        self.assertIn("schon gesetzt", ergebnis.meldung)

    def test_unbekanntes_theme_aendert_nichts(self):
        alt = _cfg(theme="lucavis-dunkel")
        ergebnis = einstellungen.set_theme(alt, "neon")
        self.assertFalse(ergebnis.ok)
        self.assertEqual(ergebnis.config, alt)
        self.assertEqual(ergebnis.effects, [])


class BrowserWechselTest(unittest.TestCase):
    def test_firefox_als_standard(self):
        ergebnis = einstellungen.set_browser(_cfg(), "firefox")
        self.assertTrue(ergebnis.ok)
        self.assertEqual(ergebnis.config.browser, "firefox")
        mimes = [effekt for effekt in ergebnis.effects if effekt.kind == "mime"]
        self.assertEqual(len(mimes), 3)
        self.assertEqual({effekt.target for effekt in mimes}, set(model.MIME_TYPES))
        self.assertTrue(all(effekt.value == "firefox-esr.desktop" for effekt in mimes))

    def test_lucavis_browser_als_standard(self):
        ergebnis = einstellungen.set_browser(_cfg(browser="firefox"), "lucavis")
        mimes = [effekt for effekt in ergebnis.effects if effekt.kind == "mime"]
        self.assertTrue(all(effekt.value == "lucavis-browser.desktop" for effekt in mimes))

    def test_gleicher_browser(self):
        ergebnis = einstellungen.set_browser(_cfg(browser="lucavis"), "lucavis")
        self.assertEqual([effekt.kind for effekt in ergebnis.effects], ["config"])
        self.assertIn("lucavis-browser.desktop", ergebnis.meldung)

    def test_unbekannter_browser(self):
        ergebnis = einstellungen.set_browser(_cfg(), "lynx")
        self.assertFalse(ergebnis.ok)
        self.assertEqual(ergebnis.effects, [])


class QuestSchalterTest(unittest.TestCase):
    def test_quest_aus_blendet_eintrag_aus(self):
        ergebnis = einstellungen.set_quest(_cfg(quest_enabled=True), False)
        self.assertTrue(ergebnis.ok)
        self.assertFalse(ergebnis.config.quest_enabled)
        datei = [effekt for effekt in ergebnis.effects if effekt.kind == "datei"]
        self.assertEqual(len(datei), 1)
        self.assertIn("Hidden=true", datei[0].value)
        self.assertEqual(datei[0].target, effects.QUEST_DESKTOP_PATH)

    def test_quest_an(self):
        ergebnis = einstellungen.set_quest(_cfg(quest_enabled=False), True)
        datei = [effekt for effekt in ergebnis.effects if effekt.kind == "datei"]
        self.assertIn("Hidden=false", datei[0].value)
        self.assertIn("Anmeldung", ergebnis.meldung)

    def test_ungueltiger_schalter(self):
        ergebnis = einstellungen.set_quest(_cfg(), "vielleicht")
        self.assertFalse(ergebnis.ok)
        self.assertEqual(ergebnis.effects, [])

    def test_adresse_setzen(self):
        ergebnis = einstellungen.set_quest_url(_cfg(), "https://quest.example.org/")
        self.assertEqual(ergebnis.config.quest_url, "https://quest.example.org/")
        self.assertTrue(any(effekt.kind == "config" for effekt in ergebnis.effects))

    def test_boese_adresse_wird_abgelehnt(self):
        ergebnis = einstellungen.set_quest_url(_cfg(), "javascript:alert(1)")
        self.assertEqual(ergebnis.config.quest_url, model.QUEST_URL_DEFAULT)


class ErststartNeuTest(unittest.TestCase):
    def test_reset_macht_erststart_wieder_faellig(self):
        ergebnis = einstellungen.reset_first_run(_cfg(first_run_done=True))
        self.assertFalse(ergebnis.config.first_run_done)
        self.assertEqual(ergebnis.effects[-1].kind, "config")
        self.assertIn("wieder faellig", ergebnis.meldung)

    def test_reset_bei_schon_offenem_erststart(self):
        ergebnis = einstellungen.reset_first_run(_cfg(first_run_done=False))
        self.assertFalse(ergebnis.config.first_run_done)


class VersionTest(unittest.TestCase):
    def test_version_ist_sichtbar(self):
        zeilen = einstellungen.version_info(_cfg(name="Testperson", first_run_done=True))
        text = "\n".join(zeilen)
        self.assertIn("Lucavis 1.0", text)
        self.assertIn("Einstellungen 1.4", text)
        self.assertIn("Testperson", text)
        self.assertIn("Standardbrowser", text)
        self.assertIn("Quest", text)

    def test_app_version_ist_1_4(self):
        self.assertEqual(model.APP_VERSION, "1.4")

    def test_version_info_zeigt_profil(self):
        text = "\n".join(einstellungen.version_info(_cfg(), "arbeit"))
        self.assertIn("Profil: Arbeitsplatz", text)
        text2 = "\n".join(einstellungen.version_info(_cfg(), "feierabend"))
        self.assertIn("Profil: Feierabend", text2)

    def test_quest_adresse_ist_die_offizielle_web_app(self):
        self.assertEqual(model.QUEST_URL_DEFAULT, "https://web.quest.app/?lang=de")


class ZettelAutostartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"HOME": str(self.heim)}, clear=False)
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_an_und_aus(self):
        ergebnis = einstellungen.set_zettel_autostart("an")
        self.assertTrue(ergebnis.ok)
        self.assertTrue(ergebnis.an)
        self.assertIn("starten beim Anmelden", ergebnis.meldung)
        self.assertTrue(zettel.autostart_an())

        aus = einstellungen.set_zettel_autostart("aus")
        self.assertTrue(aus.ok)
        self.assertFalse(aus.an)
        self.assertFalse(zettel.autostart_an())

    def test_unbekannter_wert(self):
        ergebnis = einstellungen.set_zettel_autostart("vielleicht")
        self.assertFalse(ergebnis.ok)
        self.assertIn("unklar", ergebnis.meldung)
        self.assertFalse(zettel.autostart_an())

    def test_version_info_nennt_die_zettel(self):
        zeilen = einstellungen.version_info(_cfg())
        self.assertTrue(any(zeile.startswith("Notizzettel beim Anmelden:") for zeile in zeilen))


if __name__ == "__main__":
    unittest.main()
