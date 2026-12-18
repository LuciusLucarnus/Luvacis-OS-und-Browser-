"""Tests fuer den Pruefbericht: jede Regel mit guten und schlechten Eingaben."""

import json
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import config, model, pruefbericht

JETZT = 1_700_000_000.0


def system(
    heim,
    dateien=None,
    programme=(),
    dateien_da=(),
    mime=None,
    speicher=(20 * 1024**3, 100 * 1024**3),
    benutzer="lucavis",
):
    """Fake-System: nur das, was die Regeln fragen."""
    inhalte = {str(pfad): text for pfad, text in (dateien or {}).items()}
    vorhanden = set(inhalte) | {str(pfad) for pfad in dateien_da}
    mime_werte = dict(mime or {})
    return pruefbericht.System(
        heim=Path(heim),
        lesen=lambda pfad: inhalte.get(str(pfad)),
        gibt_es=lambda pfad: str(pfad) in vorhanden,
        befehl=lambda name: name in set(programme),
        mime=lambda typ: mime_werte.get(typ),
        speicher=lambda _pfad: speicher,
        benutzer=lambda: benutzer,
    )


def gutes_system(heim):
    """Ein System, in dem alle elf Punkte gruen sind."""
    heim = Path(heim)
    cfg = config.Config()
    thema = model.theme(cfg.theme)
    dateien = {
        "/etc/lightdm/lightdm.conf.d/50-lucavis.conf": "autologin-user=lucavis\n",
        str(heim / pruefbericht.GTK_INI_RELPATH): f"[Settings]\ngtk-theme-name={thema.gtk_theme}\n",
        pruefbericht.PLYMOUTH_PATH: "Theme=lucavis\n",
        "/usr/share/plymouth/themes/lucavis/lucavis.plymouth": "[Plymouth Theme]\n",
        str(heim / pruefbericht.profil.STATE_RELPATH): json.dumps({"profile": "arbeit"}),
        pruefbericht.VERSION_PATH: f"Lucavis {model.LUCAVIS_VERSION} (Lucavis)\n",
    }
    programme = ("lucavis-ruhe-ecke", "lucavis-einstellungen", "quest")
    dateien_da = (
        "/usr/local/lib/lucavis/lucavis_core/ruhe.py",
        "/usr/local/lib/lucavis/lucavis_core/einstellungen.py",
    )
    mime = {typ: model.browser_desktop(cfg.browser) for typ in model.MIME_TYPES}
    return system(heim, dateien, programme, dateien_da, mime)


class BenutzerTest(unittest.TestCase):
    def test_normaler_nutzer_ist_gruen(self):
        punkt = pruefbericht.pruefe_benutzer(system("/tmp", benutzer="lucavis"))
        self.assertEqual(punkt.status, pruefbericht.GRUEN)
        self.assertIn("lucavis", punkt.text)

    def test_root_ist_gelb(self):
        punkt = pruefbericht.pruefe_benutzer(system("/tmp", benutzer="root"))
        self.assertEqual(punkt.status, pruefbericht.GELB)

    def test_ohne_benutzer_rot(self):
        punkt = pruefbericht.pruefe_benutzer(system("/tmp", benutzer=None))
        self.assertEqual(punkt.status, pruefbericht.ROT)


class AutologinTest(unittest.TestCase):
    def test_autologin_lucavis(self):
        sys = system(
            "/tmp",
            {"/etc/lightdm/lightdm.conf.d/50-lucavis.conf": "[Seat:*]\nautologin-user=lucavis\n"},
        )
        punkt = pruefbericht.pruefe_autologin(sys)
        self.assertEqual(punkt.status, pruefbericht.GRUEN)
        self.assertIn("lucavis", punkt.text)

    def test_andere_benutzer(self):
        sys = system("/tmp", {"/etc/lightdm/lightdm.conf": "autologin-user=lukas\n"})
        self.assertEqual(pruefbericht.pruefe_autologin(sys).status, pruefbericht.GELB)

    def test_datei_ohne_autologin(self):
        sys = system("/tmp", {"/etc/lightdm/lightdm.conf": "[Seat:*]\ngreeter-session=x\n"})
        self.assertEqual(pruefbericht.pruefe_autologin(sys).status, pruefbericht.GELB)

    def test_keine_konfiguration(self):
        self.assertEqual(
            pruefbericht.pruefe_autologin(system("/tmp")).status, pruefbericht.ROT
        )


class ThemeTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.Config()

    def _sys(self, inhalt):
        heim = Path("/tmp/lucavis-theme")
        return system(heim, {str(heim / pruefbericht.GTK_INI_RELPATH): inhalt})

    def test_richtiges_theme(self):
        punkt = pruefbericht.pruefe_theme(self._sys("gtk-theme-name=Lucavis-Dunkel\n"), self.cfg)
        self.assertEqual(punkt.status, pruefbericht.GRUEN)

    def test_anderes_theme(self):
        punkt = pruefbericht.pruefe_theme(self._sys("gtk-theme-name=Adwaita\n"), self.cfg)
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("Adwaita", punkt.text)

    def test_ohne_theme_zeile(self):
        punkt = pruefbericht.pruefe_theme(self._sys("[Settings]\n"), self.cfg)
        self.assertEqual(punkt.status, pruefbericht.GELB)

    def test_datei_fehlt(self):
        punkt = pruefbericht.pruefe_theme(system("/tmp"), self.cfg)
        self.assertEqual(punkt.status, pruefbericht.ROT)
        self.assertIn("fehlt", punkt.text)


class PlymouthTest(unittest.TestCase):
    def test_theme_da(self):
        sys = system(
            "/tmp",
            {
                pruefbericht.PLYMOUTH_PATH: "Theme=lucavis\n",
                "/usr/share/plymouth/themes/lucavis/lucavis.plymouth": "x",
            },
        )
        self.assertEqual(pruefbericht.pruefe_plymouth(sys).status, pruefbericht.GRUEN)

    def test_theme_datei_fehlt(self):
        sys = system("/tmp", {pruefbericht.PLYMOUTH_PATH: "Theme=lucavis\n"})
        self.assertEqual(pruefbericht.pruefe_plymouth(sys).status, pruefbericht.GELB)

    def test_anderes_theme(self):
        sys = system("/tmp", {pruefbericht.PLYMOUTH_PATH: "# kein Theme\nTheme=spinner\n"})
        punkt = pruefbericht.pruefe_plymouth(sys)
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("spinner", punkt.text)

    def test_konfiguration_fehlt(self):
        self.assertEqual(
            pruefbericht.pruefe_plymouth(system("/tmp")).status, pruefbericht.ROT
        )


class ProgrammeTest(unittest.TestCase):
    def test_ruhe_ecke_gut(self):
        sys = system(
            "/tmp",
            programme=["lucavis-ruhe-ecke"],
            dateien_da=["/usr/local/lib/lucavis/lucavis_core/ruhe.py"],
        )
        self.assertEqual(pruefbericht.pruefe_ruhe_ecke(sys).status, pruefbericht.GRUEN)

    def test_nur_befehl(self):
        sys = system("/tmp", programme=["lucavis-ruhe-ecke"])
        self.assertEqual(pruefbericht.pruefe_ruhe_ecke(sys).status, pruefbericht.GELB)

    def test_nur_modul(self):
        sys = system("/tmp", dateien_da=["/usr/local/lib/lucavis/lucavis_core/einstellungen.py"])
        self.assertEqual(pruefbericht.pruefe_einstellungen(sys).status, pruefbericht.GELB)

    def test_nichts_da(self):
        self.assertEqual(
            pruefbericht.pruefe_einstellungen(system("/tmp")).status, pruefbericht.ROT
        )


class ProfilTest(unittest.TestCase):
    def _sys(self, inhalt):
        heim = Path("/tmp/lucavis-profil-test")
        return system(heim, {str(heim / pruefbericht.profil.STATE_RELPATH): inhalt})

    def test_gueltig(self):
        punkt = pruefbericht.pruefe_profil(self._sys('{"profile": "arbeit"}'))
        self.assertEqual(punkt.status, pruefbericht.GRUEN)
        self.assertIn("Arbeitsplatz", punkt.text)

    def test_fehlende_datei(self):
        self.assertEqual(
            pruefbericht.pruefe_profil(system("/tmp")).status, pruefbericht.GELB
        )

    def test_kaputtes_json(self):
        punkt = pruefbericht.pruefe_profil(self._sys("{kaputt"))
        self.assertEqual(punkt.status, pruefbericht.ROT)

    def test_unbekanntes_profil(self):
        punkt = pruefbericht.pruefe_profil(self._sys('{"profile": "urlaub"}'))
        self.assertEqual(punkt.status, pruefbericht.ROT)

    def test_liste_als_json(self):
        self.assertEqual(
            pruefbericht.pruefe_profil(self._sys("[]")).status, pruefbericht.ROT
        )


