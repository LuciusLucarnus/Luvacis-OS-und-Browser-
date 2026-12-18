"""Tests fuer den GitHub-Workflow, der das echte ISO baut.

Kein PyYAML in der Pruefkette: die Struktur wird ueber Zeilen und Einrueckung
geprueft. Das reicht fuer die Pflichtfelder und die SHA-Pruefung.
"""

import re
import unittest

import _bootstrap

WORKFLOW = _bootstrap.REPO / ".github/workflows/lucavis-iso.yml"
BUILD = _bootstrap.SCRIPTS / "build.sh"
ANLEITUNG = _bootstrap.LUCAVIS / "ISO-BAUEN.md"
ARBEITSBRANCH = "main"


def lies(pfad) -> str:
    return pfad.read_text(encoding="utf-8")


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(WORKFLOW)

    def test_datei_und_name(self):
        self.assertTrue(WORKFLOW.is_file())
        self.assertTrue(self.text.startswith("name: "))

    def test_ausloeser_nur_manuell_und_push(self):
        self.assertIn("workflow_dispatch:", self.text)
        self.assertIn("push:", self.text)
        self.assertNotIn("schedule:", self.text)
        self.assertNotIn("cron:", self.text)
        self.assertIn(ARBEITSBRANCH, self.text)

    def test_branch_steht_unter_push(self):
        push = self.text.split("push:", 1)[1].split("permissions:", 1)[0]
        self.assertIn("branches:", push)
        self.assertIn(ARBEITSBRANCH, push)

    def test_runner_und_rechte(self):
        self.assertIn("runs-on: ubuntu-24.04", self.text)
        self.assertIn("timeout-minutes: 150", self.text)
        self.assertIn("permissions:\n  contents: read", self.text)

    def test_werkzeuge_werden_installiert(self):
        for paket in ("xorriso", "squashfs-tools", "curl", "isolinux",
                      "syslinux-common", "file", "gnupg"):
            self.assertIn(paket, self.text, paket)

    def test_pruefungen_vor_dem_bau(self):
        pruefen = self.text.index("bash os/scripts/pruefen.sh")
        bauen = self.text.index("bash os/scripts/build.sh")
        self.assertLess(pruefen, bauen)
        self.assertIn("set -euo pipefail", self.text)

    def test_basis_mit_sha_pruefung(self):
        self.assertIn("debian-live-12.11.0-amd64-xfce.iso", self.text)
        self.assertIn("cdimage.debian.org/cdimage/archive/12.11.0-live", self.text)
        self.assertIn("sha256sum -c -", self.text)
        self.assertIn("|| { rm -f -- \"$ZIEL\"; exit 1; }", self.text)

    def test_sha_stimmt_mit_build_sh_ueberein(self):
        aus_workflow = re.search(r"DEBIAN_ISO_SHA256: ([0-9a-f]{64})", self.text)
        aus_build = re.search(r'readonly ISO_SHA256="([0-9a-f]{64})"', lies(BUILD))
        self.assertIsNotNone(aus_workflow)
        self.assertIsNotNone(aus_build)
        self.assertEqual(aus_workflow.group(1), aus_build.group(1))

    def test_echter_bau_ohne_trockenlauf(self):
        self.assertIn("sudo bash os/scripts/build.sh", self.text)
        self.assertNotIn("--trockenlauf", self.text)

    def test_ergebnis_wird_geprueft(self):
        self.assertIn("file -b -- \"$iso\"", self.text)
        self.assertIn("grep -qi 'lucavis'", self.text)
        self.assertIn("sha256sum -c SHA256SUMS", self.text)
        self.assertIn("stat -c 'Groesse: %s Bytes  %n'", self.text)
        self.assertIn("GITHUB_STEP_SUMMARY", self.text)

    def test_kein_artefakt_upload_mehr(self):
        """Runde 26: GitHub-Speicher voll, darum kein Upload mehr."""
        self.assertNotIn("actions/upload-artifact", self.text)
        self.assertNotIn("retention-days:", self.text)

    def test_iso_kennzahlen_stehen_im_protokoll(self):
        self.assertIn("lucavisos-${LUCAVIS_VERSION}-amd64.iso", self.text)
        self.assertIn("stat -c 'ISO-Groesse: %s Bytes'", self.text)
        self.assertIn("SHA-256", self.text)

    def test_dritte_variante_fbdev(self):
        self.assertIn('"uefi-fbdev:os/build/lucavisos-1.0-uefi.iso"', self.text)

    def test_bericht_mit_trockenlauf(self):
        self.assertIn("bash os/scripts/bericht.sh", self.text)
        self.assertIn("Trockenlauf", self.text)

    def test_version_kommt_aus_dem_modell(self):
        self.assertIn('LUCAVIS_VERSION = "\\(.*\\)"', self.text)
        self.assertIn("lucavis_core/model.py", self.text)

    def test_kein_release_kein_tag_kein_token(self):
        for verboten in ("gh release", "create-release", "softprops/action-gh-release",
                         "git push", "git tag", "ghp_", "secrets."):
            self.assertNotIn(verboten, self.text, verboten)

    def test_kein_cron_und_keine_endlosschleife(self):
        self.assertIn("cancel-in-progress: false", self.text)
        self.assertNotIn("while true", self.text)


class AnleitungTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(ANLEITUNG)

    def test_datei_und_wege(self):
        self.assertTrue(ANLEITUNG.is_file())
        self.assertIn("Run workflow", self.text)
        self.assertIn("Artifacts", self.text)
        self.assertIn("dd if=lucavisos-1.0-amd64.iso", self.text)
        self.assertIn("ERSTER-START.md", self.text)
        self.assertIn("14 Tage", self.text)

    def test_nennt_die_risiken(self):
        self.assertIn("geloescht", self.text)
        self.assertIn("/dev/sdX", self.text)
        self.assertIn("SHA-256", self.text)

    def test_version_ist_erklaert(self):
        self.assertIn("LUCAVIS_VERSION", self.text)
        self.assertIn("1.0", self.text)


if __name__ == "__main__":
    unittest.main()
