"""Tests fuer scripts/boot-test.sh und den Boot-Schritt im Workflow.

QEMU laeuft hier nicht. Geprueft werden Aufbau, Aufrufe und die Regeln, die
den Lauf steuern.
"""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import _bootstrap

SKRIPT = _bootstrap.SCRIPTS / "boot-test.sh"
WORKFLOW = _bootstrap.REPO / ".github/workflows/lucavis-iso.yml"


def lies(pfad) -> str:
    return pfad.read_text(encoding="utf-8")


class BootTestSkriptTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(SKRIPT)

    def test_datei_und_rechte(self):
        self.assertTrue(SKRIPT.is_file())
        self.assertTrue(SKRIPT.stat().st_mode & 0o111, "boot-test.sh ist nicht ausfuehrbar")
        self.assertTrue(self.text.startswith("#!/usr/bin/env bash"))

    def test_optionen(self):
        for option in ("--iso", "--variante", "--ordner", "--grenze", "--hilfe",
                       "--kernel-frist", "--auszug"):
            self.assertIn(option, self.text, option)
        self.assertIn("Unbekannte Option", self.text)

    def test_qemu_ohne_grafik_am_host(self):
        self.assertIn("-display none", self.text)
        self.assertIn('-accel "tcg,thread=multi"', self.text)
        self.assertIn("-serial \"file:$log\"", self.text)
        self.assertIn("-monitor \"unix:$mon,server,nowait\"", self.text)
        self.assertIn("qemu-system-x86_64", self.text)

    def test_zeitgrenze_realistisch_und_masse(self):
        # 1800 s: Lauf 8 zeigte, dass xfce4-panel ohne KVM 627 s nach dem
        # Sitzungsstart kam. 900 s waren zu knapp.
        self.assertIn("grenze=1800", self.text)
        self.assertIn("readonly SPEICHER=2048", self.text)
        self.assertIn("readonly SMP=4", self.text)
        self.assertIn('-m "$SPEICHER"', self.text)
        self.assertIn('-smp "$SMP"', self.text)
        self.assertIn("thread=multi", self.text)
        self.assertNotIn('grenze=300', self.text)

    def test_fruehe_kernel_pruefung(self):
        self.assertIn("kernel_frist=300", self.text)
        self.assertIn("--nur-kernel", self.text)
        self.assertIn("kein Kernel im seriellen Log", self.text)
        self.assertIn("Warte nicht weiter", self.text)
        self.assertIn("kernel_wartezeit", self.text)

    def test_uefi_und_bios(self):
        self.assertIn("OVMF_CODE", self.text)
        self.assertIn("if=pflash", self.text)
        self.assertIn("-boot d", self.text)
        self.assertIn('[[ "$basis" == "uefi" || "$basis" == "bios" ]]', self.text)

    def test_serielle_konsole_auch_mit_tabulator(self):
        self.assertIn("console=ttyS0,115200", self.text)
        self.assertIn("(append|linux|linuxefi|linux16)", self.text)
        self.assertIn("[[:space:]]", self.text)
        self.assertIn("ergaenze_konsole", self.text)
        self.assertIn("-boot_image any replay", self.text)
        self.assertIn("-extract /isolinux", self.text)
        self.assertIn("-extract /boot/grub", self.text)
        self.assertIn("Testkopie", self.text)

    def test_boot_menue_startet_von_selbst(self):
        # Debian wartet auf ENTER; das Menue bekommt eine kurze Wartezeit und
        # ein ENTER ueber den QEMU-Monitor als Sicherheitsnetz.
        self.assertIn("setze_kurze_wartezeit", self.text)
        self.assertIn("timeout[[:space:]]+)0", self.text)
        self.assertIn("sendkey ret", self.text)
        self.assertIn("enter_senden", self.text)

    def test_ohne_konsole_klarer_abbruch(self):
        self.assertIn("keine Boot-Konfiguration", self.text)
        self.assertIn("In keiner Boot-Konfiguration steht eine Kernel-Zeile", self.text)
        self.assertIn("Testkopie ohne serielle Konsole", self.text)
        self.assertIn("nach dem Umbau keine serielle Konsole", self.text)

    def test_ganzer_baum_und_eingebundene_dateien(self):
        # Debian: isolinux.cfg enthaelt nur include-Zeilen, live.cfg die Kernel-Zeilen.
        self.assertIn("-extract /isolinux", self.text)
        self.assertIn("-extract /boot/grub", self.text)
        self.assertIn("-name '*.cfg'", self.text)
        self.assertIn("Boot-Konfigurationen im ISO", self.text)
        self.assertIn("Ohne Kernel-Zeile, unveraendert", self.text)
        self.assertIn('iso_pfad="${datei#"$work"}"', self.text)

    def test_beweise_im_job_protokoll(self):
        self.assertIn("letzte %s Zeilen", self.text)
        self.assertIn("Letzte %s Zeilen der seriellen Konsole",
                      lies(_bootstrap.SCRIPTS / "boot-pruefen.sh"))
        self.assertIn("zeige_auszug", self.text)
        self.assertIn("QEMU-Ausgabe (stderr", self.text)
        self.assertIn("--auszug", self.text)

    def test_screenshot_ueber_den_monitor(self):
        self.assertIn("screendump", self.text)
        self.assertIn("socat", self.text)
        self.assertIn("pnmtopng", self.text)
        # Zwei Bilder: kurz nach der Marke und nach der Panel-Zeile.
        self.assertIn("sitzung_ppm", self.text)
        self.assertIn("-sitzung.png", self.text)
        # Dritter Weg: die Sitzung schreibt ihr Bild selbst auf die FAT-Platte.
        self.assertIn("bild_platte", self.text)
        self.assertIn("-gast.png", self.text)
        self.assertIn("desktop.png", self.text)

    def test_wartet_auf_die_fertige_sitzung(self):
        # "Starting lightdm" war in Lauf 6 ein falscher Erfolg. Erlaubt ist nur
        # die Marke, die das Sitzungsprogramm selbst schreibt.
        self.assertIn("--sitzung", self.text)
        self.assertNotIn("--schnell", self.text)
        self.assertIn("--grenze", self.text)
        self.assertIn("date +%s", self.text)
        self.assertIn("sitzung_da", self.text)
        self.assertIn("sleep 15", self.text)
        # Nach der Marke wird auf die Panel-Zeile gewartet: in Lauf 8 kam das
        # Panel 627 s spaeter.
        self.assertIn("xfce4-panel", self.text)
        self.assertIn("panel_frist", self.text)
        self.assertIn("panel_frist=$(( $(date +%s) + 900 ))", self.text)

    def test_journal_geht_auf_die_serielle_konsole(self):
        self.assertIn("systemd.journald.forward_to_console=1", self.text)

    def test_uefi_efi_bild_wird_gepatcht(self):
        # Die UEFI-Firmware startet aus boot/grub/efi.img mit eigenem GRUB.
        self.assertIn("efi_bild_patchen", self.text)
        self.assertIn("/boot/grub/efi.img", self.text)
        self.assertIn("mcopy", self.text)
        self.assertIn("mdir", self.text)
        self.assertIn('args+=(-map "$work/efi.img" "$efi_pfad")', self.text)
        self.assertIn("mtools fehlt", self.text)
        self.assertIn("EFI-Bild in der Testkopie hat keine serielle Konsole", self.text)

    def test_sitzungsprotokoll_und_bildmessung(self):
        self.assertIn("zeige_sitzungslog", self.text)
        self.assertIn("'lightdm|xorg|xfce|", self.text)
        self.assertIn("bild_messen", self.text)
        self.assertIn("pnmtoplainpnm", self.text)
        self.assertIn("--bild-ok", self.text)
        self.assertIn("--bild-text", self.text)
        self.assertIn("nicht schwarz", self.text)

    def test_warnung_und_fehlschlag_getrennt(self):
        self.assertIn('[[ "$code" -eq 3 ]] && fall="Warnung"', self.text)
        self.assertIn("exit 3", self.text)
        self.assertIn("der Kernel laeuft", self.text)

    def test_pruefung_und_ergebnisdatei(self):
        self.assertIn("boot-pruefen.sh", self.text)
        self.assertIn("-ergebnis.txt", self.text)
        self.assertIn("-zeile.md", self.text)

    def test_kein_echter_start_ohne_qemu(self):
        self.assertIn("qemu-system-x86_64 fehlt", self.text)


