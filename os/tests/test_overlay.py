"""Tests fuer das Overlay: Pfade, Dateien, Menueeintraege, Workflow."""

import configparser
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

import _bootstrap
from lucavis_core import model

OVERLAY = _bootstrap.OVERLAY
BIN = _bootstrap.BIN

PFLICHTDATEIEN = [
    "etc/hostname",
    "etc/hosts",
    "etc/os-release",
    "etc/lightdm/lightdm-gtk-greeter.conf",
    "etc/lightdm/lightdm.conf.d/50-lucavis.conf",
    "etc/live/config.conf.d/50-lucavis.conf",
    "etc/plymouth/plymouthd.conf",
    "etc/skel/Desktop/lucavis-quest.desktop",
    "etc/skel/Desktop/lucavis-einstellungen.desktop",
    "etc/skel/Desktop/lucavis-ruhe-ecke.desktop",
    "etc/xdg/autostart/lucavis-erststart.desktop",
    "etc/xdg/autostart/lucavis-profil-anwenden.desktop",
    "etc/xdg/autostart/lucavis-pruefbericht.desktop",
    "etc/skel/.local/share/applications/me.steenfatt.quest.desktop",
    "etc/skel/.config/gtk-3.0/settings.ini",
    "etc/skel/.config/gtk-4.0/settings.ini",
    "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml",
    "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml",
    "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml",
    "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml",
    "usr/share/applications/lucavis-erststart.desktop",
    "usr/share/applications/lucavis-einstellungen.desktop",
    "usr/share/applications/lucavis-quest.desktop",
    "usr/share/applications/lucavis-ruhe-ecke.desktop",
    "usr/share/applications/lucavis-profil-wechseln.desktop",
    "usr/share/applications/lucavis-quest-installieren.desktop",
    "usr/share/applications/lucavis-pruefbericht.desktop",
    "usr/share/applications/lucavis-medien-ecke.desktop",
    "usr/share/applications/lucavis-tagesplan.desktop",
    "usr/share/applications/lucavis-suche.desktop",
    "usr/share/applications/lucavis-aktualisieren.desktop",
    "usr/share/applications/lucavis-zettel.desktop",
    "usr/share/applications/lucavis-fokus.desktop",
    "usr/share/applications/lucavis-klangraum.desktop",
    "usr/share/applications/lucavis-eve.desktop",
    "usr/share/applications/lucavis-eve-einrichten.desktop",
    "usr/local/bin/lucavis-eve-einrichten",
    "usr/local/lib/lucavis/lucavis_core/eve_einrichten.py",
    "usr/local/lib/lucavis/lucavis_cli/eve_einrichten.py",
    "usr/local/lib/lucavis/lucavis_ui/eve_einrichten.py",
    "usr/share/applications/lucavis-sitzung.desktop",
    "usr/share/applications/lucavis-ablage.desktop",
    "usr/share/applications/lucavis-bilderrahmen.desktop",
    "usr/share/applications/lucavis-zwischenablage.desktop",
    "usr/share/applications/lucavis-kreativ.desktop",
    "usr/share/applications/lucavis-artcraft.desktop",
    "usr/local/bin/lucavis-kreativ",
    "usr/local/bin/lucavis-artcraft",
    "usr/local/lib/lucavis/lucavis_core/kreativ.py",
    "usr/local/lib/lucavis/lucavis_cli/kreativ.py",
    "usr/local/lib/lucavis/lucavis_ui/kreativ.py",
    "etc/xdg/autostart/lucavis-zwischenablage.desktop",
    "usr/local/bin/lucavis-zwischenablage",
    "usr/local/lib/lucavis/lucavis_core/zwischenablage.py",
    "usr/local/lib/lucavis/lucavis_cli/zwischenablage.py",
    "usr/local/lib/lucavis/lucavis_ui/zwischenablage.py",
    "usr/share/icons/hicolor/scalable/apps/lucavis-zwischenablage.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-kreativ.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-artcraft.svg",
    "etc/xdg/autostart/lucavis-bilderrahmen.desktop",
    "etc/xdg/autostart/lucavis-sitzung-wiederherstellen.desktop",
    "etc/systemd/user/lucavis-sitzung-merken.service",
    "usr/local/bin/lucavis-sitzung",
    "usr/local/bin/lucavis-ablage",
    "usr/local/bin/lucavis-bilderrahmen",
    "usr/local/bin/lucavis-fokus",
    "usr/local/bin/lucavis-klangraum",
    "usr/local/bin/lucavis-eve",
    "usr/share/icons/hicolor/scalable/apps/lucavis-aktualisieren.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-zettel.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-fokus.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-klangraum.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-eve.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-sitzung.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-ablage.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-bilderrahmen.svg",
    "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml",
    "usr/share/icons/hicolor/scalable/apps/lucavis-suche.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-pruefbericht.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-tagesplan.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-medien-ecke.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-profil.svg",
    "usr/local/share/lucavis/pakete/quest-installieren.sh",
    "usr/share/icons/hicolor/scalable/apps/lucavis-ruhe-ecke.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-logo.svg",
    "usr/share/icons/hicolor/scalable/apps/lucavis-quest.svg",
    "usr/share/icons/Lucavis/index.theme",
    "usr/share/themes/Lucavis-Dunkel/index.theme",
    "usr/share/themes/Lucavis-Dunkel/gtk-3.0/gtk.css",
    "usr/share/themes/Lucavis-Hell/index.theme",
    "usr/share/themes/Lucavis-Hell/gtk-3.0/gtk.css",
    "usr/share/backgrounds/lucavis/lucavis-hintergrund.svg",
    "usr/share/plymouth/themes/lucavis/lucavis.plymouth",
    "usr/share/plymouth/themes/lucavis/lucavis.script",
    "usr/share/lucavis/version",
    "usr/local/bin/lucavis-erststart",
    "usr/local/bin/lucavis-einstellungen",
    "usr/local/bin/lucavis-quest",
    "usr/local/bin/lucavis-ruhe-ecke",
    "usr/local/bin/lucavis-profil",
    "usr/local/bin/lucavis-pruefbericht",
    "usr/local/bin/lucavis-medien-ecke",
    "usr/local/bin/lucavis-tagesplan",
    "usr/local/bin/lucavis-suche",
    "usr/local/bin/lucavis-aktualisieren",
    "usr/local/bin/lucavis-zettel",
    "usr/local/lib/lucavis/lucavis_core/model.py",
    "usr/local/lib/lucavis/lucavis_core/config.py",
    "usr/local/lib/lucavis/lucavis_core/erststart.py",
    "usr/local/lib/lucavis/lucavis_core/einstellungen.py",
    "usr/local/lib/lucavis/lucavis_core/quest.py",
    "usr/local/lib/lucavis/lucavis_core/effects.py",
    "usr/local/lib/lucavis/lucavis_core/ruhe.py",
    "usr/local/lib/lucavis/lucavis_core/ruhe_audio.py",
    "usr/local/lib/lucavis/lucavis_core/profil.py",
    "usr/local/lib/lucavis/lucavis_core/pruefbericht.py",
    "usr/local/lib/lucavis/lucavis_core/medien.py",
    "usr/local/lib/lucavis/lucavis_core/tagesplan.py",
    "usr/local/lib/lucavis/lucavis_ui/tagesplan.py",
    "usr/local/lib/lucavis/lucavis_cli/tagesplan.py",
    "usr/local/lib/lucavis/lucavis_core/suche.py",
    "usr/local/lib/lucavis/lucavis_cli/suche.py",
    "usr/local/lib/lucavis/lucavis_core/ablage.py",
    "usr/local/lib/lucavis/lucavis_cli/ablage.py",
    "usr/local/lib/lucavis/lucavis_ui/ablage.py",
    "usr/local/lib/lucavis/lucavis_core/bilderrahmen.py",
    "usr/local/lib/lucavis/lucavis_cli/bilderrahmen.py",
    "usr/local/lib/lucavis/lucavis_ui/bilderrahmen.py",
    "usr/local/lib/lucavis/lucavis_ui/suche.py",
    "usr/local/lib/lucavis/lucavis_core/aktualisierung.py",
    "usr/local/lib/lucavis/lucavis_core/zettel.py",
    "usr/local/lib/lucavis/lucavis_cli/aktualisierung.py",
    "usr/local/lib/lucavis/lucavis_cli/zettel.py",
    "usr/local/lib/lucavis/lucavis_ui/aktualisierung.py",
    "usr/local/lib/lucavis/lucavis_ui/zettel.py",
    "usr/local/lib/lucavis/lucavis_ui/pruefbericht.py",
    "usr/local/lib/lucavis/lucavis_ui/medien.py",
    "usr/local/lib/lucavis/lucavis_cli/pruefbericht.py",
    "usr/local/lib/lucavis/lucavis_cli/medien.py",
    "usr/local/lib/lucavis/lucavis_ui/erststart.py",
    "usr/local/lib/lucavis/lucavis_ui/einstellungen.py",
]


