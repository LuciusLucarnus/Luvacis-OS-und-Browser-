"""Tests fuer Runde 28: Bildschirmfoto, Nachtlicht, Hintergrund-Beweis.

Drei Dinge werden geprueft:

    lucavis_core/foto.py        XWD lesen, PNG schreiben, Name mit Zeitstempel
    lucavis_core/nachtlicht.py  Stärke zu Gamma, Zeitfenster, Konfiguration
    die Verdrahtung             Tasten, Autostart, feh im ISO, Urteil im Lauf
"""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import foto, nachtlicht

NOVAOS = Path(__file__).resolve().parent.parent
SKRIPTE = NOVAOS / "scripts"
OVERLAY = NOVAOS / "overlay"


def lies(pfad: Path) -> str:
    return pfad.read_text(encoding="utf-8")


def xwd_bauen(breite: int, hoehe: int, farben: list[tuple[int, int, int]]) -> bytes:
    """Baut ein XWD wie xwd -root: 25 Felder, dann die Pixel (BGRX)."""
    schritt = breite * 4
    pixel = bytearray()
    for i in range(breite * hoehe):
        rot, gruen, blau = farben[i % len(farben)]
        pixel += bytes((blau, gruen, rot, 0))
    kopf = struct.pack(
        ">25I",
        100, 7, 2, 24, breite, hoehe, 0, 0, 32, 0, 32, 32, schritt, 5,
        0xFF0000, 0xFF00, 0xFF, 8, 0, 0, breite, hoehe, 0, 0, 0,
    )
    return kopf + bytes(pixel)


