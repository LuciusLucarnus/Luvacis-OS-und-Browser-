"""Tests fuer die Notizzettel: anlegen, aendern, bewegen, anheften, Farbe, Neustart."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import zettel as cli
from lucavis_core import zettel


def brett_mit(anzahl=1):
    brett = zettel.Brett()
    ids = []
    for _ in range(anzahl):
        brett, neu, _meldung = zettel.anlegen(brett)
        ids.append(neu.id)
    return brett, ids


class AnlegenTest(unittest.TestCase):
    def test_erster_zettel(self):
        brett, neu, meldung = zettel.anlegen(zettel.Brett())
        self.assertEqual(neu.id, "z1")
        self.assertEqual(brett.naechste_nummer, 2)
        self.assertEqual(len(brett.zettel), 1)
        self.assertEqual(neu.farbe, zettel.FARBE_STANDARD)
        self.assertFalse(neu.angeheftet)
        self.assertIn("Zettel 1", meldung)

    def test_zweiter_zettel_liegt_versetzt(self):
        brett, ids = brett_mit(2)
        self.assertEqual(ids, ["z1", "z2"])
        erster = zettel.holen(brett, "z1")
        zweiter = zettel.holen(brett, "z2")
        self.assertEqual(zweiter.x, erster.x + zettel.ABSTAND)
        self.assertEqual(zweiter.y, erster.y + zettel.ABSTAND)

    def test_position_und_text_beim_anlegen(self):
        brett, neu, _ = zettel.anlegen(zettel.Brett(), x=400, y=300, text="Hallo")
        self.assertEqual((neu.x, neu.y), (400, 300))
        self.assertEqual(neu.text, "Hallo")

    def test_grenze_vierzig(self):
        brett, ids = brett_mit(zettel.MAX_ZETTEL)
        self.assertEqual(len(brett.zettel), zettel.MAX_ZETTEL)
        neu, keiner, meldung = zettel.anlegen(brett)
        self.assertIsNone(keiner)
        self.assertEqual(neu, brett)
        self.assertIn("gehen nicht", meldung)

    def test_nummer_wird_nach_loeschen_nicht_wiederverwendet(self):
        brett, _ids = brett_mit(2)
        brett, _ = zettel.loeschen(brett, "z2")
        brett, neu, _ = zettel.anlegen(brett)
        self.assertEqual(neu.id, "z3")


class AendernTest(unittest.TestCase):
    def setUp(self):
        self.brett, _ids = brett_mit(1)

    def test_text_setzen(self):
        brett, meldung = zettel.text_setzen(self.brett, "z1", "Zeile 1\nZeile 2")
        self.assertEqual(zettel.holen(brett, "z1").text, "Zeile 1\nZeile 2")
        self.assertIn("gespeichert", meldung)

    def test_text_gleich(self):
        brett, _ = zettel.text_setzen(self.brett, "z1", "abc")
        gleich, meldung = zettel.text_setzen(brett, "z1", "abc")
        self.assertEqual(gleich, brett)
        self.assertIn("unveraendert", meldung)

    def test_text_wird_begrenzt(self):
        brett, _ = zettel.text_setzen(self.brett, "z1", "x" * 9000)
        self.assertEqual(len(zettel.holen(brett, "z1").text), zettel.MAX_TEXT)

    def test_windows_zeilenenden(self):
        brett, _ = zettel.text_setzen(self.brett, "z1", "a\r\nb\rc")
        self.assertEqual(zettel.holen(brett, "z1").text, "a\nb\nc")

    def test_unbekannter_zettel(self):
        for ergebnis, meldung in (
            zettel.text_setzen(self.brett, "z9", "x"),
            zettel.bewegen(self.brett, "z9", 1, 2),
            zettel.groesse(self.brett, "z9", 300, 300),
            zettel.anheften(self.brett, "z9"),
            zettel.farbe_setzen(self.brett, "z9", "blau"),
            zettel.loeschen(self.brett, "z9"),
        ):
            self.assertEqual(ergebnis, self.brett)
            self.assertIn("gibt es nicht", meldung)


class BewegenTest(unittest.TestCase):
    def setUp(self):
        self.brett, _ids = brett_mit(1)

    def test_bewegen(self):
        brett, meldung = zettel.bewegen(self.brett, "z1", 680, 240)
        zettel_neu = zettel.holen(brett, "z1")
        self.assertEqual((zettel_neu.x, zettel_neu.y), (680, 240))
        self.assertIn("680, 240", meldung)

    def test_negative_position_wird_null(self):
        brett, _ = zettel.bewegen(self.brett, "z1", -50, -20)
        zettel_neu = zettel.holen(brett, "z1")
        self.assertEqual((zettel_neu.x, zettel_neu.y), (0, 0))

    def test_unsinn_bleibt_bei_alter_position(self):
        brett, meldung = zettel.bewegen(self.brett, "z1", "links", None)
        self.assertEqual(brett, self.brett)
        self.assertIn("unveraendert", meldung)

    def test_gleiche_position(self):
        zettel_neu = zettel.holen(self.brett, "z1")
        brett, meldung = zettel.bewegen(self.brett, "z1", zettel_neu.x, zettel_neu.y)
        self.assertEqual(brett, self.brett)
        self.assertIn("unveraendert", meldung)


class GroesseTest(unittest.TestCase):
    def setUp(self):
        self.brett, _ids = brett_mit(1)

    def test_groesse_setzen(self):
        brett, meldung = zettel.groesse(self.brett, "z1", 400, 320)
        zettel_neu = zettel.holen(brett, "z1")
        self.assertEqual((zettel_neu.breite, zettel_neu.hoehe), (400, 320))
        self.assertIn("400 x 320", meldung)

    def test_grenzen(self):
        brett, _ = zettel.groesse(self.brett, "z1", 10, 10)
        klein = zettel.holen(brett, "z1")
        self.assertEqual((klein.breite, klein.hoehe), (zettel.MIN_BREITE, zettel.MIN_HOEHE))
        brett, _ = zettel.groesse(self.brett, "z1", 5000, 5000)
        gross = zettel.holen(brett, "z1")
        self.assertEqual((gross.breite, gross.hoehe), (zettel.MAX_BREITE, zettel.MAX_HOEHE))


class AnheftenTest(unittest.TestCase):
    def setUp(self):
        self.brett, _ids = brett_mit(2)

    def test_umschalten(self):
        brett, meldung = zettel.anheften(self.brett, "z1")
        self.assertTrue(zettel.holen(brett, "z1").angeheftet)
        self.assertIn("angeheftet", meldung)
        brett, meldung = zettel.anheften(brett, "z1")
        self.assertFalse(zettel.holen(brett, "z1").angeheftet)
        self.assertIn("geloest", meldung)

    def test_klarer_wert(self):
        brett, _ = zettel.anheften(self.brett, "z2", True)
        brett, _ = zettel.anheften(brett, "z2", True)
        self.assertTrue(zettel.holen(brett, "z2").angeheftet)
        self.assertEqual([z.id for z in zettel.angeheftete(brett)], ["z2"])


class FarbeTest(unittest.TestCase):
    def setUp(self):
        self.brett, _ids = brett_mit(1)

    def test_farbe_setzen(self):
        brett, meldung = zettel.farbe_setzen(self.brett, "z1", "blau")
        self.assertEqual(zettel.holen(brett, "z1").farbe, "blau")
        self.assertIn("Blau", meldung)

    def test_gross_klein(self):
        brett, _ = zettel.farbe_setzen(self.brett, "z1", "GRUEN")
        self.assertEqual(zettel.holen(brett, "z1").farbe, "gruen")

    def test_unbekannte_farbe(self):
        brett, meldung = zettel.farbe_setzen(self.brett, "z1", "neon")
        self.assertEqual(brett, self.brett)
        self.assertIn("gibt es nicht", meldung)
        self.assertIn("gelb", meldung)

    def test_gleiche_farbe(self):
        brett, meldung = zettel.farbe_setzen(self.brett, "z1", "gelb")
        self.assertEqual(brett, self.brett)
        self.assertIn("schon Gelb", meldung)


class LoeschenTest(unittest.TestCase):
    def test_loeschen_behaelt_reihenfolge(self):
        brett, _ids = brett_mit(3)
        brett, meldung = zettel.loeschen(brett, "z2")
        self.assertEqual([z.id for z in brett.zettel], ["z1", "z3"])
        self.assertIn("geloescht", meldung)

    def test_alle_loeschen(self):
        brett, ids = brett_mit(2)
        for kennung in ids:
            brett, _ = zettel.loeschen(brett, kennung)
        self.assertEqual(brett.zettel, ())
        self.assertEqual(zettel.summary(brett), ["Zettel: 0"])


class SpeichernTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.datei = self.heim / "zettel.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_wiederherstellen_nach_neustart(self):
        brett, ids = brett_mit(2)
        brett, _ = zettel.text_setzen(brett, ids[0], "Einkauf: Milch")
        brett, _ = zettel.bewegen(brett, ids[0], 640, 80)
        brett, _ = zettel.groesse(brett, ids[0], 300, 260)
        brett, _ = zettel.farbe_setzen(brett, ids[0], "rosa")
        brett, _ = zettel.anheften(brett, ids[0])
        zettel.save(brett, self.datei)
        gelesen = zettel.load(self.datei)
        self.assertEqual(gelesen, brett)
        erster = zettel.holen(gelesen, "z1")
        self.assertEqual(erster.text, "Einkauf: Milch")
        self.assertEqual((erster.x, erster.y, erster.breite, erster.hoehe), (640, 80, 300, 260))
        self.assertEqual(erster.farbe, "rosa")
        self.assertTrue(erster.angeheftet)

    def test_standardpfad(self):
        ziel = zettel.save(zettel.Brett(), env={"HOME": str(self.heim)})
        self.assertEqual(ziel, self.heim / ".local/state/lucavis/zettel.json")
        self.assertTrue(ziel.is_file())

    def test_env_pfad(self):
        eigen = self.heim / "eigen.json"
        self.assertEqual(zettel.state_path(env={"LUCAVIS_ZETTEL": str(eigen)}), eigen)

    def test_fehlende_datei(self):
        self.assertEqual(zettel.load(self.heim / "nix.json"), zettel.Brett())

    def test_kaputte_datei(self):
        for inhalt in ("{kaputt", "", "null", '{"zettel": 5}', '{"zettel": [1, "x"]}'):
            self.datei.write_text(inhalt, encoding="utf-8")
            self.assertEqual(zettel.load(self.datei), zettel.Brett(), inhalt)

    def test_halbe_datei_wird_repariert(self):
        self.datei.write_text(
            json.dumps(
                {
                    "version": 1,
                    "naechste_nummer": 1,
                    "zettel": [
                        {"id": "z3", "text": "gut", "breite": 10, "hoehe": 9999, "farbe": "neon"},
                        {"text": "ohne id"},
                        {"id": "z3", "text": "doppelt"},
                        "unsinn",
                    ],
                }
            ),
            encoding="utf-8",
        )
        brett = zettel.load(self.datei)
        self.assertEqual(len(brett.zettel), 1)
        zettel_neu = brett.zettel[0]
        self.assertEqual(zettel_neu.id, "z3")
        self.assertEqual(zettel_neu.breite, zettel.MIN_BREITE)
        self.assertEqual(zettel_neu.hoehe, zettel.MAX_HOEHE)
        self.assertEqual(zettel_neu.farbe, zettel.FARBE_STANDARD)
        self.assertEqual(brett.naechste_nummer, 4)

    def test_viele_zettel(self):
        brett, _ids = brett_mit(zettel.MAX_ZETTEL)
        zettel.save(brett, self.datei)
        gelesen = zettel.load(self.datei)
        self.assertEqual(len(gelesen.zettel), zettel.MAX_ZETTEL)
        self.assertEqual(gelesen, brett)

    def test_schreiben_laesst_alte_datei_heil(self):
        zettel.save(zettel.Brett(), self.datei)
        kaputt, _neu, _ = zettel.anlegen(zettel.Brett())
        with mock.patch("lucavis_core.zettel.os.replace", side_effect=OSError("voll")):
            with self.assertRaises(OSError):
                zettel.save(kaputt, self.datei)
        self.assertEqual(zettel.load(self.datei).zettel, ())
        self.assertEqual(list(self.datei.parent.glob(".zettel-*")), [])


class KurzbefehlTest(unittest.TestCase):
    def test_erster_zettel(self):
        brett, _ids = brett_mit(1)
        pfad, befehl = zettel.kurzschlussel(brett, "z1")
        self.assertEqual(pfad, "/commands/custom/<Primary><Alt>1")
        self.assertEqual(befehl, "lucavis-zettel --zeigen z1")

    def test_zehnter_zettel_hat_keinen(self):
        brett, _ids = brett_mit(zettel.KURZBEFEHL_MAX + 1)
        self.assertIsNone(zettel.kurzschlussel(brett, "z10"))
        self.assertIsNotNone(zettel.kurzschlussel(brett, "z9"))

    def test_nummer_folgt_der_anzeige(self):
        brett, _ids = brett_mit(3)
        brett, _ = zettel.loeschen(brett, "z1")
        pfad, befehl = zettel.kurzschlussel(brett, "z2")
        self.assertEqual(pfad, "/commands/custom/<Primary><Alt>1")
        self.assertIn("z2", befehl)

    def test_unbekannter_zettel(self):
        self.assertIsNone(zettel.kurzschlussel(zettel.Brett(), "z9"))
        self.assertEqual(zettel.zeigen_befehl("z4"), ["lucavis-zettel", "--zeigen", "z4"])


class AutostartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_standard_aus(self):
        self.assertFalse(zettel.autostart_an(env={"HOME": str(self.heim)}))

    def test_an_und_aus(self):
        datei = zettel.set_autostart(True, env={"HOME": str(self.heim)})
        self.assertTrue(zettel.autostart_an(env={"HOME": str(self.heim)}))
        text = datei.read_text(encoding="utf-8")
        self.assertIn("Exec=lucavis-zettel --autostart", text)
        self.assertNotIn("Hidden=true", text)
        zettel.set_autostart(False, env={"HOME": str(self.heim)})
        self.assertFalse(zettel.autostart_an(env={"HOME": str(self.heim)}))
        self.assertIn("Hidden=true", datei.read_text(encoding="utf-8"))

    def test_pfad(self):
        self.assertEqual(
            zettel.autostart_pfad(env={"HOME": "/home/lucavis"}),
            Path("/home/lucavis/.config/autostart/lucavis-zettel.desktop"),
        )


class TextTest(unittest.TestCase):
    def test_summary(self):
        brett, ids = brett_mit(2)
        brett, _ = zettel.text_setzen(brett, ids[0], "  Milch   holen ")
        brett, _ = zettel.anheften(brett, ids[1])
        zeilen = zettel.summary(brett)
        self.assertEqual(zeilen[0], "Zettel: 2")
        self.assertIn("Milch holen", zeilen[1])
        self.assertIn("angeheftet", zeilen[2])

    def test_kern_ohne_gtk(self):
        pfad = _bootstrap.LIB / "lucavis_core" / "zettel.py"
        text = pfad.read_text(encoding="utf-8")
        self.assertNotIn("gi.repository", text)
        self.assertNotIn("import gi", text)


class AnfrageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.env = {"HOME": str(self.heim)}

    def tearDown(self):
        self.tmp.cleanup()

    def test_schreiben_und_lesen(self):
        self.assertIsNone(zettel.anfrage_lesen(env=self.env))
        zettel.anfrage_schreiben("z3", env=self.env)
        self.assertEqual(zettel.anfrage_lesen(env=self.env), "z3")
        self.assertIsNone(zettel.anfrage_lesen(env=self.env))

    def test_neu_wunsch(self):
        zettel.anfrage_schreiben(zettel.NEU_TOKEN, env=self.env)
        self.assertEqual(zettel.anfrage_lesen(env=self.env), "neu")

    def test_pfad(self):
        self.assertEqual(
            zettel.anfrage_pfad(env=self.env),
            self.heim / ".local/state/lucavis/zettel-anzeigen",
        )


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.datei = Path(self.tmp.name) / "zettel.json"
        brett, ids = brett_mit(2)
        brett, _ = zettel.text_setzen(brett, ids[0], "Einkauf")
        brett, _ = zettel.anheften(brett, ids[1])
        zettel.save(brett, self.datei)
        self.env = mock.patch.dict(os.environ, {"LUCAVIS_ZETTEL": str(self.datei)}, clear=False)
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def _lauf(self, *args):
        puffer = io.StringIO()
        with redirect_stdout(puffer), mock.patch("sys.stderr", io.StringIO()):
            code = cli.main(list(args))
        return code, puffer.getvalue()

    def test_text(self):
        code, ausgabe = self._lauf("--text")
        self.assertEqual(code, 0)
        self.assertIn("Zettel: 2", ausgabe)
        self.assertIn("Einkauf", ausgabe)
        self.assertIn("angeheftet", ausgabe)

    def test_json(self):
        code, ausgabe = self._lauf("--json")
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertEqual(len(daten["zettel"]), 2)
        self.assertEqual(daten["zettel"][0]["text"], "Einkauf")

    def test_neu(self):
        code, ausgabe = self._lauf("--neu")
        self.assertEqual(code, 0)
        self.assertIn("Zettel 3 angelegt", ausgabe)
        self.assertEqual(len(zettel.load(self.datei).zettel), 3)

    def test_neu_bei_voller_liste(self):
        brett, _ids = brett_mit(zettel.MAX_ZETTEL)
        zettel.save(brett, self.datei)
        fehler = io.StringIO()
        with redirect_stdout(io.StringIO()), mock.patch("sys.stderr", fehler):
            code = cli.main(["--neu"])
        self.assertEqual(code, 1)
        self.assertIn("gehen nicht", fehler.getvalue())
        self.assertEqual(len(zettel.load(self.datei).zettel), zettel.MAX_ZETTEL)

    def test_zeigen_unbekannt(self):
        with redirect_stdout(io.StringIO()):
            code = cli.main(["--zeigen", "z9"])
        self.assertEqual(code, 1)

    def test_version(self):
        code, ausgabe = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn("Notizzettel: 1.0", ausgabe)


if __name__ == "__main__":
    unittest.main()
