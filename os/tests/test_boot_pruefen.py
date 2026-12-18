"""Tests fuer scripts/boot-pruefen.sh mit Beispiel-Logs.

Der Test startet das Skript als Prozess. So wird genau das geprueft, was der
Workflow spaeter aufruft. Regeln:

  * Rot (Exit 1) ist nur eine Kernel-Panic.
  * Bestanden (Exit 0) braucht Kernel, Sitzungsmarke und ein Bild mit Desktop.
  * Alles dazwischen ist eine Warnung (Exit 3), mit Grund.
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import _bootstrap

SKRIPT = _bootstrap.SCRIPTS / "boot-pruefen.sh"

KERNEL = (
    "[    0.000000] Linux version 6.1.0-28-amd64 (debian-kernel@lists.debian.org)\n"
    "[    0.000000] Command line: boot=live components console=ttyS0,115200\n"
    "[    0.421000] Run /sbin/init as init process\n"
)
SYSTEMD = (
    "[  OK  ] Reached target Local File Systems.\n"
    "[  OK  ] Started Journal Service.\n"
)
# Nur der Start von lightdm. Das ist noch kein Anmeldebildschirm und erst
# recht keine Sitzung.
LIGHTDM_START = (
    "[  OK  ] Starting lightdm.service - Light Display Manager...\n"
)
ANMELDUNG = (
    "[  OK  ] Started Light Display Manager.\n"
    "lightdm[1201]: Greeter ready\n"
)
# Die Marken, die das Sitzungsprogramm selbst schreibt: erst die Sitzung,
# dann der Beweis aus X (Fenstermanager und Fenster).
SITZUNG = (
    "LUCAVIS-SITZUNG-OK 2026-12-09T14:00:00Z user=lucavis\n"
    "LUCAVIS-DESKTOP user=lucavis aufloesung=1280x800 wm=xfwm4 fenster=12\n"
)
NUR_SITZUNG = "LUCAVIS-SITZUNG-OK 2026-12-09T14:00:00Z user=lucavis\n"
BILD_GUT = ("--bild-ok", "ja", "--bild-text", "812 Farben, 78.0% der Pixel nicht schwarz")
BILD_SCHWARZ = ("--bild-ok", "nein", "--bild-text", "3 Farben, 0.4% der Pixel nicht schwarz")
# Zeilen, die den Kernel nicht beweisen: das Boot-Menue haengt noch.
NUR_MENUE = (
    "BdsDxe: starting Boot0001 \"UEFI QEMU DVD-ROM\"\n"
    "Welcome to GRUB!\n"
    "Press ENTER to boot\n"
)


def lauf(*argumente: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", str(SKRIPT), *argumente],
        capture_output=True,
        text=True,
        timeout=30,
    )


class BootPruefenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)

    def log(self, inhalt: str, name: str = "boot.log") -> Path:
        pfad = self.basis / name
        pfad.write_text(inhalt, encoding="utf-8")
        return pfad

    def test_sauberer_start(self):
        log = self.log(KERNEL + SYSTEMD + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), "--dauer", "140", *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Urteil: bestanden", ergebnis.stdout)
        self.assertIn("Kernel durchgelaufen: ja", ergebnis.stdout)
        self.assertIn("Anmeldebildschirm: ja", ergebnis.stdout)
        self.assertIn("Sitzung: ja", ergebnis.stdout)
        self.assertIn("Bild: ja", ergebnis.stdout)
        self.assertIn("Fehler im Log: keine", ergebnis.stdout)
        self.assertIn("140 s von 900 s", ergebnis.stdout)
        self.assertIn("Grund: Kernel, Sitzung und Desktop", ergebnis.stdout)
        self.assertIn("Desktop: ja", ergebnis.stdout)
        self.assertIn("wm=xfwm4", ergebnis.stdout)

    def test_keine_panik_im_sauberen_log(self):
        log = self.log(KERNEL + SYSTEMD + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertIn("Panik im Log: nein", ergebnis.stdout)

    def test_lightdm_start_allein_ist_kein_erfolg(self):
        # Genau der Fehler aus Lauf 6: der Test hielt "Starting lightdm" fuer
        # den Anmeldebildschirm und machte den Screenshot zu frueh.
        log = self.log(KERNEL + SYSTEMD + LIGHTDM_START)
        ergebnis = lauf("--log", str(log), "--dauer", "120", *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Urteil: Warnung", ergebnis.stdout)
        self.assertIn("Sitzung: nein", ergebnis.stdout)
        self.assertIn("die XFCE-Sitzung fehlt", ergebnis.stdout)

    def test_kernel_ok_aber_kein_x_ist_nur_eine_warnung(self):
        log = self.log(KERNEL + SYSTEMD)
        ergebnis = lauf("--log", str(log), "--dauer", "120")
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Urteil: Warnung", ergebnis.stdout)
        self.assertIn("kein Anmeldebildschirm im Log", ergebnis.stdout)
        self.assertIn("Anmeldebildschirm: nein", ergebnis.stdout)
        self.assertIn("Kernel durchgelaufen: ja", ergebnis.stdout)

    def test_sitzung_ohne_desktop_ist_warnung(self):
        log = self.log(KERNEL + SYSTEMD + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_SCHWARZ)
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Sitzung: ja", ergebnis.stdout)
        self.assertIn("Bild: nein", ergebnis.stdout)
        self.assertIn("der Screenshot ist aber schwarz", ergebnis.stdout)

    def test_sitzung_ohne_desktop_ist_warnung(self):
        log = self.log(KERNEL + ANMELDUNG + NUR_SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Sitzung: ja", ergebnis.stdout)
        self.assertIn("Desktop: nein", ergebnis.stdout)
        self.assertIn("X antwortet nicht", ergebnis.stdout)

    def test_bild_unbekannt_bleibt_bestanden(self):
        # Ohne netpbm im Testumfeld gibt es kein Mass; das blockiert nicht.
        log = self.log(KERNEL + SYSTEMD + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log))
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout)
        self.assertIn("Bild: unbekannt", ergebnis.stdout)

    def test_kein_kernel_ist_unklar_und_nur_eine_warnung(self):
        log = self.log(NUR_MENUE)
        ergebnis = lauf("--log", str(log), "--dauer", "120")
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout + ergebnis.stderr)
        self.assertIn("Urteil: unklar", ergebnis.stdout)
        self.assertIn("Kein Kernel-Beweis im seriellen Log", ergebnis.stdout)

    def test_kernel_panic(self):
        log = self.log(KERNEL + "Kernel panic - not syncing: VFS: Unable to mount root fs\n")
        ergebnis = lauf("--log", str(log), "--dauer", "30")
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("Urteil: gescheitert", ergebnis.stdout)
        self.assertIn("Kernel-Panic", ergebnis.stdout)
        self.assertIn("Panik im Log: ja (Zeile 4)", ergebnis.stdout)

    def test_panic_ohne_kernel_ist_gescheitert(self):
        log = self.log("Kernel panic - not syncing: No bootable device\n")
        ergebnis = lauf("--log", str(log))
        self.assertEqual(ergebnis.returncode, 1)
        self.assertIn("Urteil: gescheitert", ergebnis.stdout)

    def test_dropping_to_shell_ist_warnung(self):
        log = self.log(KERNEL + "Alert! /dev/disk/by-uuid/... does not exist. Dropping to a shell!\n")
        ergebnis = lauf("--log", str(log))
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("Dropping to a shell", ergebnis.stdout)
        self.assertIn("kein Anmeldebildschirm im Log", ergebnis.stdout)

    def test_failed_to_start_ist_warnung(self):
        log = self.log(
            KERNEL + "[FAILED] Failed to start Load Kernel Modules.\n" + ANMELDUNG + SITZUNG
        )
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("Failed to start", ergebnis.stdout)
        self.assertIn("Urteil: Warnung", ergebnis.stdout)
        self.assertIn("Sitzung steht, aber eine Fehlerzeile", ergebnis.stdout)

    def test_zeitgrenze_mit_sitzung_ist_warnung(self):
        log = self.log(KERNEL + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), "--dauer", "910", "--grenze", "900", *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("Zeitgrenze: ueberschritten", ergebnis.stdout)
        self.assertIn("910 s von 900 s", ergebnis.stdout)
        self.assertIn("Grund: Zeitgrenze ueberschritten", ergebnis.stdout)

    def test_zeitgrenze_ohne_kernel_ist_unklar(self):
        log = self.log(NUR_MENUE)
        ergebnis = lauf("--log", str(log), "--dauer", "910", "--grenze", "900")
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("Urteil: unklar", ergebnis.stdout)

    def test_eigene_grenze(self):
        log = self.log(KERNEL + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), "--dauer", "90", "--grenze", "60", *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 3)
        ergebnis = lauf("--log", str(log), "--dauer", "50", "--grenze", "60", *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 0)

    def test_gross_und_kleinschreibung(self):
        log = self.log(KERNEL + "LIGHTDM[9]: greeter startet\n" + SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout)

    def test_systemd_meldung_zaehlt_als_anmeldebildschirm(self):
        log = self.log(KERNEL + "[  OK  ] Started Light Display Manager.\n")
        ergebnis = lauf("--log", str(log))
        self.assertIn("Anmeldebildschirm: ja", ergebnis.stdout)
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout)

    def test_sitzungsmarke_zaehlt(self):
        log = self.log(KERNEL + SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stdout)
        self.assertIn("Sitzung: ja", ergebnis.stdout)

    def test_x_fehler_steht_im_grund(self):
        log = self.log(
            KERNEL + ANMELDUNG + "Xorg[1300]: (EE) Cannot open virtual console 7\n"
        )
        ergebnis = lauf("--log", str(log))
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("X-Fehler: ", ergebnis.stdout)
        self.assertIn("Cannot open virtual console 7", ergebnis.stdout)
        self.assertIn("X-Fehler: ", ergebnis.stdout.split("Grund: ", 1)[1])

    def test_letzte_lightdm_zeile_steht_im_log(self):
        log = self.log(KERNEL + ANMELDUNG + "lightdm[1201]: seat0: greeter exited\n")
        ergebnis = lauf("--log", str(log))
        self.assertIn("Letzte lightdm-Zeile: lightdm[1201]: seat0: greeter exited",
                      ergebnis.stdout)

    def test_zeilennummern(self):
        log = self.log(("fuell\n" * 400) + KERNEL + ANMELDUNG + SITZUNG)
        ergebnis = lauf("--log", str(log), *BILD_GUT)
        self.assertEqual(ergebnis.returncode, 0)
        self.assertIn("(Zeile 401)", ergebnis.stdout)

    def test_auszug_zeigt_die_letzten_80_zeilen(self):
        alt = "".join(f"alte zeile {nummer}\n" for nummer in range(1, 121))
        neu = "".join(f"neue zeile {nummer}\n" for nummer in range(1, 81))
        log = self.log(alt + KERNEL + neu)
        ergebnis = lauf("--log", str(log))
        self.assertIn("Letzte 80 Zeilen der seriellen Konsole", ergebnis.stdout)
        self.assertIn("neue zeile 80", ergebnis.stdout)
        self.assertNotIn("alte zeile 1\n", ergebnis.stdout)

    def test_auszug_ist_einstellbar(self):
        log = self.log(KERNEL + ANMELDUNG + "".join(f"zeile {n}\n" for n in range(1, 50)))
        ergebnis = lauf("--log", str(log), "--auszug", "5")
        self.assertIn("Letzte 5 Zeilen der seriellen Konsole", ergebnis.stdout)
        self.assertIn("zeile 49", ergebnis.stdout)
        self.assertNotIn("zeile 20", ergebnis.stdout)

    def test_leeres_log_ist_unklar_und_nur_eine_warnung(self):
        log = self.log("")
        ergebnis = lauf("--log", str(log))
        self.assertEqual(ergebnis.returncode, 3)
        self.assertIn("Kernel durchgelaufen: nein", ergebnis.stdout)
        self.assertIn("Urteil: unklar", ergebnis.stdout)
        self.assertIn("nichts geschrieben", ergebnis.stdout)

    def test_systemd_und_login_beweisen_den_kernel(self):
        # Debian bootet mit "quiet splash": keine Kernel-Zeile, aber systemd.
        log = self.log(
            "[  OK  ] Reached target System Initialization.\n"
            "\nDebian GNU/Linux 12 lucavis ttyS0\n\nlucavis login: "
        )
        ergebnis = lauf("--log", str(log), "--dauer", "125")
        self.assertEqual(ergebnis.returncode, 3, ergebnis.stdout)
        self.assertIn("Kernel durchgelaufen: ja", ergebnis.stdout)
        self.assertIn("kein Anmeldebildschirm im Log", ergebnis.stdout)

    def test_nur_kernel(self):
        gut = self.log(KERNEL, "gut.log")
        schlecht = self.log(NUR_MENUE, "schlecht.log")
        leer = self.log("", "leer.log")
        self.assertEqual(lauf("--log", str(gut), "--nur-kernel").returncode, 0)
        self.assertEqual(lauf("--log", str(schlecht), "--nur-kernel").returncode, 1)
        self.assertEqual(lauf("--log", str(leer), "--nur-kernel").returncode, 1)
        self.assertEqual(lauf("--log", str(gut), "--nur-kernel").stdout, "")

    def test_sitzung_warten(self):
        gut = self.log(KERNEL + ANMELDUNG + SITZUNG, "gut.log")
        lichtdm = self.log(KERNEL + ANMELDUNG, "lightdm.log")
        self.assertEqual(lauf("--log", str(gut), "--sitzung").returncode, 0)
        self.assertEqual(lauf("--log", str(lichtdm), "--sitzung").returncode, 1)
        self.assertEqual(lauf("--log", str(gut), "--sitzung").stdout, "")

    def test_json(self):
        log = self.log(KERNEL + ANMELDUNG + SITZUNG)
        ergebnis = lauf(
            "--log", str(log), "--dauer", "95", "--json", "--variante", "uefi", *BILD_GUT
        )
        self.assertEqual(ergebnis.returncode, 0)
        daten = json.loads(ergebnis.stdout)
        self.assertTrue(daten["bestanden"])
        self.assertFalse(daten["warnung"])
        self.assertEqual(daten["urteil"], "bestanden")
        self.assertIn("Sitzung", daten["grund"])
        self.assertEqual(daten["dauer"], 95)
        self.assertEqual(daten["grenze"], 900)
        self.assertEqual(daten["variante"], "uefi")
        self.assertIn("ja", daten["anmeldung"])
        self.assertIn("ja", daten["sitzung"])
        self.assertEqual(daten["bild"], "ja")

    def test_json_warnung(self):
        log = self.log(KERNEL + SYSTEMD)
        ergebnis = lauf("--log", str(log), "--json")
        self.assertEqual(ergebnis.returncode, 3)
        daten = json.loads(ergebnis.stdout)
        self.assertFalse(daten["bestanden"])
        self.assertTrue(daten["warnung"])
        self.assertEqual(daten["urteil"], "Warnung")
        self.assertIn("kein Anmeldebildschirm", daten["grund"])
        self.assertIn("nein", daten["sitzung"])

    def test_json_unklar(self):
        log = self.log(NUR_MENUE)
        ergebnis = lauf("--log", str(log), "--json")
        self.assertEqual(ergebnis.returncode, 3)
        daten = json.loads(ergebnis.stdout)
        self.assertEqual(daten["urteil"], "unklar")
        self.assertTrue(daten["warnung"])

    def test_json_gescheitert(self):
        log = self.log("Kernel panic\n")
        ergebnis = lauf("--log", str(log), "--json")
        self.assertEqual(ergebnis.returncode, 1)
        daten = json.loads(ergebnis.stdout)
        self.assertFalse(daten["bestanden"])
        self.assertFalse(daten["warnung"])
        self.assertEqual(daten["urteil"], "gescheitert")

    def test_fehlendes_log(self):
        ergebnis = lauf("--log", str(self.basis / "weg.log"))
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("Log fehlt", ergebnis.stderr)

    def test_unbekannte_option(self):
        log = self.log(KERNEL)
        ergebnis = lauf("--log", str(log), "--zuviel")
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("Unbekannte Option", ergebnis.stderr)

    def test_unbekannte_variante(self):
        log = self.log(KERNEL)
        ergebnis = lauf("--log", str(log), "--variante", "arm")
        self.assertEqual(ergebnis.returncode, 2)

    def test_hilfe(self):
        ergebnis = lauf("--hilfe")
        self.assertEqual(ergebnis.returncode, 0)
        self.assertIn("--log", ergebnis.stdout)
        self.assertIn("--nur-kernel", ergebnis.stdout)


if __name__ == "__main__":
    unittest.main()
