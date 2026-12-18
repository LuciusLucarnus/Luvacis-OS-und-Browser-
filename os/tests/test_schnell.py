"""Tests fuer die Schnell-Suche: Rechnung, Treffer, Verlauf, Tasten."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_cli import schnell as cli
from lucavis_core import schnell, suche
from lucavis_ui import schnell as fenster


def eintrag(titel, gruppe="Programme", untertitel="", befehl=(), suchtext=""):
    return suche.Eintrag(gruppe, titel, untertitel, "programm", tuple(befehl), "", suchtext)


def quellen_mit(**listen):
    return {name: (lambda liste=liste: list(liste)) for name, liste in listen.items()}


class RechnenTest(unittest.TestCase):
    def test_einfache_aufgaben(self):
        self.assertEqual(schnell.rechne("12*8"), 96)
        self.assertEqual(schnell.rechne("3+4"), 7)
        self.assertEqual(schnell.rechne("10-2.5"), 7.5)
        self.assertEqual(schnell.rechne("(3+4)/2"), 3.5)
        self.assertEqual(schnell.rechne("-5 + 2"), -3)
        self.assertEqual(schnell.rechne("2*(3+4)*2"), 28)

    def test_zahl_text(self):
        self.assertEqual(schnell.zahl_text(96.0), "96")
        self.assertEqual(schnell.zahl_text(3.5), "3.5")
        self.assertEqual(schnell.zahl_text(-2.0), "-2")

    def test_ungueltig(self):
        for text in ("", "   ", "hallo", "12*", "12/0", "(3+4", "3+4)", "1e5*2", "abc*2"):
            self.assertIsNone(schnell.rechne(text), text)
        self.assertIsNone(schnell.rechne(None))
        self.assertIsNone(schnell.rechne("x" * 200))

    def test_nur_zahlen_ist_keine_rechnung(self):
        self.assertIsNone(schnell.rechne("1200"))
        self.assertIsNone(schnell.rechne("3.5"))

    def test_rechen_eintrag(self):
        e = schnell.rechen_eintrag("12 * 8")
        self.assertEqual(e.gruppe, "Rechnung")
        self.assertEqual(e.titel, "12 * 8 = 96")
        self.assertEqual(e.art, "rechnung")
        self.assertIsNone(schnell.rechen_eintrag("keine rechnung"))


class TrefferTest(unittest.TestCase):
    def test_rechnung_steht_ganz_oben(self):
        q = quellen_mit(programme=[eintrag("Rechner")])
        ergebnis = schnell.schnell_suche("12*8", q, heim="/gibt/es/nicht")
        self.assertEqual(ergebnis.treffer[0].gruppe, "Rechnung")
        self.assertIn("= 96", ergebnis.treffer[0].titel)

    def test_programm_wird_gefunden(self):
        q = quellen_mit(
            programme=[eintrag("Ruhe-Ecke", befehl=("lucavis-ruhe-ecke",)),
                       eintrag("Tagesplan", befehl=("lucavis-tagesplan",))],
            einstellungen=[],
            dateien=[],
        )
        ergebnis = schnell.schnell_suche("ruhe", q, heim="/gibt/es/nicht")
        self.assertEqual(ergebnis.treffer[0].titel, "Ruhe-Ecke")
        self.assertEqual(ergebnis.treffer[0].gruppe, "Programme")

    def test_datei_wird_gefunden(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            (heim / "Angebot Acme.txt").write_text("x", encoding="utf-8")
            q = quellen_mit(programme=[], dateien=suche.dateien(heim))
            ergebnis = schnell.schnell_suche("angebot", q, heim=heim)
            self.assertEqual([t.titel for t in ergebnis.treffer], ["Angebot Acme.txt"])
            self.assertEqual(ergebnis.treffer[0].art, "datei")
            self.assertTrue(ergebnis.treffer[0].befehl[0] == "xdg-open")

    def test_kein_treffer_bei_quatsch(self):
        q = quellen_mit(programme=[eintrag("Tagesplan")], dateien=[])
        ergebnis = schnell.schnell_suche("xyzzy", q, heim="/gibt/es/nicht")
        self.assertEqual(ergebnis.treffer, ())
        self.assertEqual(ergebnis.hinweis, schnell.KEIN_TREFFER_HINWEIS)

    def test_leeres_feld_zeigt_fuenf_programme(self):
        with tempfile.TemporaryDirectory() as tmp:
            q = quellen_mit(programme=[eintrag(f"Programm {n}") for n in range(9)])
            ergebnis = schnell.schnell_suche("   ", q, heim=tmp)
            self.assertEqual(len(ergebnis.treffer), 5)
            self.assertTrue(all(t.gruppe == "Zuletzt" for t in ergebnis.treffer))
            self.assertEqual(ergebnis.hinweis, schnell.LEER_HINWEIS)

    def test_verlauf_steht_vorn(self):
        with tempfile.TemporaryDirectory() as tmp:
            schnell.verlauf_merken("Tagesplan", tmp)
            liste = [e.titel for e in schnell.letzte_programme(heim=tmp)]
            self.assertEqual(liste[0], "Tagesplan")
            self.assertEqual(len(liste), 5)


class DokumenteTest(unittest.TestCase):
    def _xbel(self, heim: Path, *pfade: Path) -> None:
        ziel = heim / ".local" / "share" / "recently-used.xbel"
        ziel.parent.mkdir(parents=True, exist_ok=True)
        teile = ['<?xml version="1.0" encoding="UTF-8"?>', '<xbel version="1.0">']
        for nummer, pfad in enumerate(pfade):
            teile.append(
                f'<bookmark href="file://{pfad}" added="2026-12-0{nummer + 1}T10:00:00Z" '
                f'modified="2026-12-0{nummer + 1}T10:00:00Z" visited="2026-12-0{nummer + 1}T10:00:00Z"/>'
            )
        teile.append("</xbel>")
        ziel.write_text("\n".join(teile), encoding="utf-8")

    def test_nur_vorhandene_dateien(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            da = heim / "Da.txt"
            da.write_text("x", encoding="utf-8")
            weg = heim / "Weg.txt"
            self._xbel(heim, weg, da)
            eintraege = schnell.letzte_dokumente(heim)
            self.assertEqual([e.titel for e in eintraege], ["Da.txt"])
            self.assertEqual(eintraege[0].gruppe, "Zuletzt geoeffnet")
            self.assertEqual(eintraege[0].befehl, ("xdg-open", str(da)))

    def test_ohne_xbel_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(schnell.letzte_dokumente(tmp), [])

    def test_kaputte_xbel_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            ziel = heim / ".local" / "share" / "recently-used.xbel"
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text("<xbel><bookmark", encoding="utf-8")
            self.assertEqual(schnell.letzte_dokumente(heim), [])

    def test_dokument_erscheint_bei_treffer(self):
        with tempfile.TemporaryDirectory() as tmp:
            heim = Path(tmp)
            datei = heim / "Rechnung Dezember.txt"
            datei.write_text("x", encoding="utf-8")
            self._xbel(heim, datei)
            q = quellen_mit(programme=[], dateien=[])
            ergebnis = schnell.schnell_suche("rechnung dezember", q, heim=heim)
            self.assertEqual(ergebnis.treffer[0].gruppe, "Zuletzt geoeffnet")


class TastenTest(unittest.TestCase):
    def test_escape_schliesst(self):
        self.assertEqual(schnell.taste_aktion("Escape"), "schliessen")
        self.assertEqual(schnell.taste_aktion("Esc"), "schliessen")

    def test_pfeile_und_enter(self):
        self.assertEqual(schnell.taste_aktion("Down"), "weiter")
        self.assertEqual(schnell.taste_aktion("KP_Down"), "weiter")
        self.assertEqual(schnell.taste_aktion("Up"), "zurueck")
        self.assertEqual(schnell.taste_aktion("Return"), "starten")
        self.assertEqual(schnell.taste_aktion("KP_Enter"), "starten")
        self.assertEqual(schnell.taste_aktion("a"), "")

    def test_fenster_titel(self):
        self.assertEqual(fenster.titel(), "Schnell-Suche 1.2")

    def test_fenster_ohne_gtk(self):
        import sys
        from unittest import mock

        with mock.patch.dict(sys.modules, {"gi": None}):
            with mock.patch("sys.stderr"):
                self.assertEqual(fenster.run(), 2)

    def test_fenster_ist_schmal_und_schliesst_mit_escape(self):
        text = Path(fenster.__file__).read_text(encoding="utf-8")
        self.assertIn("set_decorated(False)", text)
        self.assertIn("FENSTER_BREITE = 640", text)
        self.assertIn("taste_aktion", text)
        self.assertIn("fenster.destroy()", text)
        self.assertIn("Esc schliesst", text)


class StartTest(unittest.TestCase):
    def test_rechnung_startet_nichts(self):
        ergebnis = schnell.schnell_suche("2*3", quellen_mit(programme=[]), heim="/x")
        aufrufe = []
        erfolg, meldung = schnell.starte(ergebnis.treffer[0], run=aufrufe.append, heim="/tmp")
        self.assertTrue(erfolg)
        self.assertIn("= 6", meldung)
        self.assertEqual(aufrufe, [])

    def test_programm_wird_gemerkt(self):
        with tempfile.TemporaryDirectory() as tmp:
            treffer = suche.suche("tagesplan", {"programme": suche.programme}).treffer[0]
            aufrufe = []
            erfolg, _ = schnell.starte(treffer, run=aufrufe.append, heim=tmp)
            self.assertTrue(erfolg)
            self.assertEqual(aufrufe, [["lucavis-tagesplan"]])
            self.assertEqual(schnell.verlauf_lesen(tmp)[0], "Tagesplan")

    def test_ohne_treffer(self):
        erfolg, meldung = schnell.starte(None, run=lambda _b: None)
        self.assertFalse(erfolg)
        self.assertIn("Kein Treffer", meldung)


class CliTest(unittest.TestCase):
    def _lauf(self, *args):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = cli.main(list(args))
        return code, puffer.getvalue()

    def test_rechnen(self):
        code, ausgabe = self._lauf("--rechnen", "12*8")
        self.assertEqual(code, 0)
        self.assertEqual(ausgabe.strip(), "12*8 = 96")

    def test_rechnen_ungueltig(self):
        code, ausgabe = self._lauf("--rechnen", "hallo")
        self.assertEqual(code, 1)
        self.assertIn("Keine Rechnung", ausgabe)

    def test_text(self):
        code, ausgabe = self._lauf("--text", "")
        self.assertEqual(code, 0)
        self.assertIn("Zuletzt", ausgabe)

    def test_json(self):
        code, ausgabe = self._lauf("--json", "12*8")
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertEqual(daten["treffer"][0]["gruppe"], "Rechnung")

    def test_version(self):
        code, ausgabe = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn("Schnell-Suche: 1.2", ausgabe)


if __name__ == "__main__":
    unittest.main()
