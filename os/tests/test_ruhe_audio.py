"""Tests fuer die erzeugten Umgebungsklaenge."""

import struct
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import ruhe_audio


def kopf(daten: bytes) -> dict:
    return {
        "riff": daten[0:4],
        "welle": daten[8:12],
        "fmt": daten[12:16],
        "format": struct.unpack("<H", daten[20:22])[0],
        "kanaele": struct.unpack("<H", daten[22:24])[0],
        "rate": struct.unpack("<I", daten[24:28])[0],
        "bits": struct.unpack("<H", daten[34:36])[0],
        "data": daten[36:40],
        "groesse": struct.unpack("<I", daten[40:44])[0],
    }


class WaveTest(unittest.TestCase):
    def test_kopf_ist_gueltig(self):
        k = kopf(ruhe_audio.wav_bytes("regen", seconds=1))
        self.assertEqual(k["riff"], b"RIFF")
        self.assertEqual(k["welle"], b"WAVE")
        self.assertEqual(k["fmt"], b"fmt ")
        self.assertEqual(k["data"], b"data")
        self.assertEqual(k["format"], 1)
        self.assertEqual(k["kanaele"], 1)
        self.assertEqual(k["bits"], 16)
        self.assertEqual(k["rate"], 22050)

    def test_laenge_stimmt(self):
        for klang in ruhe_audio.SOUND_LENGTHS:
            daten = ruhe_audio.wav_bytes(klang, seconds=1)
            self.assertEqual(kopf(daten)["groesse"], 1 * 22050 * 2, klang)
            self.assertEqual(len(daten), 44 + 1 * 22050 * 2, klang)

    def test_standardlaenge(self):
        self.assertEqual(len(ruhe_audio.wav_bytes("nacht")), 44 + 20 * 22050 * 2)

    def test_gleicher_klang_ist_gleich(self):
        self.assertEqual(ruhe_audio.wav_bytes("feuer", 1), ruhe_audio.wav_bytes("feuer", 1))

    def test_klaenge_sind_verschieden(self):
        regen = ruhe_audio.wav_bytes("regen", 1)
        nacht = ruhe_audio.wav_bytes("nacht", 1)
        feuer = ruhe_audio.wav_bytes("feuer", 1)
        self.assertNotEqual(regen, nacht)
        self.assertNotEqual(regen, feuer)
        self.assertNotEqual(nacht, feuer)

    def test_werte_sind_ganzzahlen_im_bereich(self):
        werte = ruhe_audio.samples("regen", seconds=1)
        self.assertEqual(len(werte), 22050)
        for wert in werte[:500]:
            self.assertIsInstance(wert, int)
            self.assertLessEqual(abs(wert), ruhe_audio.MAX_AMPLITUDE)

    def test_jeder_klang_ist_hoerbar(self):
        for klang in ("regen", "nacht", "feuer"):
            self.assertGreater(ruhe_audio.peak(klang, seconds=1), 500, klang)
            self.assertLessEqual(ruhe_audio.peak(klang, seconds=1), ruhe_audio.MAX_AMPLITUDE, klang)

    def test_andere_rate(self):
        daten = ruhe_audio.wav_bytes("regen", seconds=1, sample_rate=8000)
        self.assertEqual(kopf(daten)["rate"], 8000)
        self.assertEqual(kopf(daten)["groesse"], 8000 * 2)

    def test_datei_schreiben(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "unter" / "regen.wav"
            pfad = ruhe_audio.write_wav(ziel, "regen", seconds=1)
            self.assertEqual(pfad, ziel)
            self.assertEqual(ziel.stat().st_size, 44 + 22050 * 2)
            self.assertEqual(ziel.read_bytes()[:4], b"RIFF")


if __name__ == "__main__":
    unittest.main()