class PfadeTest(unittest.TestCase):
    def test_alle_pflichtdateien_da(self):
        for rel in PFLICHTDATEIEN:
            pfad = OVERLAY / rel
            self.assertTrue(pfad.is_file(), f"fehlt: {rel}")

    def test_startprogramme_sind_ausfuehrbar(self):
        for name in (
            "lucavis-erststart",
            "lucavis-einstellungen",
            "lucavis-quest",
            "lucavis-ruhe-ecke",
            "lucavis-profil",
            "lucavis-pruefbericht",
            "lucavis-medien-ecke",
            "lucavis-tagesplan",
            "lucavis-suche",
            "lucavis-aktualisieren",
            "lucavis-zettel",
            "lucavis-ablage",
            "lucavis-bilderrahmen",
        ):
            pfad = BIN / name
            self.assertTrue(pfad.is_file(), name)
            self.assertTrue(pfad.stat().st_mode & 0o111, f"{name} ist nicht ausfuehrbar")
            self.assertIn("/usr/local/lib/lucavis", pfad.read_text(encoding="utf-8"))

    def test_hostname_und_branding(self):
        self.assertEqual((OVERLAY / "etc/hostname").read_text().strip(), "lucavis")
        release = (OVERLAY / "etc/os-release").read_text(encoding="utf-8")
        self.assertIn('PRETTY_NAME="LucavisOS 1.0"', release)
        self.assertIn("ID=debian", release)
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("Lucavis 1.0", version)
        self.assertIn("Einstellungen 1.4", version)
        self.assertIn("Ruhe-Ecke 1.0", version)

    def test_anmeldebildschirm_hat_theme_und_hintergrund(self):
        text = (OVERLAY / "etc/lightdm/lightdm-gtk-greeter.conf").read_text(encoding="utf-8")
        self.assertIn("theme-name=Lucavis-Dunkel", text)
        self.assertIn("font-name=Noto Sans 10", text)
        self.assertIn("background=/usr/share/backgrounds/lucavis/lucavis-hintergrund.svg", text)
        selbst = (OVERLAY / "usr/share/backgrounds/lucavis/lucavis-hintergrund.svg")
        self.assertTrue(selbst.is_file())

    def test_live_nutzer_und_autologin_passen_zusammen(self):
        live = (OVERLAY / "etc/live/config.conf.d/50-lucavis.conf").read_text(encoding="utf-8")
        self.assertIn('LIVE_USERNAME="lucavis"', live)
        self.assertIn('LIVE_HOSTNAME="lucavis"', live)
        lightdm = (OVERLAY / "etc/lightdm/lightdm.conf.d/50-lucavis.conf").read_text(encoding="utf-8")
        self.assertIn("autologin-user=lucavis", lightdm)
        self.assertIn("autologin-session=xfce", lightdm)

    def test_plymouth_theme_ist_standard(self):
        konfig = (OVERLAY / "etc/plymouth/plymouthd.conf").read_text(encoding="utf-8")
        self.assertIn("Theme=lucavis", konfig)
        theme = OVERLAY / "usr/share/plymouth/themes/lucavis/lucavis.plymouth"
        self.assertTrue(theme.is_file())
        self.assertIn("[Plymouth Theme]", theme.read_text(encoding="utf-8"))

    def test_favoritenleiste_hat_quest_und_einstellungen(self):
        # Runde 29: Die Taskleiste traegt Start, Suche und wenige angeheftete
        # Programme. Alle Apps stehen im Startmenue (alphabetische Liste).
        text = (OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").read_text(
            encoding="utf-8"
        )
        self.assertIn("lucavis-start.desktop", text)
        self.assertIn("lucavis-einstellungen.desktop", text)
        self.assertIn("lucavis-tagesplan.desktop", text)
        self.assertIn("lucavis-eve.desktop", text)
        self.assertIn("lucavis-suche.desktop", text)
        self.assertIn("tasklist", text)
        self.assertIn("showdesktop", text)
        for eintrag in (
            "lucavis-quest.desktop",
            "lucavis-ruhe-ecke.desktop",
            "lucavis-profil-wechseln.desktop",
            "lucavis-medien-ecke.desktop",
            "lucavis-pruefbericht.desktop",
            "lucavis-fokus.desktop",
            "lucavis-klangraum.desktop",
            "lucavis-sitzung.desktop",
            "lucavis-ablage.desktop",
            "lucavis-bilderrahmen.desktop",
        ):
            self.assertTrue((OVERLAY / "usr/share/applications" / eintrag).is_file(), eintrag)
        self.assertIn("lucavis-pruefbericht", (
            OVERLAY / "usr/share/applications/lucavis-pruefbericht.desktop"
        ).read_text(encoding="utf-8"))
        ET.fromstring(text)

    def test_kuerzel_for_suche_und_eve(self):
        text = (
            OVERLAY
            / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml"
        ).read_text(encoding="utf-8")
        self.assertIn("&lt;Primary&gt;space", text)
        self.assertIn('value="lucavis-suche"', text)
        self.assertIn("&lt;Primary&gt;&lt;Alt&gt;a", text)
        self.assertIn('value="lucavis-eve --toggle"', text)
        self.assertIn("&lt;Primary&gt;&lt;Alt&gt;d", text)
        self.assertIn('value="lucavis-ablage"', text)
        ET.fromstring(text)


