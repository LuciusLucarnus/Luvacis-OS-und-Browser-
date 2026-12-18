"""Tests fuer das Profil Arbeitsplatz / Feierabend."""

import json
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import config, effects, model, profil

JETZT = 1_700_000_000.0


def z(**kwargs):
    return profil.Zustand(**kwargs)


class NormalisierenTest(unittest.TestCase):
    def test_schluessel(self):
        self.assertEqual(profil.normalize_profile("arbeit"), "arbeit")
        self.assertEqual(profil.normalize_profile(" FEIERABEND "), "feierabend")

    def test_deutsche_namen(self):
        self.assertEqual(profil.normalize_profile("Arbeitsplatz"), "arbeit")
        self.assertEqual(profil.normalize_profile("feierabend"), "feierabend")

    def test_unsinn(self):
        self.assertIsNone(profil.normalize_profile("urlaub"))
        self.assertIsNone(profil.normalize_profile(None))
        self.assertIsNone(profil.normalize_profile(3))

    def test_standard_ist_feierabend(self):
        self.assertEqual(profil.Zustand().profile, "feierabend")
        self.assertEqual(model.PROFILE_DEFAULT, "feierabend")

    def test_label(self):
        self.assertEqual(profil.label("arbeit"), "Arbeitsplatz")
        self.assertEqual(profil.label("feierabend"), "Feierabend")
        self.assertEqual(profil.label("quatsch"), "Feierabend")


class UmschaltenTest(unittest.TestCase):
    def test_auf_arbeit(self):
        neu, meldung = profil.set_profile(z(), "arbeit", JETZT)
        self.assertEqual(neu.profile, "arbeit")
        self.assertEqual(neu.changed_at, JETZT)
        self.assertIn("Arbeitsplatz", meldung)
        self.assertIn("stumm", meldung)

    def test_auf_feierabend(self):
        neu, meldung = profil.set_profile(z(profile="arbeit"), "feierabend", JETZT)
        self.assertEqual(neu.profile, "feierabend")
        self.assertIn("Feierabend", meldung)
        self.assertIn("Ruhe-Ecke", meldung)

    def test_gleiches_profil(self):
        neu, meldung = profil.set_profile(z(profile="arbeit"), "arbeit", JETZT)
        self.assertEqual(neu.profile, "arbeit")
        self.assertIn("schon Arbeitsplatz", meldung)

    def test_unbekanntes_profil(self):
        alt = z()
        neu, meldung = profil.set_profile(alt, "urlaub", JETZT)
        self.assertEqual(neu, alt)
        self.assertIn("unbekannt", meldung)

    def test_toggle_hin_und_zurueck(self):
        einmal, _ = profil.toggle(z(profile="feierabend"), JETZT)
        self.assertEqual(einmal.profile, "arbeit")
        zweimal, _ = profil.toggle(einmal, JETZT)
        self.assertEqual(zweimal.profile, "feierabend")


class EffectsTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.Config(quest_enabled=True)

    def test_arbeit_blendet_alles_aus(self):
        liste = profil.effects_for(z(profile="arbeit"), self.cfg)
        arten = [effekt.kind for effekt in liste]
        self.assertEqual(arten[0], effects.NOTIFYD)
        self.assertEqual(liste[0].value, "true")
        self.assertEqual(liste[1].kind, effects.HELLIGKEIT)
        self.assertEqual(liste[1].value, "1.00")
        self.assertNotIn(effects.START, arten)
        dateien = [effekt for effekt in liste if effekt.kind == effects.FILE]
        self.assertEqual(len(dateien), 14)
        sichtbar = {
            effects.TAGESPLAN_DESKTOP_PATH,
            effects.ZWISCHENABLAGE_DESKTOP_PATH,
            effects.KREATIV_DESKTOP_PATH,
            effects.SUCHE_DESKTOP_PATH,
            effects.AKTUALISIERUNG_DESKTOP_PATH,
            effects.ZETTEL_DESKTOP_PATH,
            effects.FOKUS_DESKTOP_PATH,
            effects.EVE_DESKTOP_PATH,
            effects.SITZUNG_DESKTOP_PATH,
            effects.ABLAGE_DESKTOP_PATH,
        }
        for effekt in dateien:
            if effekt.target in sichtbar:
                self.assertIn("Hidden=false", effekt.value)
            else:
                self.assertIn("Hidden=true", effekt.value)

    def test_feierabend_macht_frei(self):
        liste = profil.effects_for(z(profile="feierabend"), self.cfg)
        self.assertEqual(liste[0].value, "false")
        self.assertEqual(liste[1].value, "0.80")
        self.assertEqual(liste[-1].kind, effects.START)
        self.assertEqual(liste[-1].target, "lucavis-ruhe-ecke")
        dateien = {effekt.target: effekt.value for effekt in liste if effekt.kind == effects.FILE}
        self.assertIn("Hidden=false", dateien[effects.QUEST_DESKTOP_PATH])
        self.assertIn("Hidden=false", dateien[effects.RUHE_DESKTOP_PATH])
        self.assertIn("Hidden=false", dateien[effects.KLANGRAUM_DESKTOP_PATH])
        self.assertIn("Hidden=false", dateien[effects.FOKUS_DESKTOP_PATH])
        self.assertIn("Hidden=false", dateien[effects.BILDERRAHMEN_DESKTOP_PATH])

    def test_quest_aus_bleibt_aus(self):
        cfg = config.Config(quest_enabled=False)
        liste = profil.effects_for(z(profile="feierabend"), cfg)
        quest_datei = [e for e in liste if e.target == effects.QUEST_DESKTOP_PATH][0]
        self.assertIn("Hidden=true", quest_datei.value)


class SpeichernTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "profil.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_und_laden(self):
        neu, _ = profil.set_profile(z(), "arbeit", JETZT)
        profil.save(neu, self.pfad)
        geladen = profil.load(self.pfad)
        self.assertEqual(geladen.profile, "arbeit")
        self.assertEqual(geladen.changed_at, JETZT)

    def test_nach_neustart_wieder_da(self):
        profil.save(z(profile="arbeit"), self.pfad)
        self.assertEqual(profil.load(self.pfad).profile, "arbeit")
        profil.save(z(profile="feierabend"), self.pfad)
        self.assertEqual(profil.load(self.pfad).profile, "feierabend")

    def test_fehlende_datei(self):
        self.assertEqual(profil.load(self.pfad).profile, model.PROFILE_DEFAULT)

    def test_kaputte_datei(self):
        self.pfad.write_text("kein json", encoding="utf-8")
        self.assertEqual(profil.load(self.pfad).profile, model.PROFILE_DEFAULT)
        self.pfad.write_text(json.dumps({"profile": "urlaub"}), encoding="utf-8")
        self.assertEqual(profil.load(self.pfad).profile, model.PROFILE_DEFAULT)

    def test_pfad_aus_umgebung(self):
        env = {"HOME": "/home/lucavis", "LUCAVIS_PROFIL": str(self.pfad)}
        self.assertEqual(profil.state_path(None, env), self.pfad)
        self.assertEqual(
            profil.state_path(None, {"HOME": "/home/lucavis"}),
            Path("/home/lucavis/.config/lucavis/profil.json"),
        )


class ZusammenfassungTest(unittest.TestCase):
    def test_arbeit(self):
        text = "\n".join(profil.summary(z(profile="arbeit")))
        self.assertIn("Profil: Arbeitsplatz", text)
        self.assertIn("stumm", text)
        self.assertIn("ausgeblendet", text)

    def test_feierabend(self):
        text = "\n".join(profil.summary(z(profile="feierabend")))
        self.assertIn("Profil: Feierabend", text)
        self.assertIn("frei", text)
        self.assertIn("80 Prozent", text)


class AnwendenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.aufrufe = []
        self.cfg = config.Config(quest_enabled=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _fake_run(self, cmd):
        self.aufrufe.append(list(cmd))
        if cmd[:2] == ["xrandr", "--query"]:
            return "Screen 0: minimum 8 x 8\nHDMI-1 connected primary 1920x1080+0+0\nHDMI-2 disconnected\n"
        return ""

    def test_arbeit_ruft_benachrichtigungen_und_xrandr(self):
        protokoll = effects.apply(
            profil.effects_for(z(profile="arbeit"), self.cfg), self.heim, run=self._fake_run
        )
        self.assertIn(
            ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-s", "true"],
            self.aufrufe,
        )
        self.assertIn(
            ["xrandr", "--output", "HDMI-1", "--brightness", "1.00"], self.aufrufe
        )
        self.assertTrue(any(zeile.startswith("HELLIGKEIT HDMI-1=1.00") for zeile in protokoll))
        self.assertTrue((self.heim / effects.QUEST_DESKTOP_PATH).is_file())
        self.assertTrue((self.heim / effects.RUHE_DESKTOP_PATH).is_file())
        self.assertNotIn(["lucavis-ruhe-ecke"], self.aufrufe)

    def test_feierabend_startet_ruhe_ecke(self):
        effects.apply(
            profil.effects_for(z(profile="feierabend"), self.cfg), self.heim, run=self._fake_run
        )
        self.assertIn(["lucavis-ruhe-ecke"], self.aufrufe)
        self.assertIn(
            ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb", "-s", "false"],
            self.aufrufe,
        )
        self.assertIn(["xrandr", "--output", "HDMI-1", "--brightness", "0.80"], self.aufrufe)

    def test_ohne_bildschirm_kein_absturz(self):
        def leer(_cmd):
            return ""

        protokoll = effects.apply(
            [effects.Effect(effects.HELLIGKEIT, "bildschirm", "0.80")], self.heim, run=leer
        )
        self.assertIn("kein Bildschirm", protokoll[0])


if __name__ == "__main__":
    unittest.main()
