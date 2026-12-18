"""Tests fuer den Zwischenablage-Verlauf, ohne GTK und ohne echtes xclip."""

from __future__ import annotations

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import zwischenablage as zw


def karte(text: str, kennung: str = "") -> zw.Eintrag:
    return zw.Eintrag(id=kennung or zw.new_id(), text=text, groesse=len(text))


def stub(ziele=("TARGETS", "UTF8_STRING", "text/plain"), text="Hallo", bild="",
         klasse="firefox", fehlt=False):
    """Ein xclip-Stub. Merkt sich, was kopiert wurde."""
    stand = {"text": text, "bild": bild, "kopiert": None}

    def run(cmd, eingabe=None):
        if fehlt:
            return 127, ""
        if "TARGETS" in cmd:
            return 0, "\n".join(ziele) + "\n"
        if "image/png" in cmd:
            return (0, bild) if bild else (1, "")
        if "xdotool" in cmd[0]:
            return (0, klasse + "\n") if klasse is not None else (1, "")
        if "-i" in cmd:
            stand["kopiert"] = eingabe
            return 0, ""
        return 0, text

    run.stand = stand  # type: ignore[attr-defined]
    return run


class AufnahmeTest(unittest.TestCase):
    def test_text_wird_gemerkt(self):
        verlauf = zw.Verlauf()
        ok, meldung = zw.aufnehmen(verlauf, stub(text="Hallo Welt"))
        self.assertTrue(ok, meldung)
        self.assertEqual(verlauf.eintraege[0].text, "Hallo Welt")
        self.assertEqual(verlauf.eintraege[0].art, zw.ART_TEXT)

    def test_gleicher_text_bleibt_einmal(self):
        verlauf = zw.Verlauf()
        zw.aufnehmen(verlauf, stub(text="gleich"))
        zw.aufnehmen(verlauf, stub(text="gleich"))
        self.assertEqual(verlauf.anzahl(), 1)

    def test_leere_zwischenablage_wird_nicht_gemerkt(self):
        verlauf = zw.Verlauf()
        ok, meldung = zw.aufnehmen(verlauf, stub(text="   \n"))
        self.assertFalse(ok)
        self.assertIn("leer", meldung)
        self.assertEqual(verlauf.anzahl(), 0)

    def test_xclip_fehlt_ist_kein_absturz(self):
        verlauf = zw.Verlauf()
        ok, _ = zw.aufnehmen(verlauf, stub(fehlt=True))
        self.assertFalse(ok)
        self.assertEqual(verlauf.anzahl(), 0)

    def test_bild_wird_als_bild_gemerkt(self):
        roh = b"\x89PNG\r\n\x1a\n" + b"x" * 32
        bild = base64.b64encode(roh).decode("ascii")
        verlauf = zw.Verlauf()
        ok, meldung = zw.aufnehmen(verlauf, stub(ziele=("TARGETS", "image/png"),
                                                text="", bild=bild))
        self.assertTrue(ok, meldung)
        eintrag = verlauf.eintraege[0]
        self.assertEqual(eintrag.art, zw.ART_BILD)
        self.assertEqual(eintrag.bild, bild)
        self.assertEqual(base64.b64decode(eintrag.bild), roh)

    def test_zu_grosses_bild_wird_abgelehnt(self):
        verlauf = zw.Verlauf()
        zu_gross = base64.b64encode(b"x" * (zw.MAX_BILD_BYTES + 10)).decode("ascii")
        ok, meldung = zw.aufnehmen(verlauf, stub(ziele=("TARGETS", "image/png"),
                                                text="", bild=zu_gross))
        self.assertFalse(ok)
        self.assertIn("gross", meldung)


