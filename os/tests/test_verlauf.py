"""Tests fuer den Zwischenablage-Verlauf, ohne echtes X und ohne xclip."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import schnell
from lucavis_core import verlauf as vs
from lucavis_ui import verlauf as ui


class Werkzeug:
    """Stub fuer xclip. Merkt sich, was geschrieben wurde."""

    def __init__(self, art: str = "xclip", inhalt: str = "") -> None:
        self.art = art
        self.inhalt = inhalt
        self.geschrieben: list[str] = []
        self.aufrufe: list[list[str]] = []

    def __call__(self, cmd, eingabe=None):
        self.aufrufe.append(list(cmd))
        if self.art == "":
            return 127, ""
        name = self.art
        if cmd[0] != name:
            return 127, ""
        if "-version" in cmd or "--version" in cmd:
            return 0, ""
        if "-o" in cmd or "--output" in cmd:
            return 0, self.inhalt
        if "-i" in cmd or "--input" in cmd:
            self.geschrieben.append(eingabe or "")
            self.inhalt = eingabe or ""
            return 0, ""
        return 0, ""


class SpeichernTest(unittest.TestCase):
    def test_normaler_text_geht(self):
        self.assertEqual(vs.speichernswert("Hallo Welt"), (True, "ok"))

    def test_leer_und_whitespace_gehen_nicht(self):
        self.assertFalse(vs.speichernswert("")[0])
        self.assertFalse(vs.speichernswert("   \n\t ")[0])
        self.assertFalse(vs.speichernswert(None)[0])

    def test_bild_geht_nicht(self):
        ok, grund = vs.speichernswert("\x89PNG\r\n\x1a\n" + "x" * 100)
        self.assertFalse(ok)
        self.assertEqual(grund, "grund=bild")

    def test_zu_langer_text_geht_nicht(self):
        ok, grund = vs.speichernswert("a" * (vs.MAX_TEXT + 1))
        self.assertFalse(ok)
        self.assertEqual(grund, "grund=zu lang")

    def test_passwortklasse_geht_nicht(self):
        self.assertFalse(vs.speichernswert("irgendein Satz", "keepassxc")[0])
        self.assertFalse(vs.speichernswert("irgendein Satz", "1Password")[0])

    def test_heuristik_bei_passwortfeld(self):
        self.assertFalse(vs.speichernswert("Xk9#pQ2m", "irgendwas", passwortfeld=True)[0])

    def test_heuristik_greift_bei_satz_nicht(self):
        self.assertTrue(vs.speichernswert("Das ist ein ganzer Satz", "", passwortfeld=True)[0])

    def test_heuristik_nur_mit_passwortfeld(self):
        self.assertTrue(vs.speichernswert("Xk9pQ2m")[0])

    def test_zu_kurzes_wort_ist_kein_passwort(self):
        self.assertTrue(vs.speichernswert("abcd", "", passwortfeld=True)[0])


class ListeTest(unittest.TestCase):
    def test_neueste_zuerst(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("eins", tmp, jetzt=1.0)
            vs.merken("zwei", tmp, jetzt=2.0)
            self.assertEqual([e.text for e in vs.lesen(tmp)], ["zwei", "eins"])

    def test_hoechstens_zwanzig(self):
        with tempfile.TemporaryDirectory() as tmp:
            for nummer in range(25):
                vs.merken(f"Text {nummer}", tmp, jetzt=float(nummer))
            liste = vs.lesen(tmp)
            self.assertEqual(len(liste), 20)
            self.assertEqual(liste[0].text, "Text 24")
            self.assertEqual(liste[-1].text, "Text 5")

    def test_doppelter_text_wandert_nach_oben(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("eins", tmp)
            vs.merken("zwei", tmp)
            vs.merken("eins", tmp)
            liste = vs.lesen(tmp)
            self.assertEqual([e.text for e in liste], ["eins", "zwei"])

    def test_kaputte_datei_ist_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = vs.pfad(tmp)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text("kein json", encoding="utf-8")
            self.assertEqual(vs.lesen(tmp), [])
            ziel.write_text(json.dumps({"eintraege": "falsch"}), encoding="utf-8")
            self.assertEqual(vs.lesen(tmp), [])

    def test_zeitstempel_und_vorschau_stehen_drin(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Zeile eins\nZeile zwei", tmp, jetzt=99.0)
            eintrag = vs.lesen(tmp)[0]
            self.assertEqual(eintrag.zeit, 99.0)
            self.assertEqual(eintrag.vorschau, "Zeile eins")

    def test_vorschau_auf_sechzig_zeichen(self):
        lang = "x" * 200
        self.assertEqual(len(vs.vorschau(lang)), vs.VORSCHAU_ZEICHEN + 3)
        self.assertTrue(vs.vorschau(lang).endswith("..."))

    def test_vorschau_leerer_text(self):
        self.assertEqual(vs.vorschau("   \n\n"), "")


class SetzenTest(unittest.TestCase):
    def test_setzen_schreibt_in_die_ablage(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Hallo Zwischenablage", tmp)
            werkzeug = Werkzeug("xclip")
            ok, meldung = vs.eintrag_setzen(0, tmp, werkzeug)
            self.assertTrue(ok, meldung)
            self.assertEqual(werkzeug.geschrieben, ["Hallo Zwischenablage"])
            self.assertIn("VERLAUF ok", meldung)

    def test_ohne_werkzeug_klarer_grund(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Hallo", tmp)
            ok, meldung = vs.eintrag_setzen(0, tmp, Werkzeug(""))
            self.assertFalse(ok)
            self.assertEqual(meldung, "VERLAUF nein grund=kein werkzeug")

    def test_xsel_als_zweiter_weg(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Hallo", tmp)
            werkzeug = Werkzeug("xsel")
            ok, _ = vs.eintrag_setzen(0, tmp, werkzeug)
            self.assertTrue(ok)
            self.assertEqual(werkzeug.geschrieben, ["Hallo"])

    def test_index_zu_gross(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Hallo", tmp)
            ok, meldung = vs.eintrag_setzen(5, tmp, Werkzeug())
            self.assertFalse(ok)
            self.assertIn("grund=kein eintrag", meldung)

    def test_leere_liste(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, meldung = vs.eintrag_setzen(0, tmp, Werkzeug())
            self.assertFalse(ok)
            self.assertIn("grund=keine liste", meldung)


class BeobachterTest(unittest.TestCase):
    def test_neuer_text_wird_gemerkt(self):
        with tempfile.TemporaryDirectory() as tmp:
            beobachter = vs.Beobachter(tmp, Werkzeug("xclip", "frisch kopiert"))
            self.assertIsNotNone(beobachter.runde())
            self.assertEqual(vs.lesen(tmp)[0].text, "frisch kopiert")

    def test_gleicher_text_zaehlt_nur_einmal(self):
        with tempfile.TemporaryDirectory() as tmp:
            werkzeug = Werkzeug("xclip", "gleich")
            beobachter = vs.Beobachter(tmp, werkzeug)
            self.assertIsNotNone(beobachter.runde())
            self.assertIsNone(beobachter.runde())
            self.assertEqual(len(vs.lesen(tmp)), 1)

    def test_ohne_werkzeug_kein_absturz(self):
        with tempfile.TemporaryDirectory() as tmp:
            beobachter = vs.Beobachter(tmp, Werkzeug(""))
            self.assertIsNone(beobachter.runde())
            self.assertEqual(vs.lesen(tmp), [])


class TastenTest(unittest.TestCase):
    def test_pfeile_enter_esc(self):
        self.assertEqual(vs.taste_aktion("Down"), "weiter")
        self.assertEqual(vs.taste_aktion("Up"), "zurueck")
        self.assertEqual(vs.taste_aktion("Return"), "einsetzen")
        self.assertEqual(vs.taste_aktion("Escape"), "schliessen")
        self.assertEqual(vs.taste_aktion("a"), "")


class SchnellSucheTest(unittest.TestCase):
    def test_gruppe_im_leeren_feld(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Zwischenablage-Test", tmp)
            ergebnis = schnell.schnell_suche("", heim=tmp)
            gruppen = dict(ergebnis.gruppen)
            self.assertIn(schnell.GRUPPE_ZWISCHENABLAGE, gruppen)

    def test_gruppe_fehlt_bei_leerer_liste(self):
        with tempfile.TemporaryDirectory() as tmp:
            ergebnis = schnell.schnell_suche("", heim=tmp)
            gruppen = dict(ergebnis.gruppen)
            self.assertNotIn(schnell.GRUPPE_ZWISCHENABLAGE, gruppen)

    def test_treffer_mit_befehl(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Bestellnummer 4711", tmp)
            eintraege = vs.eintraege(tmp)
            self.assertEqual(len(eintraege), 1)
            self.assertEqual(eintraege[0].gruppe, schnell.GRUPPE_ZWISCHENABLAGE)
            self.assertEqual(
                eintraege[0].befehl,
                ("lucavis-zwischenablage-verlauf", "--setzen-index", "0"),
            )


class AufrufTest(unittest.TestCase):
    def test_liste_auf_der_konsole(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Erster", tmp)
            vs.merken("Zweiter", tmp)
            puffer = io.StringIO()
            with redirect_stdout(puffer), _heim(tmp):
                code = ui.main(["--liste"])
            self.assertEqual(code, 0)
            self.assertIn("VERLAUF ok eintraege=2", puffer.getvalue())

    def test_version(self):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = ui.main(["--version"])
        self.assertEqual(code, 0)
        self.assertIn("Zwischenablage-Verlauf 1.0", puffer.getvalue())

    def test_leeren(self):
        with tempfile.TemporaryDirectory() as tmp:
            vs.merken("Weg damit", tmp)
            with redirect_stdout(io.StringIO()), _heim(tmp):
                ui.main(["--leeren"])
            self.assertEqual(vs.lesen(tmp), [])


class _heim:
    """Setzt HOME fuer die Dauer eines Blocks."""

    def __init__(self, pfad: str) -> None:
        self.pfad = pfad
        self.alt = ""

    def __enter__(self):
        import os

        self.alt = os.environ.get("HOME", "")
        os.environ["HOME"] = self.pfad
        return self

    def __exit__(self, *_fehler):
        import os

        os.environ["HOME"] = self.alt
        return False


if __name__ == "__main__":
    unittest.main()
