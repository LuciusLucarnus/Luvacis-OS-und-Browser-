"""Tests fuer die Skripte und die Beweise: Trockenlauf, Browser-Tausch, Anleitung."""

import unittest

import _bootstrap

SCRIPTS = _bootstrap.SCRIPTS
LUCAVIS = _bootstrap.LUCAVIS


def lies(pfad) -> str:
    return pfad.read_text(encoding="utf-8")


def funktion(text: str, name: str) -> str:
    """Rumpf einer Shell-Funktion: von 'name() {' bis zur schliessenden '}'."""
    start = text.find(f"\n{name}() {{")
    if start < 0:
        return ""
    ende = text.find("\n}\n", start)
    return text[start:ende] if ende > 0 else text[start:]


class BuildSkriptTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(SCRIPTS / "build.sh")

    def test_trockenlauf_modus(self):
        self.assertIn("--trockenlauf", self.text)
        self.assertIn("LUCAVIS_TROCKENLAUF", self.text)
        self.assertIn("build-trockenlauf", self.text)
        self.assertIn("readonly LUCAVIS_TROCKENLAUF", self.text)

    def test_hilfe_und_unbekannte_option(self):
        self.assertIn("--hilfe|--help|-h", self.text)
        self.assertIn("Unbekannte Option", self.text)

    def test_testbaum_hat_alle_ordner(self):
        rumpf = funktion(self.text, "trockenlauf_baum")
        for ordner in ("live", "isolinux", "boot/grub", "EFI/boot", "casper"):
            self.assertIn(ordner, rumpf, ordner)
        self.assertIn("isolinux.bin", rumpf)
        self.assertIn("efi.img", rumpf)

    def test_trockenlauf_baut_beide_isos(self):
        rumpf = funktion(self.text, "trockenlauf")
        self.assertIn("build_bios_iso", rumpf)
        self.assertIn("build_uefi_iso", rumpf)
        self.assertIn("build_squashfs", rumpf)
        self.assertIn("apply_overlay", rumpf)
        self.assertIn("report", rumpf)

    def test_trockenlauf_zeigt_xorriso_ausgabe(self):
        self.assertIn("xorriso-bios.log", self.text)
        self.assertIn("xorriso-uefi.log", self.text)
        self.assertIn("unsquashfs -l \"$squash\"", self.text)
        self.assertNotIn("unsquashfs -l --", self.text)

    def test_trockenlauf_ohne_download(self):
        rumpf = funktion(self.text, "trockenlauf")
        for verboten in ("download_iso", "download_quest", "prepare_quest_repo"):
            self.assertNotIn(verboten, rumpf, verboten)


class BrowserWechselTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(SCRIPTS / "neutralen-browser-ersetzen.sh")

    def test_optionen(self):
        self.assertIn("--root", self.text)
        self.assertIn("--paket", self.text)
        self.assertIn("--hilfe", self.text)
        self.assertIn("fake_root", self.text)

    def test_fake_root_schreibt_nicht_ins_system(self):
        rumpf = funktion(self.text, "fake_root")
        self.assertIn("dpkg-deb -x", rumpf)
        self.assertIn("mimeapps.list", rumpf)
        self.assertNotIn("dpkg -i", rumpf)

    def test_drei_link_typen_und_menue(self):
        self.assertIn("x-scheme-handler/http", self.text)
        self.assertIn("x-scheme-handler/https", self.text)
        self.assertIn("text/html", self.text)
        self.assertIn("usr/share/applications", self.text)

    def test_abbruch_bei_fehlendem_paket(self):
        self.assertIn("Kein Paket Lucavis-*.deb", self.text)
        self.assertIn("Das Paket fehlt", self.text)

    def test_abbruch_bei_falscher_groesse(self):
        self.assertIn("KNOWN_BYTES", self.text)
        self.assertIn("erwartet sind", self.text)


class BrowserPruefskriptTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(SCRIPTS / "browser-tausch-pruefen.sh")

    def test_baut_paket_mit_beiden_wegen(self):
        self.assertIn("dpkg-deb --build", self.text)
        self.assertIn("baue_paket_ar", self.text)
        self.assertIn("ar rc", self.text)
        self.assertIn("control.tar.gz", self.text)

    def test_kontrolliert_alles(self):
        for stelle in (
            "lucavis-browser.desktop",
            "usr/bin/lucavis-browser",
            "x-scheme-handler/http",
            "x-scheme-handler/https",
            "text/html",
            "Kein Paket Lucavis-*.deb",
            "Das Paket fehlt",
            "erwartet sind 101372028",
        ):
            self.assertIn(stelle, self.text, stelle)


class BeweisDateienTest(unittest.TestCase):
    def test_anleitung_fuer_den_ersten_start(self):
        pfad = LUCAVIS / "ERSTER-START.md"
        self.assertTrue(pfad.is_file())
        text = lies(pfad)
        for schritt in (
            "Pruefbericht",
            "Ruhe-Ecke",
            "Medien-Ecke",
            "Profil",
            "Quest",
            "Standardbrowser",
            "Einstellungen",
        ):
            self.assertIn(schritt, text, schritt)
        self.assertIn("sudo bash os/scripts/build.sh", text)
        self.assertIn("lucavis-pruefbericht --json", text)
        self.assertIn("Fehler bedeutet", text)

    def test_logs_der_trockenlaeufe(self):
        ordner = LUCAVIS / "pruefungen"
        self.assertTrue((ordner / "README.md").is_file())
        trocken = lies(ordner / "trockenlauf.log")
        self.assertIn("Trockenlauf ist durch.", trocken)
        self.assertIn("Lucavis-ISO 1.0 ist fertig.", trocken)
        self.assertIn("completed successfully.", trocken)
        self.assertIn("SHA-256:", trocken)
        for name in ("browser-tausch.log", "browser-tausch-ar.log"):
            text = lies(ordner / name)
            self.assertIn("Alle Pruefungen sind gruen.", text, name)
            self.assertIn("[ok] Standard fuer text/html", text, name)

    def test_bauausgaben_sind_ignoriert(self):
        text = lies(LUCAVIS / ".gitignore")
        self.assertIn("build/", text)
        self.assertIn("build-trockenlauf/", text)


if __name__ == "__main__":
    unittest.main()