class MenueTest(unittest.TestCase):
    def _lesen(self, name: str) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(strict=False, interpolation=None)
        parser.optionxform = str
        parser.read_string((OVERLAY / "usr/share/applications" / name).read_text(encoding="utf-8"))
        return parser

    def test_quest_eintrag(self):
        eintrag = self._lesen("lucavis-quest.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Type"], "Application")
        self.assertEqual(eintrag["Exec"], "lucavis-quest")
        self.assertEqual(eintrag["Icon"], "lucavis-quest")
        self.assertIn("Paket oder Web-App", eintrag["Comment"])
        self.assertIn("Anmeldung", eintrag["Comment"])

    def test_einstellungen_eintrag(self):
        eintrag = self._lesen("lucavis-einstellungen.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-einstellungen")
        self.assertEqual(eintrag["Icon"], "lucavis-einstellungen")

    def test_erststart_eintrag(self):
        eintrag = self._lesen("lucavis-erststart.desktop")["Desktop Entry"]
        self.assertIn("lucavis-erststart", eintrag["Exec"])
        self.assertIn("--force", eintrag["Exec"])

    def test_ruhe_ecke_eintrag(self):
        eintrag = self._lesen("lucavis-ruhe-ecke.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-ruhe-ecke")
        self.assertEqual(eintrag["Icon"], "lucavis-ruhe-ecke")
        self.assertIn("Ohne Netzwerk", eintrag["Comment"])

    def test_pruefbericht_eintrag(self):
        eintrag = self._lesen("lucavis-pruefbericht.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-pruefbericht")
        self.assertEqual(eintrag["Icon"], "lucavis-pruefbericht")
        self.assertIn("Prueft Lucavis", eintrag["Comment"])
        autostart = (OVERLAY / "etc/xdg/autostart/lucavis-pruefbericht.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Exec=lucavis-pruefbericht --autostart", autostart)
        self.assertIn("X-GNOME-Autostart-enabled=true", autostart)

    def test_medien_eintrag(self):
        eintrag = self._lesen("lucavis-medien-ecke.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-medien-ecke")
        self.assertEqual(eintrag["Icon"], "lucavis-medien-ecke")
        self.assertIn("Ohne Netzwerk", eintrag["Comment"])
        self.assertIn("AudioVideo", eintrag["Categories"])

    def test_ruhe_ecke_hat_musik_knopf(self):
        text = (OVERLAY / "usr/local/lib/lucavis/lucavis_ui/ruhe.py").read_text(encoding="utf-8")
        self.assertIn("Musik zur Ruhe-Ecke", text)
        self.assertIn("lucavis-medien-ecke", text)

    def test_eve_einrichten_eintrag(self):
        eintrag = self._lesen("lucavis-eve-einrichten.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Name"], "EVE einrichten")
        self.assertEqual(eintrag["Exec"], "lucavis-eve-einrichten")
        self.assertEqual(eintrag["Icon"], "lucavis-eve")
        self.assertIn("Schritt", eintrag["Comment"])
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("EVE einrichten 1.0", version)

    def test_version_nennt_die_neuen_apps(self):
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("Pruefbericht 1.0", version)
        self.assertIn("Sitzung 11.0", version)
        self.assertIn("Ablage 12.0", version)
        self.assertIn("Bilderrahmen 13.0", version)
        self.assertIn("Medien-Ecke 1.0", version)
        self.assertIn("Tagesplan 1.0", version)

    def test_tagesplan_eintrag(self):
        eintrag = self._lesen("lucavis-tagesplan.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-tagesplan")
        self.assertEqual(eintrag["Icon"], "lucavis-tagesplan")
        self.assertIn("Prioritaeten", eintrag["Comment"])
        self.assertIn("Office", eintrag["Categories"])

    def test_tagesplan_startet_aus_menue_panel_und_profil(self):
        menue = (OVERLAY / "usr/share/applications/lucavis-tagesplan.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Hidden=false", menue)
        panel = (OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").read_text(
            encoding="utf-8"
        )
        self.assertIn("lucavis-tagesplan.desktop", panel)
        self.assertIn("lucavis-suche.desktop", panel)
        self.assertIn("lucavis-start.desktop", panel)
        # Notizzettel und Aktualisieren stehen im Startmenue (eigene Eintraege).
        for eintrag in ("lucavis-zettel.desktop", "lucavis-aktualisieren.desktop"):
            self.assertTrue((OVERLAY / "usr/share/applications" / eintrag).is_file(), eintrag)

    def test_suche_hat_strg_leertaste(self):
        xml = (
            OVERLAY
            / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml"
        ).read_text(encoding="utf-8")
        self.assertIn("&lt;Primary&gt;space", xml)
        self.assertIn('value="lucavis-suche"', xml)
        baum = ET.fromstring(xml)
        self.assertEqual(baum.get("name"), "xfce4-keyboard-shortcuts")

    def test_suche_eintrag_und_version(self):
        eintrag = self._lesen("lucavis-suche.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-suche")
        self.assertEqual(eintrag["Icon"], "lucavis-suche")
        self.assertIn("Ohne Netzwerk", eintrag["Comment"])
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("Suche 1.0", version)
        self.assertIn("Aktualisierung 1.0", version)
        self.assertIn("Notizzettel 1.0", version)

    def test_aktualisieren_eintrag(self):
        eintrag = self._lesen("lucavis-aktualisieren.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-aktualisieren")
        self.assertEqual(eintrag["Icon"], "lucavis-aktualisieren")
        self.assertIn("System", eintrag["Categories"])

    def test_zettel_eintrag(self):
        eintrag = self._lesen("lucavis-zettel.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-zettel")
        self.assertEqual(eintrag["Icon"], "lucavis-zettel")
        self.assertIn("anheften", eintrag["Comment"])

    def test_quest_installieren_skript(self):
        pfad = OVERLAY / "usr/local/share/lucavis/pakete/quest-installieren.sh"
        self.assertTrue(pfad.stat().st_mode & 0o111, "quest-installieren.sh ist nicht ausfuehrbar")
        text = pfad.read_text(encoding="utf-8")
        self.assertIn("Quest-*.deb", text)
        self.assertIn("sudo -k", text)
        self.assertIn("dpkg -i", text)
        self.assertIn("apt-get", text)

    def test_nativer_quest_eintrag_ist_ausgeblendet(self):
        text = (OVERLAY / "etc/skel/.local/share/applications/me.steenfatt.quest.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Hidden=true", text)
        self.assertIn("NoDisplay=true", text)

    def test_profil_eintraege(self):
        text = (OVERLAY / "usr/share/applications/lucavis-profil-wechseln.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Exec=lucavis-profil --toggle", text)
        autostart = (OVERLAY / "etc/xdg/autostart/lucavis-profil-anwenden.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Exec=lucavis-profil --anwenden", autostart)

    def test_zwischenablage_eintrag_und_version(self):
        eintrag = self._lesen("lucavis-zwischenablage.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-zwischenablage")
        self.assertEqual(eintrag["Icon"], "lucavis-zwischenablage")
        self.assertEqual(eintrag["Hidden"], "false")
        self.assertIn("30", eintrag["Comment"])
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("Zwischenablage 1.0", version)

    def test_zwischenablage_dienst_startet_mit(self):
        text = (OVERLAY / "etc/xdg/autostart/lucavis-zwischenablage.desktop").read_text(
            encoding="utf-8"
        )
        self.assertIn("Exec=lucavis-zwischenablage --dienst", text)
        self.assertIn("X-Lucavis-Profil=arbeit", text)

    def test_zwischenablage_hat_strg_alt_v(self):
        xml = (
            OVERLAY
            / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml"
        ).read_text(encoding="utf-8")
        self.assertIn("&lt;Primary&gt;&lt;Alt&gt;v", xml)
        self.assertIn('value="lucavis-zwischenablage"', xml)
        ET.fromstring(xml)

    def test_kreativ_eintrag_und_version(self):
        eintrag = self._lesen("lucavis-kreativ.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-kreativ")
        self.assertEqual(eintrag["Icon"], "lucavis-kreativ")
        self.assertIn("Graphics", eintrag["Categories"])
        self.assertIn("AudioVideo", eintrag["Categories"])
        self.assertEqual(eintrag["Hidden"], "false")
        version = (OVERLAY / "usr/share/lucavis/version").read_text(encoding="utf-8")
        self.assertIn("Kreativ 1.0", version)

    def test_artcraft_launcher_eintrag(self):
        eintrag = self._lesen("lucavis-artcraft.desktop")["Desktop Entry"]
        self.assertEqual(eintrag["Exec"], "lucavis-artcraft")
        self.assertEqual(eintrag["Icon"], "lucavis-artcraft")
        self.assertIn("ohne Netz", eintrag["Comment"])

    def test_kreativ_steht_in_der_leiste(self):
        # Runde 29: Kreativ und Notizzettel stehen im Startmenue, nicht als
        # eigene Kacheln in der Taskleiste.
        for eintrag in ("lucavis-kreativ.desktop", "lucavis-zettel.desktop"):
            self.assertTrue((OVERLAY / "usr/share/applications" / eintrag).is_file(), eintrag)
        panel = (OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").read_text(
            encoding="utf-8"
        )
        self.assertIn("lucavis-start.desktop", panel)
        self.assertIn("plugin-4", panel)

    def test_build_holt_den_launcher_mit_pruefsumme(self):
        text = (_bootstrap.LUCAVIS / "scripts/build.sh").read_text(encoding="utf-8")
        self.assertIn("craft-launcher/releases/download", text)
        self.assertIn("-linux-x86_64.AppImage", text)
        self.assertIn("ARTCRAFT_VERSION=\"0.20.9\"", text)
        self.assertIn("0e9bf194af1dc111e50720d25cabcb6a9b303cfb4160e1e26aa1e3262fd9465c", text)
        self.assertIn("readonly ARTCRAFT_BYTES=24095224", text)
        self.assertIn("install_artcraft_launcher", text)
        self.assertIn("Die SHA-256 des ArtCraft Launchers stimmt nicht", text)

    def test_zwischenablage_befehl_ist_ausfuehrbar(self):
        pfad = OVERLAY / "usr/local/bin/lucavis-zwischenablage"
        self.assertTrue(pfad.stat().st_mode & 0o111, pfad.name)
        self.assertIn("lucavis_cli.zwischenablage", pfad.read_text(encoding="utf-8"))

    def test_schreibtisch_symbole_sind_ausfuehrbar(self):
        for pfad in (OVERLAY / "etc/skel/Desktop").glob("*.desktop"):
            self.assertTrue(pfad.stat().st_mode & 0o111, pfad.name)
            text = pfad.read_text(encoding="utf-8")
            self.assertIn("Exec=", text, pfad.name)

    def test_autostart_eintrag(self):
        text = (OVERLAY / "etc/xdg/autostart/lucavis-erststart.desktop").read_text(encoding="utf-8")
        self.assertIn("Exec=lucavis-erststart", text)
        self.assertIn("X-GNOME-Autostart-enabled=true", text)


