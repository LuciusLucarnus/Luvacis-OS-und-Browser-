"""Tests fuer den Ergebnistyp 'EVE fragen' in der Lucavis-Suche."""

import unittest

import _bootstrap  # noqa: F401
from lucavis_core import suche


class EveTrefferTest(unittest.TestCase):
    def test_frage_erzeugt_eve_treffer(self):
        ergebnis = suche.suche("Was ist Lucavis?")
        self.assertTrue(ergebnis.treffer)
        erster = ergebnis.treffer[0]
        self.assertEqual(erster.gruppe, "EVE")
        self.assertEqual(erster.titel, "EVE fragen")
        self.assertEqual(erster.art, "eve")

    def test_befehl_traegt_die_frage(self):
        ergebnis = suche.suche("Erklaere mir Fokus")
        befehl = suche.befehl_fuer(ergebnis.treffer[0])
        self.assertEqual(befehl[:2], ["lucavis-eve", "--frage"])
        self.assertEqual(befehl[2], "Erklaere mir Fokus")

    def test_leere_frage_hat_keinen_eve_treffer(self):
        ergebnis = suche.suche("   ")
        self.assertEqual(ergebnis.treffer, ())

    def test_quelle_ohne_frage_ist_leer(self):
        self.assertEqual(suche.eve_quelle(""), [])

    def test_eve_ist_die_erste_gruppe(self):
        self.assertEqual(suche.GRUPPEN[0], "EVE")

    def test_eve_quelle_in_quellen(self):
        self.assertIn("eve", suche.quellen())

    def test_frage_wird_gekuerzt(self):
        lang = "wort " * 100
        eintrag = suche.eve_eintrag(lang)
        self.assertLessEqual(len(eintrag.untertitel), 200)

    def test_eigene_quellen_ohne_eve(self):
        q = {"programme": lambda: [suche.Eintrag("Programme", "Tagesplan")]}
        ergebnis = suche.suche("tagesplan", q)
        self.assertEqual([t.gruppe for t in ergebnis.treffer], ["Programme"])

    def test_starten_nutzt_den_befehl(self):
        aufrufe = []
        ergebnis = suche.suche("Hallo EVE")
        gestartet, meldung = suche.starte(ergebnis.treffer[0], run=aufrufe.append)
        self.assertTrue(gestartet)
        self.assertEqual(aufrufe[0][:2], ["lucavis-eve", "--frage"])
        self.assertIn("EVE fragen", meldung)

    def test_eve_quelle_liefert_einen_eintrag(self):
        self.assertEqual(len(suche.eve_quelle("Test")), 1)


if __name__ == "__main__":
    unittest.main()
