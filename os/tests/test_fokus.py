"""Tests fuer den Fokus-Modus: Schnappschuss, Laengen, Ablauf, Statistik, Abbruch."""

import io
import json
import tempfile
import time
import unittest
import wave
from datetime import datetime
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import fokus

T0 = datetime(2026, 12, 9, 8, 0).timestamp()


class System:
    """Stub statt xfconf und pactl. Merkt sich jeden Aufruf."""

    def __init__(self):
        self.werte = {
            "/do-not-disturb": "false",
            "/saver/enabled": "true",
            "/lock/enabled": "true",
            "/panels/panel-1/autohide-behavior": "0",
        }
        self.ton = "Mute: no"
        self.aufrufe = []
        self.fehler = set()

    def __call__(self, cmd):
        self.aufrufe.append(list(cmd))
        if cmd[0] == "pactl":
            if "get-sink-mute" in cmd:
                return 0, self.ton
            if "set-sink-mute" in cmd:
                self.ton = "Mute: yes" if cmd[-1] == "1" else "Mute: no"
                return 0, ""
            return 1, "unbekannt"
        if cmd[0] != "xfconf-query":
            return 1, "unbekannt"
        pfad = cmd[cmd.index("-p") + 1]
        if pfad in self.fehler:
            return 1, "Eigenschaft fehlt"
        if "-s" in cmd:
            self.werte[pfad] = cmd[-1]
            return 0, ""
        return 0, self.werte.get(pfad, "false")