class FotoTest(unittest.TestCase):
    def test_xwd_wird_gelesen(self):
        bild = foto.xwd_lesen(xwd_bauen(4, 2, [(255, 0, 0)]))
        self.assertEqual((bild.breite, bild.hoehe), (4, 2))
        self.assertEqual(bild.rgb[:3], bytes((255, 0, 0)))

    def test_zwei_farben_kommen_an(self):
        bild = foto.xwd_lesen(xwd_bauen(2, 1, [(10, 20, 30), (40, 50, 60)]))
        self.assertEqual(bild.rgb, bytes((10, 20, 30, 40, 50, 60)))

    def test_kurzer_abzug_ist_ein_fehler(self):
        with self.assertRaises(foto.FotoFehler):
            foto.xwd_lesen(b"zu kurz")

    def test_png_hat_richtigen_kopf(self):
        daten = foto.png_schreiben(foto.xwd_lesen(xwd_bauen(8, 4, [(1, 2, 3)])))
        self.assertTrue(daten.startswith(b"\x89PNG\r\n\x1a\n"))
        breite, hoehe = struct.unpack(">II", daten[16:24])
        self.assertEqual((breite, hoehe), (8, 4))

    def test_dateiname_hat_zeitstempel(self):
        name = foto.dateiname(0.0)
        self.assertTrue(name.startswith("Bildschirmfoto-"))
        self.assertTrue(name.endswith(".png"))
        self.assertEqual(len(name), len("Bildschirmfoto-1970-01-01-000000.png"))

    def test_fensterfoto_heisst_anders(self):
        self.assertTrue(foto.dateiname(0.0, fenster=True).startswith("Fensterfoto-"))

    def test_gleicher_name_bekommt_nummer(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = Path(tmp)
            (ordner / foto.dateiname(0.0)).write_bytes(b"x")
            zweiter = foto.ziel_pfad(ordner, 0.0)
            self.assertTrue(zweiter.name.endswith("-2.png"))

    def test_speichern_schreibt_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = foto.foto_speichern(xwd_bauen(6, 3, [(9, 9, 9)]), tmp, 0.0)
            self.assertTrue(ziel.is_file())
            self.assertTrue(ziel.read_bytes().startswith(b"\x89PNG"))

    def test_ordner_ist_bilder(self):
        self.assertEqual(foto.ordner_waehlen("/home/lucavis"), Path("/home/lucavis/Bilder"))


class NachtlichtTest(unittest.TestCase):
    def test_gamma_bei_null_ist_neutral(self):
        self.assertEqual(nachtlicht.gamma_fuer(0), (1.0, 1.0, 1.0))

    def test_gamma_wird_waermer(self):
        rot, gruen, blau = nachtlicht.gamma_fuer(100)
        self.assertEqual(rot, 1.0)
        self.assertLess(gruen, 1.0)
        self.assertLess(blau, gruen)

    def test_gamma_text_fuer_xrandr(self):
        self.assertEqual(nachtlicht.gamma_text(0), "1.000:1.000:1.000")
        self.assertEqual(nachtlicht.gamma_text(100), "1.000:0.800:0.550")

    def test_staerke_wird_begrenzt(self):
        self.assertEqual(nachtlicht.staerke_begrenzen(500), 100)
        self.assertEqual(nachtlicht.staerke_begrenzen(-3), 0)
        self.assertEqual(nachtlicht.staerke_begrenzen("quatsch"), nachtlicht.STAERKE_STANDARD)

    def test_zeit_wird_gelesen(self):
        self.assertEqual(nachtlicht.uhrzeit_minuten("21:00"), 1260)
        self.assertEqual(nachtlicht.uhrzeit_minuten("07:30"), 450)
        self.assertEqual(nachtlicht.uhrzeit_minuten("25:00"), -1)
        self.assertEqual(nachtlicht.uhrzeit_minuten("abc"), -1)

    def test_fenster_ueber_mitternacht(self):
        # 22:00 Ortszeit liegt im Fenster 21:00 bis 07:00.
        import time as zeitmodul

        lokal = zeitmodul.localtime()
        # Feste Uhrzeiten statt der aktuellen Zeit: der Test lief sonst nur
        # abends gruen und mittags rot.
        abend = zeitmodul.mktime((lokal.tm_year, lokal.tm_mon, lokal.tm_mday, 22, 0, 0, 0, 0, -1))
        self.assertEqual(nachtlicht.im_fenster(abend), True)
        # 12:00 liegt draussen.
        mittag = zeitmodul.mktime((lokal.tm_year, lokal.tm_mon, lokal.tm_mday, 12, 0, 0, 0, 0, -1))
        self.assertFalse(nachtlicht.im_fenster(mittag))

    def test_fenster_gleich_start_und_ende_ist_aus(self):
        self.assertFalse(nachtlicht.im_fenster(0.0, "21:00", "21:00"))

    def test_konfiguration_bleibt_erhalten(self):
        with tempfile.TemporaryDirectory() as tmp:
            einstellung = nachtlicht.Nachtlicht(an=True, staerke=70, von="20:00", bis="06:30")
            nachtlicht.speichern(einstellung, tmp)
            gelesen = nachtlicht.laden(tmp)
            self.assertEqual(gelesen, einstellung)

    def test_kaputte_datei_gibt_standard(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = nachtlicht.pfad(tmp)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text("{kaputt", encoding="utf-8")
            self.assertEqual(nachtlicht.laden(tmp), nachtlicht.Nachtlicht())

    def test_anwenden_setzt_einen_bildschirm(self):
        aufrufe: list[list[str]] = []

        def run(befehl):
            aufrufe.append(list(befehl))
            if befehl[:2] == ["xrandr", "--current"]:
                return 0, "Screen 0: 1280x800\nVirtual-1 connected primary 1280x800+0+0\n"
            return 0, ""

        zeilen = nachtlicht.anwenden(run, nachtlicht.Nachtlicht(an=True, staerke=100))
        self.assertEqual(aufrufe[-1], ["xrandr", "--output", "Virtual-1", "--gamma", "1.000:0.800:0.550"])
        self.assertIn("ergebnis=ok", zeilen[0])

    def test_aus_setzt_gamma_zurueck(self):
        aufrufe: list[list[str]] = []

        def run(befehl):
            aufrufe.append(list(befehl))
            if befehl[:2] == ["xrandr", "--current"]:
                return 0, "DP-1 connected 1920x1080+0+0\n"
            return 0, ""

        nachtlicht.anwenden(run, nachtlicht.Nachtlicht(an=False))
        self.assertEqual(aufrufe[-1], ["xrandr", "--output", "DP-1", "--gamma", "1.000:1.000:1.000"])

    def test_ohne_bildschirm_kommt_eine_meldung(self):
        def run(befehl):
            return 1, ""

        zeilen = nachtlicht.anwenden(run, nachtlicht.Nachtlicht(an=True))
        self.assertIn("kein bildschirm", zeilen[0])


class VerdrahtungTest(unittest.TestCase):
    def test_foto_tasten_stehen_in_der_sitzung(self):
        text = lies(
            OVERLAY
            / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml"
        )
        self.assertIn('name="Print" type="string" value="lucavis-foto"', text)
        self.assertIn("&lt;Alt&gt;Print", text)
        self.assertIn("lucavis-foto --fenster", text)

    def test_autostart_der_wache(self):
        text = lies(OVERLAY / "etc/xdg/autostart/lucavis-nachtlicht.desktop")
        self.assertIn("lucavis-nachtlicht --wache", text)

    def test_feh_kommt_ins_iso(self):
        bau = lies(SKRIPTE / "build.sh")
        self.assertIn("xserver-xorg-video-fbdev feh)", bau)
        self.assertIn("for werkzeug in xdotool wmctrl xsetroot xwd feh", bau)

    def test_hintergrund_nimmt_feh_zuerst(self):
        text = lies(OVERLAY / "usr/local/bin/lucavis-hintergrund-setzen")
        self.assertIn("feh --no-fehbg --bg-fill", text)
        self.assertLess(text.index("feh"), text.index("xfconf-query"))

    def test_urteil_verlangt_flaeche(self):
        pruef = lies(SKRIPTE / "bild-pruefen.py")
        self.assertIn("BUNT_MINIMUM = 10.0", pruef)
        self.assertIn("bunt=", pruef)

    def test_programme_sind_da(self):
        for name in ("lucavis-foto", "lucavis-nachtlicht"):
            self.assertTrue((OVERLAY / "usr/local/bin" / name).is_file(), name)

    def test_bios_bleibt_erlaubt(self):
        # Lauf 30 war rot, weil die Variante "bios" abgelehnt wurde.
        text = lies(SKRIPTE / "boot-test.sh")
        self.assertIn('[[ "$basis" == "uefi" || "$basis" == "bios" ]]', text)
        self.assertIn("fbdev gibt es nur als uefi-fbdev", text)

    def test_runde_ist_28(self):
        text = lies(OVERLAY / "usr/local/lib/lucavis/lucavis_core/model.py")
        self.assertIn("LUCAVIS_RUNDE = 28", text)


if __name__ == "__main__":
    unittest.main()
