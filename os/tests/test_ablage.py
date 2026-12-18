"""Tests fuer die Ablage. Ohne GTK, mit temporaeren Dateien."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import ablage, eve

JETZT = 1765000000.0


class GroesseTest(unittest.TestCase):
    def test_klein_mittel_gross(self):
        self.assertEqual(ablage.groesse_text(0), "0 B")
        self.assertEqual(ablage.groesse_text(812), "812 B")
        self.assertEqual(ablage.groesse_text(4096), "4,0 kB")
        self.assertEqual(ablage.groesse_text(5 * 1024 ** 2), "5,0 MB")
        self.assertEqual(ablage.groesse_text(3 * 1024 ** 3), "3,0 GB")

    def test_unlesbar_gibt_null(self):
        self.assertEqual(ablage.groesse_text("viel"), "0 B")
        self.assertEqual(ablage.groesse_text(-5), "0 B")


class EintragTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def _datei(self, name: str, inhalt: bytes = b"hallo welt") -> Path:
        pfad = self.basis / name
        pfad.write_bytes(inhalt)
        return pfad

    def test_datei_mit_vorschau(self):
        pfad = self._datei("bericht.md", b"# Titel\nZeile zwei\n")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        self.assertEqual(eintrag.art, ablage.ART_DATEI)
        self.assertEqual(eintrag.groesse, 19)
        self.assertIn("Titel", eintrag.text)
        self.assertFalse(eintrag.fehlt)
        self.assertEqual(eintrag.kennung, "datei:" + str(pfad.resolve()))

    def test_bild_ohne_text(self):
        pfad = self._datei("bild.png", b"\x89PNG\r\n")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        self.assertEqual(eintrag.art, ablage.ART_BILD)
        self.assertEqual(eintrag.text, "")
        self.assertEqual(ablage.bild_pfad(eintrag), str(pfad.resolve()))

    def test_binaerdatei_ohne_text(self):
        pfad = self._datei("daten.bin", b"\xff\xfe\x00\x01")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        self.assertEqual(eintrag.art, ablage.ART_DATEI)
        self.assertEqual(eintrag.text, "")

    def test_zu_grosse_datei_nur_verweis(self):
        pfad = self._datei("gross.iso")
        with mock.patch.object(ablage.Path, "stat") as stat:
            stat.return_value = type("S", (), {"st_size": ablage.MAX_BYTES + 1})()
            eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        self.assertTrue(eintrag.gross)
        self.assertEqual(eintrag.art, ablage.ART_VERWEIS)
        self.assertEqual(eintrag.text, "")
        self.assertEqual(eintrag.pfad, str(pfad.resolve()))

    def test_fehlende_quelle(self):
        fehlt = self.basis / "weg.txt"
        eintrag = ablage.eintrag_fuer(str(fehlt), JETZT)
        self.assertTrue(eintrag.fehlt)
        self.assertEqual(eintrag.groesse, 0)

    def test_text(self):
        eintrag = ablage.eintrag_fuer("  Hallo EVE  ", JETZT)
        self.assertEqual(eintrag.art, ablage.ART_TEXT)
        self.assertEqual(eintrag.text, "Hallo EVE")
        self.assertEqual(eintrag.name, "Hallo EVE")
        self.assertTrue(eintrag.kennung.startswith("text:"))

    def test_gleicher_text_gleiche_kennung(self):
        a = ablage.eintrag_fuer("gleich", JETZT)
        b = ablage.eintrag_fuer("gleich ", JETZT + 5)
        self.assertEqual(a.kennung, b.kennung)

    def test_tilde_wird_aufgeloest(self):
        with mock.patch.dict(os.environ, {"HOME": str(self.basis)}):
            (self.basis / "note.txt").write_text("da", encoding="utf-8")
            eintrag = ablage.eintrag_fuer("~/note.txt", JETZT)
        self.assertFalse(eintrag.fehlt)
        self.assertIn("note.txt", eintrag.pfad)

    def test_kein_pfad_bei_normalem_text(self):
        self.assertIsNone(ablage.als_pfad("nur ein Satz"))
        self.assertIsNone(ablage.als_pfad("a\nb"))
        self.assertIsNone(ablage.als_pfad(7))

    def test_from_dict_und_zurueck(self):
        pfad = self._datei("x.txt")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        wieder = ablage.Eintrag.from_dict(eintrag.to_dict())
        self.assertEqual(wieder, eintrag)

    def test_from_dict_muell(self):
        self.assertIsNone(ablage.Eintrag.from_dict("nein"))
        self.assertIsNone(ablage.Eintrag.from_dict({"name": "ohne Kennung"}))


class AufnehmenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def _datei(self, name: str, inhalt: bytes = b"text") -> Path:
        pfad = self.basis / name
        pfad.write_bytes(inhalt)
        return pfad

    def test_aufnehmen_und_doppelt(self):
        pfad = self._datei("a.txt")
        stand, meldung = ablage.aufnehmen([], str(pfad), JETZT)
        self.assertEqual(len(stand), 1)
        self.assertIn("in der Ablage", meldung[0])
        stand, meldung = ablage.aufnehmen(stand, str(pfad), JETZT)
        self.assertEqual(len(stand), 1)
        self.assertIn("schon in der Ablage", meldung[0])

    def test_grenze_zwanzig(self):
        stand = []
        for nummer in range(20):
            stand, _ = ablage.aufnehmen(stand, f"Text {nummer}", JETZT)
        self.assertEqual(len(stand), 20)
        stand, meldung = ablage.aufnehmen(stand, "einer zu viel", JETZT)
        self.assertEqual(len(stand), 20)
        self.assertIn("Ablage voll", meldung[0])
        self.assertEqual(ablage.MAX_EINTRAEGE, 20)

    def test_eigene_grenze(self):
        stand = []
        for nummer in range(3):
            stand, _ = ablage.aufnehmen(stand, f"Text {nummer}", JETZT, max_eintraege=2)
        self.assertEqual(len(stand), 2)

    def test_viele_mit_doppelten_und_fehlender(self):
        eins = self._datei("eins.txt")
        zwei = self._datei("zwei.txt")
        weg = self.basis / "weg.txt"
        stand, meldungen = ablage.aufnehmen_viele(
            [], [str(eins), str(eins), str(zwei), str(weg)], JETZT
        )
        self.assertEqual(len(stand), 3)
        self.assertTrue(any("Quelle fehlt" in m for m in meldungen))

    def test_verweis_meldung(self):
        pfad = self._datei("gross.bin")
        with mock.patch.object(ablage.Path, "stat") as stat:
            stat.return_value = type("S", (), {"st_size": ablage.MAX_BYTES + 1})()
            stand, meldungen = ablage.aufnehmen([], str(pfad), JETZT)
        self.assertTrue(stand[0].gross)
        self.assertTrue(any("nur als Verweis" in m for m in meldungen))


class BearbeitenTest(unittest.TestCase):
    def setUp(self):
        self.eins = ablage.eintrag_fuer("eins", JETZT)
        self.zwei = ablage.eintrag_fuer("zwei", JETZT)

    def test_entfernen(self):
        rest, meldung = ablage.entfernen([self.eins, self.zwei], self.eins.kennung)
        self.assertEqual(rest, [self.zwei])
        self.assertIn("bleibt", meldung)

    def test_entfernen_unbekannt(self):
        rest, meldung = ablage.entfernen([self.eins], "gibt-es-nicht")
        self.assertEqual(rest, [self.eins])
        self.assertIn("nicht in der Ablage", meldung)

    def test_leeren(self):
        rest, meldung = ablage.leeren([self.eins, self.zwei])
        self.assertEqual(rest, [])
        self.assertIn("2 Eintraege", meldung)

    def test_leeren_ist_schon_leer(self):
        rest, meldung = ablage.leeren([])
        self.assertEqual(rest, [])
        self.assertIn("schon leer", meldung)


class VorschauTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_text_vorschau(self):
        eintrag = ablage.eintrag_fuer("Ein Satz mit Inhalt.", JETZT)
        text = "\n".join(ablage.vorschau(eintrag))
        self.assertIn("Text", text)
        self.assertIn("Ein Satz", text)

    def test_fehlende_quelle_wird_klar(self):
        eintrag = ablage.eintrag_fuer(str(self.basis / "weg.txt"), JETZT)
        text = "\n".join(ablage.vorschau(eintrag))
        self.assertIn("Quelle fehlt", text)
        self.assertIn("entfernst", text)

    def test_verweis_vorschau(self):
        eintrag = ablage.Eintrag("datei:/x/gross.iso", "gross.iso", ablage.ART_VERWEIS,
                                 "", ablage.MAX_BYTES + 1, gross=True)
        text = "\n".join(ablage.vorschau(eintrag))
        self.assertIn("ueber 100 MB", text)

    def test_bild_vorschau(self):
        pfad = self.basis / "bild.jpg"
        pfad.write_bytes(b"x")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        text = "\n".join(ablage.vorschau(eintrag))
        self.assertIn("Bild", text)
        self.assertEqual(ablage.bild_pfad(eintrag), str(pfad.resolve()))

    def test_kein_bild_pfad_fuer_text(self):
        self.assertEqual(ablage.bild_pfad(ablage.eintrag_fuer("nur Text", JETZT)), "")

    def test_frisch_markiert_und_entmarkiert(self):
        pfad = self.basis / "da.txt"
        pfad.write_text("da", encoding="utf-8")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        self.assertFalse(ablage.frisch(eintrag).fehlt)
        pfad.unlink()
        self.assertTrue(ablage.frisch(eintrag).fehlt)
        pfad.write_text("wieder da", encoding="utf-8")
        self.assertFalse(ablage.frisch(ablage.frisch(eintrag)).fehlt)

    def test_frisch_ohne_pfad(self):
        eintrag = ablage.eintrag_fuer("nur Text", JETZT)
        self.assertIs(ablage.frisch(eintrag), eintrag)

    def test_kopieren(self):
        self.assertEqual(ablage.kopieren(ablage.eintrag_fuer("Inhalt", JETZT)), "Inhalt")
        datei = self.basis / "a.txt"
        datei.write_text("x", encoding="utf-8")
        self.assertEqual(ablage.kopieren(ablage.eintrag_fuer(str(datei), JETZT)),
                         str(datei.resolve()))


class AktionenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_oeffnen(self):
        pfad = self.basis / "a.txt"
        pfad.write_text("x", encoding="utf-8")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        aufrufe = []

        def run(cmd):
            aufrufe.append(cmd)
            return 0, ""

        ok, meldung = ablage.oeffnen(eintrag, run)
        self.assertTrue(ok)
        self.assertEqual(aufrufe[0][0], "xdg-open")
        self.assertIn("geoeffnet", meldung)

    def test_oeffnen_fehler(self):
        pfad = self.basis / "a.txt"
        pfad.write_text("x", encoding="utf-8")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        ok, meldung = ablage.oeffnen(eintrag, lambda cmd: (127, ""))
        self.assertFalse(ok)
        self.assertIn("127", meldung)

    def test_oeffnen_fehlende_quelle(self):
        eintrag = ablage.eintrag_fuer(str(self.basis / "weg.txt"), JETZT)
        ok, meldung = ablage.oeffnen(eintrag, lambda cmd: (0, ""))
        self.assertFalse(ok)
        self.assertIn("Quelle fehlt", meldung)

    def test_oeffnen_text(self):
        ok, meldung = ablage.oeffnen(ablage.eintrag_fuer("nur Text", JETZT))
        self.assertFalse(ok)
        self.assertIn("Text", meldung)

    def test_zeigen(self):
        ordner = self.basis / "unter"
        ordner.mkdir()
        pfad = ordner / "a.txt"
        pfad.write_text("x", encoding="utf-8")
        eintrag = ablage.eintrag_fuer(str(pfad), JETZT)
        aufrufe = []

        def run(cmd):
            aufrufe.append(cmd)
            return 0, ""

        ok, _ = ablage.im_dateimanager(eintrag, run)
        self.assertTrue(ok)
        self.assertEqual(aufrufe[0][0], "thunar")
        self.assertEqual(aufrufe[0][1], str(ordner.resolve()))

    def test_zeigen_ohne_pfad_und_fehler(self):
        self.assertFalse(ablage.im_dateimanager(ablage.eintrag_fuer("Text", JETZT))[0])
        eintrag = ablage.eintrag_fuer(str(self.basis / "weg.txt"), JETZT)
        self.assertFalse(ablage.im_dateimanager(eintrag, lambda cmd: (0, ""))[0])
        datei = self.basis / "da.txt"
        datei.write_text("x", encoding="utf-8")
        ok, meldung = ablage.im_dateimanager(
            ablage.eintrag_fuer(str(datei), JETZT), lambda cmd: (1, "")
        )
        self.assertFalse(ok)
        self.assertIn("thunar", meldung)


class UebergabeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_text_enthaelt_frage_und_kontext(self):
        eintraege = [ablage.eintrag_fuer("Das ist der Zettel.", JETZT)]
        datei = self.basis / "notiz.txt"
        datei.write_text("Inhalt der Datei", encoding="utf-8")
        eintraege.append(ablage.eintrag_fuer(str(datei), JETZT))
        text = ablage.eve_text(eintraege, "Was steht hier?")
        self.assertIn("Was steht hier?", text)
        self.assertIn("Das ist der Zettel.", text)
        self.assertIn("Inhalt der Datei", text)
        self.assertIn("Kontext aus der Ablage", text)

    def test_text_ohne_frage_und_leer(self):
        text = ablage.eve_text([], "")
        self.assertIn("Fasse sie kurz zusammen", text)
        self.assertNotIn("Kontext aus der Ablage", text)

    def test_text_nutzt_die_bestehende_schnittstelle(self):
        with mock.patch("lucavis_core.eve.kontext_text", return_value="KONTEXT") as kontext:
            text = ablage.eve_text([ablage.eintrag_fuer("x", JETZT)], "Frage")
        self.assertTrue(kontext.called)
        self.assertIn("KONTEXT", text)

    def test_text_ist_begrenzt(self):
        eintrag = ablage.eintrag_fuer("x" * 20000, JETZT)
        self.assertLessEqual(len(ablage.eve_text([eintrag], "f" * 9000)), eve.MAX_FRAGE)

    def test_grosse_und_fehlende_dateien_gehen_nicht_als_kontext(self):
        gross = ablage.Eintrag("datei:/x/gross.iso", "gross.iso", ablage.ART_VERWEIS,
                               "/x/gross.iso", ablage.MAX_BYTES + 1, gross=True)
        fehlt = ablage.Eintrag("datei:/x/weg", "weg", ablage.ART_DATEI, "/x/weg", fehlt=True)
        self.assertTrue(gross.gross and fehlt.fehlt)
        with mock.patch("lucavis_core.eve.kontext_text", return_value="") as kontext:
            ablage.eve_text([gross, fehlt], "Frage")
        self.assertEqual(kontext.call_args[0][1], [])

    def test_uebergabe_schreibt_und_startet_eve(self):
        geschrieben = []
        gestartet = []
        eintraege = [ablage.eintrag_fuer("Hallo", JETZT), ablage.eintrag_fuer("Welt", JETZT)]
        ok, meldung = ablage.uebergabe(
            eintraege, "Frage", "arbeit",
            schreiben=geschrieben.append,
            starten=gestartet.append,
        )
        self.assertTrue(ok)
        self.assertIn("2 Eintraege", meldung)
        self.assertIn("Frage", geschrieben[0])
        self.assertEqual(gestartet[0], ["lucavis-eve", "--toggle"])

    def test_uebergabe_ein_eintrag(self):
        ok, meldung = ablage.uebergabe(
            [ablage.eintrag_fuer("Hallo", JETZT)], "Frage",
            schreiben=lambda t: None, starten=lambda c: None,
        )
        self.assertTrue(ok)
        self.assertIn("1 Eintrag", meldung)

    def test_uebergabe_leer(self):
        ok, meldung = ablage.uebergabe([], "Frage")
        self.assertFalse(ok)
        self.assertIn("Keine Eintraege", meldung)

    def test_uebergabe_im_feierabend_gesperrt(self):
        ok, meldung = ablage.uebergabe(
            [ablage.eintrag_fuer("x", JETZT)], "", "feierabend",
            schreiben=lambda t: self.fail("darf nicht schreiben"),
            starten=lambda c: self.fail("darf nicht starten"),
        )
        self.assertFalse(ok)
        self.assertIn("Arbeitsplatz", meldung)

    def test_uebergabe_schreibfehler(self):
        def kaputt(text):
            raise OSError("voll")

        ok, meldung = ablage.uebergabe(
            [ablage.eintrag_fuer("x", JETZT)], "", "arbeit", schreiben=kaputt,
            starten=lambda c: None,
        )
        self.assertFalse(ok)
        self.assertIn("nicht schreibbar", meldung)

    def test_uebergabe_startfehler(self):
        def kaputt(cmd):
            raise OSError("fehlt")

        ok, meldung = ablage.uebergabe(
            [ablage.eintrag_fuer("x", JETZT)], "", "arbeit",
            schreiben=lambda t: None, starten=kaputt,
        )
        self.assertFalse(ok)
        self.assertIn("startet nicht", meldung)


class AnzeigeTest(unittest.TestCase):
    def test_zeilen_mit_marken(self):
        eintraege = [
            ablage.Eintrag("datei:/x/weg", "weg.txt", ablage.ART_DATEI, "", fehlt=True),
            ablage.Eintrag("datei:/x/gross.iso", "gross.iso", ablage.ART_VERWEIS,
                           "", 200, gross=True),
            ablage.eintrag_fuer("Text", JETZT),
        ]
        text = "\n".join(ablage.zeilen(eintraege))
        self.assertIn("Quelle fehlt", text)
        self.assertIn("nur Verweis", text)
        self.assertIn("Text", text)

    def test_zeilen_leer(self):
        self.assertIn("nicht gespeichert", "\n".join(ablage.zeilen([])))

    def test_json(self):
        daten = json.loads(ablage.als_json([ablage.eintrag_fuer("Hallo", JETZT)]))
        self.assertEqual(daten["anzahl"], 1)
        self.assertEqual(daten["max"], 20)
        self.assertFalse(daten["gespeichert"])
        self.assertEqual(daten["eintraege"][0]["art"], "text")

    def test_json_leer(self):
        daten = json.loads(ablage.als_json([]))
        self.assertEqual(daten["eintraege"], [])
        self.assertIn("nicht gespeichert", daten["hinweis"])


class ProfilTest(unittest.TestCase):
    def test_arbeit_erlaubt(self):
        self.assertTrue(ablage.profil_erlaubt("arbeit")[0])

    def test_feierabend_gesperrt(self):
        erlaubt, hinweis = ablage.profil_erlaubt("feierabend")
        self.assertFalse(erlaubt)
        self.assertIn("Arbeitsplatz", hinweis)

    def test_unbekannt_ist_feierabend(self):
        self.assertFalse(ablage.profil_erlaubt("irgendwas")[0])


class AnfrageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_anfrage_hin_und_zurueck(self):
        pfad = self.basis / "anfrage"
        ablage.anfrage_schreiben("hallo", pfad)
        self.assertEqual(ablage.anfrage_nehmen(pfad), "hallo")
        self.assertEqual(ablage.anfrage_nehmen(pfad), "")

    def test_befehl_bauen_und_lesen(self):
        roh = ablage.befehl_bauen("entfernen", kennung="abc")
        self.assertEqual(ablage.befehl_lesen(roh)["befehl"], "entfernen")
        self.assertEqual(ablage.befehl_lesen(roh)["kennung"], "abc")
        self.assertEqual(ablage.befehl_lesen("kein json"), {})
        self.assertEqual(ablage.befehl_lesen(None), {})

    def test_spiegel_hin_und_zurueck(self):
        pfad = self.basis / "spiegel.json"
        eintraege = [ablage.eintrag_fuer("Hallo", JETZT)]
        ablage.spiegel_schreiben(eintraege, pfad)
        self.assertEqual(ablage.spiegel_nehmen(pfad), eintraege)
        ablage.spiegel_entfernen(pfad)
        self.assertEqual(ablage.spiegel_nehmen(pfad), [])

    def test_spiegel_kaputt(self):
        pfad = self.basis / "spiegel.json"
        pfad.write_text("{nein", encoding="utf-8")
        self.assertEqual(ablage.spiegel_nehmen(pfad), [])
        pfad.write_text('{"a": 1}', encoding="utf-8")
        self.assertEqual(ablage.spiegel_nehmen(pfad), [])

    def test_fenster_laeuft(self):
        import fcntl

        sperre = self.basis / "ablage.lock"
        self.assertFalse(ablage.fenster_laeuft(sperre))
        with sperre.open("a+b") as datei:
            self.assertFalse(ablage.fenster_laeuft(sperre))
            fcntl.flock(datei.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertTrue(ablage.fenster_laeuft(sperre))
            fcntl.flock(datei.fileno(), fcntl.LOCK_UN)
        self.assertFalse(ablage.fenster_laeuft(sperre))

    def test_pfade_aus_der_umgebung(self):
        werte = {"HOME": str(self.basis)}
        self.assertEqual(ablage.spiegel_pfad(werte), self.basis / ablage.SPIEGEL_RELPATH)
        self.assertEqual(ablage.anfrage_pfad(werte),
                         self.basis / ".local/state/lucavis" / ablage.ANFRAGE_NAME)


class KuerzelTest(unittest.TestCase):
    def test_setzen_und_lesen(self):
        aufrufe = []

        def run(cmd):
            aufrufe.append(cmd)
            return 0, ""

        ok, meldung = ablage.kurzbefehl_setzen(run)
        self.assertTrue(ok)
        self.assertIn("Ctrl+Alt+D", meldung)
        self.assertEqual(aufrufe[0][0], "xfconf-query")
        self.assertEqual(aufrufe[0][4], ablage.XFCONF_BEFEHL)
        self.assertIn("<Primary><Alt>d", ablage.XFCONF_BEFEHL)

    def test_setzen_gescheitert(self):
        ok, meldung = ablage.kurzbefehl_setzen(lambda cmd: (1, "nein"))
        self.assertFalse(ok)
        self.assertIn("gescheitert", meldung)

    def test_lesen(self):
        wert, fehler = ablage.kurzbefehl_lesen(lambda cmd: (0, "lucavis-ablage\n"))
        self.assertEqual(wert, "lucavis-ablage")
        self.assertEqual(fehler, "")
        wert, fehler = ablage.kurzbefehl_lesen(lambda cmd: (1, ""))
        self.assertEqual(wert, "")
        self.assertIn("nicht gesetzt", fehler)


if __name__ == "__main__":
    unittest.main()
