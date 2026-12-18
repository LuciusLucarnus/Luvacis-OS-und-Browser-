"""Tests fuer die Ruhe-Ecke: Timer, Lautstaerke, Fokus, Neustart."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import effects, ruhe

JETZT = 1_000_000.0


def z(**kwargs):
    return ruhe.Zustand(**kwargs)


class MinutenTest(unittest.TestCase):
    def test_vorgaben(self):
        for wert in ruhe.PRESET_MINUTES:
            self.assertEqual(ruhe.normalize_minutes(wert), wert)

    def test_ausserhalb_der_grenzen(self):
        self.assertEqual(ruhe.normalize_minutes(0), ruhe.DEFAULT_MINUTES)
        self.assertEqual(ruhe.normalize_minutes(-5), ruhe.DEFAULT_MINUTES)
        self.assertEqual(ruhe.normalize_minutes(181), ruhe.DEFAULT_MINUTES)

    def test_text_und_kommazahl(self):
        self.assertEqual(ruhe.normalize_minutes("10"), 10)
        self.assertEqual(ruhe.normalize_minutes(" 15 min "), 15)
        self.assertEqual(ruhe.normalize_minutes(15.4), 15)

    def test_unsinn(self):
        self.assertEqual(ruhe.normalize_minutes("viel"), ruhe.DEFAULT_MINUTES)
        self.assertEqual(ruhe.normalize_minutes(None), ruhe.DEFAULT_MINUTES)
        self.assertEqual(ruhe.normalize_minutes(True), ruhe.DEFAULT_MINUTES)

    def test_set_minutes(self):
        neu, meldung = ruhe.set_minutes(z(), 50)
        self.assertEqual(neu.minutes, 50)
        self.assertIn("50 Minuten", meldung)
        gleich, meldung2 = ruhe.set_minutes(neu, 50)
        self.assertEqual(gleich, neu)
        self.assertIn("schon gewaehlt", meldung2)


class LautstaerkeTest(unittest.TestCase):
    def test_grenzen(self):
        self.assertEqual(ruhe.clamp_volume(-10), 0)
        self.assertEqual(ruhe.clamp_volume(0), 0)
        self.assertEqual(ruhe.clamp_volume(100), 100)
        self.assertEqual(ruhe.clamp_volume(999), 100)

    def test_rundet_auf_schritt(self):
        self.assertEqual(ruhe.clamp_volume(47), 45)
        self.assertEqual(ruhe.clamp_volume(48), 50)
        self.assertEqual(ruhe.clamp_volume(13), 15)

    def test_text_und_unsinn(self):
        self.assertEqual(ruhe.clamp_volume("60"), 60)
        self.assertEqual(ruhe.clamp_volume("60%"), 60)
        self.assertEqual(ruhe.clamp_volume("laut"), ruhe.DEFAULT_VOLUME)
        self.assertEqual(ruhe.clamp_volume(True), ruhe.DEFAULT_VOLUME)
        self.assertEqual(ruhe.clamp_volume(None), ruhe.DEFAULT_VOLUME)

    def test_lautstaerke_null_schaltet_klang_aus(self):
        neu, meldung = ruhe.set_volume(z(volume=40, sound_on=True), 0)
        self.assertEqual(neu.volume, 0)
        self.assertFalse(neu.sound_on)
        self.assertIn("Klang ist aus", meldung)

    def test_klang_an_bei_null_bleibt_aus(self):
        neu, meldung = ruhe.toggle_sound(z(volume=0, sound_on=False))
        self.assertFalse(neu.sound_on)
        self.assertIn("bleibt aus", meldung)

    def test_klang_an_und_aus(self):
        an, _ = ruhe.toggle_sound(z(volume=40, sound_on=False))
        self.assertTrue(an.sound_on)
        aus, meldung = ruhe.toggle_sound(an)
        self.assertFalse(aus.sound_on)
        self.assertIn("aus", meldung)

    def test_klang_waehlen(self):
        neu, meldung = ruhe.set_sound(z(sound="regen"), "feuer")
        self.assertEqual(neu.sound, "feuer")
        self.assertIn("Feuer", meldung)
        gleich, meldung2 = ruhe.set_sound(neu, "feuer")
        self.assertEqual(gleich, neu)
        self.assertIn("schon gewaehlt", meldung2)

    def test_unbekannter_klang(self):
        neu, _ = ruhe.set_sound(z(sound="regen"), "vulkan")
        self.assertEqual(neu.sound, "regen")


class TimerTest(unittest.TestCase):
    def test_start_setzt_ende_und_fokus(self):
        neu, meldung = ruhe.start_timer(z(minutes=5), JETZT)
        self.assertEqual(neu.timer_ends_at, JETZT + 300)
        self.assertTrue(neu.focus_on)
        self.assertTrue(neu.focus_by_timer)
        self.assertFalse(neu.focus_restore)
        self.assertIn("5 Minuten", meldung)

    def test_restzeit_und_format(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        self.assertEqual(ruhe.remaining_seconds(neu, JETZT), 300)
        self.assertEqual(ruhe.format_remaining(300), "05:00")
        self.assertEqual(ruhe.remaining_seconds(neu, JETZT + 150), 150)
        self.assertEqual(ruhe.format_remaining(150), "02:30")
        self.assertEqual(ruhe.format_remaining(-3), "00:00")

    def test_restzeit_nie_negativ(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        self.assertEqual(ruhe.remaining_seconds(neu, JETZT + 9999), 0)

    def test_vor_dem_ende_passiert_nichts(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        gleich, meldung = ruhe.tick(neu, JETZT + 299)
        self.assertEqual(gleich, neu)
        self.assertEqual(meldung, "")

    def test_ende_schaltet_fokus_und_klang_aus(self):
        neu, _ = ruhe.start_timer(z(minutes=5, sound_on=True), JETZT)
        fertig, meldung = ruhe.tick(neu, JETZT + 300)
        self.assertTrue(fertig.finished)
        self.assertIsNone(fertig.timer_ends_at)
        self.assertFalse(fertig.focus_on)
        self.assertFalse(fertig.sound_on)
        self.assertIn("Zeit ist um", meldung)

    def test_fokus_der_schon_an_war_bleibt_an(self):
        neu, _ = ruhe.start_timer(z(minutes=5, focus_on=True), JETZT)
        self.assertTrue(neu.focus_restore)
        fertig, _ = ruhe.tick(neu, JETZT + 300)
        self.assertTrue(fertig.focus_on)

    def test_fokus_von_hand_waehrend_des_timers(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        von_hand, meldung = ruhe.set_focus(neu, False)
        self.assertFalse(von_hand.focus_on)
        self.assertFalse(von_hand.focus_by_timer)
        self.assertIn("aus", meldung)
        fertig, _ = ruhe.tick(von_hand, JETZT + 300)
        self.assertFalse(fertig.focus_on)

    def test_stop_stellt_fokus_zurueck(self):
        neu, _ = ruhe.start_timer(z(minutes=5, focus_on=False), JETZT)
        gestoppt, meldung = ruhe.stop_timer(neu, JETZT + 10)
        self.assertIsNone(gestoppt.timer_ends_at)
        self.assertFalse(gestoppt.focus_on)
        self.assertIn("gestoppt", meldung)

    def test_stop_ohne_timer(self):
        gleich, meldung = ruhe.stop_timer(z(), JETZT)
        self.assertEqual(gleich, z())
        self.assertIn("kein Timer", meldung)

    def test_timer_running(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        self.assertTrue(ruhe.timer_running(neu, JETZT + 1))
        self.assertFalse(ruhe.timer_running(neu, JETZT + 300))
        self.assertFalse(ruhe.timer_running(z(), JETZT))


class FokusTest(unittest.TestCase):
    def test_schalter_an_und_aus(self):
        an, meldung = ruhe.set_focus(z(), True)
        self.assertTrue(an.focus_on)
        self.assertIn("Nicht stoeren ist an", meldung)
        aus, _ = ruhe.set_focus(an, "aus")
        self.assertFalse(aus.focus_on)

    def test_unklarer_wert(self):
        gleich, meldung = ruhe.set_focus(z(), "vielleicht")
        self.assertEqual(gleich, z())
        self.assertIn("unklar", meldung)

    def test_effect_fuer_benachrichtigungen(self):
        effekt = ruhe.focus_effect(z(focus_on=True))
        self.assertEqual(effekt.kind, effects.NOTIFYD)
        self.assertEqual(effekt.target, "/do-not-disturb")
        self.assertEqual(effekt.value, "true")
        self.assertEqual(ruhe.focus_effect(z(focus_on=False)).value, "false")


class NeustartTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "ruhe.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_speichern_und_laden(self):
        neu, _ = ruhe.start_timer(z(minutes=15, volume=55, sound="nacht", sound_on=True), JETZT)
        ruhe.save(neu, self.pfad)
        geladen = ruhe.load(self.pfad)
        self.assertEqual(geladen, neu)

    def test_kaputte_datei_gibt_standard(self):
        self.pfad.write_text("kein json", encoding="utf-8")
        self.assertEqual(ruhe.load(self.pfad), ruhe.Zustand())
        self.pfad.write_text(json.dumps({"volume": "laut", "sound": "vulkan"}), encoding="utf-8")
        geladen = ruhe.load(self.pfad)
        self.assertEqual(geladen.volume, ruhe.DEFAULT_VOLUME)
        self.assertEqual(geladen.sound, ruhe.DEFAULT_SOUND)

    def test_laufender_timer_laeuft_nach_neustart_weiter(self):
        neu, _ = ruhe.start_timer(z(minutes=25), JETZT)
        ruhe.save(neu, self.pfad)
        geladen = ruhe.load(self.pfad)
        weiter, meldung = ruhe.resume_after_restart(geladen, JETZT + 60)
        self.assertEqual(weiter.timer_ends_at, neu.timer_ends_at)
        self.assertEqual(ruhe.remaining_seconds(weiter, JETZT + 60), 25 * 60 - 60)
        self.assertIn("laeuft weiter", meldung)

    def test_abgelaufener_timer_beim_start(self):
        neu, _ = ruhe.start_timer(z(minutes=5), JETZT)
        ruhe.save(neu, self.pfad)
        geladen = ruhe.load(self.pfad)
        fertig, meldung = ruhe.resume_after_restart(geladen, JETZT + 400)
        self.assertTrue(fertig.finished)
        self.assertFalse(fertig.focus_on)
        self.assertIn("Zeit ist um", meldung)

    def test_erledigter_timer_ohne_lauf(self):
        fertig, meldung = ruhe.resume_after_restart(z(finished=True), JETZT)
        self.assertFalse(fertig.finished)
        self.assertIn("abgelaufen", meldung)

    def test_nichts_zu_tun(self):
        gleich, meldung = ruhe.resume_after_restart(z(), JETZT)
        self.assertEqual(gleich, z())
        self.assertEqual(meldung, "")

    def test_pfad_aus_umgebung(self):
        env = {"HOME": "/home/lucavis", "LUCAVIS_RUHE_STATE": str(self.pfad)}
        self.assertEqual(ruhe.state_path(None, env), self.pfad)
        self.assertEqual(
            ruhe.state_path(None, {"HOME": "/home/lucavis"}),
            Path("/home/lucavis/.config/lucavis/ruhe.json"),
        )


class AusblendenTest(unittest.TestCase):
    def test_plan_geht_von_1_nach_015(self):
        plan = ruhe.fade_schedule()
        self.assertEqual(len(plan), ruhe.FADE_STEPS + 1)
        self.assertEqual(plan[0], 1.0)
        self.assertEqual(plan[-1], ruhe.FADE_MIN_OPACITY)
        for vorher, nachher in zip(plan, plan[1:]):
            self.assertLess(nachher, vorher)

    def test_plan_bleibt_im_bereich(self):
        for wert in ruhe.fade_schedule(seconds=2.5, steps=5):
            self.assertGreaterEqual(wert, ruhe.FADE_MIN_OPACITY)
            self.assertLessEqual(wert, 1.0)

    def test_takt_ist_plausibel(self):
        takt = ruhe.fade_interval_ms()
        self.assertGreaterEqual(takt, 10)
        self.assertLessEqual(takt * ruhe.FADE_STEPS, int(ruhe.FADE_SECONDS * 1000) + 200)


class KlangTest(unittest.TestCase):
    def test_paplay_lautstaerke(self):
        self.assertEqual(ruhe.volume_to_paplay(0), 0)
        self.assertEqual(ruhe.volume_to_paplay(100), 65536)
        self.assertEqual(ruhe.volume_to_paplay(50), 32768)
        self.assertEqual(ruhe.volume_to_paplay(45), 29491)
        self.assertEqual(ruhe.volume_to_paplay(200), 65536)

    def test_spieler_waehlen(self):
        self.assertEqual(ruhe.player_for(["paplay", "aplay"]), "paplay")
        self.assertEqual(ruhe.player_for(["aplay"]), "aplay")
        self.assertIsNone(ruhe.player_for([]))
        self.assertIsNone(ruhe.player_for(["ffplay"]))

    def test_befehl(self):
        self.assertEqual(
            ruhe.player_command("paplay", "/tmp/x.wav", 50),
            ["paplay", "--volume=32768", "/tmp/x.wav"],
        )
        self.assertEqual(ruhe.player_command("aplay", "/tmp/x.wav", 50), ["aplay", "-q", "/tmp/x.wav"])


class ZusammenfassungTest(unittest.TestCase):
    def test_zeilen(self):
        neu, _ = ruhe.start_timer(z(minutes=25, sound="feuer", sound_on=True, volume=35), JETZT)
        text = "\n".join(ruhe.summary(neu, JETZT + 60))
        self.assertIn("25 Minuten", text)
        self.assertIn("24:00", text)
        self.assertIn("Feuer", text)
        self.assertIn("Nicht stoeren: an", text)
        self.assertIn("Netzwerk: nicht noetig", text)


class AufgabentitelTest(unittest.TestCase):
    def test_normalize_titel(self):
        self.assertEqual(ruhe.normalize_titel("  Angebot \n schreiben "), "Angebot schreiben")
        self.assertEqual(ruhe.normalize_titel("x" * 500), "x" * ruhe.TITEL_MAX)
        self.assertEqual(ruhe.normalize_titel("a\x00b"), "ab")
        self.assertEqual(ruhe.normalize_titel(None), "")
        self.assertEqual(ruhe.normalize_titel(7), "")

    def test_set_titel(self):
        neu, meldung = ruhe.set_titel(z(), "Angebot schreiben")
        self.assertEqual(neu.titel, "Angebot schreiben")
        self.assertIn("Angebot schreiben", meldung)
        leer, meldung2 = ruhe.set_titel(neu, "   ")
        self.assertEqual(leer.titel, "")
        self.assertIn("Ohne Titel", meldung2)

    def test_titel_bleibt_beim_timer(self):
        zustand, _ = ruhe.start_timer(z(titel="Titel"), JETZT)
        self.assertEqual(zustand.titel, "Titel")
        self.assertTrue(ruhe.timer_running(zustand, JETZT + 1))
        nach_nullen, _ = ruhe.stop_timer(zustand)
        self.assertEqual(nach_nullen.titel, "Titel")

    def test_summary_nennt_die_aufgabe(self):
        text = "\n".join(ruhe.summary(z(titel="Angebot"), JETZT))
        self.assertIn("Aufgabe: Angebot", text)
        self.assertNotIn("Aufgabe:", "\n".join(ruhe.summary(z(), JETZT)))

    def test_titel_ueberlebt_neustart(self):
        daten = ruhe.Zustand(titel="Bleibt", minutes=50).to_dict()
        self.assertEqual(ruhe.Zustand.from_dict(daten).titel, "Bleibt")
        self.assertEqual(ruhe.Zustand.from_dict({"titel": 9}).titel, "")
        self.assertEqual(ruhe.Zustand.from_dict({"titel": "  a  b "}).titel, "a b")


def _ruhe_cli():
    from lucavis_cli import ruhe as ruhe_cli

    return ruhe_cli


class AufrufTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pfad = Path(self.tmp.name) / "ruhe.json"
        self.env = mock.patch.dict(os.environ, {"LUCAVIS_RUHE_STATE": str(self.pfad)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_aufgabe_startet_25_minuten(self):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = _ruhe_cli().main(["--aufgabe", "Angebot", "--minuten", "25", "--status"])
        self.assertEqual(code, 0)
        daten = json.loads(puffer.getvalue())
        self.assertEqual(daten["aufgabe"], "Angebot")
        self.assertEqual(daten["minutes"], 25)
        self.assertIsNotNone(daten["timer_ends_at"])
        gespeichert = json.loads(self.pfad.read_text(encoding="utf-8"))
        self.assertEqual(gespeichert["titel"], "Angebot")

    def test_befehl_des_tagesplans_passt_zum_parser(self):
        from lucavis_core import tagesplan

        befehl = tagesplan.jetzt_befehl("Angebot schreiben")
        args = _ruhe_cli().build_parser().parse_args(befehl[1:])
        self.assertEqual(args.aufgabe, "Angebot schreiben")
        self.assertEqual(args.minuten, tagesplan.JETZT_MINUTEN)


if __name__ == "__main__":
    unittest.main()
