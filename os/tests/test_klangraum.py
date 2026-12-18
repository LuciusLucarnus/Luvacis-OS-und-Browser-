"""Tests fuer den Klangraum: Spuren, Pegel, Presets, Mix, Timer, Klaenge, Ausgabe."""

import io
import json
import struct
import tempfile
import unittest
import wave
from datetime import datetime
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import klangraum

T0 = datetime(2026, 12, 9, 20, 0).timestamp()


class SpurenTest(unittest.TestCase):
    def test_sechs_spuren(self):
        self.assertEqual(
            [key for key, _ in klangraum.SPUREN],
            ["regen", "cafe", "kamin", "nacht", "zug", "rauschen"],
        )

    def test_namen_sind_eindeutig(self):
        labels = [label for _, label in klangraum.SPUREN]
        self.assertEqual(len(labels), len(set(labels)))

    def test_jede_spur_hat_einen_startwert(self):
        for key in klangraum.SPUR_KEYS:
            self.assertIn(key, klangraum.SEEDS)

    def test_drei_presets(self):
        self.assertEqual(len(klangraum.PRESETS), 3)
        for label, werte in klangraum.PRESETS.values():
            self.assertTrue(label)
            self.assertTrue(werte)
            for key, wert in werte.items():
                self.assertIn(key, klangraum.SPUR_KEYS)
                self.assertGreaterEqual(wert, 0)
                self.assertLessEqual(wert, klangraum.MAX_PEGEL)


