"""Tests fuer die Aenderungen: Inhalt und Ausfuehrung."""

import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import config, effects, model


class InhaltTest(unittest.TestCase):
    def test_gtk_ini_dunkel_und_hell(self):
        dunkel = effects.gtk_ini("lucavis-dunkel")
        hell = effects.gtk_ini("lucavis-hell")
        self.assertIn("gtk-theme-name=Lucavis-Dunkel", dunkel)
        self.assertIn("gtk-application-prefer-dark-theme=1", dunkel)
        self.assertIn("gtk-theme-name=Lucavis-Hell", hell)
        self.assertIn("gtk-application-prefer-dark-theme=0", hell)
        self.assertTrue(dunkel.startswith("[Settings]"))

    def test_xsettings_xml_hat_theme_und_icons(self):
        xml = effects.xsettings_xml("lucavis-hell")
        self.assertIn('value="Lucavis-Hell"', xml)
        self.assertIn('value="Lucavis"', xml)
        self.assertTrue(xml.startswith("<?xml"))

    def test_quest_desktop_eintrag(self):
        text = effects.quest_desktop(config.Config())
        self.assertIn("Exec=lucavis-quest", text)
        self.assertIn("Icon=lucavis-quest", text)
        self.assertIn("Hidden=false", text)
        self.assertIn("Anmeldung", text)
        self.assertIn(f"X-Lucavis-Quest-URL={model.QUEST_URL_DEFAULT}", text)
        self.assertIn("Categories=Network;Utility;", text)

    def test_quest_desktop_ausgeblendet(self):
        text = effects.quest_desktop(config.Config(quest_enabled=False))
        self.assertIn("Hidden=true", text)


class ListeTest(unittest.TestCase):
    def test_theme_effects(self):
        liste = effects.theme_effects("lucavis-dunkel")
        self.assertEqual(len(liste), 5)
        self.assertEqual(
            [effekt.target for effekt in liste if effekt.kind == "xfconf"],
            ["Net/ThemeName", "Net/IconThemeName"],
        )

    def test_browser_effects_deckt_alle_mime_typen(self):
        liste = effects.browser_effects("firefox")
        self.assertEqual([effekt.target for effekt in liste], list(model.MIME_TYPES))
        self.assertTrue(all(effekt.value == "firefox-esr.desktop" for effekt in liste))

    def test_full_effects_enthaelt_config_am_ende(self):
        liste = effects.full_effects(config.Config())
        self.assertEqual(liste[-1].kind, "config")
        self.assertEqual(liste[-1].target, config.CONFIG_RELPATH)

    def test_changes_between_nichts_geaendert(self):
        cfg = config.Config()
        liste = effects.changes_between(cfg, cfg)
        self.assertEqual([effekt.kind for effekt in liste], ["config"])

    def test_changes_between_alle_drei(self):
        alt = config.Config()
        neu = config.Config(theme="lucavis-hell", browser="firefox", quest_enabled=False)
        arten = [effekt.kind for effekt in effects.changes_between(alt, neu)]
        self.assertEqual(arten.count("datei"), 4)
        self.assertEqual(arten.count("xfconf"), 2)
        self.assertEqual(arten.count("mime"), 3)
        self.assertEqual(arten.count("config"), 1)


class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.aufrufe = []

    def tearDown(self):
        self.tmp.cleanup()

    def test_dateien_landen_im_home(self):
        protokoll = effects.apply(
            [effects.Effect("datei", ".config/gtk-3.0/settings.ini", "INHALT\n")],
            self.heim,
            run=self.aufrufe.append,
        )
        ziel = self.heim / ".config/gtk-3.0/settings.ini"
        self.assertEqual(ziel.read_text(encoding="utf-8"), "INHALT\n")
        self.assertEqual(len(protokoll), 1)
        self.assertIn("DATEI", protokoll[0])

    def test_config_wird_geschrieben(self):
        cfg = config.Config(name="Testperson")
        effects.apply([effects.config_effect(cfg)], self.heim, run=self.aufrufe.append)
        self.assertTrue((self.heim / config.CONFIG_RELPATH).is_file())
        self.assertEqual(config.load(self.heim / config.CONFIG_RELPATH).name, "Testperson")

    def test_mime_und_xfconf_rufen_befehle(self):
        effects.apply(effects.browser_effects("lucavis"), self.heim, run=self.aufrufe.append)
        self.assertEqual(len(self.aufrufe), 3)
        self.assertEqual(self.aufrufe[0][0], "xdg-mime")
        self.assertEqual(self.aufrufe[0][1], "default")
        self.assertEqual(self.aufrufe[0][2], "lucavis-browser.desktop")

        self.aufrufe.clear()
        effects.apply([effects.Effect("xfconf", "Net/ThemeName", "Lucavis-Hell")],
                      self.heim, run=self.aufrufe.append)
        self.assertEqual(self.aufrufe[0][0], "xfconf-query")
        self.assertIn("/Net/ThemeName", self.aufrufe[0])

    def test_dry_run_schreibt_nichts_und_ruft_nichts(self):
        protokoll = effects.apply(effects.full_effects(config.Config()), self.heim,
                                  run=self.aufrufe.append, dry_run=True)
        self.assertTrue(protokoll)
        self.assertEqual(self.aufrufe, [])
        self.assertEqual(list(self.heim.iterdir()), [])

    def test_unbekannte_art_wird_gemeldet(self):
        protokoll = effects.apply([effects.Effect("zauber", "x", "y")], self.heim,
                                  run=self.aufrufe.append)
        self.assertIn("UNBEKANNT", protokoll[0])