class QuestTest(unittest.TestCase):
    def test_natives_paket(self):
        sys = system("/tmp", programme=["quest"])
        self.assertEqual(
            pruefbericht.pruefe_quest(sys, config.Config()).status, pruefbericht.GRUEN
        )

    def test_web_app(self):
        punkt = pruefbericht.pruefe_quest(system("/tmp"), config.Config())
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("Web-App", punkt.text)

    def test_quest_aus(self):
        cfg = config.Config(quest_enabled=False)
        self.assertEqual(
            pruefbericht.pruefe_quest(system("/tmp"), cfg).status, pruefbericht.ROT
        )

    def test_ungueltige_adresse(self):
        cfg = config.Config(quest_url="ftp://beispiel")
        self.assertEqual(
            pruefbericht.pruefe_quest(system("/tmp"), cfg).status, pruefbericht.ROT
        )


class BrowserTest(unittest.TestCase):
    def setUp(self):
        self.cfg = config.Config()
        self.erwartet = model.browser_desktop(self.cfg.browser)

    def test_alle_drei(self):
        sys = system(
            "/tmp", mime={typ: self.erwartet for typ in model.MIME_TYPES}
        )
        self.assertEqual(pruefbericht.pruefe_browser(sys, self.cfg).status, pruefbericht.GRUEN)

    def test_teilweise(self):
        sys = system("/tmp", mime={"x-scheme-handler/https": self.erwartet})
        punkt = pruefbericht.pruefe_browser(sys, self.cfg)
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("1 von 3", punkt.text)

    def test_anderer_browser(self):
        sys = system(
            "/tmp", mime={typ: "firefox-esr.desktop" for typ in model.MIME_TYPES}
        )
        punkt = pruefbericht.pruefe_browser(sys, self.cfg)
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("firefox-esr.desktop", punkt.text)

    def test_gar_nichts(self):
        self.assertEqual(
            pruefbericht.pruefe_browser(system("/tmp"), self.cfg).status, pruefbericht.ROT
        )


class VersionTest(unittest.TestCase):
    def test_richtige_version(self):
        sys = system("/tmp", {pruefbericht.VERSION_PATH: "Lucavis 1.0 (Lucavis)\n"})
        self.assertEqual(pruefbericht.pruefe_version(sys).status, pruefbericht.GRUEN)

    def test_andere_version(self):
        sys = system("/tmp", {pruefbericht.VERSION_PATH: "Lucavis 2.0 (Test)\n"})
        punkt = pruefbericht.pruefe_version(sys)
        self.assertEqual(punkt.status, pruefbericht.GELB)
        self.assertIn("2.0", punkt.text)

    def test_fehlt(self):
        self.assertEqual(pruefbericht.pruefe_version(system("/tmp")).status, pruefbericht.ROT)


class SpeicherTest(unittest.TestCase):
    def test_viel_platz(self):
        sys = system("/tmp", speicher=(9 * 1024**3, 100 * 1024**3))
        self.assertEqual(pruefbericht.pruefe_speicher(sys).status, pruefbericht.GRUEN)

    def test_wenig_platz(self):
        sys = system("/tmp", speicher=(2 * 1024**3, 100 * 1024**3))
        self.assertEqual(pruefbericht.pruefe_speicher(sys).status, pruefbericht.GELB)

    def test_zu_wenig_platz(self):
        sys = system("/tmp", speicher=(100 * 1024**2, 100 * 1024**3))
        self.assertEqual(pruefbericht.pruefe_speicher(sys).status, pruefbericht.ROT)

    def test_unbekannt(self):
        sys = system("/tmp", speicher=None)
        self.assertEqual(pruefbericht.pruefe_speicher(sys).status, pruefbericht.GELB)


class BerichtTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_gutes_system_ist_gruen(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        self.assertEqual(len(bericht.punkte), 11)
        self.assertEqual(bericht.status(), pruefbericht.GRUEN)
        self.assertEqual(bericht.zaehlen(), {pruefbericht.GRUEN: 11, pruefbericht.GELB: 0, pruefbericht.ROT: 0})

    def test_kaputtes_system_ist_rot(self):
        bericht = pruefbericht.pruefen(system(self.heim), config.Config(), now=JETZT)
        self.assertEqual(bericht.status(), pruefbericht.ROT)
        self.assertGreaterEqual(bericht.zaehlen()[pruefbericht.ROT], 3)

    def test_text_hat_alle_punkte(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        text = "\n".join(bericht.lines())
        for punkt in bericht.punkte:
            self.assertIn(punkt.titel, text)
        self.assertIn("[gruen]", text)
        self.assertIn(model.version_line(), text)

    def test_json_ist_lesbar(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        daten = json.loads(bericht.json_text())
        self.assertEqual(daten["status"], pruefbericht.GRUEN)
        self.assertEqual(len(daten["punkte"]), 11)
        self.assertEqual(len(daten["text"]), len(bericht.lines()))
        self.assertEqual(daten["punkte"][0]["key"], "benutzer")

    def test_speichern_und_laden(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        pfad = pruefbericht.speichern(bericht, self.heim / "state/pruefbericht.json")
        self.assertTrue(pfad.is_file())
        daten = pruefbericht.lade(self.heim / "state/pruefbericht.json")
        assert daten is not None
        self.assertEqual(daten["status"], pruefbericht.GRUEN)
        self.assertIn("Pruefbericht:", daten["zusammenfassung"])

    def test_zweites_speichern_ersetzt(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        ziel = self.heim / "bericht.json"
        pruefbericht.speichern(bericht, ziel)
        kaputt = pruefbericht.pruefen(system(self.heim), config.Config(), now=JETZT)
        pruefbericht.speichern(kaputt, ziel)
        daten = json.loads(ziel.read_text(encoding="utf-8"))
        self.assertEqual(daten["status"], pruefbericht.ROT)

    def test_punkt_finden(self):
        bericht = pruefbericht.pruefen(gutes_system(self.heim), config.Config(), now=JETZT)
        self.assertIsNotNone(bericht.punkt("theme"))
        self.assertIsNone(bericht.punkt("gibtsnicht"))


class ZustandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pfad_aus_umgebung(self):
        env = {"HOME": str(self.heim)}
        self.assertEqual(
            pruefbericht.state_path(None, env),
            self.heim / pruefbericht.STATE_RELPATH,
        )
        env2 = {"HOME": str(self.heim), pruefbericht.STATE_ENV: "/tmp/x.json"}
        self.assertEqual(pruefbericht.state_path(None, env2), Path("/tmp/x.json"))

    def test_autostart_schreibt_einmal(self):
        ziel = self.heim / "state/bericht.json"
        pfad, geschrieben = pruefbericht.autostart_schreiben(ziel, now=JETZT)
        self.assertTrue(geschrieben)
        self.assertTrue(pfad.is_file())
        erster = pfad.read_text(encoding="utf-8")
        pfad2, geschrieben2 = pruefbericht.autostart_schreiben(ziel, now=JETZT + 60)
        self.assertFalse(geschrieben2)
        self.assertEqual(pfad2.read_text(encoding="utf-8"), erster)

    def test_autostart_schalter(self):
        datei = self.heim / "autostart.desktop"
        self.assertTrue(pruefbericht.autostart_an(datei))
        pruefbericht.set_autostart(False, datei)
        self.assertTrue(datei.is_file())
        self.assertIn("Hidden=true", datei.read_text(encoding="utf-8"))
        self.assertFalse(pruefbericht.autostart_an(datei))
        pruefbericht.set_autostart(True, datei)
        self.assertFalse(datei.exists())
        self.assertTrue(pruefbericht.autostart_an(datei))


if __name__ == "__main__":
    unittest.main()