class GeheimTest(unittest.TestCase):
    def test_passwort_hinweis_verhindert_das_speichern(self):
        verlauf = zw.Verlauf()
        ok, meldung = zw.aufnehmen(
            verlauf, stub(ziele=("TARGETS", "UTF8_STRING", "x-kde-passwordManagerHint"),
                          text="geheim"))
        self.assertFalse(ok)
        self.assertIn("Geheim", meldung)
        self.assertEqual(verlauf.anzahl(), 0)

    def test_ausgeschlossene_fensterklasse(self):
        for klasse in ("KeePassXC", "Bitwarden", "org.keepassxc.KeePassXC"):
            verlauf = zw.Verlauf()
            ok, _ = zw.aufnehmen(verlauf, stub(text="passwort", klasse=klasse))
            self.assertFalse(ok, klasse)
            self.assertEqual(verlauf.anzahl(), 0, klasse)

    def test_normale_fensterklasse_ist_erlaubt(self):
        verlauf = zw.Verlauf()
        ok, _ = zw.aufnehmen(verlauf, stub(text="normal", klasse="firefox"))
        self.assertTrue(ok)
        self.assertEqual(verlauf.eintraege[0].quelle, "firefox")

    def test_leere_klasse_ist_kein_ausschluss(self):
        self.assertFalse(zw.ist_ausgeschlossen(""))
        self.assertTrue(zw.ist_ausgeschlossen("KeePassXC"))
        self.assertFalse(zw.ist_ausgeschlossen("thunderbird"))


class GrenzeTest(unittest.TestCase):
    def test_hoechstens_30_eintraege(self):
        verlauf = zw.Verlauf()
        for nummer in range(45):
            verlauf.hinzufuegen(karte(f"Text {nummer}"))
        self.assertEqual(verlauf.anzahl(), zw.MAX_EINTRAEGE)
        self.assertEqual(verlauf.eintraege[0].text, "Text 44")
        self.assertNotIn("Text 0", [e.text for e in verlauf.eintraege])

    def test_pins_ueberleben_die_grenze(self):
        verlauf = zw.Verlauf()
        alt = karte("wichtig", "pin-alt")
        alt.angepinnt = True
        verlauf.hinzufuegen(alt)
        for nummer in range(40):
            verlauf.hinzufuegen(karte(f"Text {nummer}"))
        self.assertEqual(verlauf.anzahl(), zw.MAX_EINTRAEGE)
        self.assertIsNotNone(verlauf.finde("pin-alt"))
        self.assertEqual(verlauf.sortiert()[0].id, "pin-alt")

    def test_grosser_text_wird_gekuerzt(self):
        verlauf = zw.Verlauf()
        lang = "a" * (zw.MAX_TEXT + 500)
        verlauf.hinzufuegen(karte(lang))
        eintrag = verlauf.eintraege[0]
        self.assertTrue(eintrag.gekuerzt)
        self.assertEqual(len(eintrag.text), zw.MAX_TEXT)
        self.assertEqual(eintrag.groesse, len(lang))

    def test_mehr_als_30_aus_der_datei_werden_gekuerzt(self):
        roh = {"version": 1, "eintraege": [karte(f"T{n}").to_dict() for n in range(50)]}
        verlauf = zw.Verlauf.from_dict(roh)
        self.assertEqual(verlauf.anzahl(), zw.MAX_EINTRAEGE)


class FilterTest(unittest.TestCase):
    def aufbau(self):
        verlauf = zw.Verlauf()
        for text in ("Rechnung von Mai", "Einkaufsliste", "Rechnung von Juni", "Notiz"):
            verlauf.hinzufuegen(karte(text))
        return verlauf

    def test_leer_zeigt_alles(self):
        verlauf = self.aufbau()
        self.assertEqual(len(verlauf.filtern("")), 4)

    def test_tippen_filtert(self):
        verlauf = self.aufbau()
        treffer = verlauf.filtern("rechnung")
        self.assertEqual([e.text for e in treffer],
                         ["Rechnung von Juni", "Rechnung von Mai"])

    def test_mehrere_woerter(self):
        verlauf = self.aufbau()
        self.assertEqual([e.text for e in verlauf.filtern("rechnung juni")],
                         ["Rechnung von Juni"])

    def test_kein_treffer(self):
        self.assertEqual(self.aufbau().filtern("gibtsnicht"), [])

    def test_filter_ignoriert_gross_klein(self):
        self.assertEqual(len(self.aufbau().filtern("RECHNUNG")), 2)


