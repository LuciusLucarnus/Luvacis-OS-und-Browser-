"""Tests fuer den Tagesplan: drei Prioritaeten, freie Liste, Tageswechsel."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import tagesplan as cli
from lucavis_core import tagesplan

TAG = "2026-12-09"
MORGEN = "2026-12-10"


def plan_mit(*texte, datum=TAG):
    plan = tagesplan.Plan()
    for nummer, text in enumerate(texte):
        plan, _ = tagesplan.prioritaet_setzen(plan, datum, nummer, text)
    return plan


def liste_mit(plan, *texte, datum=TAG):
    for text in texte:
        plan, _ = tagesplan.aufgabe_hinzufuegen(plan, datum, text)
    return plan


class PrioritaetenTest(unittest.TestCase):
    def test_neuer_tag_hat_drei_leere_plaetze(self):
        tag = tagesplan.tag_holen(tagesplan.Plan(), TAG)
        self.assertEqual(len(tagesplan.prioritaeten(tag)), 3)
        self.assertTrue(all(aufgabe.leer() for aufgabe in tagesplan.prioritaeten(tag)))

    def test_setzen_und_ablesen(self):
        plan = plan_mit("Angebot schreiben", "", "Zahlen pruefen")
        prio = tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))
        self.assertEqual([aufgabe.text for aufgabe in prio],
                         ["Angebot schreiben", "", "Zahlen pruefen"])

    def test_platz_wird_ersetzt_nicht_verschoben(self):
        plan = plan_mit("eins", "zwei")
        plan, meldung = tagesplan.prioritaet_setzen(plan, TAG, 0, "neu")
        prio = tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))
        self.assertEqual([aufgabe.text for aufgabe in prio], ["neu", "zwei", ""])
        self.assertIn("Prioritaet 1", meldung)

    def test_nummer_ausserhalb(self):
        for nummer in (-1, 3, 9):
            neu, meldung = tagesplan.prioritaet_setzen(tagesplan.Plan(), TAG, nummer, "x")
            self.assertEqual(neu, tagesplan.Plan())
            self.assertIn("gibt es nicht", meldung)

    def test_leere_eingaben_aendern_nichts(self):
        plan = plan_mit("bleibt")
        for wert in ("", "   ", "\n\t", None):
            neu, meldung = tagesplan.prioritaet_setzen(plan, TAG, 0, wert)
            self.assertEqual(neu, plan, wert)
            self.assertIn("Leerer Text", meldung)

    def test_gleicher_text_meldet_sich(self):
        plan = plan_mit("gleich")
        neu, meldung = tagesplan.prioritaet_setzen(plan, TAG, 0, "gleich")
        self.assertEqual(neu, plan)
        self.assertIn("heisst schon so", meldung)

    def test_text_wird_geputzt(self):
        plan = plan_mit("  viel    Leerraum  ")
        prio = tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))
        self.assertEqual(prio[0].text, "viel Leerraum")

    def test_abhaken_und_wieder_oeffnen(self):
        plan = plan_mit("abhaken")
        plan, meldung = tagesplan.prioritaet_abhaken(plan, TAG, 0)
        self.assertTrue(tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))[0].erledigt)
        self.assertIn("erledigt", meldung)
        plan, meldung = tagesplan.prioritaet_abhaken(plan, TAG, 0)
        self.assertFalse(tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))[0].erledigt)
        self.assertIn("offen", meldung)

    def test_abhaken_mit_klarem_wert(self):
        plan = plan_mit("x")
        plan, _ = tagesplan.prioritaet_abhaken(plan, TAG, 0, True)
        self.assertTrue(tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))[0].erledigt)
        plan, _ = tagesplan.prioritaet_abhaken(plan, TAG, 0, True)
        self.assertTrue(tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))[0].erledigt)

    def test_leere_prioritaet_laesst_sich_nicht_abhaken(self):
        neu, meldung = tagesplan.prioritaet_abhaken(tagesplan.Plan(), TAG, 1)
        self.assertEqual(neu, tagesplan.Plan())
        self.assertIn("ist leer", meldung)

    def test_neuer_text_setzt_haken_zurueck(self):
        plan = plan_mit("alt")
        plan, _ = tagesplan.prioritaet_abhaken(plan, TAG, 0)
        plan, _ = tagesplan.prioritaet_setzen(plan, TAG, 0, "neu")
        self.assertFalse(tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))[0].erledigt)

    def test_leeren(self):
        plan = plan_mit("weg damit", "bleibt")
        plan, meldung = tagesplan.loeschen(plan, TAG, "prioritaet", 0)
        prio = tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))
        self.assertEqual([aufgabe.text for aufgabe in prio], ["", "bleibt", ""])
        self.assertIn("geleert", meldung)


class FreieListeTest(unittest.TestCase):
    def test_hinzufuegen_haelt_die_reihenfolge(self):
        plan = liste_mit(plan_mit(), "a", "b", "c")
        liste = tagesplan.tag_holen(plan, TAG).liste
        self.assertEqual([aufgabe.text for aufgabe in liste], ["a", "b", "c"])

    def test_leere_eingabe_kommt_nicht_in_die_liste(self):
        neu, meldung = tagesplan.aufgabe_hinzufuegen(tagesplan.Plan(), TAG, "   ")
        self.assertEqual(tagesplan.tag_holen(neu, TAG).liste, ())
        self.assertIn("Leerer Text", meldung)

    def test_liste_ist_begrenzt(self):
        plan = liste_mit(plan_mit(), *[f"aufgabe {n}" for n in range(tagesplan.MAX_LISTE)])
        neu, meldung = tagesplan.aufgabe_hinzufuegen(plan, TAG, "eine zu viel")
        self.assertTrue(meldung.startswith("Die Liste ist voll"))
        self.assertEqual(len(tagesplan.tag_holen(neu, TAG).liste), tagesplan.MAX_LISTE)

    def test_abhaken(self):
        plan = liste_mit(plan_mit(), "a", "b")
        plan, meldung = tagesplan.aufgabe_abhaken(plan, TAG, 1)
        liste = tagesplan.tag_holen(plan, TAG).liste
        self.assertFalse(liste[0].erledigt)
        self.assertTrue(liste[1].erledigt)
        self.assertIn("b ist erledigt", meldung)

    def test_abhaken_ausserhalb(self):
        neu, meldung = tagesplan.aufgabe_abhaken(tagesplan.Plan(), TAG, 4)
        self.assertIn("gibt es nicht", meldung)

    def test_loeschen_behaelt_reihenfolge(self):
        plan = liste_mit(plan_mit(), "a", "b", "c")
        plan, meldung = tagesplan.loeschen(plan, TAG, "liste", 1)
        liste = tagesplan.tag_holen(plan, TAG).liste
        self.assertEqual([aufgabe.text for aufgabe in liste], ["a", "c"])
        self.assertIn("Geloescht: b", meldung)

    def test_aendern_behaelt_platz(self):
        plan = liste_mit(plan_mit(), "a", "b", "c")
        plan, _ = tagesplan.aufgabe_abhaken(plan, TAG, 1)
        plan, meldung = tagesplan.aufgabe_aendern(plan, TAG, 1, "b neu")
        liste = tagesplan.tag_holen(plan, TAG).liste
        self.assertEqual([aufgabe.text for aufgabe in liste], ["a", "b neu", "c"])
        self.assertFalse(liste[1].erledigt)
        self.assertIn("b neu", meldung)

    def test_aendern_mit_leerem_text(self):
        plan = liste_mit(plan_mit(), "a")
        neu, meldung = tagesplan.aufgabe_aendern(plan, TAG, 0, " ")
        self.assertEqual(neu, plan)
        self.assertIn("Leerer Text", meldung)

    def test_unbekannte_art(self):
        neu, meldung = tagesplan.loeschen(tagesplan.Plan(), TAG, "zauber", 0)
        self.assertEqual(neu, tagesplan.Plan())
        self.assertIn("Unbekannte Art", meldung)


class VerschiebenTest(unittest.TestCase):
    def test_prioritaet_geht_auf_morgen(self):
        plan = plan_mit("erste", "zweite", "dritte")
        plan, meldung = tagesplan.verschieben(plan, TAG, "prioritaet", 0)
        heute_prio = tagesplan.prioritaeten(tagesplan.tag_holen(plan, TAG))
        self.assertEqual([aufgabe.text for aufgabe in heute_prio], ["", "zweite", "dritte"])
        morgen = tagesplan.tag_holen(plan, MORGEN)
        self.assertEqual([aufgabe.text for aufgabe in morgen.liste], ["erste"])
        self.assertIn("10.12.2026", meldung)

    def test_listenaufgabe_geht_auf_morgen(self):
        plan = liste_mit(plan_mit(), "a", "b")
        plan, _ = tagesplan.verschieben(plan, TAG, "liste", 0)
        self.assertEqual(
            [aufgabe.text for aufgabe in tagesplan.tag_holen(plan, TAG).liste], ["b"]
        )
        self.assertEqual(
            [aufgabe.text for aufgabe in tagesplan.tag_holen(plan, MORGEN).liste], ["a"]
        )

    def test_verschobene_aufgabe_ist_wieder_offen(self):
        plan = liste_mit(plan_mit(), "a")
        plan, _ = tagesplan.aufgabe_abhaken(plan, TAG, 0)
        plan, _ = tagesplan.verschieben(plan, TAG, "liste", 0)
        self.assertFalse(tagesplan.tag_holen(plan, MORGEN).liste[0].erledigt)

    def test_ziel_tag_frei_waehlbar(self):
        plan = liste_mit(plan_mit(), "a")
        plan, _ = tagesplan.verschieben(plan, TAG, "liste", 0, "2026-12-15")
        self.assertEqual(
            [aufgabe.text for aufgabe in tagesplan.tag_holen(plan, "2026-12-15").liste],
            ["a"],
        )

    def test_gleicher_tag_ist_kein_ziel(self):
        plan = liste_mit(plan_mit(), "a")
        neu, meldung = tagesplan.verschieben(plan, TAG, "liste", 0, TAG)
        self.assertEqual(neu, plan)
        self.assertIn("selbe Tag", meldung)

    def test_leere_prioritaet_verschiebt_nichts(self):
        neu, meldung = tagesplan.verschieben(tagesplan.Plan(), TAG, "prioritaet", 2)
        self.assertIn("ist leer", meldung)
        self.assertEqual(tagesplan.tag_holen(neu, MORGEN).liste, ())

    def test_morgen_zaehlt_monats_und_jahreswechsel(self):
        self.assertEqual(tagesplan.datum_plus("2026-12-31"), "2027-01-01")
        self.assertEqual(tagesplan.datum_plus("2026-02-28"), "2026-03-01")
        self.assertEqual(tagesplan.datum_plus("2028-02-28"), "2028-02-29")
        self.assertEqual(tagesplan.datum_plus("kaputt"), "kaputt")


class TageswechselTest(unittest.TestCase):
    def test_jeder_tag_hat_seinen_eigenen_plan(self):
        plan = plan_mit("heute eins")
        plan = liste_mit(plan, "heute liste")
        plan, _ = tagesplan.prioritaet_setzen(plan, MORGEN, 0, "morgen eins")
        heute = tagesplan.tag_holen(plan, TAG)
        morgen = tagesplan.tag_holen(plan, MORGEN)
        self.assertEqual(heute.prioritaeten[0].text, "heute eins")
        self.assertEqual(morgen.prioritaeten[0].text, "morgen eins")
        self.assertEqual([a.text for a in heute.liste], ["heute liste"])
        self.assertEqual(morgen.liste, ())

    def test_alte_tage_bleiben_erhalten(self):
        plan = plan_mit("alt", datum="2026-12-01")
        plan, _ = tagesplan.prioritaet_setzen(plan, TAG, 0, "neu")
        self.assertEqual([tag.datum for tag in plan.tage], ["2026-12-01", TAG])

    def test_startansicht_nur_einmal(self):
        plan = tagesplan.Plan()
        self.assertTrue(tagesplan.start_ansicht_offen(plan, TAG))
        plan, meldung = tagesplan.start_ansicht_fertig(plan, TAG)
        self.assertFalse(tagesplan.start_ansicht_offen(plan, TAG))
        self.assertIn("geschlossen", meldung)
        neu, meldung = tagesplan.start_ansicht_fertig(plan, TAG)
        self.assertEqual(neu, plan)
        self.assertIn("schon offen", meldung)
        self.assertTrue(tagesplan.start_ansicht_offen(plan, MORGEN))

    def test_heute_nutzt_zeitstempel(self):
        self.assertEqual(tagesplan.heute(1_000_000.0), "1970-01-12")
        self.assertEqual(tagesplan.heute(0.0), "1970-01-01")

    def test_datum_text(self):
        self.assertEqual(tagesplan.datum_text(TAG), "09.12.2026")
        self.assertEqual(tagesplan.datum_text("quatsch"), "quatsch")


class SpeichernTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip(self):
        plan = liste_mit(plan_mit("eins", "zwei", "drei"), "liste a")
        plan, _ = tagesplan.prioritaet_abhaken(plan, TAG, 1)
        plan, _ = tagesplan.aufgabe_abhaken(plan, TAG, 0)
        plan, _ = tagesplan.start_ansicht_fertig(plan, TAG)
        ziel = self.heim / "state" / "tagesplan.json"
        tagesplan.save(plan, ziel)
        gelesen = tagesplan.load(ziel)
        self.assertEqual(gelesen, plan)
        self.assertEqual(tagesplan.tag_holen(gelesen, TAG).prioritaeten[1].erledigt, True)

    def test_datei_liegt_unter_local_state(self):
        ziel = tagesplan.save(plan_mit("x"), env={"HOME": str(self.heim)})
        self.assertEqual(ziel, self.heim / ".local/state/lucavis/tagesplan.json")
        self.assertTrue(ziel.is_file())
        inhalt = json.loads(ziel.read_text(encoding="utf-8"))
        self.assertEqual(inhalt["version"], tagesplan.STATE_VERSION)
        self.assertEqual(inhalt["tage"][0]["datum"], TAG)

    def test_env_pfad_gewinnt(self):
        eigen = self.heim / "eigen.json"
        self.assertEqual(
            tagesplan.state_path(env={"LUCAVIS_TAGESPLAN": str(eigen)}), eigen
        )

    def test_fehlende_datei_ist_leerer_plan(self):
        self.assertEqual(tagesplan.load(self.heim / "gibt-es-nicht.json"), tagesplan.Plan())

    def test_kaputte_datei_ist_leerer_plan(self):
        ziel = self.heim / "tagesplan.json"
        for inhalt in ("{kaputt", "", "[]", '{"tage": 5}', "null", '{"tage": [1, 2]}'):
            ziel.write_text(inhalt, encoding="utf-8")
            self.assertEqual(tagesplan.load(ziel), tagesplan.Plan(), inhalt)

    def test_halbe_datei_wird_repariert(self):
        ziel = self.heim / "tagesplan.json"
        ziel.write_text(
            json.dumps(
                {
                    "version": 1,
                    "tage": [
                        {"datum": "09.12.2026", "prioritaeten": []},
                        {"datum": TAG, "prioritaeten": [{"text": "eins"}, "unsinn"],
                         "liste": [{"text": "a"}, {"text": ""}, "x"]},
                        {"datum": TAG, "prioritaeten": [{"text": "doppelt"}]},
                    ],
                }
            ),
            encoding="utf-8",
        )
        plan = tagesplan.load(ziel)
        self.assertEqual(len(plan.tage), 1)
        tag = plan.tage[0]
        self.assertEqual(tag.datum, TAG)
        self.assertEqual(len(tag.prioritaeten), 3)
        self.assertEqual([a.text for a in tag.liste], ["a"])
        self.assertEqual(tag.prioritaeten[0].text, "eins")

    def test_fuenf_prioritaeten_werden_auf_drei_gekuerzt(self):
        tag = tagesplan.Tag.from_dict(
            {"datum": TAG, "prioritaeten": [{"text": t} for t in "abcde"]}
        )
        self.assertIsNotNone(tag)
        self.assertEqual([a.text for a in tag.prioritaeten], ["a", "b", "c"])

    def test_schreiben_laesst_alte_datei_heil_bei_fehler(self):
        ziel = self.heim / "state" / "tagesplan.json"
        tagesplan.save(plan_mit("alt"), ziel)
        with mock.patch("lucavis_core.tagesplan.os.replace", side_effect=OSError("voll")):
            with self.assertRaises(OSError):
                tagesplan.save(plan_mit("neu"), ziel)
        self.assertEqual(
            tagesplan.tag_holen(tagesplan.load(ziel), TAG).prioritaeten[0].text, "alt"
        )
        reste = list(ziel.parent.glob(".tagesplan-*"))
        self.assertEqual(reste, [])

    def test_zustandsdatei_im_text(self):
        self.assertIn(".local/state/lucavis/tagesplan.json", tagesplan.STATE_RELPATH)


class TextTest(unittest.TestCase):
    def test_sauber(self):
        self.assertEqual(tagesplan.sauber("  a \n b  "), "a b")
        self.assertEqual(tagesplan.sauber("a\x00b"), "ab")
        self.assertEqual(len(tagesplan.sauber("x" * 500)), tagesplan.MAX_TEXT)
        self.assertEqual(tagesplan.sauber(42), "42")

    def test_summary_zeigt_alles(self):
        plan = liste_mit(plan_mit("eins"), "liste a")
        plan, _ = tagesplan.prioritaet_abhaken(plan, TAG, 0)
        zeilen = tagesplan.summary(plan, TAG)
        self.assertIn("Tag: 09.12.2026", zeilen)
        self.assertIn("Prioritaet 1: [x] eins", zeilen)
        self.assertIn("Prioritaet 2: [ ] (leer)", zeilen)
        self.assertIn("Liste: 1 Aufgaben", zeilen)
        self.assertIn("  1. [ ] liste a", zeilen)

    def test_summary_nennt_offene_startansicht(self):
        self.assertIn(
            "Startansicht: offen (noch nicht gefragt)",
            tagesplan.summary(tagesplan.Plan(), TAG),
        )

    def test_jetzt_befehl(self):
        self.assertEqual(
            tagesplan.jetzt_befehl("  Angebot   schreiben "),
            ["lucavis-ruhe-ecke", "--aufgabe", "Angebot schreiben", "--minuten", "25"],
        )
        self.assertEqual(tagesplan.jetzt_befehl(None)[2], "")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.datei = self.heim / "tagesplan.json"
        plan = liste_mit(plan_mit("eins"), "liste a")
        tagesplan.save(plan, self.datei)
        self.env = mock.patch.dict(
            os.environ, {"LUCAVIS_TAGESPLAN": str(self.datei)}, clear=False
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def _lauf(self, *args):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = cli.main(list(args))
        return code, puffer.getvalue()

    def test_text(self):
        code, ausgabe = self._lauf("--text", "--datum", TAG)
        self.assertEqual(code, 0)
        self.assertIn("Prioritaet 1: [ ] eins", ausgabe)
        self.assertIn("1. [ ] liste a", ausgabe)

    def test_json(self):
        code, ausgabe = self._lauf("--json", "--datum", TAG)
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertEqual(daten["datum"], TAG)
        self.assertEqual(len(daten["prioritaeten"]), 3)
        self.assertEqual(daten["liste"][0]["text"], "liste a")
        self.assertTrue(daten["start_ansicht_offen"])

    def test_ungueltiges_datum(self):
        with redirect_stdout(io.StringIO()), mock.patch("sys.stderr", io.StringIO()):
            code = cli.main(["--text", "--datum", "09.12.2026"])
        self.assertEqual(code, 1)

    def test_version(self):
        code, ausgabe = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn("Tagesplan: 1.0", ausgabe)


if __name__ == "__main__":
    unittest.main()