class ZustandTest(unittest.TestCase):
    def test_leer_ist_leise(self):
        z = klangraum.Zustand()
        self.assertEqual(klangraum.aktive_spuren(z), ())
        self.assertEqual(klangraum.hoerbar(z), {})
        self.assertEqual(klangraum.preset_name(z), "kein Preset")

    def test_pfad_aus_home(self):
        pfad = klangraum.state_path(None, {"HOME": "/tmp/heim"})
        self.assertEqual(pfad, Path("/tmp/heim/.local/state/lucavis/klangraum.json"))

    def test_pfad_aus_env(self):
        pfad = klangraum.state_path(None, {"LUCAVIS_KLANGRAUM": "/tmp/k.json"})
        self.assertEqual(pfad, Path("/tmp/k.json"))

    def test_kaputte_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "klangraum.json"
            ziel.write_text("nicht json", encoding="utf-8")
            self.assertEqual(klangraum.load(ziel).pegel, {})

    def test_fehlende_datei(self):
        self.assertEqual(klangraum.load("/tmp/gibt-es-nicht-klang.json").pegel, {})

    def test_speichern_und_laden(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "klangraum.json"
            z = klangraum.Zustand(pegel={"regen": 40, "zug": 20}, preset="regen-stadt",
                                  eigener_mix={"regen": 80}, timer_minuten=15,
                                  timer_ende=T0 + 900)
            klangraum.save(z, ziel)
            neu = klangraum.load(ziel)
            self.assertEqual(neu.pegel["regen"], 40)
            self.assertEqual(neu.preset, "regen-stadt")
            self.assertEqual(neu.timer_minuten, 15)
            self.assertEqual(neu.eigener_mix["regen"], 80)
            self.assertEqual(list(Path(tmp).glob(".klangraum-*")), [])

    def test_falsche_werte_werden_geklemmt(self):
        z = klangraum.Zustand.from_dict(
            {"pegel": {"regen": 400, "zug": -5, "cafe": "laut"}, "preset": "quatsch",
             "timer_minuten": 9999, "timer_ende": "morgen"}
        )
        self.assertEqual(z.pegel["regen"], 100)
        self.assertEqual(z.pegel["zug"], 0)
        self.assertNotIn("cafe", z.pegel)
        self.assertEqual(z.preset, "")
        self.assertEqual(z.timer_minuten, 1440)
        self.assertIsNone(z.timer_ende)

    def test_liste_als_pegel(self):
        z = klangraum.Zustand.from_dict({"pegel": [10, 20, 30, 40, 50, 60]})
        self.assertEqual(z.pegel["rauschen"], 60)
        self.assertEqual(z.pegel["regen"], 10)

    def test_json_ist_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "k.json"
            klangraum.save(klangraum.Zustand(pegel={"nacht": 30}), ziel)
            daten = json.loads(ziel.read_text(encoding="utf-8"))
            self.assertEqual(daten["pegel"]["nacht"], 30)


class PegelTest(unittest.TestCase):
    def test_setzen(self):
        z, text = klangraum.set_pegel(klangraum.Zustand(), "regen", 45)
        self.assertEqual(klangraum.pegel(z, "regen"), 45)
        self.assertIn("45 Prozent", text)

    def test_auf_null_ist_aus(self):
        z, text = klangraum.set_pegel(klangraum.Zustand(pegel={"regen": 45}), "regen", 0)
        self.assertEqual(klangraum.aktive_spuren(z), ())
        self.assertIn("aus", text)

    def test_grenzen(self):
        z, _ = klangraum.set_pegel(klangraum.Zustand(), "zug", 250)
        self.assertEqual(klangraum.pegel(z, "zug"), 100)
        z, _ = klangraum.set_pegel(z, "zug", -10)
        self.assertEqual(klangraum.pegel(z, "zug"), 0)

    def test_unbekannte_spur(self):
        z, text = klangraum.set_pegel(klangraum.Zustand(), "vogel", 50)
        self.assertIn("Unbekannte", text)
        self.assertEqual(z.pegel, {})

    def test_mehrere_spuren_gleichzeitig(self):
        z = klangraum.Zustand()
        z, _ = klangraum.set_pegel(z, "regen", 40)
        z, _ = klangraum.set_pegel(z, "kamin", 30)
        self.assertEqual(klangraum.aktive_spuren(z), ("regen", "kamin"))
        self.assertEqual(klangraum.pegel(z, "regen"), 40)

    def test_pegel_als_zahl(self):
        self.assertAlmostEqual(klangraum.pegeln(klangraum.Zustand(pegel={"regen": 50}), "regen"), 0.5)

    def test_setzen_loescht_preset(self):
        z, _ = klangraum.preset_anwenden(klangraum.Zustand(), "cafe-morgen")
        z, _ = klangraum.set_pegel(z, "regen", 10)
        self.assertEqual(z.preset, "")


class PresetTest(unittest.TestCase):
    def test_preset_setzt_genau_seine_spuren(self):
        z, text = klangraum.preset_anwenden(klangraum.Zustand(pegel={"kamin": 90}), "regen-stadt")
        self.assertEqual(z.preset, "regen-stadt")
        self.assertEqual(klangraum.pegel(z, "regen"), 60)
        self.assertEqual(klangraum.pegel(z, "zug"), 25)
        self.assertEqual(klangraum.pegel(z, "kamin"), 0)
        self.assertIn("Regen ueber der Stadt", text)

    def test_alle_presets_funktionieren(self):
        for key in klangraum.PRESET_KEYS:
            z, _ = klangraum.preset_anwenden(klangraum.Zustand(), key)
            self.assertGreater(len(klangraum.hoerbar(z)), 0, key)

    def test_unbekanntes_preset(self):
        z, text = klangraum.preset_anwenden(klangraum.Zustand(), "disco")
        self.assertIn("Unbekanntes", text)
        self.assertEqual(z.pegel, {})

    def test_preset_name(self):
        z, _ = klangraum.preset_anwenden(klangraum.Zustand(), "kamin-buch")
        self.assertEqual(klangraum.preset_name(z), "Kamin und Buch")


class MixTest(unittest.TestCase):
    def test_leerer_mix_wird_nicht_gespeichert(self):
        z, text = klangraum.mix_speichern(klangraum.Zustand())
        self.assertEqual(z.eigener_mix, {})
        self.assertIn("leer", text)

    def test_mix_speichern_und_laden(self):
        z, _ = klangraum.set_pegel(klangraum.Zustand(), "nacht", 35)
        z, _ = klangraum.set_pegel(z, "zug", 15)
        z, text = klangraum.mix_speichern(z)
        self.assertEqual(z.preset, "eigener")
        self.assertIn("gespeichert", text)
        geaendert = klangraum.Zustand(pegel={"regen": 90}, eigener_mix=z.eigener_mix)
        neu, _ = klangraum.mix_laden(geaendert)
        self.assertEqual(klangraum.pegel(neu, "regen"), 0)
        self.assertEqual(klangraum.pegel(neu, "nacht"), 35)
        self.assertEqual(neu.preset, "eigener")

    def test_mix_laden_ohne_mix(self):
        z, text = klangraum.mix_laden(klangraum.Zustand())
        self.assertIn("keinen eigenen Mix", text)
        self.assertEqual(z.pegel, {})


class TimerTest(unittest.TestCase):
    def test_timer_setzen(self):
        z, text = klangraum.timer_setzen(klangraum.Zustand(), 15, T0)
        self.assertEqual(z.timer_minuten, 15)
        self.assertEqual(z.timer_ende, T0 + 900)
        self.assertIn("15 Minuten", text)

    def test_alle_vier_zeiten(self):
        for minuten in (5, 15, 30, 60):
            z, _ = klangraum.timer_setzen(klangraum.Zustand(), minuten, T0)
            self.assertEqual(klangraum.timer_rest(z, T0), minuten * 60)

    def test_timer_aus(self):
        z = klangraum.Zustand(timer_minuten=30, timer_ende=T0 + 1800)
        neu, text = klangraum.timer_setzen(z, "aus", T0)
        self.assertIsNone(neu.timer_ende)
        self.assertIn("aus", text)

    def test_unbekannte_zeit(self):
        z, text = klangraum.timer_setzen(klangraum.Zustand(), 7, T0)
        self.assertIsNone(z.timer_ende)
        self.assertIn("Unbekannte Zeit", text)

    def test_rest_und_ablauf(self):
        z, _ = klangraum.timer_setzen(klangraum.Zustand(), 5, T0)
        self.assertEqual(klangraum.timer_rest(z, T0), 300)
        self.assertFalse(klangraum.timer_abgelaufen(z, T0 + 299))
        self.assertTrue(klangraum.timer_abgelaufen(z, T0 + 300))
        self.assertEqual(klangraum.timer_rest(z, T0 + 400), 0)

    def test_timer_text(self):
        self.assertIn("aus", klangraum.timer_text(klangraum.Zustand(), T0))
        z, _ = klangraum.timer_setzen(klangraum.Zustand(), 30, T0)
        self.assertIn("30 Minuten", klangraum.timer_text(z, T0))
        self.assertIn("abgelaufen", klangraum.timer_text(z, T0 + 30 * 60))

    def test_fade(self):
        z, _ = klangraum.timer_setzen(klangraum.Zustand(), 5, T0)
        self.assertEqual(klangraum.fade_faktor(z, T0), 1.0)
        self.assertAlmostEqual(klangraum.fade_faktor(z, T0 + 300 - 10), 0.5)
        self.assertEqual(klangraum.fade_faktor(z, T0 + 300), 0.0)
        self.assertEqual(klangraum.fade_faktor(klangraum.Zustand(), T0), 1.0)

    def test_pegel_mit_fade(self):
        z = klangraum.Zustand(pegel={"regen": 80})
        z, _ = klangraum.timer_setzen(z, 5, T0)
        werte = klangraum.pegel_mit_fade(z, T0 + 300 - 10)
        self.assertAlmostEqual(werte["regen"], 0.4)
        self.assertEqual(klangraum.pegel_mit_fade(z, T0 + 400)["regen"], 0.0)

    def test_text_zeigt_preset_und_spuren(self):
        z, _ = klangraum.preset_anwenden(klangraum.Zustand(), "regen-stadt")
        zeilen = klangraum.text(z, T0)
        self.assertIn("Regen ueber der Stadt", zeilen[0])
        self.assertIn("Regen 60%", zeilen[1])
        self.assertIn("Timer", zeilen[2])


class KlangTest(unittest.TestCase):
    def test_jede_spur_ist_nicht_still(self):
        for key in klangraum.SPUR_KEYS:
            werte = klangraum.samples(key, 0.2)
            self.assertGreater(max(abs(w) for w in werte), 0.01, key)

    def test_werte_bleiben_im_bereich(self):
        for key in klangraum.SPUR_KEYS:
            for wert in klangraum.samples(key, 0.2):
                self.assertGreaterEqual(wert, -2.5)
                self.assertLessEqual(wert, 2.5)

    def test_gleicher_startwert_gibt_gleichen_klang(self):
        self.assertEqual(klangraum.samples("regen", 0.1), klangraum.samples("regen", 0.1))
        self.assertNotEqual(klangraum.samples("regen", 0.1), klangraum.samples("regen", 0.1, seed=99))

    def test_laenge_der_abtastwerte(self):
        self.assertEqual(len(klangraum.samples("nacht", 0.5)), 11025)

    def test_mischung_ist_still_ohne_pegel(self):
        self.assertEqual(set(klangraum.mischung({}, 0.1)), {0})

    def test_mischung_wird_lauter(self):
        leise = klangraum.mischung({"regen": 0.2}, 0.2)
        laut = klangraum.mischung({"regen": 1.0}, 0.2)
        self.assertGreater(max(abs(w) for w in laut), max(abs(w) for w in leise))

    def test_mischung_uebersteuert_nicht(self):
        alle = {key: 1.0 for key in klangraum.SPUR_KEYS}
        for wert in klangraum.mischung(alle, 0.2):
            self.assertGreaterEqual(wert, -30000)
            self.assertLessEqual(wert, 30000)

    def test_wav_kopf_und_laenge(self):
        daten = klangraum.wav_bytes({"regen": 0.5}, 0.5)
        self.assertEqual(daten[:4], b"RIFF")
        self.assertEqual(daten[8:12], b"WAVE")
        with wave.open(io.BytesIO(daten)) as datei:
            self.assertEqual(datei.getframerate(), klangraum.SAMPLE_RATE)
            self.assertEqual(datei.getnframes(), 11025)

    def test_pcm_laenge(self):
        roh = klangraum.pcm_bytes({"nacht": 0.5}, 0.1)
        self.assertEqual(len(roh), 2205 * 2)
        self.assertEqual(len(struct.unpack("<2205h", roh)), 2205)

    def test_unbekannte_spur_ist_still(self):
        self.assertEqual(set(klangraum.samples("vogel", 0.05)), {0})


class AusgabeTest(unittest.TestCase):
    def test_paplay_befehl(self):
        befehl = klangraum.player_befehl("paplay")
        self.assertEqual(befehl[0], "paplay")
        self.assertIn("--raw", befehl)
        self.assertIn("--channels=1", befehl)

    def test_aplay_befehl(self):
        befehl = klangraum.player_befehl("aplay")
        self.assertEqual(befehl[0], "aplay")
        self.assertIn("S16_LE", befehl)

    def test_unbekannter_abspieler(self):
        self.assertIsNone(klangraum.player_befehl("mpv"))

    def test_abspieler_finden(self):
        self.assertEqual(klangraum.player_finden(["aplay"]), "aplay")
        self.assertEqual(klangraum.player_finden(["paplay", "aplay"]), "paplay")
        self.assertIsNone(klangraum.player_finden(["ffplay"]))


if __name__ == "__main__":
    unittest.main()
