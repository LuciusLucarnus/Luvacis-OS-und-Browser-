"""Tests fuer die Medien-Ecke: Liste, Zufall, Wiederholen, Dauer, Position."""

import json
import random
import struct
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import medien, ruhe_audio

JETZT = 1_700_000_000.0


def titel(name: str, art: str = "musik") -> medien.Titel:
    return medien.Titel(pfad=Path("/tmp") / f"{name}.mp3", name=name, art=art)


class SammelnTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.basis = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _datei(self, pfad: Path, inhalt: bytes = b"x") -> Path:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(inhalt)
        return pfad

    def test_datei_und_ordner(self):
        self._datei(self.basis / "Musik/b.mp3")
        self._datei(self.basis / "Musik/a.flac")
        self._datei(self.basis / "Musik/tief/c.ogg")
        self._datei(self.basis / "Video/film.mkv")
        self._datei(self.basis / "notizen.txt")
        gefunden = medien.sammeln([self.basis])
        namen = [eintrag.name for eintrag in gefunden]
        self.assertEqual(namen, ["a", "b", "c", "film"])
        arten = {eintrag.name: eintrag.art for eintrag in gefunden}
        self.assertEqual(arten["film"], "video")
        self.assertEqual(arten["a"], "musik")

    def test_doppelte_zaehlen_einmal(self):
        datei = self._datei(self.basis / "a.mp3")
        gefunden = medien.sammeln([self.basis, datei, str(datei)])
        self.assertEqual(len(gefunden), 1)

    def test_unbekannte_datei(self):
        self._datei(self.basis / "a.txt")
        self.assertEqual(medien.sammeln([self.basis]), [])

    def test_fehlender_pfad(self):
        self.assertEqual(medien.sammeln([self.basis / "gibtsnicht"]), [])

    def test_maximum(self):
        for nummer in range(5):
            self._datei(self.basis / f"t{nummer}.mp3")
        self.assertEqual(len(medien.sammeln([self.basis], max_dateien=2)), 2)

    def test_name_wird_gelesen(self):
        datei = self._datei(self.basis / "Mein_langes.Lied.mp3")
        self.assertEqual(medien.titel_name(datei), "Mein langes Lied")


class DauerFormatTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(medien.format_dauer(None), "--:--")
        self.assertEqual(medien.format_dauer(0), "00:00")
        self.assertEqual(medien.format_dauer(65.4), "01:05")
        self.assertEqual(medien.format_dauer(3725), "1:02:05")

    def test_wav(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = ruhe_audio.write_wav(Path(ordner) / "test.wav", "regen", seconds=2)
            wert = medien.dauer(pfad)
        self.assertIsNotNone(wert)
        self.assertAlmostEqual(wert, 2.0, places=2)

    def test_flac(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.flac"
            rate = 44100
            abtastungen = rate * 3
            block = bytearray(34)
            wert = (rate << 44) | (1 << 41) | (15 << 36) | abtastungen
            block[10:18] = wert.to_bytes(8, "big")
            pfad.write_bytes(b"fLaC" + bytes([0x80]) + len(block).to_bytes(3, "big") + bytes(block))
            self.assertAlmostEqual(medien.dauer(pfad), 3.0, places=3)

    def test_flac_kaputt(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.flac"
            pfad.write_bytes(b"fLaC kaputt")
            self.assertIsNone(medien.dauer(pfad))

    def test_mp3(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.mp3"
            kopf = bytes([0xFF, 0xFB, 0x90, 0x00])
            rahmen = kopf + b"\x00" * 413
            pfad.write_bytes(rahmen * 10)
            wert = medien.dauer(pfad)
        self.assertIsNotNone(wert)
        self.assertAlmostEqual(wert, 10 * 1152 / 44100, places=3)

    def test_mp3_mit_id3(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.mp3"
            id3 = b"ID3\x03\x00\x00" + bytes([0, 0, 0, 12]) + b"\x00" * 12
            kopf = bytes([0xFF, 0xFB, 0x90, 0x00])
            pfad.write_bytes(id3 + (kopf + b"\x00" * 413) * 4)
            self.assertAlmostEqual(medien.dauer(pfad), 4 * 1152 / 44100, places=3)

    def test_mp3_ohne_rahmen(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.mp3"
            pfad.write_bytes(b"das ist keine mp3")
            self.assertIsNone(medien.dauer(pfad))

    def test_unbekannte_endung(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "test.mp4"
            pfad.write_bytes(b"x")
            self.assertIsNone(medien.dauer(pfad))

    def test_kaputter_mp3_kopf(self):
        self.assertIsNone(medien._mp3_kopf(b"\x00\x00\x00\x00", 0))
        self.assertIsNone(medien._mp3_kopf(b"\xff\xff\xff\x00", 0))
        self.assertIsNone(medien._mp3_kopf(b"\xff\xe0\x90\x00", 0))
        self.assertIsNone(medien._mp3_kopf(b"\xff", 0))


class ListeTest(unittest.TestCase):
    def setUp(self):
        self.liste = medien.liste_aus([titel("A"), titel("B"), titel("C")])

    def test_start(self):
        self.assertEqual(medien.aktuell(self.liste).name, "A")
        self.assertEqual(len(self.liste.titel), 3)

    def test_weiter(self):
        neu, meldung, spielt = medien.weiter(self.liste)
        self.assertTrue(spielt)
        self.assertEqual(neu.index, 1)
        self.assertIn("B", meldung)

    def test_ende_ohne_wiederholen(self):
        liste = medien.set_index(self.liste, 2)
        neu, meldung, spielt = medien.weiter(liste)
        self.assertFalse(spielt)
        self.assertEqual(neu.index, 2)
        self.assertIn("Ende", meldung)

    def test_wiederholen_alle(self):
        liste, _ = medien.set_wiederholen(self.liste, "alle")
        liste = medien.set_index(liste, 2)
        neu, _, spielt = medien.weiter(liste)
        self.assertTrue(spielt)
        self.assertEqual(neu.index, 0)

    def test_wiederholen_eins(self):
        liste, _ = medien.set_wiederholen(self.liste, "eins")
        neu, meldung, spielt = medien.weiter(liste)
        self.assertTrue(spielt)
        self.assertEqual(neu.index, 0)
        self.assertIn("wiederholt", meldung)

    def test_zurueck(self):
        liste = medien.set_index(self.liste, 1)
        neu, meldung = medien.zurueck(liste)
        self.assertEqual(neu.index, 0)
        self.assertIn("A", meldung)
        neu2, meldung2 = medien.zurueck(neu)
        self.assertEqual(neu2.index, 0)
        self.assertIn("erste", meldung2)

    def test_zurueck_mit_wiederholen(self):
        liste, _ = medien.set_wiederholen(self.liste, "alle")
        neu, _ = medien.zurueck(liste)
        self.assertEqual(neu.index, 2)

    def test_leere_liste(self):
        leer = medien.Liste()
        self.assertIsNone(medien.aktuell(leer))
        _, meldung, spielt = medien.weiter(leer)
        self.assertFalse(spielt)
        self.assertIn("leer", meldung)
        self.assertIn("leer", medien.zurueck(leer)[1])
        self.assertIn("leer", medien.springen(leer, 0)[1])

    def test_springen(self):
        neu, meldung = medien.springen(self.liste, 2)
        self.assertEqual(neu.index, 2)
        self.assertIn("3 von 3", meldung)
        self.assertEqual(medien.springen(self.liste, 9)[0].index, 0)

    def test_wiederholen_schalten(self):
        neu, meldung = medien.set_wiederholen(self.liste, "alle")
        self.assertEqual(neu.wiederholen, "alle")
        self.assertIn("Alle", meldung)
        self.assertEqual(medien.set_wiederholen(self.liste, "quatsch")[0], self.liste)
        self.assertEqual(medien.naechste_wiederholung("aus"), "alle")
        self.assertEqual(medien.naechste_wiederholung("alle"), "eins")
        self.assertEqual(medien.naechste_wiederholung("eins"), "aus")
        self.assertEqual(medien.naechste_wiederholung("quatsch"), "aus")


class ZufallTest(unittest.TestCase):
    def test_reihenfolge_ohne_doppelte(self):
        reihe = medien.zufallsreihenfolge(10, 3, random.Random(7))
        self.assertEqual(len(reihe), 10)
        self.assertEqual(sorted(reihe), list(range(10)))
        self.assertEqual(reihe[0], 3)

    def test_gleicher_startwert_gleiche_reihe(self):
        a = medien.zufallsreihenfolge(8, 0, random.Random(1))
        b = medien.zufallsreihenfolge(8, 0, random.Random(1))
        self.assertEqual(a, b)

    def test_leere_und_kaputte_werte(self):
        self.assertEqual(medien.zufallsreihenfolge(0), ())
        self.assertEqual(medien.zufallsreihenfolge(-3), ())
        self.assertEqual(medien.zufallsreihenfolge(3, 99)[0], 0)

    def test_zufall_an_und_aus(self):
        liste = medien.liste_aus([titel("A"), titel("B"), titel("C"), titel("D")])
        an = medien.set_zufall(liste, True, random.Random(3))
        self.assertTrue(an.zufall)
        self.assertEqual(sorted(an.reihenfolge), [0, 1, 2, 3])
        aus = medien.set_zufall(an, False)
        self.assertFalse(aus.zufall)
        self.assertEqual(aus.reihenfolge, ())

    def test_alle_titel_kommen_einmal(self):
        liste = medien.liste_aus([titel(str(n)) for n in range(6)])
        liste = medien.set_zufall(liste, True, random.Random(11))
        gesehen = [liste.index]
        for _ in range(5):
            liste, _, spielt = medien.weiter(liste, random.Random(11))
            self.assertTrue(spielt)
            gesehen.append(liste.index)
        self.assertEqual(sorted(gesehen), list(range(6)))
        _, _, spielt = medien.weiter(liste, random.Random(11))
        self.assertFalse(spielt)

    def test_zufall_mit_wiederholen(self):
        liste = medien.liste_aus([titel(str(n)) for n in range(3)])
        liste = medien.set_zufall(liste, True, random.Random(2))
        liste, _ = medien.set_wiederholen(liste, "alle")
        for _ in range(6):
            liste, _, spielt = medien.weiter(liste, random.Random(2))
            self.assertTrue(spielt)

    def test_zurueck_im_zufall(self):
        liste = medien.liste_aus([titel(str(n)) for n in range(5)])
        liste = medien.set_zufall(liste, True, random.Random(5))
        vorher = liste.index
        neu, _ = medien.zurueck(liste, random.Random(5))
        self.assertNotEqual(neu.index, vorher)
        self.assertEqual(sorted(neu.reihenfolge), list(range(5)))

    def test_reihenfolge_erneuern(self):
        liste = medien.liste_aus([titel("A"), titel("B")])
        self.assertEqual(medien.reihenfolge_erneuern(liste).reihenfolge, ())
        liste = medien.set_zufall(liste, True)
        self.assertEqual(
            sorted(medien.reihenfolge_erneuern(liste).reihenfolge), [0, 1]
        )


class LautstaerkeTest(unittest.TestCase):
    def test_runden_und_begrenzen(self):
        self.assertEqual(medien.clamp_lautstaerke(62), 60)
        self.assertEqual(medien.clamp_lautstaerke(63), 65)
        self.assertEqual(medien.clamp_lautstaerke(-20), 0)
        self.assertEqual(medien.clamp_lautstaerke(200), 100)
        self.assertEqual(medien.clamp_lautstaerke("70%"), 70)
        self.assertEqual(medien.clamp_lautstaerke("laut"), medien.LAUTSTAERKE_DEFAULT)
        self.assertEqual(medien.clamp_lautstaerke(True), medien.LAUTSTAERKE_DEFAULT)

    def test_setzen(self):
        liste = medien.liste_aus([titel("A")])
        neu, meldung = medien.set_lautstaerke(liste, 80)
        self.assertEqual(neu.lautstaerke, 80)
        self.assertIn("80", meldung)
        self.assertEqual(medien.set_lautstaerke(neu, 80)[1], "Lautstaerke bleibt 80 Prozent.")


class EngineTest(unittest.TestCase):
    def test_auswahl(self):
        self.assertEqual(medien.engine_for(["parole"]), "parole")
        self.assertEqual(medien.engine_for(["parole", "mpv"]), "mpv")
        self.assertIsNone(medien.engine_for([]))

    def test_befehle(self):
        eintrag = titel("A")
        mpv = medien.befehl("mpv", eintrag, 12.5, 70)
        self.assertEqual(mpv[0], "mpv")
        self.assertIn("--volume=70", mpv)
        self.assertIn("--start=12.50", mpv)
        self.assertEqual(mpv[-1], str(eintrag.pfad))
        ffplay = medien.befehl("ffplay", eintrag, 3, 40)
        self.assertIn("-ss", ffplay)
        self.assertIn("3.00", ffplay)
        parole = medien.befehl("parole", eintrag)
        self.assertEqual(parole, ["parole", str(eintrag.pfad)])
        gst = medien.befehl("gst-play-1.0", eintrag)
        self.assertEqual(gst[0], "gst-play-1.0")

    def test_position_koennen(self):
        self.assertTrue(medien.engine_kann_position("mpv"))
        self.assertTrue(medien.engine_kann_position("ffplay"))
        self.assertFalse(medien.engine_kann_position("parole"))
        self.assertFalse(medien.engine_kann_position(None))

    def test_mixer(self):
        self.assertEqual(medien.mixer_for(["pactl"]), "pactl")
        self.assertEqual(medien.mixer_for(["amixer"]), "amixer")
        self.assertIsNone(medien.mixer_for([]))
        self.assertEqual(
            medien.mixer_befehl("pactl", 55),
            ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "55%"],
        )
        self.assertEqual(medien.mixer_befehl("amixer", 600), ["amixer", "-q", "sset", "Master", "100%"])

    def test_beschriftung(self):
        self.assertEqual(medien.engine_label("parole"), "Parole")
        self.assertEqual(medien.engine_label(None), "kein Abspielprogramm")


class ZustandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "medien.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_und_laden(self):
        z = medien.Zustand(pfad="/tmp/a.mp3", position=42.5, lautstaerke=75, zufall=True, wiederholen="alle")
        medien.save(z, self.pfad)
        geladen = medien.load(self.pfad)
        self.assertEqual(geladen.pfad, "/tmp/a.mp3")
        self.assertEqual(geladen.position, 42.5)
        self.assertEqual(geladen.lautstaerke, 75)
        self.assertTrue(geladen.zufall)
        self.assertEqual(geladen.wiederholen, "alle")

    def test_kaputte_datei(self):
        self.pfad.write_text("kein json", encoding="utf-8")
        self.assertEqual(medien.load(self.pfad).lautstaerke, medien.LAUTSTAERKE_DEFAULT)
        self.pfad.write_text(json.dumps({"lautstaerke": "laut", "wiederholen": "nie"}), encoding="utf-8")
        geladen = medien.load(self.pfad)
        self.assertEqual(geladen.wiederholen, medien.WIEDERHOLEN_DEFAULT)

    def test_dauern_merken(self):
        z = medien.Zustand()
        z = z.mit_dauer("/tmp/a.wav", 12.0).mit_dauer("/tmp/b.wav", 3.0).mit_dauer("/tmp/a.wav", 14.0)
        self.assertEqual(z.dauer_von("/tmp/a.wav"), 14.0)
        self.assertEqual(len(z.dauern), 2)
        medien.save(z, self.pfad)
        self.assertEqual(medien.load(self.pfad).dauer_von("/tmp/b.wav"), 3.0)

    def test_position(self):
        z = medien.Zustand().mit_position("/tmp/a.mp3", 31.5, JETZT)
        self.assertEqual(z.pfad, "/tmp/a.mp3")
        self.assertEqual(z.position, 31.5)
        self.assertEqual(z.geaendert, JETZT)
        self.assertEqual(z.ohne_position().pfad, "")
        self.assertEqual(medien.Zustand().mit_lautstaerke(160).lautstaerke, 100)

    def test_schalter(self):
        z = medien.Zustand().mit_schaltern(True, "eins")
        self.assertTrue(z.zufall)
        self.assertEqual(z.wiederholen, "eins")

    def test_weiterhoeren(self):
        liste = medien.liste_aus([titel("A"), titel("B")])
        z = medien.Zustand(pfad=str(liste.titel[1].pfad), position=17.0)
        nummer, position, meldung = medien.weiterhoeren(liste, z)
        self.assertEqual(nummer, 1)
        self.assertEqual(position, 17.0)
        self.assertIn("00:17", meldung)
        self.assertEqual(medien.weiterhoeren(liste, medien.Zustand())[0], 0)
        fremd = medien.Zustand(pfad="/tmp/weg.mp3", position=9.0)
        self.assertEqual(medien.weiterhoeren(liste, fremd), (0, 0.0, ""))
        self.assertEqual(medien.weiterhoeren(medien.Liste(), z), (0, 0.0, ""))

    def test_pfad_aus_umgebung(self):
        env = {"HOME": "/home/lucavis"}
        self.assertEqual(
            medien.state_path(None, env), Path("/home/lucavis") / medien.STATE_RELPATH
        )
        self.assertEqual(
            medien.state_path(None, {"HOME": "/x", medien.STATE_ENV: "/tmp/y.json"}),
            Path("/tmp/y.json"),
        )

    def test_summary(self):
        liste = medien.liste_aus([titel("A"), titel("B")])
        zeilen = "\n".join(medien.summary(liste, medien.Zustand()))
        self.assertIn("Titel: A", zeilen)
        self.assertIn("Anzahl: 2", zeilen)
        self.assertIn("Zufall: aus", zeilen)
        self.assertIn("Lautstaerke: 60", zeilen)


class TiteleiTest(unittest.TestCase):
    def test_art_und_endungen(self):
        self.assertEqual(medien.art("a.mp3"), "musik")
        self.assertEqual(medien.art("a.mkv"), "video")
        self.assertTrue(medien.ist_medium("x.WAV"))
        self.assertFalse(medien.ist_medium("x.pdf"))

    def test_dict(self):
        eintrag = titel("A", "video")
        daten = eintrag.to_dict()
        self.assertEqual(daten["art"], "video")
        self.assertIn("Video", eintrag.label())


if __name__ == "__main__":
    unittest.main()