class KonsolePatchenTest(unittest.TestCase):
    """Das echte sed-Muster aus dem Skript, gegen Debian-artige Konfigurationen.

    Debian trennt Schluesselwort und Adresse mal mit Leerzeichen, mal mit
    Tabulator. Beides muss console=ttyS0 bekommen.
    """

    @classmethod
    def setUpClass(cls):
        text = lies(SKRIPT)
        # Die echte Funktion aus dem Skript nehmen und in bash ausfuehren.
        # So prueft der Test den Code, der spaeter auch laeuft.
        anfang = text.index("KONSOLE_ARGS=")
        ende = text.index("\n}\n", text.index("ergaenze_konsole()")) + 3
        cls.funktion = text[anfang:ende]

    def patche(self, inhalt: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / "cfg"
            datei.write_text(inhalt, encoding="utf-8")
            subprocess.run(
                ["bash", "-c", self.funktion + '\nergaenze_konsole "$1" || true\n',
                 "_", str(datei)],
                check=True, capture_output=True, text=True,
            )
            return datei.read_text(encoding="utf-8")

    def test_grub_mit_tabulator(self):
        inhalt = (
            "menuentry 'Live system' {\n"
            "\tlinux\t/live/vmlinuz boot=live components quiet splash\n"
            "\tinitrd\t/live/initrd.img\n"
            "}\n"
        )
        ergebnis = self.patche(inhalt)
        self.assertIn(
            "console=tty0 console=ttyS0,115200 systemd.journald.forward_to_console=1",
            ergebnis,
        )
        self.assertNotIn("initrd\t/live/initrd.img console", ergebnis)

    def test_grub_mit_leerzeichen_und_linuxefi(self):
        inhalt = "linux /live/vmlinuz boot=live\nlinuxefi /live/vmlinuz boot=live\n"
        ergebnis = self.patche(inhalt)
        self.assertEqual(ergebnis.count("console=ttyS0,115200"), 2)
        self.assertEqual(ergebnis.count("systemd.journald.forward_to_console=1"), 2)

    def test_isolinux_append(self):
        inhalt = (
            "label live\n"
            "\tkernel /live/vmlinuz\n"
            "\tappend initrd=/live/initrd.img boot=live components\n"
        )
        ergebnis = self.patche(inhalt)
        self.assertIn(
            "console=tty0 console=ttyS0,115200 systemd.journald.forward_to_console=1",
            ergebnis,
        )
        self.assertNotIn("kernel /live/vmlinuz console", ergebnis)

    def test_kernel_zeile_aus_variable(self):
        # Debian setzt die Kernel-Zeile im UEFI-Zweig aus set cmdline zusammen.
        inhalt = (
            'set cmdline="boot=live components quiet splash"\n'
            'menuentry \'Live\' {\n\tlinux /live/vmlinuz $cmdline\n}\n'
        )
        ergebnis = self.patche(inhalt)
        self.assertIn("console=ttyS0,115200 systemd.journald.forward_to_console=1\"", ergebnis)
        self.assertIn("console=tty0", ergebnis)

    def test_unbekannte_form_bleibt_unveraendert(self):
        inhalt = "timeout 0\ndefault vesamenu.c32\n"
        self.assertEqual(self.patche(inhalt), inhalt)


class WorkflowBootTest(unittest.TestCase):
    def setUp(self):
        self.text = lies(WORKFLOW)

    def test_boot_schritt_kommt_nach_dem_bau(self):
        bauen = self.text.index("sudo bash os/scripts/build.sh")
        boot = self.text.index("os/scripts/boot-test.sh")
        self.assertLess(bauen, boot)

    def test_beide_varianten(self):
        self.assertIn("bios:os/build/lucavisos-1.0-bios.iso", self.text)
        self.assertIn("uefi:os/build/lucavisos-1.0-uefi.iso", self.text)
        self.assertIn("--grenze 1800", self.text)

    def test_werkzeuge(self):
        for paket in ("qemu-system-x86", "ovmf", "socat", "netpbm", "mtools"):
            self.assertIn(paket, self.text, paket)

    def test_zusammenfassung_mit_grund(self):
        self.assertIn("## Boot-Test in QEMU", self.text)
        self.assertIn("| Variante | Ergebnis | Dauer | Grund | Screenshot |", self.text)
        self.assertIn("GITHUB_STEP_SUMMARY", self.text)

    def test_bilder_stehen_als_base64_im_protokoll(self):
        """Runde 26: kein Upload mehr, die Bilder stehen im Job-Protokoll."""
        self.assertNotIn("actions/upload-artifact", self.text)
        self.assertIn("BILD-BASE64", lies(SKRIPT))

    def test_warnung_ist_kein_fehlschlag(self):
        self.assertIn("os/boot/warnung.txt", self.text)
        self.assertIn("::warning::", self.text)
        self.assertIn("Der Lauf bleibt gruen", self.text)

    def test_nur_fehlender_kernel_macht_rot(self):
        self.assertIn("os/boot/fehler.txt", self.text)
        self.assertIn("exit 1", self.text)
        self.assertIn("keinen Kernel hochgebracht", self.text)
        fehler = self.text.split("if [[ -s os/boot/fehler.txt ]]", 1)[1]
        self.assertIn("exit 1", fehler.split("warnung.txt", 1)[0])

    def test_ergebnisse_stehen_im_job_protokoll(self):
        self.assertIn("os/boot/*-ergebnis.txt", self.text)


class AnleitungBootTest(unittest.TestCase):
    def setUp(self):
        self.text = (_bootstrap.LUCAVIS / "ISO-BAUEN.md").read_text(encoding="utf-8")

    def test_abschnitt_boot_test(self):
        self.assertIn("## Der Boot-Test in QEMU", self.text)
        self.assertIn("### Was der Test prueft", self.text)
        self.assertIn("### Was der Test nicht prueft", self.text)
        self.assertIn("### Den Screenshot lesen", self.text)

    def test_grenzen_genannt(self):
        for wort in ("Keine echte Hardware", "Keine GPU", "Kein Ton", "screendump"):
            self.assertIn(wort, self.text, wort)
        self.assertIn("7 Tage", self.text)
        self.assertIn("lucavisos-1.0-boot", self.text)

    def test_neue_regeln_erklaert(self):
        self.assertIn("1800 Sekunden", self.text)
        self.assertIn("300 Sekunden", self.text)
        self.assertIn("LUCAVIS-SITZUNG-OK", self.text)
        self.assertIn("systemd.journald.forward_to_console=1", self.text)
        self.assertIn("boot/grub/efi.img", self.text)
        self.assertIn("letzten 80 Zeilen", self.text)
        self.assertIn("Warnung", self.text)


if __name__ == "__main__":
    unittest.main()


class VncUndUefiTest(unittest.TestCase):
    """Runde 23: Bild ueber VNC, UEFI mit eigenem Eintrag und Beweis."""

    def setUp(self):
        self.text = lies(SKRIPT)

    def test_vnc_statt_nur_screendump(self):
        self.assertIn("-vnc", self.text)
        self.assertIn("127.0.0.1:1", self.text)
        self.assertIn("vnc-bild.py", self.text)
        # screendump bleibt als Vergleichsbild.
        self.assertIn("screendump", self.text)

    def test_vnc_bild_ist_kandidat(self):
        self.assertIn("vnc_ppm", self.text)
        self.assertIn("sitzung_vnc_ppm", self.text)

    def test_grafikkarte_waehlbar(self):
        self.assertIn("--vga", self.text)
        self.assertIn("vga_zweiter_versuch", self.text)
        self.assertIn("qxl", self.text)

    def test_uefi_eigener_eintrag_ohne_search(self):
        self.assertIn("setze_start_eintrag", self.text)
        self.assertIn("(cd0)/live/vmlinuz", self.text)

    def test_kernel_zeile_wird_belegt(self):
        marke = lies(_bootstrap.OVERLAY / "usr/local/bin/lucavis-sitzung-marke")
        self.assertIn("LUCAVIS-CMDLINE", marke)
        self.assertIn("/proc/cmdline", marke)


class Runde24Test(unittest.TestCase):
    """Runde 24: Framebuffer-Gegenprobe, GRUB-Debug, Fenster-Zurueck."""

    def setUp(self):
        self.text = lies(SKRIPT)

    def test_grub_mit_debug_und_echo(self):
        self.assertIn("set debug=all", self.text)
        self.assertIn("set pager=0", self.text)
        self.assertIn("LUCAVIS-GRUB vor linux", self.text)
        self.assertIn("LUCAVIS-GRUB nach linux", self.text)
        self.assertIn("LUCAVIS-GRUB nach initrd", self.text)

    def test_grub_auf_serielle_konsole(self):
        self.assertIn("serial --unit=0 --speed=115200", self.text)
        self.assertIn("terminal_output console serial", self.text)

    def test_framebuffer_gegenprobe(self):
        self.assertIn("lucavis-fb.raw", self.text)
        self.assertIn("fb-bild.py", self.text)
        self.assertIn("LUCAVIS-FB", self.text)
        self.assertIn("LUCAVIS-WERKZEUGE", self.text)

    def test_probe_zeigt_qemu_ausgabe(self):
        self.assertIn("$karte-qemu.log", self.text)

    def test_framebuffer_marke_im_overlay(self):
        marke = lies(_bootstrap.OVERLAY / "usr/local/bin/lucavis-framebuffer-marke")
        self.assertIn("/sys/class/graphics/fb0", marke)
        self.assertIn("virtual_size", marke)
        self.assertIn("fbset -i", marke)
        self.assertIn("xrandr --current", marke)
        self.assertIn("dd if=/dev/fb0", marke)

    def test_fenster_zurueck_im_overlay(self):
        self.assertTrue((_bootstrap.OVERLAY / "usr/local/bin/lucavis-fenster-zurueck").is_file())
        autostart = _bootstrap.OVERLAY / "etc/xdg/autostart"
        self.assertTrue((autostart / "lucavis-fenster-zurueck.desktop").is_file())
        self.assertTrue((autostart / "lucavis-framebuffer-marke.desktop").is_file())

    def test_grub_cfg_des_iso_bekommt_den_eintrag(self):
        self.assertIn('setze_start_eintrag "$work/grub/grub.cfg"', self.text)
        self.assertIn('/boot/grub/grub.cfg', self.text)
        self.assertIn("LUCAVIS-GRUB vor linux", self.text)

    def test_startprogramme_sind_ausfuehrbar(self):
        bau = lies(_bootstrap.SCRIPTS / "build.sh")
        for name in ("lucavis-fenster-zurueck", "lucavis-framebuffer-marke"):
            self.assertIn(f"usr/local/bin/{name}", bau)
        for name in ("lucavis-fenster-zurueck", "lucavis-framebuffer-marke"):
            self.assertTrue((_bootstrap.OVERLAY / "usr/local/bin" / name).is_file())


class Runde25Test(unittest.TestCase):
    """Runde 25: A/B-Test, ISO-grub.cfg, Testwerkzeuge, Zwischenablage."""

    def setUp(self):
        self.text = lies(SKRIPT)

    def test_xwd_gegen_framebuffer(self):
        self.assertIn("xwd-bild.py", self.text)
        self.assertIn("xwd-rot.xwd", self.text)
        self.assertIn("fb-rot.raw", self.text)
        self.assertIn("xwd-vorher.xwd", self.text)

    def test_fenstertest_wird_ausgewertet(self):
        self.assertIn("fenster.txt", self.text)
        self.assertIn("LUCAVIS-FENSTERTEST", self.text)

    def test_gast_script_setzt_rot_und_misst_fenster(self):
        pfad = _bootstrap.OVERLAY / "usr/local/bin/lucavis-bild-und-fenster-test"
        self.assertTrue(pfad.is_file())
        text = lies(pfad)
        self.assertIn("xsetroot -solid red", text)
        self.assertIn("xwd -root", text)
        self.assertIn("xdotool getwindowgeometry", text)
        self.assertIn("lucavis-fenster-zurueck", text)

    def test_testwerkzeuge_im_iso(self):
        bau = lies(_bootstrap.SCRIPTS / "build.sh")
        self.assertIn("installiere_testwerkzeuge", bau)
        for paket in ("xdotool", "wmctrl", "x11-xserver-utils", "x11-apps"):
            self.assertIn(paket, bau)
        self.assertIn("installiere_testwerkzeuge", bau.split("main()")[1])

    def test_autostart_fuer_den_bildtest(self):
        self.assertTrue(
            (_bootstrap.OVERLAY / "etc/xdg/autostart/lucavis-bild-und-fenster-test.desktop").is_file()
        )

    def test_zwischenablage_verlauf_im_overlay(self):
        self.assertTrue((_bootstrap.BIN / "lucavis-zwischenablage-verlauf").is_file())
        bau = lies(_bootstrap.SCRIPTS / "build.sh")
        self.assertIn("lucavis-zwischenablage-verlauf", bau)


class Runde25NachtragTest(unittest.TestCase):
    """Runde 25, Nachbesserung nach Lauf 19."""

    def setUp(self):
        self.text = lies(SKRIPT)

    def test_bildplatte_ist_gross_genug(self):
        self.assertIn('BILD_PLATTE_MB:-64', self.text)
        self.assertNotIn('BILD_PLATTE_MB:-16', self.text)

    def test_chroot_bekommt_resolv_conf(self):
        bau = lies(_bootstrap.SCRIPTS / "build.sh")
        self.assertIn("/etc/resolv.conf", bau)
        self.assertIn("Acquire::Retries", bau)


class Runde26Test(unittest.TestCase):
    """Runde 26: Bildschirm-Beweis, fbdev-Weg, Bilder als Base64."""

    def setUp(self):
        self.text = lies(SKRIPT)

    def test_fbdev_variante_ist_erlaubt(self):
        self.assertIn("basis=\"${variante%-fbdev}\"", self.text)
        self.assertIn('if [[ "$variante" == *-fbdev ]]; then', self.text)

    def test_kernel_zeile_fuer_fbdev(self):
        # Runde 28: nur noch UEFI mit efifb, kein vga= und kein vesafb.
        self.assertIn("nomodeset video=efifb lucavis.fbdev=1", self.text)
        self.assertIn("if ((fbdev)); then", self.text)

    def test_bios_fbdev_ist_abgehakt(self):
        self.assertIn('"$variante" == "bios-fbdev"', self.text)
        self.assertIn("bios-fbdev ist abgehakt", self.text)
        self.assertNotIn("vga=0x361 lucavis.fbdev", self.text)
        self.assertNotIn("vesafb", self.text)

    def test_bilder_als_base64(self):
        self.assertIn("BILD-BASE64 beginn", self.text)
        self.assertIn("BILD-BASE64 ende", self.text)
        self.assertIn("pnmscale -xysize 480 300", self.text)
        self.assertIn("base64 -w0", self.text)

    def test_bilder_werden_wiederholt_verkleinert(self):
        self.assertIn('bild_base64 "$rot_ppm"', self.text)
        self.assertIn('$variante-fb-rot.ppm', self.text)
        self.assertIn('bild_base64 "$vnc_ppm"', self.text)

    def test_fbdev_haken_im_overlay(self):
        datei = _bootstrap.OVERLAY / "usr/lib/live/config/9000-lucavis-fbdev"
        self.assertTrue(datei.is_file())
        self.assertIn("lucavis.fbdev=1", datei.read_text(encoding="utf-8"))

    def test_gast_prueft_beobachter_und_position(self):
        gast = (_bootstrap.OVERLAY / "usr/local/bin/lucavis-bild-und-fenster-test").read_text(
            encoding="utf-8"
        )
        self.assertIn("--positionen", gast)
        self.assertIn("--zurueck-position", gast)
        self.assertIn('xdotool windowmove "$id" 500 300', gast)
        self.assertIn("FENSTERTEST position ergebnis", gast)

    def test_fb_bild_nennt_dominante_farbe(self):
        fb = lies(_bootstrap.SCRIPTS / "fb-bild.py")
        self.assertIn("FB-FARBE dominant=", fb)
        self.assertIn("anteil=", fb)

    def test_boot_pruefen_kennt_fbdev_variante(self):
        pruef = lies(_bootstrap.SCRIPTS / "boot-pruefen.sh")
        self.assertIn('basis="${variante%-fbdev}"', pruef)

    def test_sitzung_setzt_hintergrund_fuer_jeden_ausgang(self):
        # Runde 27: Die Arbeit macht lucavis-hintergrund-setzen, die Sitzung
        # ruft es nur auf und meldet die Zeile.
        marke = lies(_bootstrap.OVERLAY / "usr/local/bin/lucavis-sitzung-marke")
        self.assertIn("lucavis-hintergrund-setzen", marke)
        setzer = lies(_bootstrap.OVERLAY / "usr/local/bin/lucavis-hintergrund-setzen")
        self.assertIn("HINTERGRUND quelle=", setzer)
        self.assertIn("xfconf-query -c xfce4-desktop", setzer)
        self.assertIn("monitor$ausgang", setzer)