class PinTest(unittest.TestCase):
    def test_pin_geht_nach_oben(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(karte("alt"))
        verlauf.hinzufuegen(karte("neu"))
        self.assertTrue(verlauf.pinnen(verlauf.eintraege[1].id)[0])
        self.assertEqual(verlauf.sortiert()[0].text, "alt")
        self.assertTrue(verlauf.eintraege[1].angepinnt)

    def test_pin_umschalten(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(karte("eins"))
        kennung = verlauf.eintraege[0].id
        self.assertTrue(verlauf.pinnen(kennung)[0])
        self.assertTrue(verlauf.finde(kennung).angepinnt)
        self.assertTrue(verlauf.pinnen(kennung)[0])
        self.assertFalse(verlauf.finde(kennung).angepinnt)

    def test_unbekannter_pin(self):
        ok, meldung = zw.Verlauf().pinnen("gibtsnicht")
        self.assertFalse(ok)
        self.assertIn("nicht", meldung)


class EntfernenTest(unittest.TestCase):
    def test_entfernen(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(karte("weg"))
        kennung = verlauf.eintraege[0].id
        ok, _ = verlauf.entfernen(kennung)
        self.assertTrue(ok)
        self.assertEqual(verlauf.anzahl(), 0)

    def test_entfernen_unbekannt(self):
        self.assertFalse(zw.Verlauf().entfernen("x")[0])

    def test_alles_loeschen(self):
        verlauf = zw.Verlauf()
        verlauf.hinzufuegen(karte("a"))
        verlauf.hinzufuegen(karte("b"))
        ok, meldung = verlauf.leeren()
        self.assertTrue(ok)
        self.assertIn("geloescht", meldung)
        self.assertEqual(verlauf.anzahl(), 0)

    def test_leeren_ohne_pins(self):
        verlauf = zw.Verlauf()
        pin = karte("pin", "p")
        pin.angepinnt = True
        verlauf.hinzufuegen(pin)
        verlauf.hinzufuegen(karte("normal"))
        verlauf.leeren(mit_pins=False)
        self.assertEqual([e.text for e in verlauf.eintraege], ["pin"])


class KopierenTest(unittest.TestCase):
    def test_rueckgabe_in_die_zwischenablage(self):
        run = stub()
        ok, _ = zw.text_kopieren("zurueck", run)
        self.assertTrue(ok)
        self.assertEqual(run.stand["kopiert"], "zurueck")

    def test_xclip_fehler_wird_gemeldet(self):
        ok, meldung = zw.text_kopieren("x", stub(fehlt=True))
        self.assertFalse(ok)
        self.assertIn("xclip", meldung)

    def test_leerer_eintrag_kommt_nicht_in_den_verlauf(self):
        verlauf = zw.Verlauf()
        self.assertFalse(verlauf.hinzufuegen(karte("   "))[0])


class SpeichernTest(unittest.TestCase):
    def test_neustart_mit_gespeichertem_verlauf(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "zwischenablage.json"
            verlauf = zw.Verlauf()
            pin = karte("pin", "p1")
            pin.angepinnt = True
            verlauf.hinzufuegen(pin)
            verlauf.hinzufuegen(karte("Text mit Umlaut: schön"))
            zw.speichern(verlauf, pfad)

            zweiter = zw.laden(pfad)
            self.assertEqual(zweiter.anzahl(), 2)
            self.assertEqual(zweiter.finde("p1").text, "pin")
            self.assertTrue(zweiter.finde("p1").angepinnt)
            self.assertEqual(zweiter.eintraege[0].text, "Text mit Umlaut: schön")

    def test_fehlende_datei_ist_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(zw.laden(Path(tmp) / "fehlt.json").anzahl(), 0)

    def test_kaputte_datei_ist_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "kaputt.json"
            pfad.write_text("{ kein json", encoding="utf-8")
            self.assertEqual(zw.laden(pfad).anzahl(), 0)

    def test_datei_ist_lesbar_und_ohne_zeitstempel(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "z.json"
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(karte("Text"))
            zw.speichern(verlauf, pfad)
            roh = json.loads(pfad.read_text(encoding="utf-8"))
            self.assertEqual(roh["version"], 1)
            self.assertEqual(roh["eintraege"][0]["text"], "Text")
            for schluessel in ("zeit", "datum", "timestamp", "created"):
                self.assertNotIn(schluessel, roh["eintraege"][0])

    def test_loeschen(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "z.json"
            zw.speichern(zw.Verlauf(), pfad)
            self.assertTrue(zw.loeschen(pfad))
            self.assertFalse(pfad.exists())
            self.assertFalse(zw.loeschen(pfad))

    def test_state_pfad_aus_env(self):
        self.assertEqual(zw.state_path(None, {"HOME": "/home/test"}),
                         Path("/home/test") / zw.STATE_RELPATH)
        self.assertEqual(zw.state_path(None, {zw.STATE_ENV: "/tmp/x.json"}),
                         Path("/tmp/x.json"))

    def test_bild_ueberlebt_den_neustart(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / "z.json"
            bild = base64.b64encode(b"\x89PNG-test").decode("ascii")
            verlauf = zw.Verlauf()
            verlauf.hinzufuegen(zw.Eintrag(id="b1", art=zw.ART_BILD, bild=bild, groesse=9))
            zw.speichern(verlauf, pfad)
            wieder = zw.laden(pfad)
            self.assertEqual(wieder.finde("b1").art, zw.ART_BILD)
            self.assertEqual(wieder.finde("b1").bild, bild)


class EveTest(unittest.TestCase):
    def test_frage_enthaelt_den_text(self):
        text = zw.eve_frage(karte("Was ist Lucavis?"))
        self.assertIn("Was ist Lucavis?", text)
        self.assertIn("Zwischenablage", text)

    def test_eigene_frage(self):
        text = zw.eve_frage(karte("Inhalt"), "Fasse das zusammen")
        self.assertTrue(text.startswith("Fasse das zusammen"))

    def test_an_eve_schreibt(self):
        gespeichert = {}
        ok, _ = zw.an_eve(karte("Hallo"), schreiben=lambda t: gespeichert.setdefault("t", t))
        self.assertTrue(ok)
        self.assertIn("Hallo", gespeichert["t"])

    def test_bild_geht_als_hinweis_an_eve(self):
        bild = zw.Eintrag(id="b", art=zw.ART_BILD, bild="AAAA")
        self.assertIn("Bild", zw.eve_frage(bild))


class ProfilTest(unittest.TestCase):
    def test_arbeitsplatz_erlaubt(self):
        ok, _ = zw.profil_erlaubt("arbeit")
        self.assertTrue(ok)

    def test_feierabend_gesperrt(self):
        ok, hinweis = zw.profil_erlaubt("feierabend")
        self.assertFalse(ok)
        self.assertIn("Arbeitsplatz", hinweis)

    def test_kurzbefehl(self):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append(cmd)
            return 0, ""

        ok, meldung = zw.kurzbefehl_setzen(run)
        self.assertTrue(ok)
        self.assertIn("Ctrl+Alt+V", meldung)
        self.assertIn("xfconf-query", aufrufe[0][0])
        self.assertEqual(aufrufe[0][-1], "lucavis-zwischenablage")

    def test_kurzbefehl_fehler(self):
        ok, meldung = zw.kurzbefehl_setzen(lambda cmd, eingabe=None: (1, "nein"))
        self.assertFalse(ok)
        self.assertIn("nein", meldung)


if __name__ == "__main__":
    unittest.main()
