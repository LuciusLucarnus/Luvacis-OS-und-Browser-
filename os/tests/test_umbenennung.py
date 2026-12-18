"""Der alte Arbeitsname steht in Runde 22 nirgends mehr im Repo.

Der Test baut das Wort absichtlich aus zwei Teilen zusammen ("no" + "va").
Sonst wuerde er sich selbst finden und immer fehlschlagen.
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent.parent
ALT = "no" + "va"
PROJEKTORDNER = "no" + "vaos"
BINAER = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".iso",
    ".deb",
    ".gz",
    ".ico",
    ".pyc",
    ".zip",
)


def _ohne_ordnerpfad(text: str) -> str:
    """Entfernt Pfade und Verweise auf den Projektordner, sonst nichts."""
    text = text.replace(PROJEKTORDNER + "/", "")
    return re.sub(rf"(?<![a-z]){PROJEKTORDNER}(?![a-z_])", "", text, flags=re.IGNORECASE)


def _dateien() -> list[str]:
    try:
        ausgabe = subprocess.run(
            ["git", "ls-files"],
            cwd=WURZEL,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if ausgabe.returncode != 0:
        return []
    return [zeile for zeile in ausgabe.stdout.splitlines() if zeile.strip()]


class UmbenennungTest(unittest.TestCase):
    def setUp(self) -> None:
        self.dateien = _dateien()

    def test_git_liste_da(self) -> None:
        self.assertTrue(self.dateien, "git ls-files liefert keine Dateien")

    def test_kein_alter_name_in_dateinamen(self) -> None:
        treffer = []
        for name in self.dateien:
            rest = name
            if rest.startswith(PROJEKTORDNER + "/"):
                rest = rest[len(PROJEKTORDNER) + 1 :]
            if ALT in rest.lower():
                treffer.append(name)
        self.assertEqual(treffer, [], f"Dateinamen mit altem Namen: {treffer[:10]}")

    def test_kein_alter_name_im_inhalt(self) -> None:
        treffer = []
        for name in self.dateien:
            if name.lower().endswith(BINAER):
                continue
            pfad = WURZEL / name
            try:
                text = pfad.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            # Der Projektordner selbst behaelt seinen Namen; nur der Inhalt zaehlt.
            if ALT in _ohne_ordnerpfad(text).lower():
                treffer.append(name)
        self.assertEqual(treffer, [], f"Dateien mit altem Namen: {treffer[:10]}")

    def test_neuer_name_steht_an_den_wichtigen_stellen(self) -> None:
        basis = WURZEL / "os"
        iso = (basis / "scripts" / "build.sh").read_text(encoding="utf-8")
        self.assertIn("lucavisos-1.0-bios.iso", iso)
        self.assertIn("lucavisos-1.0-uefi.iso", iso)
        release = (basis / "overlay" / "etc" / "os-release").read_text(encoding="utf-8")
        self.assertIn('NAME="LucavisOS"', release)
        self.assertIn('PRETTY_NAME="LucavisOS 1.0"', release)
        einstellungen = basis / "overlay" / "usr" / "local" / "lib" / "lucavis"
        self.assertTrue(einstellungen.is_dir())


if __name__ == "__main__":
    unittest.main()
