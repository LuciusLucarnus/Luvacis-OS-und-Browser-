"""Tests fuer Quest als Web-App: Startbefehl und Menueeintrag."""

import unittest

import _bootstrap  # noqa: F401
from lucavis_core import config, model, quest

URL = "https://quest.example.org/"


class StartbefehlTest(unittest.TestCase):
    def test_app_fenster_wenn_browser_das_kann(self):
        befehl = quest.launcher_for(URL, "lucavis", available=["lucavis-browser"], native=False)
        self.assertTrue(befehl.gefunden)
        self.assertTrue(befehl.app_window)
        self.assertFalse(befehl.nativ)
        self.assertEqual(befehl.argv, ["lucavis-browser", f"--app={URL}"])
        self.assertIn("Browserfenster", befehl.hinweis)
        self.assertIn("Anmeldung", befehl.hinweis)

    def test_firefox_ohne_app_fenster(self):
        befehl = quest.launcher_for(URL, "firefox", available=["firefox"], native=False)
        self.assertTrue(befehl.gefunden)
        self.assertFalse(befehl.app_window)
        self.assertEqual(befehl.argv, ["firefox", URL])
        self.assertIn("Tab", befehl.hinweis)

    def test_kein_browser(self):
        befehl = quest.launcher_for(URL, "lucavis", available=[], native=False)
        self.assertFalse(befehl.gefunden)
        self.assertEqual(befehl.argv, [])
        self.assertIn("Kein Browser und kein Quest-Paket", befehl.hinweis)

    def test_wunsch_firefox_hat_vorrang(self):
        befehl = quest.launcher_for(
            URL, "firefox", available=["lucavis-browser", "firefox"], native=False
        )
        self.assertEqual(befehl.argv[0], "firefox")

    def test_ohne_wunsch_gewinnt_app_fenster(self):
        befehl = quest.launcher_for(URL, "lucavis", available=["firefox", "chromium"], native=False)
        self.assertEqual(befehl.argv[0], "chromium")
        self.assertTrue(befehl.app_window)

    def test_chromium_als_ersatz(self):
        befehl = quest.launcher_for(URL, "lucavis", available=["chromium-browser"], native=False)
        self.assertEqual(befehl.argv, ["chromium-browser", f"--app={URL}"])

    def test_nur_unbekannter_browser(self):
        befehl = quest.launcher_for(URL, "lucavis", available=["lynx"], native=False)
        self.assertFalse(befehl.gefunden)
        self.assertIn("Kein passender Browser", befehl.hinweis)

    def test_natives_paket_hat_vorrang(self):
        befehl = quest.launcher_for(URL, "lucavis", available=["lucavis-browser"], native=True)
        self.assertTrue(befehl.gefunden)
        self.assertTrue(befehl.nativ)
        self.assertTrue(befehl.app_window)
        self.assertEqual(befehl.argv, [quest.model.QUEST_NATIVE_BIN])
        self.assertIn("installiertes Paket", befehl.hinweis)

    def test_nativer_pfad_wird_benutzt(self):
        befehl = quest.launcher_for(
            URL, "lucavis", available=[], native=True, native_pfad=["/opt/Quest/quest"]
        )
        self.assertEqual(befehl.argv, ["/opt/Quest/quest"])

    def test_web_app_adresse_ist_die_offizielle(self):
        self.assertEqual(model.QUEST_URL_DEFAULT, "https://web.quest.app/?lang=de")

    def test_available_browsers_nutzt_which(self):
        self.assertEqual(
            quest.available_browsers(which=lambda name: name == "firefox"),
            ["firefox"],
        )


class MenueeintragTest(unittest.TestCase):
    def test_eintrag_ist_web_app(self):
        text = quest.desktop_entry(config.Config())
        self.assertIn("X-Lucavis-WebApp=true", text)
        self.assertIn("Exec=lucavis-quest", text)
        self.assertIn("Anmeldung", text)
        self.assertIn("Hidden=false", text)
        self.assertIn("X-Lucavis-Quest-Paket=", text)

    def test_eintrag_im_arbeitsplatz_ist_aus(self):
        text = quest.desktop_entry(config.Config(), "arbeit")
        self.assertIn("Hidden=true", text)

    def test_quest_aus_ist_aus(self):
        text = quest.desktop_entry(config.Config(quest_enabled=False), "feierabend")
        self.assertIn("Hidden=true", text)

    def test_quest_adresse_kommt_aus_der_konfiguration(self):
        cfg = config.Config(quest_url="https://quest.example.org/")
        self.assertIn("X-Lucavis-Quest-URL=https://quest.example.org/", quest.desktop_entry(cfg))

    def test_ausgeblendet(self):
        text = quest.desktop_entry(config.Config(quest_enabled=False))
        self.assertIn("Hidden=true", text)

    def test_pfad(self):
        self.assertEqual(
            str(quest.desktop_path("/home/user")),
            "/home/user/.local/share/applications/" + model.QUEST_DESKTOP_ID,
        )


if __name__ == "__main__":
    unittest.main()
