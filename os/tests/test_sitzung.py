"""Tests fuer die Sitzung: merken, wiederherstellen, Profile, Grenzen, Absturz."""

import json
import os
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import effects, sitzung

JETZT = 1765000000.0

WMCTRL = """0x03a00007  0 navigator.Firefox  host  Lucavis Handoff
0x03a00008  0 Thunar.Thunar      host  Dateien
0x03a00009  0 xfce4-terminal     host  Terminal
0x03a00010 -1 xfce4-panel        host  Panel
0x03a00011  1 unknown.Thing      host  Irgendwas
0x03a00012  0 Thunar.Thunar      host  Noch ein Dateifenster
0x03a00013  0 xfce4-terminal     host
"""


def p(befehl, titel=""):
    return sitzung.Programm(befehl=befehl, titel=titel)


def stub_wmctrl(ausgabe=WMCTRL, code=0):
    def run(cmd):
        return code, ausgabe

    return run


class ZustandTest(unittest.TestCase):
    def test_leer(self):
        z = sitzung.Zustand()
        self.assertEqual(z.max_programme, 10)
        self.assertEqual(z.profile, {})
        self.assertTrue(z.sauber)
        self.assertFalse(z.offen)

    def test_pfad_aus_home(self):
        pfad = sitzung.state_path(None, {"HOME": "/tmp/heim"})
        self.assertEqual(pfad, Path("/tmp/heim/.local/state/lucavis/sitzung.json"))

    def test_pfad_aus_env(self):
        pfad = sitzung.state_path(None, {"LUCAVIS_SITZUNG": "/tmp/s.json"})
        self.assertEqual(pfad, Path("/tmp/s.json"))

    def test_fehlende_datei(self):
        self.assertEqual(sitzung.load("/tmp/gibt-es-nicht-sitzung.json").profile, {})

    def test_kaputte_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "s.json"
            ziel.write_text("kein json", encoding="utf-8")
            self.assertEqual(sitzung.load(ziel).profile, {})

    def test_falsche_typen(self):
        z = sitzung.Zustand.from_dict({
            "max_programme": "viele",
            "profile": {"arbeit": [{"befehl": ""}, 5, {"befehl": "thunar"}], "urlaub": []},
            "sauber": "ja",
            "offen": 1,
            "zeit": "gestern",
        })
        self.assertEqual(z.max_programme, sitzung.MAX_PROGRAMME)
        self.assertEqual([programm.befehl for programm in z.profile["arbeit"]], ["thunar"])
        self.assertNotIn("urlaub", z.profile)
        self.assertTrue(z.sauber)
        self.assertFalse(z.offen)
        self.assertIsNone(z.zeit)

    def test_speichern_und_laden(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "s.json"
            z = sitzung.Zustand(profile={"arbeit": (p("thunar", "Dateien"),)},
                                sauber=True, offen=True, zeit=JETZT)
            sitzung.save(z, ziel)
            neu = sitzung.load(ziel)
            self.assertEqual(neu.profile["arbeit"][0].befehl, "thunar")
            self.assertTrue(neu.offen)
            self.assertEqual(neu.zeit, JETZT)
            self.assertEqual(list(Path(tmp).glob(".sitzung-*")), [])

    def test_max_wird_geklemmt(self):
        self.assertEqual(sitzung.Zustand.from_dict({"max_programme": 99}).max_programme, 50)
        self.assertEqual(sitzung.Zustand.from_dict({"max_programme": 0}).max_programme, 1)

    def test_mehr_als_zehn_beim_laden(self):
        befehle = ["thunar", "firefox-esr", "xfce4-terminal", "lucavis-zettel",
                   "lucavis-fokus", "lucavis-eve", "lucavis-tagesplan",
                   "libreoffice-writer", "lucavis-klangraum", "lucavis-ruhe-ecke",
                   "lucavis-medien-ecke"]
        eintraege = [{"befehl": befehl} for befehl in befehle]
        z = sitzung.Zustand.from_dict({"profile": {"arbeit": eintraege}})
        self.assertEqual(len(z.profile["arbeit"]), 10)


class FensterTest(unittest.TestCase):
    def test_liest_bekannte_fenster(self):
        programme = sitzung.fenster_lesen(stub_wmctrl())
        self.assertEqual([programm.befehl for programm in programme],
                         ["firefox-esr", "thunar", "xfce4-terminal"])

    def test_doppelte_werden_zusammengefasst(self):
        programme = sitzung.fenster_lesen(stub_wmctrl())
        self.assertEqual(sum(1 for programm in programme if programm.befehl == "thunar"), 1)

    def test_panel_und_unbekanntes_fallen_weg(self):
        programme = sitzung.fenster_lesen(stub_wmctrl())
        self.assertNotIn("xfce4-panel", [programm.befehl for programm in programme])
        self.assertNotIn("unknown.Thing", " ".join(programm.klasse for programm in programme))

    def test_titel_bleibt(self):
        programme = sitzung.fenster_lesen(stub_wmctrl())
        self.assertEqual(programme[0].titel, "Lucavis Handoff")

    def test_wmctrl_fehlt(self):
        self.assertEqual(sitzung.fenster_lesen(stub_wmctrl("", 127)), [])

    def test_klasse_zu_befehl(self):
        self.assertEqual(sitzung.programm_fuer_klasse("navigator.Firefox"), "firefox-esr")
        self.assertEqual(sitzung.programm_fuer_klasse("Thunar.Thunar"), "thunar")
        self.assertEqual(sitzung.programm_fuer_klasse("lucavis-eve"), "lucavis-eve")
        self.assertEqual(sitzung.programm_fuer_klasse("unbekannt"), "")
        self.assertEqual(sitzung.programm_fuer_klasse(None), "")

    def test_reihenfolge_bleibt(self):
        ausgabe = (
            "0x1 0 lucavis-eve host EVE\n"
            "0x2 0 Thunar.Thunar host Dateien\n"
            "0x3 0 lucavis-klangraum host Klangraum\n"
        )
        programme = sitzung.fenster_lesen(stub_wmctrl(ausgabe))
        self.assertEqual([programm.befehl for programm in programme],
                         ["lucavis-eve", "thunar", "lucavis-klangraum"])


class MerkenTest(unittest.TestCase):
    def test_merkt_und_setzt_marken(self):
        z, zeilen = sitzung.merken(sitzung.Zustand(), [p("thunar"), p("firefox-esr")],
                                   "arbeit", JETZT)
        self.assertEqual(len(z.profile["arbeit"]), 2)
        self.assertTrue(z.offen)
        self.assertTrue(z.sauber)
        self.assertIn("2 Programm", zeilen[0])

    def test_doppelte_werden_entfernt(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar"), p("thunar"), p("thunar")],
                              "arbeit", JETZT)
        self.assertEqual(len(z.profile["arbeit"]), 1)

    def test_grenze_zehn(self):
        viele = [p(befehl) for befehl in
                 ("thunar", "firefox-esr", "xfce4-terminal", "lucavis-zettel", "lucavis-fokus",
                  "lucavis-eve", "lucavis-tagesplan", "libreoffice-writer",
                  "lucavis-klangraum", "lucavis-ruhe-ecke", "lucavis-medien-ecke")]
        z, zeilen = sitzung.merken(sitzung.Zustand(), viele, "arbeit", JETZT)
        self.assertEqual(len(z.profile["arbeit"]), 10)
        self.assertTrue(any("Grenze" in zeile for zeile in zeilen))

    def test_eigene_grenze(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar"), p("firefox-esr")],
                              "arbeit", JETZT, max_programme=1)
        self.assertEqual(len(z.profile["arbeit"]), 1)
        self.assertEqual(z.max_programme, 1)

    def test_anderes_profil_bleibt(self):
        z = sitzung.Zustand(profile={"feierabend": (p("lucavis-klangraum"),)})
        z, _ = sitzung.merken(z, [p("thunar")], "arbeit", JETZT)
        self.assertEqual(len(z.profile["feierabend"]), 1)
        self.assertEqual(len(z.profile["arbeit"]), 1)

    def test_grenze_setzen(self):
        z = sitzung.Zustand(profile={"arbeit": tuple(p(f"p{n}") for n in range(5))})
        neu, meldung = sitzung.grenze_setzen(z, 3)
        self.assertEqual(neu.max_programme, 3)
        self.assertEqual(len(neu.profile["arbeit"]), 3)
        self.assertIn("3 Programme", meldung)

    def test_grenze_setzen_klemmt(self):
        self.assertEqual(sitzung.grenze_setzen(sitzung.Zustand(), 99)[0].max_programme, 50)
        self.assertEqual(sitzung.grenze_setzen(sitzung.Zustand(), 0)[0].max_programme, 1)
        self.assertEqual(sitzung.grenze_setzen(sitzung.Zustand(), "viele")[0].max_programme, 10)

    def test_leere_liste(self):
        z, zeilen = sitzung.merken(sitzung.Zustand(), [], "arbeit", JETZT)
        self.assertEqual(z.profile["arbeit"], ())
        self.assertTrue(z.offen)
        self.assertIn("0 Programm", zeilen[0])


class WiederherstellenTest(unittest.TestCase):
    def _zustand(self, offen=True):
        return sitzung.Zustand(
            profile={
                "arbeit": (p("thunar"), p("lucavis-eve"), p("lucavis-klangraum")),
                "feierabend": (p("lucavis-klangraum"), p("lucavis-eve")),
            },
            offen=offen,
            sauber=True,
            zeit=JETZT,
        )

    def test_arbeitsplatz_offset_keine_freizeit_apps(self):
        neu, programme, merkmale = sitzung.wiederherstellen(
            self._zustand(), "arbeit", JETZT, vorhandene={"thunar", "lucavis-eve",
                                                          "lucavis-klangraum"})
        self.assertEqual([programm.befehl for programm in programme], ["thunar", "lucavis-eve"])
        self.assertTrue(any("klangraum" in zeile for zeile in merkmale))

    def test_feierabend_offset_keine_arbeitsprogramme(self):
        _, programme, _ = sitzung.wiederherstellen(
            self._zustand(), "feierabend", JETZT, vorhandene={"lucavis-klangraum", "lucavis-eve"})
        self.assertEqual([programm.befehl for programm in programme], ["lucavis-klangraum"])

    def test_reihenfolge_bleibt(self):
        z = sitzung.Zustand(profile={"arbeit": (p("firefox-esr"), p("thunar"),
                                                 p("xfce4-terminal"))})
        _, programme, _ = sitzung.wiederherstellen(
            z, "arbeit", JETZT, vorhandene={"firefox-esr", "thunar", "xfce4-terminal"})
        self.assertEqual([programm.befehl for programm in programme],
                         ["firefox-esr", "thunar", "xfce4-terminal"])

    def test_fehlendes_programm_wird_uebersprungen(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"), p("firefox-esr"))})
        _, programme, merkmale = sitzung.wiederherstellen(
            z, "arbeit", JETZT, vorhandene={"thunar"})
        self.assertEqual([programm.befehl for programm in programme], ["thunar"])
        self.assertTrue(any("firefox-esr" in zeile for zeile in merkmale))

    def test_ohne_angabe_wird_which_gefragt(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"),)})
        _, programme, _ = sitzung.wiederherstellen(
            z, "arbeit", JETZT, vorhandene=set())
        self.assertEqual(programme, [])

    def test_grenze_gilt_auch_beim_oeffnen(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"), p("firefox-esr"))},
                            max_programme=1)
        _, programme, merkmale = sitzung.wiederherstellen(
            z, "arbeit", JETZT, vorhandene={"thunar", "firefox-esr"})
        self.assertEqual(len(programme), 1)
        self.assertTrue(any("Grenze" in zeile for zeile in merkmale))

    def test_offen_wird_false(self):
        neu, _, _ = sitzung.wiederherstellen(self._zustand(), "arbeit", JETZT,
                                             vorhandene={"thunar"})
        self.assertFalse(neu.offen)

    def test_unbekanntes_profil_benutzt_feierabend(self):
        self.assertEqual(sitzung.profil_erlaubt("urlaub"), "feierabend")
        self.assertEqual(sitzung.profil_erlaubt("arbeit"), "arbeit")


class AbsturzTest(unittest.TestCase):
    def test_sauberes_merken_erlaubt_automatik(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar")], "arbeit", JETZT)
        self.assertTrue(sitzung.automatisch(z))

    def test_nach_absturz_keine_automatik(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"),)}, offen=False, sauber=True)
        self.assertFalse(sitzung.automatisch(z))

    def test_nach_wiederherstellen_keine_automatik(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar")], "arbeit", JETZT)
        neu, _, _ = sitzung.wiederherstellen(z, "arbeit", JETZT, vorhandene={"thunar"})
        self.assertFalse(sitzung.automatisch(neu))

    def test_angebot_nach_absturz(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"),)}, offen=False)
        self.assertIn("Absturz", sitzung.angebot(z))

    def test_angebot_nach_sauberem_merken(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar")], "arbeit", JETZT)
        self.assertIn("wiederherstellen", sitzung.angebot(z))
        self.assertNotIn("Absturz", sitzung.angebot(z))

    def test_kein_angebot_ohne_daten(self):
        self.assertEqual(sitzung.angebot(sitzung.Zustand()), "")


class StartenTest(unittest.TestCase):
    def test_startet_in_reihenfolge(self):
        aufrufe = []
        anzahl, meldungen = sitzung.starten([p("thunar"), p("firefox-esr")], aufrufe.append)
        self.assertEqual(anzahl, 2)
        self.assertEqual(aufrufe, [["thunar"], ["firefox-esr"]])
        self.assertEqual(meldungen, [])

    def test_fehler_wird_gemeldet(self):
        def run(cmd):
            raise OSError("nicht da")

        anzahl, meldungen = sitzung.starten([p("thunar")], run)
        self.assertEqual(anzahl, 0)
        self.assertIn("startet nicht", meldungen[0])

    def test_hinweis(self):
        self.assertEqual(sitzung.hinweis(3), "3 Fenster wiederhergestellt.")
        self.assertEqual(sitzung.hinweis(1), "1 Fenster wiederhergestellt.")
        self.assertIn("Keine", sitzung.hinweis(0))


class VergessenTest(unittest.TestCase):
    def test_vergessen_leert_alles(self):
        z, zeilen = sitzung.merken(sitzung.Zustand(), [p("thunar")], "arbeit", JETZT)
        neu, meldung = sitzung.vergessen(z)
        self.assertEqual(neu.profile, {})
        self.assertFalse(neu.offen)
        self.assertIn("geloescht", meldung)
        self.assertIn("gemerkt", " ".join(zeilen))

    def test_liste_zeigt_profile(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar", "Dateien"),),
                                     "feierabend": (p("lucavis-klangraum"),)}, zeit=JETZT)
        zeilen = "\n".join(sitzung.liste(z))
        self.assertIn("Arbeitsplatz: 1 Programm", zeilen)
        self.assertIn("Feierabend: 1 Programm", zeilen)
        self.assertIn("thunar — Dateien", zeilen)

    def test_liste_nur_ein_profil(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"),)})
        zeilen = "\n".join(sitzung.liste(z, "arbeit"))
        self.assertIn("thunar", zeilen)
        self.assertNotIn("Feierabend", zeilen)

    def test_liste_leer(self):
        self.assertIn("Noch keine Sitzung", "\n".join(sitzung.liste(sitzung.Zustand())))


class JsonTest(unittest.TestCase):
    def test_json_hat_profile_und_angebot(self):
        z, _ = sitzung.merken(sitzung.Zustand(), [p("thunar")], "arbeit", JETZT)
        daten = json.loads(sitzung.als_json(z))
        self.assertEqual(daten["profile"]["arbeit"][0]["befehl"], "thunar")
        self.assertTrue(daten["automatisch"])
        self.assertIn("wiederherstellen", daten["angebot"])

    def test_json_nur_ein_profil(self):
        z = sitzung.Zustand(profile={"arbeit": (p("thunar"),),
                                     "feierabend": (p("lucavis-klangraum"),)})
        daten = json.loads(sitzung.als_json(z, "feierabend"))
        self.assertEqual(list(daten["profile"]), ["feierabend"])


class ProfilregelTest(unittest.TestCase):
    def test_arbeit_programme(self):
        self.assertTrue(effects.programm_erlaubt("lucavis-eve", "arbeit"))
        self.assertFalse(effects.programm_erlaubt("lucavis-eve", "feierabend"))

    def test_feierabend_programme(self):
        self.assertTrue(effects.programm_erlaubt("lucavis-klangraum", "feierabend"))
        self.assertFalse(effects.programm_erlaubt("lucavis-klangraum", "arbeit"))

    def test_beide_profile(self):
        for profil in ("arbeit", "feierabend"):
            self.assertTrue(effects.programm_erlaubt("thunar", profil))
            self.assertTrue(effects.programm_erlaubt("firefox-esr", profil))

    def test_unbekanntes_programm(self):
        self.assertFalse(effects.programm_erlaubt("boese", "arbeit"))

    def test_sitzung_ist_in_beiden_profilen_sichtbar(self):
        for profil in ("arbeit", "feierabend"):
            text = effects.sitzung_desktop(profil)
            self.assertIn("Hidden=false", text)
            self.assertIn("Exec=lucavis-sitzung", text)


if __name__ == "__main__":
    unittest.main()
