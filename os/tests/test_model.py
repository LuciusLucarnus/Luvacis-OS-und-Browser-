"""Tests fuer die festen Werte und Pruefungen."""

import unittest

import _bootstrap  # noqa: F401
from lucavis_core import model


class NameTest(unittest.TestCase):
    def test_leerer_name_gibt_standard(self):
        self.assertEqual(model.normalize_name(""), model.NAME_FALLBACK)
        self.assertEqual(model.normalize_name("   "), model.NAME_FALLBACK)
        self.assertEqual(model.normalize_name(None), model.NAME_FALLBACK)

    def test_leerraum_wird_zusammengefasst(self):
        self.assertEqual(model.normalize_name("  Anna   Maria  "), "Anna Maria")

    def test_steuerzeichen_werden_entfernt(self):
        self.assertEqual(model.normalize_name("An\x07na\n"), "Anna")

    def test_langer_name_wird_gekuerzt(self):
        lang = "A" * 80
        self.assertEqual(len(model.normalize_name(lang)), model.NAME_MAX_LENGTH)

    def test_name_mit_umlaut_bleibt(self):
        self.assertEqual(model.normalize_name("Jürgen"), "Jürgen")


class SprachTest(unittest.TestCase):
    def test_bekannte_sprache(self):
        self.assertEqual(model.normalize_language("de"), "de")
        self.assertEqual(model.normalize_language(" EN "), "en")

    def test_unbekannte_sprache(self):
        self.assertIsNone(model.normalize_language("fr"))
        self.assertIsNone(model.normalize_language(3))
        self.assertIsNone(model.normalize_language(None))


class ThemeTest(unittest.TestCase):
    def test_bekanntes_theme(self):
        self.assertEqual(model.normalize_theme("lucavis-hell"), "lucavis-hell")

    def test_unbekanntes_theme(self):
        self.assertIsNone(model.normalize_theme("windows95"))

    def test_theme_liefert_gtk_namen(self):
        thema = model.theme("lucavis-dunkel")
        self.assertEqual(thema.gtk_theme, "Lucavis-Dunkel")
        self.assertEqual(thema.icon_theme, "Lucavis")

    def test_theme_fallback(self):
        self.assertEqual(model.theme("gibtsnicht").key, model.DEFAULT_THEME)


class BrowserTest(unittest.TestCase):
    def test_bekannter_browser(self):
        self.assertEqual(model.normalize_browser("firefox"), "firefox")

    def test_unbekannter_browser(self):
        self.assertIsNone(model.normalize_browser("lynx"))

    def test_desktop_datei_je_browser(self):
        self.assertEqual(model.browser_desktop("lucavis"), "lucavis-browser.desktop")
        self.assertEqual(model.browser_desktop("firefox"), "firefox-esr.desktop")

    def test_mime_typen(self):
        self.assertEqual(
            model.MIME_TYPES,
            ("x-scheme-handler/http", "x-scheme-handler/https", "text/html"),
        )


class UrlTest(unittest.TestCase):
    def test_https_ist_erlaubt(self):
        self.assertEqual(model.normalize_url("https://quest.de"), "https://quest.de")

    def test_schraegstrich_am_ende_bleibt(self):
        self.assertEqual(model.normalize_url("https://quest.de/"), "https://quest.de/")
        self.assertEqual(
            model.normalize_url("https://quest.de/pfad/"), "https://quest.de/pfad/"
        )

    def test_leerraum_wird_entfernt(self):
        self.assertEqual(model.normalize_url("  https://quest.de/x  "), "https://quest.de/x")

    def test_http_ist_erlaubt(self):
        self.assertEqual(model.normalize_url("http://localhost:8080"), "http://localhost:8080")

    def test_boese_schemata_werden_abgelehnt(self):
        for boese in ("javascript:alert(1)", "file:///etc/passwd", "ftp://x.de", "", None, 42):
            self.assertEqual(model.normalize_url(boese), model.QUEST_URL_DEFAULT, boese)

    def test_nur_schema_ist_zu_kurz(self):
        self.assertEqual(model.normalize_url("https://"), model.QUEST_URL_DEFAULT)


class BoolTest(unittest.TestCase):
    def test_echte_werte(self):
        self.assertIs(model.normalize_bool(True), True)
        self.assertIs(model.normalize_bool(False), False)

    def test_zahlen(self):
        self.assertIs(model.normalize_bool(1), True)
        self.assertIs(model.normalize_bool(0), False)
        self.assertIsNone(model.normalize_bool(2))

    def test_texte(self):
        self.assertIs(model.normalize_bool("an"), True)
        self.assertIs(model.normalize_bool("AUS"), False)
        self.assertIs(model.normalize_bool("nein"), False)
        self.assertIsNone(model.normalize_bool("vielleicht"))


class VersionTest(unittest.TestCase):
    def test_versionszeile_hat_beide_nummern(self):
        zeile = model.version_line()
        self.assertIn("Lucavis 1.0", zeile)
        self.assertIn("Einstellungen 1.4", zeile)

    def test_quest_hinweis_ist_ehrlich(self):
        self.assertIn("Web-App", model.QUEST_LOGIN_HINT)
        self.assertIn("Anmeldung", model.QUEST_LOGIN_HINT)
        self.assertIn("Browserfenster", model.QUEST_LOGIN_HINT)
        self.assertIn("Paket", model.QUEST_LOGIN_HINT)
        self.assertIn("eigenen Quest-Fenster", model.QUEST_LOGIN_HINT)


if __name__ == "__main__":
    unittest.main()
