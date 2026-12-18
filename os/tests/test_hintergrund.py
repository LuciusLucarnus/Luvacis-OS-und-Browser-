"""Tests fuer Runde 27: Hintergrund als PNG und der Beweis im Lauf.

Zwei Programme sind neu:

    scripts/hintergrund-bauen.py  baut das Bild beim Bau als PNG
    scripts/bild-pruefen.py       bewertet den VNC-Abzug (Farben, Mehrheit)

Dazu kommt die Verdrahtung: build.sh, xfconf, Sitzung, Gast-Test, Boot-Test
und der Workflow.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

NOVAOS = Path(__file__).resolve().parent.parent
SKRIPTE = NOVAOS / "scripts"
OVERLAY = NOVAOS / "overlay"
WORKFLOW = NOVAOS.parent / ".github" / "workflows" / "lucavis-iso.yml"

BAUEN = SKRIPTE / "hintergrund-bauen.py"
PRUEFEN = SKRIPTE / "bild-pruefen.py"


def lies(pfad: Path) -> str:
    return pfad.read_text(encoding="utf-8")


def ppm_bauen(breite: int, hoehe: int, farben: list[tuple[int, int, int]]) -> bytes:
    """Baut ein P6-PPM; die Farben werden der Reihe nach gefuellt."""
    kopf = f"P6\n{breite} {hoehe}\n255\n".encode("ascii")
    pixel = bytearray()
    for i in range(breite * hoehe):
        pixel += bytes(farben[i % len(farben)])
    return kopf + bytes(pixel)


class HintergrundBauenTest(unittest.TestCase):
    """Das Bild muss ein echtes PNG in Bildschirmgroesse sein."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ziel = Path(cls.tmp.name) / "hintergrund.png"
        cls.ergebnis = subprocess.run(
            [sys.executable, str(BAUEN), "--ausgabe", str(cls.ziel)],
            capture_output=True,
            text=True,
            check=False,
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_lauf_ist_gruen(self):
        self.assertEqual(self.ergebnis.returncode, 0, self.ergebnis.stderr)

    def test_datei_ist_ein_png(self):
        self.assertTrue(self.ziel.is_file())
        self.assertTrue(self.ziel.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_groesse_ist_1280x800(self):
        self.assertIn("breite=1280 hoehe=800", self.ergebnis.stdout)

    def test_hat_viele_farben(self):
        # Ein Verlauf plus Bahn plus Ring: deutlich mehr als zwei Farben.
        self.assertIn("farben=", self.ergebnis.stdout)
        zahl = int(self.ergebnis.stdout.split("farben=")[1].split()[0])
        self.assertGreater(zahl, 1000)

    def test_datei_bleibt_klein(self):
        self.assertLess(self.ziel.stat().st_size, 2_000_000)

    def test_png_kopf_wird_gelesen(self):
        ergebnis = subprocess.run(
            [sys.executable, str(PRUEFEN), "--png", str(self.ziel)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("PNG-BILD breite=1280 hoehe=800", ergebnis.stdout)

    def test_falsche_groesse_wird_abgelehnt(self):
        ergebnis = subprocess.run(
            [sys.executable, str(BAUEN), "--ausgabe", str(self.ziel), "--breite", "0"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 2)


class BildPruefenTest(unittest.TestCase):
    """Der Abzug muss mehr als zwei Farben haben, und nicht schwarz sein."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ordner = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def lauf(self, daten: bytes) -> subprocess.CompletedProcess:
        pfad = self.ordner / "bild.ppm"
        pfad.write_bytes(daten)
        return subprocess.run(
            [sys.executable, str(PRUEFEN), "--datei", str(pfad)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_schwarzes_bild_ist_nein(self):
        ergebnis = self.lauf(ppm_bauen(8, 8, [(0, 0, 0)]))
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("urteil=nein", ergebnis.stdout)
        self.assertIn("dominant=0,0,0", ergebnis.stdout)

    def test_schwarze_mehrheit_ist_nein(self):
        # Drei Farben, aber fast alles schwarz: das ist kein Hintergrund.
        farben = [(0, 0, 0)] * 20 + [(200, 100, 50), (10, 90, 200)]
        ergebnis = self.lauf(ppm_bauen(8, 8, farben))
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("haeufigste Farbe ist schwarz", ergebnis.stdout)

    def test_zwei_farben_sind_nein(self):
        ergebnis = self.lauf(ppm_bauen(8, 8, [(255, 0, 0), (0, 0, 0)]))
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("nur 2 Farben", ergebnis.stdout)

    def test_buntes_bild_ist_ok(self):
        farben = [(10, 20, 30), (40, 50, 60), (70, 80, 90), (200, 210, 220)]
        ergebnis = self.lauf(ppm_bauen(8, 8, farben))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout)
        self.assertIn("urteil=ok", ergebnis.stdout)
        self.assertIn("farben=4", ergebnis.stdout)

    def test_anteil_steht_im_protokoll(self):
        ergebnis = self.lauf(ppm_bauen(10, 10, [(1, 2, 3), (4, 5, 6), (7, 8, 9)]))
        self.assertIn("anteil=", ergebnis.stdout)
        self.assertIn("%", ergebnis.stdout)

    def test_kein_ppm_ist_ein_fehler(self):
        ergebnis = self.lauf(b"kein bild")
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("kein P6-PPM", ergebnis.stderr)

    def test_fehlende_datei_ist_ein_fehler(self):
        ergebnis = subprocess.run(
            [sys.executable, str(PRUEFEN), "--datei", str(self.ordner / "fehlt.ppm")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ergebnis.returncode, 2)


class VerdrahtungTest(unittest.TestCase):
    """Bild im ISO, Hintergrund fuer jeden Monitor, Urteil im Protokoll."""

    def test_build_baut_das_png(self):
        bau = lies(SKRIPTE / "build.sh")
        self.assertIn("hintergrund-bauen.py", bau)
        self.assertIn("hintergrund_anlegen", bau)
        self.assertIn("usr/share/backgrounds/lucavis/lucavis-hintergrund.png", bau)

    def test_build_prueft_das_bild_im_iso(self):
        # Runde 27: Die Dateien liegen im Squashfs. Darum wird das Squashfs
        # aus dem ISO geholt und das PNG mit unsquashfs gelesen.
        bau = lies(SKRIPTE / "build.sh")
        self.assertIn("pruefe_hintergrund_im_iso", bau)
        self.assertIn("-extract /live/filesystem.squashfs", bau)
        self.assertIn("unsquashfs -cat", bau)
        self.assertEqual(bau.count("pruefe_hintergrund_im_iso\n"), 2)

    def test_xfconf_nennt_das_png(self):
        text = lies(
            OVERLAY
            / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml"
        )
        self.assertIn("lucavis-hintergrund.png", text)
        self.assertIn('name="image-show" type="bool" value="true"', text)
        self.assertNotIn("last-image\" type=\"string\" value=\"/usr/share/backgrounds/lucavis/lucavis-hintergrund.svg", text)

    def test_setzprogramm_kennt_jeden_ausgang(self):
        text = lies(OVERLAY / "usr/local/bin/lucavis-hintergrund-setzen")
        self.assertIn("lucavis-hintergrund.png", text)
        self.assertIn("monitor$ausgang", text)
        self.assertIn("image-show", text)
        self.assertIn("HINTERGRUND quelle=", text)

    def test_sitzung_ruft_das_setzprogramm(self):
        text = lies(OVERLAY / "usr/local/bin/lucavis-sitzung-marke")
        self.assertIn("lucavis-hintergrund-setzen", text)
        # Runde 27: jede Zeile ins Journal, nicht nur die letzte. Sonst
        # fehlen die gesetzten xfconf-Werte im Protokoll.
        self.assertNotIn("lucavis-hintergrund-setzen 2>&1 | tail -n1", text)
        self.assertIn("while IFS= read -r zeile", text)

    def test_gast_test_setzt_den_hintergrund_zurueck(self):
        text = lies(OVERLAY / "usr/local/bin/lucavis-bild-und-fenster-test")
        stelle = text.index("lucavis-hintergrund-setzen")
        self.assertLess(stelle, text.index("LUCAVIS-TEST fertig"))

    def test_boot_test_bewertet_den_abzug(self):
        text = lies(SKRIPTE / "boot-test.sh")
        self.assertIn("bild-pruefen.py", text)
        self.assertIn("Bild nach dem Hintergrund:", text)

    def test_setzprogramm_startet_xfdesktop_neu(self):
        # Runde 27: ein Signal allein hat den Abzug nicht bunt gemacht.
        text = lies(OVERLAY / "usr/local/bin/lucavis-hintergrund-setzen")
        self.assertIn("pkill -x xfdesktop", text)
        self.assertIn("nohup xfdesktop", text)
        self.assertIn("HINTERGRUND-WERTE", text)

    def test_qxl_versuch_bekommt_enter(self):
        text = lies(SKRIPTE / "boot-test.sh")
        self.assertIn("sendkey ret", text)
        self.assertIn("probe_mon", text)

    def test_fbdev_nimmt_efifb(self):
        # Runde 28: vga=0x361 ist abgehakt, der fbdev-Weg laeuft ueber efifb.
        text = lies(SKRIPTE / "boot-test.sh")
        self.assertIn("video=efifb", text)
        self.assertNotIn("vga=0x361 lucavis.fbdev", text)

    def test_workflow_hat_qxl(self):
        text = lies(WORKFLOW)
        self.assertIn("qemu-system-modules-spice", text)

    def test_runde_ist_28(self):
        text = lies(OVERLAY / "usr/local/lib/lucavis/lucavis_core/model.py")
        self.assertIn("LUCAVIS_RUNDE = 28", text)


if __name__ == "__main__":
    unittest.main()