class BildTest(unittest.TestCase):
    def test_symbole_sind_gueltiges_svg(self):
        for pfad in (OVERLAY / "usr/share/icons/hicolor/scalable/apps").glob("*.svg"):
            ET.fromstring(pfad.read_text(encoding="utf-8"))

    def test_hintergrund_ist_gueltiges_svg(self):
        ET.fromstring((OVERLAY / "usr/share/backgrounds/lucavis/lucavis-hintergrund.svg").read_text())

    def test_icon_theme_erbt_adwaita(self):
        text = (OVERLAY / "usr/share/icons/Lucavis/index.theme").read_text(encoding="utf-8")
        self.assertIn("Inherits=Adwaita,hicolor", text)


class SchichtenTest(unittest.TestCase):
    def test_kern_importiert_kein_gtk(self):
        for pfad in (OVERLAY / "usr/local/lib/lucavis/lucavis_core").glob("*.py"):
            text = pfad.read_text(encoding="utf-8")
            self.assertNotIn("import gi", text, pfad.name)
            self.assertNotIn("gi.repository", text, pfad.name)

    def test_gui_laedt_gtk_erst_beim_start(self):
        for pfad in (OVERLAY / "usr/local/lib/lucavis/lucavis_ui").glob("*.py"):
            text = pfad.read_text(encoding="utf-8")
            if "import gi" in text:
                self.assertIn("try:", text, pfad.name)

    def test_version_im_modell(self):
        self.assertEqual(model.APP_VERSION, "1.4")
        self.assertEqual(model.LUCAVIS_VERSION, "1.0")


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.text = _bootstrap.WORKFLOW.read_text(encoding="utf-8")

    def test_workflow_baut_iso(self):
        self.assertIn("ubuntu-24.04", self.text)
        self.assertIn("bash os/scripts/pruefen.sh", self.text)
        self.assertIn("bash os/scripts/build.sh", self.text)
        # Runde 26: kein Artefakt-Upload mehr (GitHub-Speicher voll).
        self.assertNotIn("actions/upload-artifact", self.text)
        self.assertIn("squashfs-tools", self.text)
        self.assertIn("xorriso", self.text)

    def test_workflow_prueft_die_summen(self):
        self.assertIn("sha256sum -c", self.text)

    def test_workflow_hat_kein_gh_token_im_klartext(self):
        self.assertNotIn("ghp_", self.text)
        self.assertNotIn("token:", self.text)


if __name__ == "__main__":
    unittest.main()


class BildHelferTest(unittest.TestCase):
    """Das Bild aus der Sitzung kommt von einem eigenen Programm, nicht von QEMU."""

    def setUp(self):
        self.pfad = BIN / "lucavis-desktop-bild"

    def test_da_und_ausfuehrbar(self):
        self.assertTrue(self.pfad.is_file())
        self.assertTrue(self.pfad.stat().st_mode & 0o111)

    def test_ohne_ziel_klarer_hinweis(self):
        ergebnis = subprocess.run(
            [sys.executable, str(self.pfad)], capture_output=True, text=True, check=False
        )
        self.assertEqual(ergebnis.returncode, 2)
        self.assertIn("ZIEL", ergebnis.stderr)

    def test_gtk_fehlt_ist_kein_absturz(self):
        ergebnis = subprocess.run(
            [sys.executable, str(self.pfad), "/tmp/gibt-es-nicht.png"],
            capture_output=True, text=True, check=False,
        )
        self.assertIn(ergebnis.returncode, (0, 1))
        if ergebnis.returncode == 1:
            self.assertTrue(ergebnis.stderr.strip())
