"""Tests fuer die Lucavis-Suche: Bewertung, Quellen, Grenze, Auswahl, Start."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import suche as cli
from lucavis_core import suche


def eintrag(titel, gruppe="Programme", untertitel="", befehl=(), suchtext=""):
    return suche.Eintrag(gruppe, titel, untertitel, "programm", tuple(befehl), "", suchtext)


def quellen_mit(**listen):
    """Feste Listen als Quellen. Jede Quelle zaehlt ihre Aufrufe."""
    aufrufe = {}

    def bauen(name, eintraege):
        def quelle():
            aufrufe[name] = aufrufe.get(name, 0) + 1
            return list(eintraege)

        return quelle

    mapping = {name: bauen(name, liste) for name, liste in listen.items()}
    return mapping, aufrufe


class FaltenTest(unittest.TestCase):
    def test_klein_und_umlaute(self):
        self.assertEqual(suche.falten("Ärger"), "aerger")
        self.assertEqual(suche.falten("Öl"), "oel")
        self.assertEqual(suche.falten("Übung"), "uebung")
        self.assertEqual(suche.falten("Straße"), "strasse")
        self.assertEqual(suche.falten("Café"), "cafe")

    def test_woerter_trennen(self):
        self.assertEqual(suche.woerter("Ruhe-Ecke 2.0"), ["ruhe", "ecke", "2", "0"])
        self.assertEqual(suche.woerter("a_b/c"), ["a", "b", "c"])
        self.assertEqual(suche.normal("  Medien   Ecke "), "medien ecke")

    def test_leer(self):
        self.assertEqual(suche.falten(None), "")
        self.assertEqual(suche.woerter(None), [])
        self.assertEqual(suche.normal(None), "")


class EntfernungTest(unittest.TestCase):
    def test_gleich(self):
        self.assertEqual(suche._entfernung_osa("tagesplan", "tagesplan"), 0)

    def test_eine_aenderung(self):
        self.assertEqual(suche._entfernung_osa("tagespln", "tagesplan"), 1)
        self.assertEqual(suche._entfernung_osa("tagesplann", "tagesplan"), 1)
        self.assertEqual(suche._entfernung_osa("tagesplna", "tagesplan"), 1)
        self.assertEqual(suche._entfernung_osa("tagesplan", "tagespkan"), 1)

    def test_zu_weit(self):
        self.assertIsNone(suche._entfernung_osa("tgesplna", "tagesplan"))
        self.assertIsNone(suche._entfernung_osa("katze", "hund"))

    def test_art_des_fehlers(self):
        self.assertEqual(suche.fehler_art("tagespln", "tagesplan"), "eine Auslassung")
        self.assertEqual(suche.fehler_art("tagesplann", "tagesplan"), "ein Zusatz")
        self.assertEqual(suche.fehler_art("tagesplna", "tagesplan"), "ein Dreher")
        self.assertEqual(suche.fehler_art("tagespXan", "tagesplan"), "ein falsches Zeichen")


class StufenTest(unittest.TestCase):
    def test_exakt_vor_wortanfang(self):
        q, _ = quellen_mit(programme=[eintrag("Suche"), eintrag("Suche nach Dateien")])
        ergebnis = suche.suche("suche", q)
        self.assertEqual(ergebnis.treffer[0].stufe, "exakt")
        self.assertEqual(ergebnis.treffer[0].titel, "Suche")
        self.assertEqual(ergebnis.treffer[1].stufe, "wortanfang")
        self.assertIn("genau die Eingabe", ergebnis.treffer[0].begruendung)

    def test_exakt_gilt_auch_fuer_untertitel(self):
        q, _ = quellen_mit(programme=[eintrag("Einstellungen", untertitel="Theme")])
        ergebnis = suche.suche("theme", q)
        self.assertEqual(ergebnis.treffer[0].stufe, "exakt")
        self.assertIn("Untertitel 'Theme'", ergebnis.treffer[0].begruendung)

    def test_wortanfang_vor_teilwort(self):
        q, _ = quellen_mit(programme=[eintrag("Handbuch"), eintrag("Buchladen")])
        ergebnis = suche.suche("buch", q)
        self.assertEqual([t.titel for t in ergebnis.treffer], ["Buchladen", "Handbuch"])
        self.assertEqual(ergebnis.treffer[0].stufe, "wortanfang")
        self.assertEqual(ergebnis.treffer[1].stufe, "teilwort")
        self.assertIn("beginnt", ergebnis.treffer[0].begruendung)
        self.assertIn("steht in", ergebnis.treffer[1].begruendung)

    def test_teilwort_in_der_mitte(self):
        q, _ = quellen_mit(programme=[eintrag("Ruhe-Ecke")])
        ergebnis = suche.suche("uh", q)
        self.assertEqual(ergebnis.treffer[0].stufe, "teilwort")

    def test_wortstellung_ist_egal(self):
        q, _ = quellen_mit(programme=[eintrag("Ruhe-Ecke")])
        for frage in ("ruhe ecke", "ecke ruhe", "Ecke  RuhE"):
            ergebnis = suche.suche(frage, q)
            self.assertEqual(len(ergebnis.treffer), 1, frage)
            self.assertIn(ergebnis.treffer[0].stufe, ("exakt", "wortanfang"))

    def test_gross_klein_egal(self):
        q, _ = quellen_mit(programme=[eintrag("Medien-Ecke")])
        for frage in ("medien-ecke", "MEDIEN-ECKE", "Medien-Ecke"):
            self.assertEqual(len(suche.suche(frage, q).treffer), 1, frage)

    def test_umlaute_tolerant(self):
        q, _ = quellen_mit(programme=[eintrag("Prüfbericht")])
        self.assertEqual(suche.suche("pruefbericht", q).treffer[0].stufe, "exakt")
        self.assertEqual(suche.suche("prüfbericht", q).treffer[0].stufe, "exakt")
        andere, _ = quellen_mit(programme=[eintrag("Pruefbericht")])
        self.assertEqual(suche.suche("prüfbericht", andere).treffer[0].stufe, "exakt")

    def test_umlaut_in_der_mitte(self):
        q, _ = quellen_mit(programme=[eintrag("Übung machen")])
        self.assertEqual(suche.suche("uebung", q).treffer[0].stufe, "wortanfang")

    def test_tippfehler_auslassung_zusatz_dreher(self):
        q, _ = quellen_mit(programme=[eintrag("Tagesplan")])
        for frage in ("tagespln", "tagesplann", "tagesplna"):
            ergebnis = suche.suche(frage, q)
            self.assertEqual(len(ergebnis.treffer), 1, frage)
            self.assertEqual(ergebnis.treffer[0].stufe, "tippfehler", frage)
            self.assertIn("neben 'tagesplan'", ergebnis.treffer[0].begruendung)

    def test_tippfehler_nur_ab_drei_zeichen(self):
        q, _ = quellen_mit(programme=[eintrag("Ruhe")])
        self.assertEqual(suche.suche("rux", q).treffer, ())

    def test_bewertung_ist_stabil(self):
        q, _ = quellen_mit(
            programme=[eintrag("Eins"), eintrag("Zwei")],
            einstellungen=[eintrag("Eins", untertitel="doppelt")],
        )
        eins = suche.suche("eins", q)
        zwei = suche.suche("eins", q)
        self.assertEqual([t.titel for t in eins.treffer], [t.titel for t in zwei.treffer])
        self.assertEqual([t.punkte for t in eins.treffer], [t.punkte for t in zwei.treffer])


class GrenzeTest(unittest.TestCase):
    def test_leere_eingabe(self):
        q, aufrufe = quellen_mit(programme=[eintrag("Eins")])
        for frage in ("", "   ", "\t\n", None):
            ergebnis = suche.suche(frage, q)
            self.assertEqual(ergebnis.treffer, (), frage)
            self.assertEqual(ergebnis.hinweis, suche.LEER_HINWEIS)
        self.assertEqual(aufrufe, {}, "keine Quelle darf bei leerer Eingabe laufen")

    def test_nur_leerzeichen_liest_keine_dateien(self):
        q, aufrufe = quellen_mit(dateien=[eintrag("Datei", gruppe="Dateien")])
        suche.suche("  ", q)
        self.assertNotIn("dateien", aufrufe)

    def test_keine_treffer(self):
        q, _ = quellen_mit(programme=[eintrag("Tagesplan")])
        ergebnis = suche.suche("xyzabc", q)
        self.assertTrue(ergebnis.leer)
        self.assertEqual(ergebnis.hinweis, suche.KEIN_TREFFER_HINWEIS)
        self.assertEqual(ergebnis.gesamt, 0)

    def test_mehr_als_fuenfzig_treffer(self):
        viele = [eintrag(f"Test {nummer}") for nummer in range(60)]
        q, _ = quellen_mit(programme=viele)
        ergebnis = suche.suche("test", q)
        self.assertEqual(len(ergebnis.treffer), suche.MAX_TREFFER)
        self.assertEqual(ergebnis.gesamt, 60)
        self.assertTrue(ergebnis.gekuerzt)
        self.assertIn("50 von 60 Treffern", ergebnis.hinweis)
        self.assertEqual(ergebnis.to_dict()["grenze"], 50)
        self.assertEqual(ergebnis.to_dict()["anzahl"], 50)

    def test_genau_fuenfzig_ist_nicht_gekuerzt(self):
        q, _ = quellen_mit(programme=[eintrag(f"Test {n}") for n in range(50)])
        ergebnis = suche.suche("test", q)
        self.assertFalse(ergebnis.gekuerzt)
        self.assertEqual(ergebnis.hinweis, "")
        self.assertEqual(ergebnis.gruppen, (("Programme", 50),))

    def test_kaputte_quelle_stoppt_nicht(self):
        def kaputt():
            raise RuntimeError("absichtlich")

        q = {"programme": kaputt, "aktionen": suche.aktionen}
        ergebnis = suche.suche("herunterfahren", q)
        self.assertEqual(len(ergebnis.treffer), 1)
        self.assertEqual(ergebnis.treffer[0].titel, "Herunterfahren")

    def test_falscher_typ_wird_ignoriert(self):
        q, _ = quellen_mit(programme=["kein Eintrag", eintrag("Echter Treffer")])
        ergebnis = suche.suche("echte", q)
        self.assertEqual([t.titel for t in ergebnis.treffer], ["Echter Treffer"])


class JsonTest(unittest.TestCase):
    def test_json_hat_begruendung_je_treffer(self):
        q, _ = quellen_mit(
            programme=[eintrag("Ruhe-Ecke", befehl=("lucavis-ruhe-ecke",))],
            aktionen=[eintrag("Ruhe-Ecke starten", gruppe="Aktionen",
                              befehl=("lucavis-ruhe-ecke",))],
        )
        ergebnis = suche.suche("ruhe", q)
        daten = ergebnis.to_dict()
        self.assertEqual(daten["frage"], "ruhe")
        self.assertEqual(daten["anzahl"], len(ergebnis.treffer))
        self.assertEqual(daten["gekuerzt"], False)
        self.assertTrue(all(t["begruendung"] for t in daten["treffer"]))
        self.assertEqual(daten["treffer"][0]["befehl"], ["lucavis-ruhe-ecke"])
        self.assertEqual(
            [g["gruppe"] for g in daten["gruppen"]], ["Programme", "Aktionen"]
        )
        json.dumps(daten)  # muss ohne Fehler gehen

    def test_text_nennt_gruppen_und_stufe(self):
        q, _ = quellen_mit(programme=[eintrag("Tagesplan")])
        zeilen = suche.suche("tagesplan", q).als_text()
        self.assertIn("[Programme]", zeilen)
        self.assertTrue(any("exakt" in zeile for zeile in zeilen))
        self.assertTrue(any("Punkte" in zeile for zeile in zeilen))


class AuswahlTest(unittest.TestCase):
    def setUp(self):
        q, _ = quellen_mit(
            programme=[
                eintrag("Aaa", suchtext="gemeinsam"),
                eintrag("Bbb", suchtext="gemeinsam"),
                eintrag("Ccc", suchtext="gemeinsam"),
            ]
        )
        self.ergebnis = suche.suche("gemeinsam", q)
        self.fehler = suche.suche("xyzabc", q)
        self.reihenfolge = [t.titel for t in self.ergebnis.treffer]

    def test_erster_treffer_ist_vorausgewaehlt(self):
        self.assertEqual(self.reihenfolge, ["Aaa", "Bbb", "Ccc"])
        auswahl = suche.Auswahl.von(self.ergebnis)
        self.assertEqual(auswahl.index, 0)
        self.assertEqual(auswahl.gewaehlt().titel, "Aaa")

    def test_runter_und_hoch_mit_umlauf(self):
        auswahl = suche.Auswahl.von(self.ergebnis)
        auswahl = auswahl.weiter()
        self.assertEqual(auswahl.gewaehlt().titel, "Bbb")
        auswahl = auswahl.weiter().weiter()
        self.assertEqual(auswahl.index, 0)
        auswahl = auswahl.zurueck()
        self.assertEqual(auswahl.gewaehlt().titel, "Ccc")

    def test_enter_gibt_den_markierten(self):
        auswahl = suche.Auswahl.von(self.ergebnis).weiter()
        self.assertEqual(auswahl.enter().titel, "Bbb")

    def test_esc_schliesst_ohne_auswahl(self):
        auswahl = suche.Auswahl.von(self.ergebnis)
        self.assertIsNone(auswahl.esc())
        self.assertEqual(auswahl.enter().titel, "Aaa")

    def test_ohne_treffer(self):
        auswahl = suche.Auswahl.von(self.fehler)
        self.assertTrue(auswahl.leer)
        self.assertEqual(auswahl.index, -1)
        self.assertIsNone(auswahl.enter())
        self.assertIsNone(auswahl.gewaehlt())
        self.assertEqual(auswahl.weiter(), auswahl)
        self.assertEqual(auswahl.zurueck(), auswahl)

    def test_springe_begrenzt(self):
        auswahl = suche.Auswahl.von(self.ergebnis)
        self.assertEqual(auswahl.springe(99).index, 2)
        self.assertEqual(auswahl.springe(-5).index, 0)


class AktionTest(unittest.TestCase):
    def test_fuenf_aktionen_mit_befehl(self):
        befehle = {e.titel: e.befehl for e in suche.aktionen()}
        self.assertEqual(befehle["Ruhe-Ecke starten"], ("lucavis-ruhe-ecke",))
        self.assertEqual(befehle["Profil umschalten"], ("lucavis-profil", "--toggle"))
        self.assertEqual(befehle["Pruefbericht oeffnen"], ("lucavis-pruefbericht",))
        self.assertEqual(befehle["Bildschirm sperren"], ("xflock4",))
        self.assertEqual(befehle["Herunterfahren"], ("systemctl", "poweroff"))
        self.assertEqual(len(befehle), 5)

    def test_starte_setzt_den_befehl_zusammen(self):
        aufrufe = []
        treffer = [t for t in suche.suche(
            "profil umschalten",
            {"aktionen": suche.aktionen},
        ).treffer if t.art == "aktion"][0]
        erfolg, meldung = suche.starte(treffer, run=aufrufe.append)
        self.assertTrue(erfolg)
        self.assertEqual(aufrufe, [["lucavis-profil", "--toggle"]])
        self.assertIn("Gestartet", meldung)
        self.assertIn("Profil umschalten", meldung)

    def test_starte_mit_leerem_treffer(self):
        erfolg, meldung = suche.starte(None, run=lambda _b: None)
        self.assertFalse(erfolg)
        self.assertIn("Kein Treffer", meldung)

    def test_starte_ohne_befehl(self):
        erfolg, meldung = suche.starte(eintrag("Ohne Befehl"), run=lambda _b: None)
        self.assertFalse(erfolg)
        self.assertIn("keinen Befehl", meldung)

    def test_starte_faengt_fehler(self):
        def kaputt(_befehl):
            raise OSError("kein Programm")

        erfolg, meldung = suche.starte(
            eintrag("Kaputt", befehl=("gibt-es-nicht",)), run=kaputt
        )
        self.assertFalse(erfolg)
        self.assertIn("startet nicht", meldung)

    def test_befehl_fuer(self):
        treffer = suche.suche("tagesplan", {"programme": suche.programme}).treffer[0]
        self.assertEqual(suche.befehl_fuer(treffer), ["lucavis-tagesplan"])


class QuelleTest(unittest.TestCase):
    def test_aufgaben_aus_dem_tagesplan(self):
        from lucavis_core import tagesplan

        plan = tagesplan.Plan()
        plan, _ = tagesplan.prioritaet_setzen(plan, "2026-12-09", 0, "Angebot schreiben")
        plan, _ = tagesplan.prioritaet_setzen(plan, "2026-12-09", 1, "Alte Sache")
        plan, _ = tagesplan.prioritaet_abhaken(plan, "2026-12-09", 1)
        plan, _ = tagesplan.aufgabe_hinzufuegen(plan, "2026-12-09", "Kabel bestellen")
        plan, _ = tagesplan.start_ansicht_fertig(plan, "2026-12-09")
        eintraege = suche.aufgaben(plan, "2026-12-09")
        self.assertEqual([e.titel for e in eintraege], ["Angebot schreiben", "Kabel bestellen"])
        self.assertEqual(eintraege[0].gruppe, "Aufgaben")
        self.assertIn("Prioritaet 1", eintraege[0].untertitel)
        self.assertEqual(eintraege[1].untertitel, "Liste heute")
        self.assertEqual(list(eintraege[0].befehl), tagesplan.jetzt_befehl("Angebot schreiben"))

    def test_aufgaben_ohne_tag(self):
        from lucavis_core import tagesplan

        self.assertEqual(suche.aufgaben(tagesplan.Plan(), "2030-01-01"), [])

    def test_dateien_im_benutzerordner(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            (heim / "Notiz.txt").write_text("x", encoding="utf-8")
            (heim / "Bilder").mkdir()
            (heim / "Bilder" / "Foto.jpg").write_text("x", encoding="utf-8")
            (heim / ".geheim").write_text("x", encoding="utf-8")
            (heim / ".cache").mkdir()
            (heim / ".cache" / "muell.txt").write_text("x", encoding="utf-8")
            eintraege = suche.dateien(heim)
            titel = sorted(e.titel for e in eintraege)
            self.assertEqual(titel, ["Foto.jpg", "Notiz.txt"])
            foto = [e for e in eintraege if e.titel == "Foto.jpg"][0]
            self.assertEqual(foto.untertitel, "Bilder")
            self.assertEqual(foto.art, "datei")
            self.assertEqual(foto.befehl[0], "xdg-open")
            self.assertTrue(foto.befehl[1].endswith("Bilder/Foto.jpg"))
            notiz = [e for e in eintraege if e.titel == "Notiz.txt"][0]
            self.assertEqual(notiz.untertitel, "Benutzerordner")

    def test_dateien_tiefe_und_grenze(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            tief = heim / "a" / "b" / "c" / "d"
            tief.mkdir(parents=True)
            (tief / "zu-tief.txt").write_text("x", encoding="utf-8")
            (heim / "a" / "b" / "c" / "gerade-noch.txt").write_text("x", encoding="utf-8")
            titel = [e.titel for e in suche.dateien(heim)]
            self.assertIn("gerade-noch.txt", titel)
            self.assertNotIn("zu-tief.txt", titel)
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            for nummer in range(8):
                (heim / f"datei-{nummer}.txt").write_text("x", encoding="utf-8")
            self.assertEqual(len(suche.dateien(heim, max_dateien=5)), 5)

    def test_dateien_ohne_ordner(self):
        self.assertEqual(suche.dateien("/gibt/es/nicht"), [])

    def test_programme_und_einstellungen(self):
        titel = [e.titel for e in suche.programme()]
        self.assertIn("Lucavis-Suche", titel)
        self.assertIn("Tagesplan", titel)
        self.assertTrue(all(e.befehl for e in suche.programme()))
        self.assertTrue(all(e.gruppe == "Einstellungen" for e in suche.einstellungen()))

    def test_suche_ohne_netz(self):
        pfad = _bootstrap.LIB / "lucavis_core" / "suche.py"
        text = pfad.read_text(encoding="utf-8")
        for verboten in ("urllib", "requests", "http.client", "socket", "gi.repository"):
            self.assertNotIn(verboten, text, verboten)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.q, self.aufrufe = quellen_mit(
            programme=[eintrag("Ruhe-Ecke", befehl=("lucavis-ruhe-ecke",)),
                       eintrag("Tagesplan", befehl=("lucavis-tagesplan",))],
        )
        self.patch = mock.patch.object(suche, "quellen", lambda: self.q)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def _lauf(self, *args):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = cli.main(list(args))
        return code, puffer.getvalue()

    def test_text(self):
        code, ausgabe = self._lauf("--text", "ruhe")
        self.assertEqual(code, 0)
        self.assertIn("Frage: ruhe", ausgabe)
        self.assertIn("[Programme]", ausgabe)
        self.assertIn("Ruhe-Ecke", ausgabe)

    def test_json(self):
        code, ausgabe = self._lauf("--json", "tagesplan")
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertEqual(daten["normalisiert"], "tagesplan")
        self.assertEqual(daten["treffer"][0]["stufe"], "exakt")
        self.assertIn("genau die Eingabe", daten["treffer"][0]["begruendung"])

    def test_leere_frage(self):
        code, ausgabe = self._lauf("--text")
        self.assertEqual(code, 0)
        self.assertIn(suche.LEER_HINWEIS, ausgabe)
        self.assertEqual(self.aufrufe, {})

    def test_version(self):
        code, ausgabe = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn("Suche: 1.0", ausgabe)


if __name__ == "__main__":
    unittest.main()