class ZustandTest(unittest.TestCase):
    def test_pfad_aus_home(self):
        pfad = fokus.state_path(None, {"HOME": "/tmp/heim"})
        self.assertEqual(pfad, Path("/tmp/heim/.local/state/lucavis/fokus.json"))

    def test_pfad_aus_env(self):
        pfad = fokus.state_path(None, {"LUCAVIS_FOKUS": "/tmp/f.json", "HOME": "/tmp/h"})
        self.assertEqual(pfad, Path("/tmp/f.json"))

    def test_fehlende_datei(self):
        z = fokus.load("/tmp/gibt-es-nicht-fokus.json")
        self.assertIsNone(z.start)
        self.assertEqual(z.laenge, fokus.ART_KURZ)

    def test_kaputte_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "fokus.json"
            ziel.write_text("{kaputt", encoding="utf-8")
            z = fokus.load(ziel)
            self.assertEqual(z.start, None)

    def test_falsche_typen_werden_sicher(self):
        z = fokus.Zustand.from_dict(
            {"laenge": 7, "start": "gestern", "dauer": None, "vorher": ["x"], "tage": [1, 2]}
        )
        self.assertEqual(z.laenge, fokus.ART_KURZ)
        self.assertIsNone(z.start)
        self.assertEqual(z.dauer, 0)
        self.assertEqual(z.vorher, {})
        self.assertEqual(z.tage, ())

    def test_speichern_und_laden(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "fokus.json"
            z = fokus.Zustand(laenge=fokus.ART_TIEF, start=T0, ende=T0 + 3000, dauer=50,
                              vorher={"ton": "0"}, tage=(fokus.Tag("2026-12-09", 25, 1, 25),))
            fokus.save(z, ziel)
            neu = fokus.load(ziel)
            self.assertEqual(neu.laenge, fokus.ART_TIEF)
            self.assertEqual(neu.dauer, 50)
            self.assertEqual(neu.vorher, {"ton": "0"})
            self.assertEqual(neu.tage[0].minuten, 25)
            self.assertEqual(list(Path(tmp).glob(".fokus-*")), [])

    def test_mehr_als_vierzehn_tage_werden_gekuerzt(self):
        tage = tuple(fokus.Tag(f"2026-11-{tag:02d}", 1, 1, 1) for tag in range(1, 25))
        z = fokus.Zustand.from_dict({"tage": [t.to_dict() for t in tage]})
        self.assertEqual(len(z.tage), fokus.MAX_TAGE)
        self.assertEqual(z.tage[-1].datum, "2026-11-24")


class LaengenTest(unittest.TestCase):
    def test_drei_laengen(self):
        self.assertEqual([k for k, _ in fokus.LAENGEN], ["kurz", "tief", "frei"])
        self.assertEqual(dict(fokus.LAENGEN), {"kurz": 25, "tief": 50, "frei": 0})

    def test_kurz_und_tief(self):
        self.assertEqual(fokus.laenge_zu_dauer("kurz"), ("kurz", 25))
        self.assertEqual(fokus.laenge_zu_dauer(" TIEF "), ("tief", 50))

    def test_frei(self):
        self.assertEqual(fokus.laenge_zu_dauer("frei"), ("frei", 0))

    def test_unbekannt_gibt_kurz(self):
        self.assertEqual(fokus.laenge_zu_dauer("stundenlang"), ("kurz", 25))
        self.assertEqual(fokus.laenge_zu_dauer(None), ("kurz", 25))

    def test_profil_arbeit_erlaubt(self):
        self.assertEqual(fokus.profil_erlaubt("arbeit")[0], True)

    def test_profil_feierabend_gesperrt(self):
        erlaubt, text = fokus.profil_erlaubt("feierabend")
        self.assertFalse(erlaubt)
        self.assertIn("Feierabend", text)
        self.assertIn("Arbeitsplatz", text)


class SchnappschussTest(unittest.TestCase):
    def test_liest_alle_werte(self):
        system = System()
        werte, fehlend = fokus.vorher_lesen(system)
        self.assertEqual(werte["benachrichtigungen"], "false")
        self.assertEqual(werte["bildschirmschoner"], "true")
        self.assertEqual(werte["sperre"], "true")
        self.assertEqual(werte["dock"], "0")
        self.assertEqual(werte["ton"], "0")
        self.assertEqual(fehlend, ())

    def test_unlesbares_wird_notiert(self):
        system = System()
        system.fehler.add("/saver/enabled")
        werte, fehlend = fokus.vorher_lesen(system)
        self.assertNotIn("bildschirmschoner", werte)
        self.assertIn("bildschirmschoner", fehlend)

    def test_ohne_pactl_kein_ton(self):
        def run(cmd):
            if cmd[0] == "pactl":
                return 127, "not found"
            return 0, "false"

        werte, fehlend = fokus.vorher_lesen(run)
        self.assertNotIn("ton", werte)
        self.assertIn("ton", fehlend)

    def test_lesen_startet_mit_xfconf(self):
        system = System()
        fokus.vorher_lesen(system)
        self.assertTrue(all(cmd[0] in ("xfconf-query", "pactl") for cmd in system.aufrufe))


class StartTest(unittest.TestCase):
    def test_sitzung_kurz_setzt_ende(self):
        z, protokoll = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        self.assertEqual(z.start, T0)
        self.assertEqual(z.ende, T0 + 25 * 60)
        self.assertEqual(z.dauer, 25)
        self.assertIn("25 Minuten", protokoll[0])

    def test_frei_hat_kein_ende(self):
        z, _ = fokus.start(fokus.Zustand(), "frei", System(), T0)
        self.assertIsNone(z.ende)
        self.assertIsNone(fokus.rest_sekunden(z, T0 + 999))

    def test_schnappschuss_wird_gesichert(self):
        z, _ = fokus.start(fokus.Zustand(), "tief", System(), T0)
        self.assertEqual(z.vorher["benachrichtigungen"], "false")
        self.assertEqual(z.vorher["dock"], "0")
        self.assertEqual(z.vorher["ton"], "0")

    def test_system_wird_abgeschaltet(self):
        system = System()
        fokus.start(fokus.Zustand(), "kurz", system, T0)
        self.assertEqual(system.werte["/do-not-disturb"], "true")
        self.assertEqual(system.werte["/saver/enabled"], "false")
        self.assertEqual(system.werte["/lock/enabled"], "false")
        self.assertEqual(system.werte["/panels/panel-1/autohide-behavior"], "2")
        self.assertEqual(system.ton, "Mute: yes")

    def test_start_meldet_fehlende_eigenschaft(self):
        system = System()
        system.fehler.add("/saver/enabled")
        z, protokoll = fokus.start(fokus.Zustand(), "kurz", system, T0)
        self.assertIn("bildschirmschoner", z.fehlend)
        self.assertTrue(any("bildschirmschoner" in zeile for zeile in protokoll))

    def test_start_ueberschreibt_keine_laufende_statistik(self):
        alt = fokus.Zustand(tage=(fokus.Tag("2026-12-08", 25, 1, 25),))
        z, _ = fokus.start(alt, "kurz", System(), T0)
        self.assertEqual(len(z.tage), 1)

    def test_laeuft_erkennt_sitzung(self):
        z, _ = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        self.assertTrue(fokus.laeuft(z))
        self.assertFalse(fokus.laeuft(fokus.Zustand()))

    def test_stand_kurz(self):
        z, _ = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        self.assertIn("noch 25 Minuten", fokus.kurz_stand(z, T0))

    def test_stand_frei(self):
        z, _ = fokus.start(fokus.Zustand(), "frei", System(), T0)
        self.assertIn("frei", fokus.kurz_stand(z, T0 + 60 * 10))
        self.assertIn("10 Minuten", fokus.kurz_stand(z, T0 + 60 * 10))

    def test_stand_aus(self):
        self.assertEqual(fokus.kurz_stand(fokus.Zustand(), T0), "Fokus: aus.")


class StopTest(unittest.TestCase):
    def test_alte_werte_zurueck(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, protokoll = fokus.stop(z, system, T0 + 25 * 60)
        self.assertEqual(system.werte["/do-not-disturb"], "false")
        self.assertEqual(system.werte["/saver/enabled"], "true")
        self.assertEqual(system.werte["/lock/enabled"], "true")
        self.assertEqual(system.werte["/panels/panel-1/autohide-behavior"], "0")
        self.assertEqual(system.ton, "Mute: no")
        self.assertIsNone(neu.start)
        self.assertEqual(neu.vorher, {})

    def test_statistik_bekommt_minuten(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "tief", system, T0)
        neu, _ = fokus.stop(z, system, T0 + 50 * 60)
        self.assertEqual(len(neu.tage), 1)
        tag = neu.tage[0]
        self.assertEqual(tag.minuten, 50)
        self.assertEqual(tag.sitzungen, 1)
        self.assertEqual(tag.laengste, 50)

    def test_minuten_werden_auf_die_laenge_begrenzt(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, _ = fokus.stop(z, system, T0 + 90 * 60)
        self.assertEqual(neu.tage[0].minuten, 25)

    def test_kurze_sitzung_zaehlt_eine_minute(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, _ = fokus.stop(z, system, T0 + 5)
        self.assertEqual(neu.tage[0].minuten, 1)

    def test_zwei_sitzungen_am_selben_tag(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        z, _ = fokus.stop(z, system, T0 + 25 * 60)
        z, _ = fokus.start(z, "kurz", system, T0 + 60 * 60)
        z, _ = fokus.stop(z, system, T0 + 60 * 60 + 25 * 60)
        tag = z.tage[0]
        self.assertEqual(tag.sitzungen, 2)
        self.assertEqual(tag.minuten, 50)
        self.assertEqual(tag.laengste, 25)

    def test_zwei_tage_getrennt(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        z, _ = fokus.stop(z, system, T0 + 25 * 60)
        morgen = T0 + 24 * 60 * 60
        z, _ = fokus.start(z, "tief", system, morgen)
        z, _ = fokus.stop(z, system, morgen + 50 * 60)
        self.assertEqual(len(z.tage), 2)
        self.assertEqual(z.tage[0].minuten, 25)
        self.assertEqual(z.tage[1].minuten, 50)

    def test_stop_ohne_sitzung(self):
        neu, protokoll = fokus.stop(fokus.Zustand(), System(), T0)
        self.assertIn("keine Sitzung", protokoll[0])
        self.assertEqual(neu.tage, ())

    def test_unlesbarer_ton_bleibt_unberuehrt(self):
        system = System()
        system.fehler.add("/do-not-disturb")
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        fokus.stop(z, system, T0 + 60)
        self.assertIn("/do-not-disturb", [cmd[cmd.index("-p") + 1] for cmd in system.aufrufe if cmd[0] == "xfconf-query" and "-s" in cmd])


class AblaufTest(unittest.TestCase):
    def test_noch_nicht_abgelaufen(self):
        z, _ = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        neu, fertig, protokoll = fokus.ablauf(z, System(), T0 + 24 * 60)
        self.assertFalse(fertig)
        self.assertEqual(protokoll, [])
        self.assertIsNotNone(neu.start)

    def test_abgelaufen_stellt_zurueck_und_zaehlt(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, fertig, protokoll = fokus.ablauf(z, system, T0 + 25 * 60)
        self.assertTrue(fertig)
        self.assertEqual(system.werte["/do-not-disturb"], "false")
        self.assertEqual(neu.tage[0].minuten, 25)
        self.assertEqual(neu.letzter_grund, "abgelaufen")
        self.assertTrue(any("Statistik" in zeile for zeile in protokoll))

    def test_frei_laeuft_nie_ab(self):
        z, _ = fokus.start(fokus.Zustand(), "frei", System(), T0)
        _, fertig, _ = fokus.ablauf(z, System(), T0 + 7 * 24 * 60 * 60)
        self.assertFalse(fertig)

    def test_rest_sekunden(self):
        z, _ = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        self.assertEqual(fokus.rest_sekunden(z, T0 + 60), 24 * 60)
        self.assertEqual(fokus.rest_sekunden(z, T0 + 25 * 60), 0)


class AbbruchTest(unittest.TestCase):
    def test_angebot_nur_bei_alter_sitzung(self):
        self.assertEqual(fokus.angebot(fokus.Zustand()), "")
        z, _ = fokus.start(fokus.Zustand(), "kurz", System(), T0)
        self.assertIn("wiederherstellen", fokus.angebot(z).lower())

    def test_wiederherstellen_setzt_alte_werte(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, protokoll = fokus.wiederherstellen(z, system, T0 + 600)
        self.assertEqual(system.werte["/do-not-disturb"], "false")
        self.assertEqual(system.ton, "Mute: no")
        self.assertIsNone(neu.start)
        self.assertIn("Wiederherstellen", protokoll[0])

    def test_wiederherstellen_zaehlt_keine_sitzung(self):
        system = System()
        z, _ = fokus.start(fokus.Zustand(), "kurz", system, T0)
        neu, _ = fokus.wiederherstellen(z, system, T0 + 600)
        self.assertEqual(neu.tage, ())
        self.assertEqual(neu.letzter_grund, "wiederhergestellt")

    def test_wiederherstellen_ohne_sitzung(self):
        neu, protokoll = fokus.wiederherstellen(fokus.Zustand(), System(), T0)
        self.assertEqual(neu.start, None)
        self.assertIn("Nichts", protokoll[0])

    def test_nach_absturz_bleiben_werte_in_der_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "fokus.json"
            system = System()
            z, _ = fokus.start(fokus.Zustand(), "tief", system, T0)
            fokus.save(z, ziel)
            # Neustart: neuer Prozess liest die Datei.
            neu = fokus.load(ziel)
            self.assertTrue(fokus.laeuft(neu))
            self.assertEqual(neu.vorher["sperre"], "true")
            wieder, _ = fokus.wiederherstellen(neu, system, T0 + 120)
            self.assertEqual(system.werte["/saver/enabled"], "true")
            self.assertIsNone(wieder.start)


class StatistikTest(unittest.TestCase):
    def _zustand(self):
        tage = (
            fokus.Tag("2026-12-07", 25, 1, 25),
            fokus.Tag("2026-12-08", 50, 2, 30),
            fokus.Tag("2026-12-09", 25, 1, 25),
        )
        return fokus.Zustand(tage=tage)

    def test_letzte_tage(self):
        self.assertEqual(len(fokus.statistik(self._zustand(), 2)), 2)
        self.assertEqual(fokus.statistik(self._zustand(), 2)[-1].datum, "2026-12-09")

    def test_text_hat_kopfzeile_und_summe(self):
        zeilen = fokus.statistik_text(self._zustand())
        self.assertIn("Tag", zeilen[0])
        self.assertIn("100 Minuten", zeilen[-1])

    def test_text_ohne_daten(self):
        self.assertEqual(fokus.statistik_text(fokus.Zustand()), ["Noch keine Fokus-Sitzung."])

    def test_json(self):
        daten = json.loads(fokus.statistik_json(self._zustand(), 2))
        self.assertEqual(len(daten["tage"]), 2)
        self.assertEqual(daten["tage"][-1]["datum"], "2026-12-09")

    def test_grenze_vierzehn(self):
        self.assertEqual(len(fokus.statistik(self._zustand(), 99)), 3)
        self.assertEqual(len(fokus.statistik(self._zustand(), 0)), 1)


class TonTest(unittest.TestCase):
    def test_wav_kopf(self):
        daten = fokus.ton_bytes()
        self.assertEqual(daten[:4], b"RIFF")
        self.assertEqual(daten[8:12], b"WAVE")
        with wave.open(io.BytesIO(daten)) as datei:
            self.assertEqual(datei.getnchannels(), 1)
            self.assertEqual(datei.getframerate(), fokus.TON_RATE)
            self.assertGreater(datei.getnframes(), 0)

    def test_ton_ist_nicht_still(self):
        with wave.open(io.BytesIO(fokus.ton_bytes())) as datei:
            roh = datei.readframes(datei.getnframes())
        self.assertTrue(any(byte != 0 for byte in roh))

    def test_ton_schreiben(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "ende.wav"
            fokus.ton_schreiben(ziel)
            self.assertGreater(ziel.stat().st_size, 1000)

    def test_ton_befehl(self):
        self.assertEqual(fokus.ton_befehl("/tmp/a.wav", "aplay"), ["aplay", "-q", "/tmp/a.wav"])
        self.assertEqual(fokus.ton_befehl("/tmp/a.wav", "paplay"), ["paplay", "/tmp/a.wav"])
        self.assertEqual(fokus.ton_befehl("/tmp/a.wav", "mpv"), ["mpv", "/tmp/a.wav"])


class SpeichernTest(unittest.TestCase):
    def test_grosse_statistik_bleibt_lesbar(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "fokus.json"
            z = fokus.Zustand(tage=tuple(fokus.Tag(f"2026-12-{tag:02d}", 25, 1, 25) for tag in range(1, 10)))
            fokus.save(z, ziel)
            self.assertEqual(len(fokus.load(ziel).tage), 9)

    def test_zustand_mit_allen_feldern(self):
        z = fokus.Zustand(laenge=fokus.ART_FREI, start=time.time(), vorher={"ton": "1"},
                          fehlend=("dock",), tage=(), letzter_grund="laeuft")
        daten = z.to_dict()
        self.assertEqual(daten["laenge"], "frei")
        self.assertEqual(daten["fehlend"], ["dock"])


if __name__ == "__main__":
    unittest.main()
