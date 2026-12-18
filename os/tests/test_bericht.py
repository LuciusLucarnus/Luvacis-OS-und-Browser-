"""Tests fuer scripts/bericht.sh.

Der Bericht darf keine Zahl erfinden. Die Tests geben deshalb Logs mit
bekannten Werten vor und pruefen, dass genau diese Werte im Bericht stehen.
"""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import _bootstrap

SKRIPT = _bootstrap.SCRIPTS / "bericht.sh"
README = _bootstrap.LUCAVIS / "README.md"

GRUEN = "Ran 42 tests in 0.4s\n\nOK\n"
ROT = "Ran 7 tests in 0.2s\n\nFAILED (failures=2)\n\n2 Pruefung(en) sind fehlgeschlagen.\n"
TROCKEN = (
    "  Squashfs: 111 Bytes (/x)\n"
    "  Overlay im Squashfs: 3 Dateien unter usr/local/lib/lucavis\n"
    "  lucavisos-1.0-bios.iso: 222 Bytes\n"
    "  lucavisos-1.0-uefi.iso: 333 Bytes\n"
)


class BerichtTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.wurzel = Path(self.tmp.name)
        self.aus = self.wurzel / "aus"
        self.aus.mkdir()
        self.laeufe = 0

    def datei(self, name: str, inhalt: str) -> Path:
        pfad = self.wurzel / name
        pfad.write_text(inhalt, encoding="utf-8")
        return pfad

    def apps(self, zeilen: list[str]) -> Path:
        return self.datei("apps.tsv", "\n".join(zeilen) + "\n")

    def bericht(self, *argumente: str) -> subprocess.CompletedProcess:
        self.laeufe += 1
        return subprocess.run(
            ["bash", str(SKRIPT), "--ausgabe-ordner", str(self.aus), *argumente],
            capture_output=True,
            text=True,
            timeout=180,
        )

    def standard(self, pruefen: str = GRUEN, trocken: str = TROCKEN, apps=None):
        return self.bericht(
            "--pruefen-log", str(self.datei("pruef.log", pruefen)),
            "--trockenlauf-log", str(self.datei("trocken.log", trocken)),
            "--trockenlauf-dir", str(self.wurzel / "leer"),
            "--apps-datei", str(apps or self.apps(["Einstellungen\t1.4\tTheme und Sprache.\tlucavis-einstellungen --status"])),
        )

    def md(self) -> str:
        return (self.aus / "BERICHT.md").read_text(encoding="utf-8")

    def html(self) -> str:
        return (self.aus / "BERICHT.html").read_text(encoding="utf-8")

    # -- Grundlauf ---------------------------------------------------------

    def test_schreibt_beide_dateien(self):
        ergebnis = self.standard()
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertTrue((self.aus / "BERICHT.md").is_file())
        self.assertTrue((self.aus / "BERICHT.html").is_file())

    def test_pflichtabschnitte_markdown(self):
        self.standard()
        text = self.md()
        for abschnitt in (
            "## In zwei Minuten",
            "## Pruefungen",
            "## Trockenlauf",
            "## Die Apps",
            "## Was noch nie auf echter Hardware lief",
            "## So entsteht dieser Bericht",
        ):
            self.assertIn(abschnitt, text, abschnitt)

    def test_version_und_runde_aus_model(self):
        self.standard()
        text = self.md()
        self.assertIn("Lucavis 1.0 (Lucavis)", text)
        # Die Runde kommt aus model.py; der Test liest sie dort, statt sie
        # in jeder Runde von Hand nachzuziehen.
        model = (_bootstrap.LIB / "lucavis_core" / "model.py").read_text(encoding="utf-8")
        runde = re.search(r'^LUCAVIS_RUNDE = (\d+)$', model, re.M).group(1)
        self.assertIn(f"Runde {runde}", text)

    def test_testzahl_aus_log(self):
        self.standard()
        self.assertIn("| Tests | 42 |", self.md())
        self.assertIn("42", self.html())

    def test_trockenlauf_werte_aus_log(self):
        self.standard()
        text = self.md()
        self.assertIn("| Squashfs | 111 Bytes |", text)
        self.assertIn("| Overlay im Squashfs | 3 Dateien |", text)
        self.assertIn("| BIOS-ISO | 222 Bytes |", text)
        self.assertIn("| UEFI-ISO | 333 Bytes |", text)
        for wert in ("111", "222", "333", "3 Dateien"):
            self.assertIn(wert, self.html())

    def test_keine_erfundenen_zahlen(self):
        self.standard()
        text = self.md()
        for fremd in ("3145728", "2617344", "102400", "1101"):
            self.assertNotIn(fremd, text)

    def test_manipuliertes_log_aendert_den_bericht(self):
        self.standard(pruefen="Ran 777 tests in 9s\n\nOK\n", trocken=TROCKEN.replace("111", "555"))
        text = self.md()
        self.assertIn("| Tests | 777 |", text)
        self.assertIn("| Squashfs | 555 Bytes |", text)
        self.assertNotIn("42", text)

    def test_fehlende_werte_werden_benannt(self):
        self.standard(trocken="nur Muell\n")
        text = self.md()
        self.assertIn("keine Angabe", text)
        self.assertNotIn("Squashfs | 111", text)

    def test_pruefsummen_aus_sha256sums(self):
        ordner = self.wurzel / "tl"
        ordner.mkdir()
        (ordner / "lucavisos-1.0-bios.iso").write_text("bios", encoding="utf-8")
        (ordner / "lucavisos-1.0-uefi.iso").write_text("uefi", encoding="utf-8")
        summen = subprocess.run(["sha256sum", "lucavisos-1.0-bios.iso"], cwd=ordner,
                                capture_output=True, text=True, check=True).stdout
        summen += subprocess.run(["sha256sum", "lucavisos-1.0-uefi.iso"], cwd=ordner,
                                 capture_output=True, text=True, check=True).stdout
        (ordner / "SHA256SUMS").write_text(summen, encoding="utf-8")
        self.bericht(
            "--pruefen-log", str(self.datei("pruef.log", GRUEN)),
            "--trockenlauf-log", str(self.datei("trocken.log", TROCKEN)),
            "--trockenlauf-dir", str(ordner),
            "--apps-datei", str(self.apps(["A\t1.0\tText.\tlucavis-a --status"])),
        )
        text = self.md()
        self.assertIn("geprueft, alle Dateien stimmen", text)
        self.assertIn(summen.split()[0], text)

    def test_apps_aus_datei(self):
        self.standard()
        text = self.md()
        self.assertIn("### Einstellungen", text)
        self.assertIn("Version: 1.4", text)
        self.assertIn("`lucavis-einstellungen --status`", text)
        self.assertIn('href="#die-apps"', self.html())

    def test_apps_echt_aus_help(self):
        ergebnis = self.bericht(
            "--pruefen-log", str(self.datei("pruef.log", GRUEN)),
            "--trockenlauf-log", str(self.datei("trocken.log", TROCKEN)),
            "--trockenlauf-dir", str(self.wurzel / "leer"),
        )
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        text = self.md()
        self.assertIn("### Klangraum", text)
        self.assertIn("### EVE", text)
        self.assertIn("lucavis-klangraum --status", text)
        self.assertIn("model.py: KLANGRAUM_VERSION", text)
        # Der Befehl muss der echte Programmname sein, nicht der Modulname.
        self.assertIn("`lucavis-medien-ecke --text`", text)
        self.assertIn("`lucavis-ruhe-ecke --status`", text)
        self.assertIn("`lucavis-suche --text Fokus`", text)
        self.assertIn("`lucavis-aktualisieren --pruefen`", text)
        self.assertNotIn("lucavis-medien --text", text)

    def test_keine_pycache_im_overlay(self):
        text = SKRIPT.read_text(encoding="utf-8")
        self.assertIn("PYTHONPYCACHEPREFIX", text)
        self.assertNotIn("__pycache__", self.md() if (self.aus / "BERICHT.md").exists() else "")

    def test_stub_boot_zaehlt_nicht_als_echter_boot(self):
        (self.aus / "boot-test.log").write_text(
            "Boot-Test: Laeufe mit Stub-QEMU.\nBoot-Test bios ist bestanden.\n",
            encoding="utf-8")
        self.standard()
        self.assertIn("nur mit Stub-QEMU geprueft, nicht echt", self.md())

    def test_grenzen_aus_logs(self):
        (self.aus / "boot-test.log").write_text(
            "Ein echter QEMU-Boot lief hier nicht. QEMU fehlt.\n"
            "=== 8. Ohne GTK\n"
            "Der Ton wurde nicht gehoert.\n", encoding="utf-8")
        self.standard()
        text = self.md()
        self.assertIn("## Was noch nie auf echter Hardware lief", text)
        self.assertIn("boot-test.log:1", text)
        self.assertIn("boot-test.log:3", text)
        # Ueberschriften aus den Logs sind kein Beleg.
        self.assertNotIn("=== 8", text)

    # -- Rot ---------------------------------------------------------------

    def test_rot_schreibt_klaren_text_und_exit_1(self):
        ergebnis = self.standard(pruefen=ROT)
        self.assertEqual(ergebnis.returncode, 1)
        text = self.md()
        self.assertIn("## Pruefungen rot", text)
        self.assertIn("Die Pruefungen sind rot.", text)
        self.assertNotIn("| Tests | 7 |", text)
        self.assertNotIn("| Tests | 42 |", text)
        self.assertIn("Pruefungen rot", self.html())

    def test_rot_ohne_testzahl_im_log(self):
        ergebnis = self.standard(pruefen="irgendwas ist kaputt\n")
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("## Pruefungen rot", self.md())

    def test_rot_schreibt_keine_schoenen_zahlen(self):
        self.standard(pruefen=ROT)
        text = self.md()
        self.assertIn("rot, siehe oben", text)
        self.assertNotIn("alle gruen", text)

    # -- HTML --------------------------------------------------------------

    def test_html_ohne_externe_quellen(self):
        self.standard()
        text = self.html()
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)
        self.assertNotIn("<script", text.lower())
        self.assertNotIn("<link", text.lower())
        self.assertNotIn("@import", text.lower())
        self.assertNotIn("<img", text.lower())

    def test_html_grundgeruest(self):
        self.standard()
        text = self.html()
        self.assertIn('lang="de"', text)
        self.assertIn('name="viewport"', text)
        self.assertIn("<style>", text)
        self.assertIn("@media (max-width: 600px)", text)
        self.assertIn("<nav", text)
        self.assertIn("max-width: 46rem", text)

    def test_html_inhaltsverzeichnis(self):
        self.standard()
        text = self.html()
        for name, kennung in (
            ("In zwei Minuten", "in-zwei-minuten"),
            ("Die Apps", "die-apps"),
            ("Trockenlauf", "trockenlauf"),
        ):
            self.assertIn(f'<a href="#{kennung}">{name}</a>', text)
            self.assertIn(f'id="{kennung}"', text)

    def test_html_und_markdown_gleichwertig(self):
        self.standard()
        md, seite = self.md(), self.html()
        md_abschnitte = re.findall(r"^## (.+)$", md, re.M)
        self.assertGreaterEqual(len(md_abschnitte), 5)
        for abschnitt in md_abschnitte:
            self.assertIn(f">{abschnitt}</h2>", seite, abschnitt)
        for zahl in ("42", "111", "222", "333"):
            self.assertIn(zahl, md)
            self.assertIn(zahl, seite)

    def test_html_maskiert_beschreibung(self):
        self.standard(apps=self.apps(["Böse\t1.0\tEin <b>Test</b> & mehr.\tlucavis-x --status"]))
        seite = self.html()
        self.assertNotIn("<b>Test</b>", seite)
        self.assertIn("&lt;b&gt;Test&lt;/b&gt;", seite)
        self.assertIn("&amp; mehr", seite)

    # -- Aufruf ------------------------------------------------------------

    def test_hilfe(self):
        ergebnis = subprocess.run(["bash", str(SKRIPT), "--hilfe"],
                                  capture_output=True, text=True, timeout=30)
        self.assertEqual(ergebnis.returncode, 0)
        self.assertIn("--pruefen-log", ergebnis.stdout)

    def test_unbekannte_option(self):
        ergebnis = subprocess.run(["bash", str(SKRIPT), "--zuviel"],
                                  capture_output=True, text=True, timeout=30)
        self.assertEqual(ergebnis.returncode, 2)

    def test_fehlendes_log(self):
        ergebnis = subprocess.run(
            ["bash", str(SKRIPT), "--ausgabe-ordner", str(self.aus),
             "--pruefen-log", str(self.wurzel / "weg.log")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("Log fehlt", ergebnis.stderr)


class ReadmeTest(unittest.TestCase):
    def test_abschnitt_wo_steht_lucavis(self):
        text = README.read_text(encoding="utf-8")
        self.assertIn("## Wo steht Lucavis gerade?", text)
        self.assertIn("pruefungen/BERICHT.md", text)
        self.assertIn("pruefungen/BERICHT.html", text)


if __name__ == "__main__":
    unittest.main()
