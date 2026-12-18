"""Tests fuer den Positions-Beobachter (Runde 26).

Runde 25 endete mit ``FENSTER-ZURUECK nein grund=keine liste``: niemand
schrieb die Liste. Hier wird geprueft, was der Beobachter merkt und wie er
ein Fenster auf die vorherige Position zuruecksetzt -- ohne X, ohne GTK.
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import fenster as fw
from lucavis_core import fenster_positionen as orte
from lucavis_ui import fenster as ui


def f(kennung="41943088", x=120, y=90, breite=420, hoehe=260):
    return fw.Fenster(kennung, "xmessage", "Fenstertest", x, y, breite, hoehe)


class SpeicherTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_leere_datei_ergibt_leeres_dict(self):
        self.assertEqual(orte.lesen(self.heim), {})

    def test_kaputte_datei_ergibt_leeres_dict(self):
        ziel = orte.positionen_pfad(self.heim)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text("{ das ist kein json", encoding="utf-8")
        self.assertEqual(orte.lesen(self.heim), {})

    def test_schreiben_und_lesen(self):
        eintrag = orte.Position("0x1", 10, 20, 800, 600, 1.5)
        orte.schreiben({"0x1": [eintrag]}, self.heim)
        gelesen = orte.lesen(self.heim)
        self.assertEqual(gelesen["0x1"][0].x, 10)
        self.assertEqual(gelesen["0x1"][0].zeit, 1.5)

    def test_verlauf_ist_begrenzt(self):
        verlauf = [orte.Position("0x1", i, i, 100, 100, float(i)) for i in range(9)]
        orte.schreiben({"0x1": verlauf}, self.heim)
        self.assertEqual(len(orte.lesen(self.heim)["0x1"]), orte.MAX_VERLAUF)

    def test_ohne_kennung_wird_verworfen(self):
        self.assertIsNone(orte.Position.from_dict({"x": 1, "y": 2}))
        self.assertIsNone(orte.Position.from_dict("quatsch"))


class BeobachterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.uhr = [0.0]

    def tearDown(self):
        self.tmp.cleanup()

    def beobachter(self):
        return orte.PositionsBeobachter(self.heim, jetzt=lambda: self.uhr[0])

    def test_erste_position_wird_gemerkt(self):
        b = self.beobachter()
        neu = b.schritt([f()])
        self.assertEqual(len(neu), 1)
        self.assertEqual(neu[0].x, 120)

    def test_gleiche_position_zaehlt_nicht_doppelt(self):
        b = self.beobachter()
        b.schritt([f()])
        self.assertEqual(b.schritt([f()]), [])

    def test_bewegung_legt_neuen_eintrag_an(self):
        b = self.beobachter()
        b.schritt([f()])
        self.uhr[0] = 5.0
        neu = b.schritt([f(x=500, y=300)])
        self.assertEqual(neu[0].x, 500)
        self.assertEqual(len(b.daten["41943088"]), 2)

    def test_fenster_ohne_groesse_wird_ignoriert(self):
        b = self.beobachter()
        self.assertEqual(b.schritt([f(breite=0, hoehe=0)]), [])

    def test_runde_schreibt_die_datei(self):
        b = self.beobachter()

        def run(cmd):
            if cmd[0] == "wmctrl":
                return 0, "0x1 0 120 90 420 260 host xmessage Fenstertest\n"
            return 127, ""

        b.runde(run)
        self.assertIn("0x1", orte.lesen(self.heim))


class VorherigeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_vorherige_ist_die_zweite(self):
        orte.schreiben(
            {"0x1": [orte.Position("0x1", 500, 300, 420, 260, 9.0),
                     orte.Position("0x1", 120, 90, 420, 260, 1.0)]},
            self.heim,
        )
        alt = orte.vorherige("0x1", self.heim)
        self.assertEqual((alt.x, alt.y), (120, 90))

    def test_ohne_zweiten_eintrag_keine_vorherige(self):
        orte.schreiben({"0x1": [orte.Position("0x1", 5, 6, 100, 100, 1.0)]}, self.heim)
        self.assertIsNone(orte.vorherige("0x1", self.heim))


class ZurueckSetzenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        orte.schreiben(
            {"0x1": [orte.Position("0x1", 500, 300, 420, 260, 9.0),
                     orte.Position("0x1", 120, 90, 420, 260, 1.0)]},
            self.heim,
        )
        self.aufrufe = []

    def tearDown(self):
        self.tmp.cleanup()

    def run_bauen(self, offen=True):
        def run(cmd):
            self.aufrufe.append(list(cmd))
            if cmd[0] == "wmctrl":
                if offen:
                    return 0, "0x1 0 500 300 420 260 host xmessage Fenstertest\n"
                return 0, ""
            if cmd[0] == "xdotool":
                return 0, ""
            return 127, ""

        return run

    def test_setzt_groesse_dann_position(self):
        ergebnis = orte.zurueck_setzen(self.run_bauen(), self.heim)
        self.assertEqual(len(ergebnis), 1)
        self.assertTrue(ergebnis[0][1])
        self.assertIn(["xdotool", "windowmove", "0x1", "120", "90"], self.aufrufe)

    def test_fenster_nicht_offen_bleibt_aussen_vor(self):
        ergebnis = orte.zurueck_setzen(self.run_bauen(offen=False), self.heim)
        self.assertEqual(ergebnis, [])

    def test_meldung_enthaelt_position_und_zustand(self):
        ergebnis = orte.zurueck_setzen(self.run_bauen(), self.heim)
        zeilen = orte.zeilen(ergebnis)
        self.assertIn("FENSTER-POSITION ok", zeilen[0])
        self.assertIn("x=120 y=90", zeilen[0])

    def test_fehlendes_xdotool_meldet_nein(self):
        def run(cmd):
            if cmd[0] == "wmctrl":
                return 0, "0x1 0 500 300 420 260 host xmessage Fenstertest\n"
            return 127, ""

        ergebnis = orte.zurueck_setzen(run, self.heim)
        self.assertFalse(ergebnis[0][1])
        self.assertIn("nein", orte.zeilen(ergebnis)[0])


if __name__ == "__main__":
    unittest.main()


class AufrufTest(unittest.TestCase):
    """Die zwei neuen Schalter von lucavis-fenster-zurueck."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.alt = os.environ.get("HOME")
        os.environ["HOME"] = self.tmp.name

    def tearDown(self):
        if self.alt is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.alt
        self.tmp.cleanup()

    def lauf(self, *argumente):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = ui.main(list(argumente))
        return code, puffer.getvalue()

    def test_positionen_ohne_daten(self):
        code, ausgabe = self.lauf("--positionen")
        self.assertEqual(code, 1)
        self.assertIn("liste=leer", ausgabe)

    def test_positionen_zeigt_kennung(self):
        orte.schreiben({"0x1": [orte.Position("0x1", 120, 90, 420, 260, 1.0)]})
        code, ausgabe = self.lauf("--positionen")
        self.assertEqual(code, 0)
        self.assertIn("kennung=0x1 x=120 y=90", ausgabe)

    def test_zurueck_position_ohne_bewegung(self):
        code, ausgabe = self.lauf("--zurueck-position")
        self.assertEqual(code, 1)
        self.assertIn("keine bewegung", ausgabe)


class OverlayTest(unittest.TestCase):
    """Der Beobachter muss beim Sitzungsstart mitlaufen und im ISO landen."""

    def test_autostart_startet_den_beobachter(self):
        datei = _bootstrap.OVERLAY / "etc/xdg/autostart/lucavis-fenster-beobachter.desktop"
        self.assertTrue(datei.is_file())
        text = datei.read_text(encoding="utf-8")
        self.assertIn("lucavis-fenster-zurueck --beobachten", text)

    def test_fbdev_haken_nur_mit_schalter(self):
        datei = _bootstrap.OVERLAY / "usr/lib/live/config/9000-lucavis-fbdev"
        self.assertTrue(datei.is_file())
        text = datei.read_text(encoding="utf-8")
        self.assertIn("lucavis.fbdev=1", text)
        self.assertIn('Driver "fbdev"', text)
        self.assertIn("/proc/cmdline", text)

    def test_bau_macht_haken_und_treiber_ausfuehrbar(self):
        bau = (_bootstrap.SCRIPTS / "build.sh").read_text(encoding="utf-8")
        self.assertIn("usr/lib/live/config/9000-lucavis-fbdev", bau)
        self.assertIn("xserver-xorg-video-fbdev", bau)
