"""Tests fuer den Bilderrahmen. Ohne Bildschirm, mit temporaeren Bildern."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import bilderrahmen

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 20
WEBP = b"RIFF\x20\x00\x00\x00WEBPVP8 " + b"\x00" * 10
KAPUTT = b"das ist kein bild" + b"\x00" * 10


class KonfigurationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_standard(self):
        cfg = bilderrahmen.Konfiguration()
        self.assertEqual(cfg.ruhe_minuten, 5)
        self.assertTrue(cfg.uhr)
        self.assertEqual(cfg.ordner, "")
        self.assertEqual(bilderrahmen.BILD_SEKUNDEN, 8)

    def test_from_dict_putzt(self):
        cfg = bilderrahmen.Konfiguration.from_dict(
            {"ordner": "  /tmp/bilder  ", "ruhe_minuten": 999, "uhr": "nein"}
        )
        self.assertEqual(cfg.ordner, "/tmp/bilder")
        self.assertEqual(cfg.ruhe_minuten, 120)
        self.assertTrue(cfg.uhr)

    def test_from_dict_muell(self):
        self.assertEqual(bilderrahmen.Konfiguration.from_dict("nein").ruhe_minuten, 5)
        cfg = bilderrahmen.Konfiguration.from_dict({"uhr": False, "ruhe_minuten": 0})
        self.assertFalse(cfg.uhr)
        self.assertEqual(cfg.ruhe_minuten, 1)

    def test_speichern_und_laden(self):
        ziel = self.basis / "bilderrahmen.json"
        cfg = bilderrahmen.Konfiguration(ordner="/tmp/fotos", ruhe_minuten=7, uhr=False)
        bilderrahmen.save(cfg, ziel)
        self.assertEqual(bilderrahmen.load(ziel), cfg)

    def test_kaputte_datei(self):
        ziel = self.basis / "bilderrahmen.json"
        ziel.write_text("{nein", encoding="utf-8")
        self.assertEqual(bilderrahmen.load(ziel), bilderrahmen.Konfiguration())

    def test_pfad_aus_der_umgebung(self):
        werte = {"HOME": str(self.basis)}
        self.assertEqual(bilderrahmen.config_path(env=werte),
                         self.basis / bilderrahmen.KONFIG_RELPATH)

    def test_ordner_setzen(self):
        ordner = self.basis / "fotos"
        ordner.mkdir()
        cfg, text = bilderrahmen.ordner_setzen(bilderrahmen.Konfiguration(), str(ordner))
        self.assertEqual(cfg.ordner, str(ordner))
        self.assertIn("Bildordner", text)

    def test_ordner_fehlt(self):
        cfg, text = bilderrahmen.ordner_setzen(
            bilderrahmen.Konfiguration(), str(self.basis / "weg")
        )
        self.assertEqual(cfg.ordner, "")
        self.assertIn("Kein Ordner", text)

    def test_ordner_leeren(self):
        cfg = bilderrahmen.Konfiguration(ordner="/tmp/fotos")
        neu, text = bilderrahmen.ordner_setzen(cfg, "")
        self.assertEqual(neu.ordner, "")
        self.assertIn("geleert", text)

    def test_ruhe_setzen(self):
        cfg, text = bilderrahmen.ruhe_setzen(bilderrahmen.Konfiguration(), "12")
        self.assertEqual(cfg.ruhe_minuten, 12)
        self.assertIn("12 Minuten", text)
        self.assertEqual(bilderrahmen.ruhe_setzen(cfg, 0)[0].ruhe_minuten, 1)
        self.assertEqual(bilderrahmen.ruhe_setzen(cfg, 999)[0].ruhe_minuten, 120)
        self.assertEqual(bilderrahmen.ruhe_setzen(cfg, "viel")[1],
                         "Die Ruhezeit muss eine Zahl in Minuten sein.")

    def test_uhr_setzen(self):
        cfg, text = bilderrahmen.uhr_setzen(bilderrahmen.Konfiguration(), "aus")
        self.assertFalse(cfg.uhr)
        self.assertIn("aus", text)
        self.assertTrue(bilderrahmen.uhr_setzen(cfg, "an")[0].uhr)
        self.assertTrue(bilderrahmen.uhr_setzen(cfg, "ja")[0].uhr)
        self.assertFalse(bilderrahmen.uhr_setzen(cfg, "0")[0].uhr)
        self.assertEqual(bilderrahmen.uhr_setzen(cfg, "vielleicht")[1],
                         "Die Uhr kennt nur an oder aus.")


class BildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def _schreiben(self, name: str, inhalt: bytes) -> Path:
        pfad = self.basis / name
        pfad.write_bytes(inhalt)
        return pfad

    def test_echte_formate(self):
        for name, inhalt in (("a.png", PNG), ("b.jpg", JPG), ("c.webp", WEBP)):
            self.assertTrue(bilderrahmen.ist_bild(self._schreiben(name, inhalt)), name)

    def test_kaputte_datei(self):
        self.assertFalse(bilderrahmen.ist_bild(self._schreiben("kaputt.png", KAPUTT)))

    def test_falsche_endung(self):
        self.assertFalse(bilderrahmen.ist_bild(self._schreiben("a.png.txt", PNG)))
        self.assertFalse(bilderrahmen.ist_bild(self._schreiben("a.gif", PNG)))

    def test_fehlende_datei(self):
        self.assertFalse(bilderrahmen.ist_bild(self.basis / "weg.png"))

    def test_bilder_findet_und_sortiert(self):
        self._schreiben("b.png", PNG)
        self._schreiben("A.jpg", JPG)
        self._schreiben("c.webp", WEBP)
        self._schreiben("kaputt.png", KAPUTT)
        self._schreiben("notiz.txt", b"text")
        (self.basis / "unterordner").mkdir()
        self._schreiben("unterordner/d.png", PNG)
        gefunden = [p.name for p in bilderrahmen.bilder(self.basis)]
        self.assertEqual(gefunden, ["A.jpg", "b.png", "c.webp"])

    def test_bilder_ohne_ordner(self):
        self.assertEqual(bilderrahmen.bilder(""), [])
        self.assertEqual(bilderrahmen.bilder(self.basis / "weg"), [])

    def test_fehlende_zaehlt_kaputte(self):
        self._schreiben("a.png", PNG)
        self._schreiben("kaputt.png", KAPUTT)
        self._schreiben("halb.jpg", b"\xff\xd8")
        self.assertEqual(bilderrahmen.fehlende(self.basis), 2)
        self.assertEqual(bilderrahmen.fehlende(self.basis / "weg"), 0)

    def test_naechstes_bild_ohne_doppel(self):
        liste = ["a", "b", "c"]
        ergebnis = bilderrahmen.reihenfolge(liste, 30, zufall=lambda k: k[0])
        self.assertEqual(len(ergebnis), 30)
        for links, rechts in zip(ergebnis, ergebnis[1:]):
            self.assertNotEqual(links, rechts)

    def test_naechstes_bild_einzeln(self):
        self.assertEqual(bilderrahmen.naechstes_bild(["nur"], "nur"), "nur")

    def test_naechstes_bild_leer(self):
        self.assertIsNone(bilderrahmen.naechstes_bild([], None))

    def test_zufall_waehlt_aus_den_kandidaten(self):
        gesehen = []

        def waehlen(kandidaten):
            gesehen.append(list(kandidaten))
            return kandidaten[-1]

        self.assertEqual(bilderrahmen.naechstes_bild(["a", "b"], "a", waehlen), "b")
        self.assertEqual(gesehen[0], ["b"])


class RuheTest(unittest.TestCase):
    def test_idle_lesen(self):
        self.assertEqual(bilderrahmen.idle_sekunden(lambda cmd: (0, "305000\n")), 305)

    def test_idle_unlesbar(self):
        self.assertIsNone(bilderrahmen.idle_sekunden(lambda cmd: (0, "")))
        self.assertIsNone(bilderrahmen.idle_sekunden(lambda cmd: (127, "")))
        self.assertIsNone(bilderrahmen.idle_sekunden(lambda cmd: (0, "viel")))

    def test_ruhe_erreicht(self):
        self.assertFalse(bilderrahmen.ruhe_erreicht(299, 5))
        self.assertTrue(bilderrahmen.ruhe_erreicht(300, 5))
        self.assertFalse(bilderrahmen.ruhe_erreicht(None, 5))
        self.assertFalse(bilderrahmen.ruhe_erreicht("300", 5))
        self.assertTrue(bilderrahmen.ruhe_erreicht(60, 1))


class VollbildTest(unittest.TestCase):
    def test_vollbild_erkannt(self):
        def run(cmd):
            if cmd[0] == "wmctrl":
                return 0, "0x01 0 host Dateien\n0x02 0 host Film\n"
            if cmd[:3] == ["xprop", "-id", "0x02"]:
                return 0, "_NET_WM_STATE(ATOM) = _NET_WM_STATE_FULLSCREEN\n"
            return 0, "_NET_WM_STATE(ATOM) = \n"

        self.assertTrue(bilderrahmen.vollbild_aktiv(run))

    def test_kein_vollbild(self):
        def run(cmd):
            if cmd[0] == "wmctrl":
                return 0, "0x01 0 host Dateien\n"
            return 0, "_NET_WM_STATE(ATOM) = _NET_WM_STATE_MAXIMIZED_HORZ\n"

        self.assertFalse(bilderrahmen.vollbild_aktiv(run))

    def test_wmctrl_fehlt(self):
        self.assertFalse(bilderrahmen.vollbild_aktiv(lambda cmd: (127, "")))

    def test_leere_liste(self):
        self.assertFalse(bilderrahmen.vollbild_aktiv(lambda cmd: (0, "")))


class StartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)
        self.ordner = self.basis / "fotos"
        self.ordner.mkdir()
        (self.ordner / "a.png").write_bytes(PNG)
        self.cfg = bilderrahmen.Konfiguration(ordner=str(self.ordner))

    def test_start_im_arbeitsplatz_gesperrt(self):
        erlaubt, hinweis = bilderrahmen.start_erlaubt(self.cfg, "arbeit")
        self.assertFalse(erlaubt)
        self.assertIn("Feierabend", hinweis)

    def test_start_im_feierabend(self):
        erlaubt, hinweis = bilderrahmen.start_erlaubt(self.cfg, "feierabend")
        self.assertTrue(erlaubt, hinweis)

    def test_fokus_sperrt(self):
        erlaubt, hinweis = bilderrahmen.start_erlaubt(
            self.cfg, "feierabend", fokus=True
        )
        self.assertFalse(erlaubt)
        self.assertIn("Fokus", hinweis)

    def test_vollbild_sperrt(self):
        erlaubt, hinweis = bilderrahmen.start_erlaubt(
            self.cfg, "feierabend", vollbild=True
        )
        self.assertFalse(erlaubt)
        self.assertIn("Vollbild", hinweis)

    def test_klangraum_stoert_nicht(self):
        erlaubt, _ = bilderrahmen.start_erlaubt(
            self.cfg, "feierabend", klangraum=True
        )
        self.assertTrue(erlaubt)

    def test_ohne_ordner(self):
        erlaubt, hinweis = bilderrahmen.start_erlaubt(
            bilderrahmen.Konfiguration(), "feierabend"
        )
        self.assertFalse(erlaubt)
        self.assertIn("Kein Bildordner", hinweis)

    def test_leerer_ordner(self):
        leer = self.basis / "leer"
        leer.mkdir()
        erlaubt, hinweis = bilderrahmen.start_erlaubt(
            bilderrahmen.Konfiguration(ordner=str(leer)), "feierabend"
        )
        self.assertFalse(erlaubt)
        self.assertIn("Keine Bilder", hinweis)

    def test_fokus_aktiv_liest_den_stand(self):
        with mock.patch("lucavis_core.fokus.laeuft", return_value=True):
            self.assertTrue(bilderrahmen.fokus_aktiv())


class HinweisTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def test_ohne_ordner(self):
        text = "\n".join(bilderrahmen.hinweis(bilderrahmen.Konfiguration()))
        self.assertIn("kein Bildordner", text)
        self.assertIn("--ordner", text)

    def test_ordner_fehlt(self):
        cfg = bilderrahmen.Konfiguration(ordner=str(self.basis / "weg"))
        text = "\n".join(bilderrahmen.hinweis(cfg))
        self.assertIn("Ordner fehlt", text)

    def test_leerer_ordner(self):
        cfg = bilderrahmen.Konfiguration(ordner=str(self.basis))
        text = "\n".join(bilderrahmen.hinweis(cfg))
        self.assertIn("Keine Bilder", text)
        self.assertIn("nichts", text.lower())
        self.assertIn("ruhig", text)

    def test_mit_bildern(self):
        (self.basis / "a.png").write_bytes(PNG)
        (self.basis / "kaputt.png").write_bytes(KAPUTT)
        text = "\n".join(bilderrahmen.hinweis(
            bilderrahmen.Konfiguration(ordner=str(self.basis))
        ))
        self.assertIn("1 Bilder", text)
        self.assertIn("uebersprungen", text)

    def test_uhr(self):
        self.assertEqual(bilderrahmen.uhr_text(1765000000.0)[:2].isdigit(), True)
        self.assertEqual(len(bilderrahmen.uhr_text(1765000000.0)), 5)
        self.assertEqual(bilderrahmen.uhr_text("nein"), "")

    def test_status_und_json(self):
        cfg = bilderrahmen.Konfiguration(ordner=str(self.basis), ruhe_minuten=9, uhr=False)
        text = "\n".join(bilderrahmen.status_text(cfg))
        self.assertIn("Ruhezeit: 9 Minuten", text)
        self.assertIn("Uhr: aus", text)
        daten = json.loads(bilderrahmen.als_json(cfg))
        self.assertEqual(daten["ruhe_minuten"], 9)
        self.assertEqual(daten["bild_sekunden"], 8)
        self.assertIn(".webp", daten["formate"])
        self.assertFalse(daten["uhr"])

    def test_profil(self):
        self.assertTrue(bilderrahmen.profil_erlaubt("feierabend")[0])
        self.assertFalse(bilderrahmen.profil_erlaubt("arbeit")[0])
        self.assertFalse(bilderrahmen.profil_erlaubt("irgendwas")[0])


if __name__ == "__main__":
    unittest.main()