class ProfilDateienTest(unittest.TestCase):
    def test_arbeitsplatz_versteckt_freizeit_apps(self):
        liste = effects.app_entries(config.Config(), "arbeit")
        self.assertEqual(len(liste), 14)
        ruhe = [e for e in liste if e.target == effects.RUHE_DESKTOP_PATH][0]
        quest = [e for e in liste if e.target == effects.QUEST_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", ruhe.value)
        self.assertIn("Hidden=true", quest.value)

    def test_arbeitsplatz_zeigt_den_tagesplan(self):
        liste = effects.app_entries(config.Config(), "arbeit")
        tagesplan = [e for e in liste if e.target == effects.TAGESPLAN_DESKTOP_PATH][0]
        self.assertIn("Hidden=false", tagesplan.value)
        self.assertIn("Exec=lucavis-tagesplan", tagesplan.value)

    def test_feierabend_zeigt_quest_und_ruhe(self):
        liste = effects.app_entries(config.Config(), "feierabend")
        for ziel in (effects.QUEST_DESKTOP_PATH, effects.RUHE_DESKTOP_PATH):
            effekt = [e for e in liste if e.target == ziel][0]
            self.assertIn("Hidden=false", effekt.value)

    def test_suche_bleibt_in_beiden_profilen_sichtbar(self):
        for profil in ("arbeit", "feierabend"):
            liste = effects.app_entries(config.Config(), profil)
            suche = [e for e in liste if e.target == effects.SUCHE_DESKTOP_PATH][0]
            self.assertIn("Hidden=false", suche.value, profil)
            self.assertIn("Exec=lucavis-suche", suche.value)

    def test_aktualisierung_und_zettel_bleiben_sichtbar(self):
        for profil in ("arbeit", "feierabend"):
            liste = effects.app_entries(config.Config(), profil)
            for ziel, befehl in (
                (effects.AKTUALISIERUNG_DESKTOP_PATH, "Exec=lucavis-aktualisieren"),
                (effects.ZETTEL_DESKTOP_PATH, "Exec=lucavis-zettel"),
            ):
                effekt = [e for e in liste if e.target == ziel][0]
                self.assertIn("Hidden=false", effekt.value, (profil, ziel))
                self.assertIn(befehl, effekt.value)

    def test_fokus_bleibt_in_beiden_profilen_sichtbar(self):
        for profil in ("arbeit", "feierabend"):
            liste = effects.app_entries(config.Config(), profil)
            fokus = [e for e in liste if e.target == effects.FOKUS_DESKTOP_PATH][0]
            self.assertIn("Hidden=false", fokus.value, profil)
            self.assertIn("Exec=lucavis-fokus", fokus.value)

    def test_klangraum_nur_im_feierabend(self):
        arbeit = effects.app_entries(config.Config(), "arbeit")
        feierabend = effects.app_entries(config.Config(), "feierabend")
        k_arbeit = [e for e in arbeit if e.target == effects.KLANGRAUM_DESKTOP_PATH][0]
        k_frei = [e for e in feierabend if e.target == effects.KLANGRAUM_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", k_arbeit.value)
        self.assertIn("Hidden=false", k_frei.value)
        self.assertIn("Exec=lucavis-klangraum", k_frei.value)

    def test_eve_nur_im_arbeitsplatz(self):
        arbeit = effects.app_entries(config.Config(), "arbeit")
        feierabend = effects.app_entries(config.Config(), "feierabend")
        e_arbeit = [e for e in arbeit if e.target == effects.EVE_DESKTOP_PATH][0]
        e_frei = [e for e in feierabend if e.target == effects.EVE_DESKTOP_PATH][0]
        self.assertIn("Hidden=false", e_arbeit.value)
        self.assertIn("Hidden=true", e_frei.value)
        self.assertIn("Exec=lucavis-eve", e_arbeit.value)

    def test_sitzung_bleibt_in_beiden_profilen_sichtbar(self):
        for profil in ("arbeit", "feierabend"):
            liste = effects.app_entries(config.Config(), profil)
            eintrag = [e for e in liste if e.target == effects.SITZUNG_DESKTOP_PATH][0]
            self.assertIn("Hidden=false", eintrag.value)
            self.assertIn("Exec=lucavis-sitzung", eintrag.value)

    def test_ablage_ist_nur_im_arbeitsplatz_da(self):
        arbeit = [e for e in effects.app_entries(config.Config(), "arbeit")
                  if e.target == effects.ABLAGE_DESKTOP_PATH][0]
        feierabend = [e for e in effects.app_entries(config.Config(), "feierabend")
                      if e.target == effects.ABLAGE_DESKTOP_PATH][0]
        self.assertIn("Hidden=false", arbeit.value)
        self.assertIn("Exec=lucavis-ablage", arbeit.value)
        self.assertIn("Hidden=true", feierabend.value)

    def test_ablage_ist_nicht_in_der_programm_tabelle(self):
        self.assertNotIn("lucavis-ablage", effects.PROGRAMM_PROFILE)

    def test_kreativ_ist_in_beiden_profilen_da(self):
        for profil in ("arbeit", "feierabend"):
            liste = effects.app_entries(config.Config(), profil)
            eintrag = [e for e in liste if e.target == effects.KREATIV_DESKTOP_PATH][0]
            self.assertIn("Hidden=false", eintrag.value, profil)
            self.assertIn("Exec=lucavis-kreativ", eintrag.value)

    def test_zwischenablage_ist_nur_im_arbeitsplatz_da(self):
        arbeit = [e for e in effects.app_entries(config.Config(), "arbeit")
                  if e.target == effects.ZWISCHENABLAGE_DESKTOP_PATH][0]
        feierabend = [e for e in effects.app_entries(config.Config(), "feierabend")
                      if e.target == effects.ZWISCHENABLAGE_DESKTOP_PATH][0]
        self.assertIn("Hidden=false", arbeit.value)
        self.assertIn("Exec=lucavis-zwischenablage", arbeit.value)
        self.assertIn("Hidden=true", feierabend.value)

    def test_bilderrahmen_ist_nur_im_feierabend_da(self):
        feierabend = [e for e in effects.app_entries(config.Config(), "feierabend")
                      if e.target == effects.BILDERRAHMEN_DESKTOP_PATH][0]
        arbeit = [e for e in effects.app_entries(config.Config(), "arbeit")
                  if e.target == effects.BILDERRAHMEN_DESKTOP_PATH][0]
        self.assertIn("Hidden=false", feierabend.value)
        self.assertIn("Exec=lucavis-bilderrahmen", feierabend.value)
        self.assertIn("Hidden=true", arbeit.value)

    def test_feierabend_blendet_den_tagesplan_aus(self):
        liste = effects.app_entries(config.Config(), "feierabend")
        tagesplan = [e for e in liste if e.target == effects.TAGESPLAN_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", tagesplan.value)

    def test_quest_schalter_schlaegt_profil(self):
        cfg = config.Config(quest_enabled=False)
        liste = effects.app_entries(cfg, "feierabend")
        quest_effekt = [e for e in liste if e.target == effects.QUEST_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", quest_effekt.value)

    def test_full_effects_nimmt_profil(self):
        liste = effects.full_effects(config.Config(), "arbeit")
        quest_effekt = [e for e in liste if e.target == effects.QUEST_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", quest_effekt.value)


class NeueArtenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.aufrufe = []

    def tearDown(self):
        self.tmp.cleanup()

    def _fake(self, cmd):
        self.aufrufe.append(list(cmd))
        if cmd[:2] == ["xrandr", "--query"]:
            return "HDMI-1 connected primary 1280x720+0+0\n"
        return ""

    def test_start_startet_programm(self):
        protokoll = effects.apply(
            [effects.Effect(effects.START, "lucavis-ruhe-ecke", "")],
            self.heim,
            run=self._fake,
        )
        self.assertEqual(self.aufrufe, [["lucavis-ruhe-ecke"]])
        self.assertIn("START lucavis-ruhe-ecke", protokoll)

    def test_helligkeit_nutzt_xrandr(self):
        protokoll = effects.apply(
            [effects.Effect(effects.HELLIGKEIT, "bildschirm", "0.8")],
            self.heim,
            run=self._fake,
        )
        self.assertEqual(
            self.aufrufe[-1], ["xrandr", "--output", "HDMI-1", "--brightness", "0.80"]
        )
        self.assertEqual(protokoll, ["HELLIGKEIT HDMI-1=0.80"])

    def test_helligkeit_begrenzt_werte(self):
        self.assertIn("0.10", effects.brightness_line("0.01", lambda _cmd: None, True))
        self.assertIn("1.00", effects.brightness_line("7", lambda _cmd: None, True))
        self.assertIn("unlesbar", effects.brightness_line("hell", lambda _cmd: None, True))

    def test_notifyd_setzt_schalter(self):
        effects.apply(
            [effects.Effect(effects.NOTIFYD, "/do-not-disturb", "true")],
            self.heim,
            run=self._fake,
        )
        self.assertEqual(
            self.aufrufe[0],
            ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-s", "true"],
        )


if __name__ == "__main__":
    unittest.main()
