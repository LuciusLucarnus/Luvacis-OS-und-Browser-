"""Tests fuer Runde 29: Icon-Set, Taskleiste, Startmenue, Regeln.

Lokal pruefbar ist hier alles, was ohne ISO und ohne Bildschirm geht:
SVG-Quellen, PNG-Groessen und -Format, Kontaktboegen, Panel-Aufbau,
Fensterrahmen-Themes, Startmenue-Logik, Systembereich-Logik und die festen
Regeln gegen Werbung, Telemetrie, Konto-Zwang und Update-Naeufe.
"""

from __future__ import annotations

import configparser
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

import _bootstrap
from lucavis_core import desktop_regeln, startmenue, systembereich

NOVAOS = Path(__file__).resolve().parent.parent
OVERLAY = NOVAOS / "overlay"
LIB = OVERLAY / "usr/local/lib/lucavis"
BIN = OVERLAY / "usr/local/bin"
HICOLOR = OVERLAY / "usr/share/icons/hicolor"
LUCAVIS_ICONS = OVERLAY / "usr/share/icons/Lucavis"
QUELLEN_FENSTER = NOVAOS / "design/fenster"
BELEGE = NOVAOS / "belege"
GROESSEN = (16, 24, 32, 48, 64, 128, 256)
ERLAUBTE_FARBEN = {"#1C2535", "#33425A", "#EEF1F5", "#93A2B8", "#E63E4A", "none"}

ERWARTETE_ICONS = {
    "lucavis-ablage",
    "lucavis-akku",
    "lucavis-aktualisieren",
    "lucavis-artcraft",
    "lucavis-benachrichtigungen",
    "lucavis-bilderrahmen",
    "lucavis-browser",
    "lucavis-dateien",
    "lucavis-desktop-zeigen",
    "lucavis-einstellungen",
    "lucavis-energie",
    "lucavis-erststart",
    "lucavis-eve",
    "lucavis-fenster-maximieren",
    "lucavis-fenster-minimieren",
    "lucavis-fenster-schliessen",
    "lucavis-fenster-wiederherstellen",
    "lucavis-fokus",
    "lucavis-foto",
    "lucavis-klangraum",
    "lucavis-kreativ",
    "lucavis-lautstaerke",
    "lucavis-logo",
    "lucavis-medien-ecke",
    "lucavis-nachtlicht",
    "lucavis-papierkorb",
    "lucavis-profil",
    "lucavis-pruefbericht",
    "lucavis-quest",
    "lucavis-ruhe-ecke",
    "lucavis-sitzung",
    "lucavis-sperren",
    "lucavis-start",
    "lucavis-suche",
    "lucavis-tagesplan",
    "lucavis-terminal",
    "lucavis-uhr",
    "lucavis-wlan",
    "lucavis-zettel",
    "lucavis-zwischenablage",
}

SYSTEM_OVERRIDES = {
    "folder": "lucavis-dateien",
    "folder-open": "lucavis-dateien",
    "user-home": "lucavis-dateien",
    "user-trash": "lucavis-papierkorb",
    "user-trash-full": "lucavis-papierkorb",
    "web-browser": "lucavis-browser",
    "firefox-esr": "lucavis-browser",
    "user-desktop": "lucavis-desktop-zeigen",
}


def png_lesen(pfad: Path) -> tuple[int, int, int, int, bytes]:
    """Liest ein PNG (nur was die Tests brauchen) und prueft die Struktur."""
    daten = pfad.read_bytes()
    if not daten.startswith(b"\x89PNG\r\n\x1a\n"):
        raise AssertionError(f"{pfad}: falsche PNG-Signatur")
    pos = 8
    breite = hoehe = bit = farbtyp = 0
    idat = bytearray()
    while pos < len(daten):
        laenge = struct.unpack(">I", daten[pos : pos + 4])[0]
        art = daten[pos + 4 : pos + 8]
        inhalt = daten[pos + 8 : pos + 8 + laenge]
        pruef = struct.unpack(">I", daten[pos + 8 + laenge : pos + 12 + laenge])[0]
        if zlib.crc32(art + inhalt) & 0xFFFFFFFF != pruef:
            raise AssertionError(f"{pfad}: CRC falsch in {art!r}")
        if art == b"IHDR":
            breite, hoehe, bit, farbtyp = struct.unpack(">IIBB", inhalt[:10])
        elif art == b"IDAT":
            idat += inhalt
        elif art == b"IEND":
            break
        pos += 12 + laenge
    if not idat:
        raise AssertionError(f"{pfad}: kein IDAT")
    roh = zlib.decompress(bytes(idat))
    kanaele = {2: 3, 6: 4}.get(farbtyp)
    if kanaele is None:
        raise AssertionError(f"{pfad}: Farbtyp {farbtyp} nicht erwartet")
    if len(roh) != hoehe * (1 + breite * kanaele):
        raise AssertionError(f"{pfad}: entpackte Groesse passt nicht")
    return breite, hoehe, bit, farbtyp, roh


def svg_text(pfad: Path) -> str:
    return pfad.read_text(encoding="utf-8")


def ohne_kommentare(text: str) -> str:
    """Entfernt XML-Kommentare, damit nur echte Werte geprueft werden."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


class IconSetTest(unittest.TestCase):
    def test_alle_icons_sind_da(self):
        vorhanden = {p.stem for p in (HICOLOR / "scalable/apps").glob("*.svg")}
        self.assertEqual(vorhanden, ERWARTETE_ICONS)

    def test_svgs_sind_gueltig_und_ohne_text(self):
        verboten = {"text", "tspan", "image", "linearGradient", "radialGradient",
                    "filter", "style", "script", "foreignObject", "use"}
        for pfad in sorted((HICOLOR / "scalable/apps").glob("*.svg")):
            wurzel = ET.fromstring(svg_text(pfad))
            self.assertEqual(wurzel.tag.split("}")[-1], "svg", pfad.name)
            self.assertEqual(wurzel.get("viewBox"), "0 0 64 64", pfad.name)
            for element in wurzel.iter():
                tag = element.tag.split("}")[-1]
                self.assertNotIn(tag, verboten, f"{pfad.name}: <{tag}>")
                for attr in ("fill", "stroke"):
                    wert = element.get(attr)
                    if wert is not None:
                        self.assertIn(wert, ERLAUBTE_FARBEN, f"{pfad.name}: {wert}")
            titel = [e for e in wurzel if e.tag.split("}")[-1] == "title"]
            self.assertTrue(titel and (titel[0].text or "").strip(), pfad.name)
            # Keine Emojis oder Sonderzeichen im Titel.
            self.assertTrue((titel[0].text or "").isascii(), pfad.name)

    def test_alle_icons_nutzen_dasselbe_raster(self):
        for pfad in sorted((HICOLOR / "scalable/apps").glob("*.svg")):
            wurzel = ET.fromstring(svg_text(pfad))
            formen = [e for e in wurzel if e.tag.split("}")[-1] not in ("title",)]
            self.assertGreaterEqual(len(formen), 2, pfad.name)
            platte = formen[0]
            self.assertEqual(platte.tag.split("}")[-1], "rect", pfad.name)
            self.assertEqual(
                (platte.get("x"), platte.get("y"), platte.get("width"),
                 platte.get("height"), platte.get("rx")),
                ("4", "4", "56", "56", "12"),
                pfad.name,
            )
            self.assertEqual(platte.get("fill"), "#1C2535", pfad.name)
            self.assertEqual(platte.get("stroke"), "#33425A", pfad.name)
            self.assertEqual(platte.get("stroke-width"), "2", pfad.name)
            for element in formen[1:]:
                tag = element.tag.split("}")[-1]
                if element.get("stroke") not in (None, "none"):
                    breite = float(element.get("stroke-width"))
                    self.assertIn(breite, {3.5, 4.0, 4.5, 5.0}, pfad.name)
                    if tag in ("line", "polyline", "polygon", "path"):
                        self.assertEqual(element.get("stroke-linecap"), "round", pfad.name)
                    if tag in ("polyline", "polygon", "path"):
                        self.assertEqual(element.get("stroke-linejoin"), "round", pfad.name)

    def test_pngs_in_allen_sieben_groessen(self):
        for name in sorted(ERWARTETE_ICONS):
            for groesse in GROESSEN:
                pfad = HICOLOR / f"{groesse}x{groesse}" / "apps" / f"{name}.png"
                self.assertTrue(pfad.is_file(), f"fehlt: {pfad}")
                breite, hoehe, bit, farbtyp, roh = png_lesen(pfad)
                self.assertEqual((breite, hoehe, bit, farbtyp), (groesse, groesse, 8, 6))
                self.assertGreater(pfad.stat().st_size, 80, pfad.name)

    def test_pngs_sind_nicht_leer_und_haben_klare_farben(self):
        for name in ("lucavis-start", "lucavis-suche", "lucavis-papierkorb",
                     "lucavis-einstellungen", "lucavis-browser"):
            for groesse in (16, 24, 32):
                pfad = HICOLOR / f"{groesse}x{groesse}" / "apps" / f"{name}.png"
                breite, hoehe, _bit, _farbtyp, roh = png_lesen(pfad)
                schritt = 1 + breite * 4
                sichtbar = 0
                farben = set()
                for y in range(hoehe):
                    zeile = roh[y * schritt + 1 : (y + 1) * schritt]
                    for x in range(breite):
                        r, g, b, a = zeile[x * 4 : x * 4 + 4]
                        if a > 128:
                            sichtbar += 1
                            farben.add((r // 32, g // 32, b // 32))
                self.assertGreater(sichtbar, groesse * groesse // 4, f"{name}@{groesse}")
                self.assertGreaterEqual(len(farben), 2, f"{name}@{groesse}")

    def test_lucavis_theme_ueberschreibt_systemnamen(self):
        for name, quelle in SYSTEM_OVERRIDES.items():
            svg = LUCAVIS_ICONS / "scalable/apps" / f"{name}.svg"
            self.assertTrue(svg.is_file(), name)
            self.assertIn("viewBox=\"0 0 64 64\"", svg_text(svg))
            self.assertEqual(
                svg_text(svg).split("<title>")[1].split("</title>")[0],
                svg_text(HICOLOR / "scalable/apps" / f"{quelle}.svg").split("<title>")[1].split("</title>")[0],
                name,
            )
            for groesse in GROESSEN:
                png = LUCAVIS_ICONS / f"{groesse}x{groesse}" / "apps" / f"{name}.png"
                self.assertTrue(png.is_file(), f"{name}@{groesse}")
                breite, hoehe, _bit, farbtyp, _roh = png_lesen(png)
                self.assertEqual((breite, hoehe, farbtyp), (groesse, groesse, 6))

    def test_index_theme_nennt_alle_groessen(self):
        text = (LUCAVIS_ICONS / "index.theme").read_text(encoding="utf-8")
        self.assertIn("Inherits=Adwaita,hicolor", text)
        for groesse in GROESSEN:
            self.assertIn(f"{groesse}x{groesse}/apps", text)
        self.assertIn("scalable/apps", text)

    def test_fensterzeichen_sind_gueltige_svgs(self):
        erwartet = {"minimieren", "maximieren", "wiederherstellen", "schliessen", "menue"}
        vorhanden = {p.stem for p in QUELLEN_FENSTER.glob("*.svg")}
        self.assertEqual(vorhanden, erwartet)
        for pfad in sorted(QUELLEN_FENSTER.glob("*.svg")):
            wurzel = ET.fromstring(svg_text(pfad))
            self.assertEqual(wurzel.get("viewBox"), "0 0 64 64")
            self.assertNotIn("<text", svg_text(pfad))

    def test_kontaktboegen_sind_da_und_unterscheiden_sich(self):
        erwartet = {
            "icons-gross-dunkel.png": (1256, 788),
            "icons-gross-hell.png": (1256, 788),
            "icons-mittel-dunkel.png": (846, 286),
            "icons-mittel-hell.png": (846, 286),
            "icons-klein-dunkel.png": (694, 416),
            "icons-klein-hell.png": (694, 416),
        }
        for name, masse in erwartet.items():
            pfad = BELEGE / name
            self.assertTrue(pfad.is_file(), name)
            breite, hoehe, bit, farbtyp, roh = png_lesen(pfad)
            self.assertEqual((breite, hoehe, bit, farbtyp), (*masse, 8, 2), name)
            self.assertGreater(pfad.stat().st_size, 10_000, name)
        dunkel = png_lesen(BELEGE / "icons-gross-dunkel.png")[4]
        hell = png_lesen(BELEGE / "icons-gross-hell.png")[4]
        self.assertLess(sum(dunkel[1:4]), 120)   # dunkler Grund oben links
        self.assertGreater(sum(hell[1:4]), 600)  # heller Grund oben links
        self.assertNotEqual(dunkel, hell)

    def test_jedes_desktop_icon_hat_ein_bild(self):
        for ordner in (
            OVERLAY / "usr/share/applications",
            OVERLAY / "etc/skel/Desktop",
            OVERLAY / "etc/xdg/autostart",
        ):
            for pfad in sorted(ordner.glob("*.desktop")):
                parser = configparser.ConfigParser(strict=False, interpolation=None)
                parser.optionxform = str
                parser.read_string(svg_text(pfad))
                if not parser.has_section("Desktop Entry"):
                    continue
                icon = parser["Desktop Entry"].get("Icon")
                if not icon:
                    continue
                self.assertTrue(
                    (HICOLOR / "scalable/apps" / f"{icon}.svg").is_file()
                    or (LUCAVIS_ICONS / "scalable/apps" / f"{icon}.svg").is_file(),
                    f"{pfad.name}: Icon {icon} fehlt",
                )


class PanelTest(unittest.TestCase):
    def setUp(self):
        self.pfad = OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
        self.text = svg_text(self.pfad)
        self.baum = ET.fromstring(self.text)
        self.plugins: dict[str, ET.Element] = {}
        for prop in self.baum.iter("property"):
            if prop.get("name", "").startswith("plugin-") and prop.get("type") == "string":
                self.plugins[prop.get("name")] = prop

    def _wert(self, element: ET.Element, name: str) -> str | None:
        for prop in element.findall("property"):
            if prop.get("name") == name:
                return prop.get("value")
        return None

    def _items(self, nummer: str) -> list[str]:
        plugin = self.plugins[f"plugin-{nummer}"]
        for prop in plugin.findall("property"):
            if prop.get("name") == "items":
                return [w.get("value") for w in prop.findall("value")]
        return []

    def test_taskleiste_ist_unten_und_hat_alle_bereiche(self):
        self.assertIn('value="p=10;x=0;y=0"', self.text)
        self.assertIn("Taskleiste unten", self.text)
        panel = None
        for prop in self.baum.iter("property"):
            if prop.get("name") == "panel-1":
                panel = prop
        self.assertIsNotNone(panel)
        self.assertEqual(self._wert(panel, "position"), "p=10;x=0;y=0")
        self.assertEqual(self._wert(panel, "length"), "100.00000000000000000000")
        self.assertEqual(int(self._wert(panel, "size")), 42)
        ids = [v.get("value") for v in panel.find("property[@name='plugin-ids']").findall("value")]
        self.assertEqual(ids, [str(i) for i in range(1, 10)])

    def test_start_suche_angeheftet_tasklist_systembereich(self):
        self.assertEqual(self.plugins["plugin-1"].get("value"), "launcher")
        self.assertEqual(self._items("1"), ["lucavis-start.desktop"])
        self.assertEqual(self.plugins["plugin-2"].get("value"), "launcher")
        self.assertEqual(self._items("2"), ["lucavis-suche.desktop"])
        self.assertEqual(
            self._items("3"),
            [
                "lucavis-dateien.desktop",
                "lucavis-terminal.desktop",
                "lucavis-tagesplan.desktop",
                "lucavis-eve.desktop",
                "lucavis-einstellungen.desktop",
            ],
        )
        task = self.plugins["plugin-4"]
        self.assertEqual(task.get("value"), "tasklist")
        self.assertEqual(self._wert(task, "show-labels"), "true")
        self.assertEqual(self._wert(task, "grouping"), "true")
        self.assertEqual(self._wert(task, "show-handle"), "false")
        sep = self.plugins["plugin-5"]
        self.assertEqual(sep.get("value"), "separator")
        self.assertEqual(self._wert(sep, "expand"), "true")
        self.assertEqual(self.plugins["plugin-6"].get("value"), "systray")
        self.assertEqual(self.plugins["plugin-7"].get("value"), "launcher")
        self.assertEqual(
            self._items("7"),
            [
                "lucavis-wlan.desktop",
                "lucavis-lautstaerke.desktop",
                "lucavis-benachrichtigungen.desktop",
            ],
        )
        uhr = self.plugins["plugin-8"]
        self.assertEqual(uhr.get("value"), "clock")
        self.assertEqual(self._wert(uhr, "digital-layout"), "3")
        self.assertEqual(self._wert(uhr, "digital-time-format"), "%H:%M")
        self.assertEqual(self._wert(uhr, "digital-date-format"), "%d.%m.%Y")
        self.assertEqual(self.plugins["plugin-9"].get("value"), "showdesktop")

    def test_panel_launcher_haben_vorhandene_eintraege_mit_icons(self):
        for nummer in ("1", "2", "3", "7"):
            for kennung in self._items(nummer):
                pfad = OVERLAY / "usr/share/applications" / kennung
                self.assertTrue(pfad.is_file(), kennung)
                text = svg_text(pfad)
                icon = re.search(r"^Icon=(.+)$", text, re.M)
                self.assertIsNotNone(icon, kennung)
                self.assertTrue(
                    (HICOLOR / "scalable/apps" / f"{icon.group(1)}.svg").is_file(),
                    f"{kennung}: Icon {icon.group(1)} fehlt",
                )

    def test_panel_hat_kein_altes_menue_und_keine_werbung(self):
        werte = ohne_kommentare(self.text)
        for verboten in ("applicationsmenu", "whisker", "werbung", "empfehlung"):
            self.assertNotIn(verboten, werte.lower())
        self.assertNotIn("telemetry", werte.lower())

    def test_systemknoepfe_rufen_systembereich_auf(self):
        for kennung, modus in (
            ("lucavis-wlan.desktop", "wlan"),
            ("lucavis-lautstaerke.desktop", "lautstaerke"),
            ("lucavis-benachrichtigungen.desktop", "benachrichtigungen"),
        ):
            text = svg_text(OVERLAY / "usr/share/applications" / kennung)
            self.assertIn(f"Exec=lucavis-systembereich {modus}", text)
            self.assertIn("NoDisplay=true", text)

    def test_desktop_zeigt_dateien_und_papierkorb(self):
        text = svg_text(OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml")
        self.assertIn('name="show-home" type="bool" value="true"', text)
        self.assertIn('name="show-trash" type="bool" value="true"', text)
        self.assertIn('name="show-filesystem" type="bool" value="false"', text)
        self.assertTrue((LUCAVIS_ICONS / "scalable/apps/user-home.svg").is_file())
        self.assertTrue((LUCAVIS_ICONS / "scalable/apps/user-trash.svg").is_file())

    def test_desktop_bleibt_dunkel_und_nutzt_lucavis_icons(self):
        xsettings = svg_text(OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml")
        self.assertIn('value="Lucavis-Dunkel"', xsettings)
        self.assertIn('value="Lucavis"', xsettings)
        for pfad in (
            OVERLAY / "etc/skel/.config/gtk-3.0/settings.ini",
            OVERLAY / "etc/skel/.config/gtk-4.0/settings.ini",
        ):
            text = svg_text(pfad)
            self.assertIn("gtk-theme-name=Lucavis-Dunkel", text)
            self.assertIn("gtk-icon-theme-name=Lucavis", text)

    def test_fensterknoepfe_sind_windows_nahe(self):
        xfwm = svg_text(OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml")
        self.assertIn('name="theme" type="string" value="Lucavis-Dunkel"', xfwm)
        self.assertIn('name="button_layout" type="string" value="|HMC"', xfwm)
        xsettings = svg_text(OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml")
        self.assertIn('value="minimize,maximize,close"', xsettings)


class FensterThemeTest(unittest.TestCase):
    def test_themerc_und_rahmenbilder(self):
        for thema, farbe in (("Lucavis-Dunkel", "#EEF1F5"), ("Lucavis-Hell", "#1B2433")):
            ordner = OVERLAY / "usr/share/themes" / thema / "xfwm4"
            themerc = svg_text(ordner / "themerc")
            self.assertIn("button_layout=|HMC", themerc)
            self.assertIn(f"active_text_color={farbe}", themerc)
            for zustand in ("active", "inactive"):
                for name in ("top-left", "top-right", "left", "right", "bottom",
                             "bottom-left", "bottom-right") + tuple(
                    f"title-{n}" for n in range(1, 6)
                ):
                    png = ordner / f"{name}-{zustand}.png"
                    self.assertTrue(png.is_file(), f"{thema}: {png.name}")
                    breite, hoehe, bit, farbtyp, _roh = png_lesen(png)
                    self.assertEqual((bit, farbtyp), (8, 2))

    def test_knoepfe_mit_zustaenden(self):
        for thema in ("Lucavis-Dunkel", "Lucavis-Hell"):
            ordner = OVERLAY / "usr/share/themes" / thema / "xfwm4"
            for knopf in ("hide", "maximize", "maximize-toggled", "close", "menu"):
                for zustand in ("active", "inactive", "prelight", "pressed"):
                    png = ordner / f"{knopf}-{zustand}.png"
                    self.assertTrue(png.is_file(), f"{thema}: {png.name}")
                    breite, hoehe, bit, farbtyp, _roh = png_lesen(png)
                    self.assertEqual((breite, hoehe, bit, farbtyp), (32, 32, 8, 6))

    def test_schliessen_ist_rot_beim_ueberfahren(self):
        for thema in ("Lucavis-Dunkel", "Lucavis-Hell"):
            png = OVERLAY / "usr/share/themes" / thema / "xfwm4/close-prelight.png"
            breite, hoehe, _bit, _farbtyp, roh = png_lesen(png)
            schritt = 1 + breite * 4
            rot = 0
            for y in range(hoehe):
                zeile = roh[y * schritt + 1 : (y + 1) * schritt]
                for x in range(breite):
                    r, g, b, a = zeile[x * 4 : x * 4 + 4]
                    if a > 200 and r > 200 and g < 100 and b < 100:
                        rot += 1
            self.assertGreater(rot, 100, thema)

    def test_gtk_css_hat_dunkle_menues_und_aktive_markierung(self):
        text = svg_text(OVERLAY / "usr/share/themes/Lucavis-Dunkel/gtk-3.0/gtk.css")
        self.assertIn("#E63E4A" if "#E63E4A" in text else "#e63e4a", text)
        self.assertIn(".tasklist-button:checked", text)
        self.assertIn("inset 0 -3px #e63e4a", text)
        self.assertIn(".context-menu", text)
        self.assertIn(".startmenue", text)
        self.assertIn("#111824", text)
        hell = svg_text(OVERLAY / "usr/share/themes/Lucavis-Hell/gtk-3.0/gtk.css")
        self.assertIn(".tasklist-button:checked", hell)
        self.assertIn("#e63e4a", hell)


class _FakePopen:
    def __init__(self):
        self.aufrufe: list[list[str]] = []

    def __call__(self, befehl, **_kwargs):
        self.aufrufe.append(list(befehl))
        return object()


def _desktop_dir(tmp: Path, name: str, inhalt: str) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    pfad = tmp / name
    pfad.write_text("[Desktop Entry]\n" + inhalt.strip() + "\n", encoding="utf-8")
    return pfad


class StartMenuTest(unittest.TestCase):
    def _ordner(self, tmp: Path) -> Path:
        _desktop_dir(
            tmp,
            "lucavis-dateien.desktop",
            "Type=Application\nName=Dateien\nComment=Dateien oeffnen\nExec=thunar %U\nIcon=lucavis-dateien\n",
        )
        _desktop_dir(
            tmp,
            "lucavis-einstellungen.desktop",
            "Type=Application\nName=Lucavis-Einstellungen\nComment=Theme\nExec=lucavis-einstellungen\nIcon=lucavis-einstellungen\n",
        )
        _desktop_dir(
            tmp,
            "zettel.desktop",
            "Type=Application\nName=Zettel\nComment=Notiz anheften\nExec=lucavis-zettel\nIcon=lucavis-zettel\nKeywords=Notiz;Haftnotiz;\n",
        )
        _desktop_dir(
            tmp,
            "versteckt.desktop",
            "Type=Application\nName=Versteckt\nExec=true\nHidden=true\n",
        )
        _desktop_dir(
            tmp,
            "ohne-anzeige.desktop",
            "Type=Application\nName=Ohne Anzeige\nExec=true\nNoDisplay=true\n",
        )
        _desktop_dir(
            tmp,
            "gnome-only.desktop",
            "Type=Application\nName=GNOME Only\nExec=true\nOnlyShowIn=GNOME;\n",
        )
        _desktop_dir(
            tmp,
            "link.desktop",
            "Type=Link\nName=Ein Link\nURL=https://example.org\n",
        )
        return tmp

    def test_alphabetische_liste_und_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(Path(tmp))
            namen = [p.name for p in startmenue.programme([ordner])]
            self.assertEqual(namen, ["Dateien", "Lucavis-Einstellungen", "Zettel"])
            self.assertEqual(
                [p.id for p in startmenue.angeheftet([ordner])],
                ["lucavis-dateien.desktop", "lucavis-einstellungen.desktop"],
            )
            treffer = startmenue.suchen([ordner], "notiz")
            self.assertEqual([p.id for p in treffer], ["zettel.desktop"])
            self.assertEqual(startmenue.suchen([ordner], "einstellungen")[0].id, "lucavis-einstellungen.desktop")
            self.assertEqual(startmenue.suchen([ordner], "gibtsnicht"), [])
            self.assertEqual(len(startmenue.suchen([ordner], "")), 3)

    def test_startbefehl_ohne_platzhalter(self):
        programm = startmenue.suchen([self._ordner(Path(tempfile.mkdtemp()))], "dateien")[0]
        self.assertEqual(startmenue.startbefehl(programm), ["thunar"])
        popen = _FakePopen()
        erfolg, meldung = startmenue.starten(programm, popen=popen)
        self.assertTrue(erfolg)
        self.assertEqual(popen.aufrufe, [["thunar"]])
        self.assertIn("thunar", meldung)

    def test_start_ohne_befehl_ist_ein_fehler(self):
        erfolg, meldung = startmenue.befehl_starten([])
        self.assertFalse(erfolg)
        self.assertTrue(meldung)

    def test_overlay_hat_angeheftete_und_kein_altes_menue(self):
        ordner = [OVERLAY / "usr/share/applications"]
        angeheftet = startmenue.angeheftet(ordner)
        self.assertEqual([p.id for p in angeheftet], list(startmenue.PINNED_IDS))
        for programm in angeheftet:
            self.assertTrue((HICOLOR / "scalable/apps" / f"{programm.icon}.svg").is_file(), programm.icon)
        alle = startmenue.programme(ordner)
        ids = {p.id for p in alle}
        self.assertIn("lucavis-quest.desktop", ids)
        self.assertIn("lucavis-foto.desktop", ids)
        self.assertIn("lucavis-nachtlicht.desktop", ids)
        self.assertIn("lucavis-klangraum.desktop", ids)
        self.assertNotIn("me.steenfatt.quest.desktop", ids)
        # Interne Knoepfe stehen nicht in der Programm-Liste.
        self.assertNotIn("lucavis-start.desktop", ids)
        self.assertNotIn("lucavis-wlan.desktop", ids)

    def test_suche_hat_keine_werbung_oder_empfehlungen(self):
        ordner = [OVERLAY / "usr/share/applications"]
        for begriff in ("werbung", "empfehlung", "telemetrie", "tracking", "cloud", "spiel"):
            self.assertEqual(startmenue.suchen(ordner, begriff), [], begriff)
        for programm in startmenue.programme(ordner):
            self.assertNotIn("http://", programm.exec)
            self.assertNotIn("https://", programm.exec)

    def test_cli_liste_json_und_suche(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(Path(tmp))
            skript = str(BIN / "lucavis-startmenue")
            umgebung = dict(os.environ)
            umgebung["PYTHONPATH"] = str(LIB)

            def lauf(*args: str) -> subprocess.CompletedProcess[str]:
                return subprocess.run(
                    [sys.executable, skript, "--ordner", str(ordner), *args],
                    capture_output=True, text=True, check=False, env=umgebung,
                )

            liste = lauf("--liste")
            self.assertEqual(liste.returncode, 0, liste.stderr)
            self.assertEqual(liste.stdout.splitlines(), ["Dateien", "Lucavis-Einstellungen", "Zettel"])
            daten = lauf("--json")
            self.assertEqual(daten.returncode, 0, daten.stderr)
            geladen = json.loads(daten.stdout)
            self.assertEqual(set(geladen), {"angeheftet", "programme"})
            self.assertEqual(len(geladen["programme"]), 3)
            suche = lauf("--suche", "notiz")
            self.assertEqual(suche.returncode, 0)
            self.assertIn("Zettel", suche.stdout)

    def test_start_eintrag_und_bin_rechte(self):
        text = svg_text(OVERLAY / "usr/share/applications/lucavis-start.desktop")
        self.assertIn("Exec=lucavis-startmenue", text)
        self.assertIn("Icon=lucavis-start", text)
        self.assertIn("NoDisplay=true", text)
        for name in ("lucavis-startmenue", "lucavis-systembereich"):
            pfad = BIN / name
            self.assertTrue(pfad.is_file(), name)
            self.assertTrue(pfad.stat().st_mode & 0o111, name)
            self.assertIn("lucavis_cli", svg_text(pfad))
        build = (NOVAOS / "scripts/build.sh").read_text(encoding="utf-8")
        self.assertIn("lucavis-startmenue", build)
        self.assertIn("lucavis-systembereich", build)

    def test_startmenue_ist_lokal_ohne_netz(self):
        for pfad in (
            LIB / "lucavis_core/startmenue.py",
            LIB / "lucavis_cli/startmenue.py",
            LIB / "lucavis_ui/startmenue.py",
        ):
            text = svg_text(pfad)
            for verboten in ("import urllib", "import requests", "import socket", "webbrowser", "http.client"):
                self.assertNotIn(verboten, text, pfad.name)

    def test_ohne_gtk_klarer_hinweis(self):
        from lucavis_ui import startmenue as ui

        alt = sys.stderr
        with open(os.devnull, "w") as leer:
            sys.stderr = leer
            try:
                ergebnis = ui.run()
            finally:
                sys.stderr = alt
        self.assertIn(ergebnis, (0, 2))


class SystembereichTest(unittest.TestCase):
    def test_wlan_status(self):
        def runner(befehl):
            self.assertEqual(befehl[0], "nmcli")
            return 0, "yes:Heimnetz\nno:Nachbar\n"

        self.assertIn("verbunden mit Heimnetz", systembereich.wlan_status(runner))
        self.assertIn("nicht verbunden", systembereich.wlan_status(lambda b: (0, "no:Nachbar\n")))
        self.assertIn("keine WLAN-Verwaltung", systembereich.wlan_status(lambda b: (127, "")))

    def test_lautstaerke_lesen_und_setzen(self):
        self.assertEqual(
            systembereich.lautstaerke_lesen(lambda b: (0, "Volume: front-left: 45000 / 69% / -8.1 dB\n")),
            (69, "pactl"),
        )
        self.assertEqual(
            systembereich.lautstaerke_lesen(
                lambda b: (0, "Mono: Playback 60 [60%] [-18.00dB] [on]\n")
                if b[0] == "amixer" else (127, "")
            ),
            (60, "amixer"),
        )
        self.assertEqual(systembereich.lautstaerke_lesen(lambda b: (127, "")), (None, ""))
        aufrufe: list[list[str]] = []

        def stub(befehl):
            aufrufe.append(befehl)
            if befehl[1:3] == ["get-sink-volume", "@DEFAULT_SINK@"]:
                return 0, "Volume: 50%\n"
            return 0, ""

        erfolg, meldung = systembereich.lautstaerke_setzen(150, stub)
        self.assertTrue(erfolg)
        self.assertIn("100", meldung)
        self.assertIn("100%", aufrufe[-1])
        erfolg, _ = systembereich.lautstaerke_setzen(30, lambda b: (127, ""))
        self.assertFalse(erfolg)
        erfolg, meldung = systembereich.lautstaerke_setzen("quatsch", stub)
        self.assertFalse(erfolg)

    def test_benachrichtigungen_still(self):
        self.assertFalse(systembereich.dnd_lesen(lambda b: (0, "false\n")))
        self.assertTrue(systembereich.dnd_lesen(lambda b: (0, "true\n")))
        self.assertFalse(systembereich.dnd_lesen(lambda b: (1, "")))
        aufrufe: list[list[str]] = []

        def stub(befehl):
            aufrufe.append(befehl)
            return 0, ""

        erfolg, meldung = systembereich.dnd_setzen(True, stub)
        self.assertTrue(erfolg)
        self.assertIn("still", meldung)
        self.assertEqual(aufrufe[-1][-1], "true")
        erfolg, _ = systembereich.dnd_setzen(False, lambda b: (1, ""))
        self.assertFalse(erfolg)

    def test_text_status(self):
        self.assertIn("WLAN", systembereich.text_status("wlan", lambda b: (127, "")))
        self.assertIn("nicht verfuegbar", systembereich.text_status("lautstaerke", lambda b: (127, "")))
        self.assertIn("an", systembereich.text_status("benachrichtigungen", lambda b: (0, "false")))
        self.assertIn("Unbekannter", systembereich.text_status("quatsch", lambda b: (0, "")))

    def test_cli_text_laeuft_ohne_bildschirm(self):
        umgebung = dict(os.environ)
        umgebung["PYTHONPATH"] = str(LIB)
        umgebung.pop("DISPLAY", None)
        ergebnis = subprocess.run(
            [sys.executable, str(BIN / "lucavis-systembereich"), "lautstaerke", "--text"],
            capture_output=True, text=True, check=False, env=umgebung,
        )
        self.assertEqual(ergebnis.returncode, 0, ergebnis.stderr)
        self.assertIn("Lautstaerke", ergebnis.stdout)

    def test_fenster_ohne_gtk_klarer_hinweis(self):
        from lucavis_ui import systembereich as ui

        alt = sys.stderr
        with open(os.devnull, "w") as leer:
            sys.stderr = leer
            try:
                ergebnis = ui.run("wlan")
            finally:
                sys.stderr = alt
        self.assertIn(ergebnis, (0, 2))


class RegelnTest(unittest.TestCase):
    def test_regeln_sind_festgehalten(self):
        self.assertEqual(len(desktop_regeln.REGELN), 7)
        text = (NOVAOS / "REGELN.md").read_text(encoding="utf-8")
        for teil in ("Werbung", "Konto", "Telemetrie", "Bloatware",
                     "Updates", "Microsoft", "kostenlos"):
            self.assertIn(teil, text)

    def test_keine_desktop_datei_verletzt_die_regeln(self):
        for ordner in (
            OVERLAY / "usr/share/applications",
            OVERLAY / "etc/skel/Desktop",
        ):
            for pfad in sorted(ordner.glob("*.desktop")):
                fehler = desktop_regeln.eintrag_pruefen(svg_text(pfad))
                self.assertEqual(fehler, [], f"{pfad.name}: {fehler}")

    def test_autostart_ohne_update_und_netz(self):
        for pfad in sorted((OVERLAY / "etc/xdg/autostart").glob("*.desktop")):
            fehler = desktop_regeln.autostart_pruefen(pfad.name, svg_text(pfad))
            self.assertEqual(fehler, [], f"{pfad.name}: {fehler}")
            self.assertNotIn("aktualisier", pfad.name.lower())

    def test_regelpruefer_faengt_werbung_und_telemetrie(self):
        schlecht = (
            "[Desktop Entry]\nType=Application\nName=Super Angebot\n"
            "Comment=Jetzt kaufen mit Werbung\nExec=curl https://example.org\n"
            "X-GNOME-Telemetry=true\nCategories=Game;\n"
        )
        fehler = desktop_regeln.eintrag_pruefen(schlecht)
        self.assertTrue(any("telemetry" in f.casefold() or "telemetrie" in f.casefold() for f in fehler), fehler)
        self.assertTrue(any("kaufen" in f or "verbotener Text" in f for f in fehler), fehler)
        self.assertTrue(any("Netzbefehl" in f for f in fehler))
        self.assertTrue(any("Spiel" in f for f in fehler))
        self.assertTrue(desktop_regeln.autostart_pruefen("lucavis-aktualisieren.desktop", "Exec=lucavis-aktualisieren"))
        self.assertTrue(desktop_regeln.autostart_pruefen("lucavis-dienst.desktop", "Exec=curl https://example.org"))

    def test_konfiguration_hat_keine_werbe_oder_telemetrie_schluessel(self):
        xmls = [
            OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml",
            OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml",
            OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml",
            OVERLAY / "etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml",
        ]
        verboten = ("telemetry", "tracking", "recall", "werbung", "empfehlung", "sponsored")
        for pfad in xmls:
            text = ohne_kommentare(svg_text(pfad)).lower()
            for wort in verboten:
                self.assertNotIn(wort, text, f"{pfad.name}: {wort}")

    def test_keine_neuen_laufzeitpakete_im_bau(self):
        build = (NOVAOS / "scripts/build.sh").read_text(encoding="utf-8")
        for paket in ("whiskermenu", "xfce4-pulseaudio-plugin", "gnome-online-accounts",
                      "tracker", "zeitgeist", "python3-pil", "imagemagick"):
            self.assertNotIn(paket, build, paket)
        bauen = (NOVAOS / "scripts/icons-bauen.py").read_text(encoding="utf-8")
        for modul in ("PIL", "cairo", "cairosvg", "requests"):
            self.assertNotIn(f"import {modul}", bauen)

    def test_keine_bloatware_und_keine_cloud_knoepfe(self):
        ids = {p.name for p in (OVERLAY / "usr/share/applications").glob("*.desktop")}
        for verboten in ("werbung", "shop", "store", "cloud", "konto", "tipp", "empfehlung"):
            self.assertFalse(any(verboten in i.lower() for i in ids), verboten)


class IconsBauenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("icons_bauen", NOVAOS / "scripts/icons-bauen.py")
        cls.modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.modul)

    def test_rasterizer_zeichnet_und_lehnt_text_ab(self):
        m = self.modul
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect x="4" y="4" width="56" height="56" rx="12" fill="#1C2535"/>'
            '<circle cx="32" cy="32" r="12" fill="#E63E4A"/></svg>'
        )
        bild = m.bild_aus_svg(svg, 32)
        self.assertEqual(len(bild), 32 * 32 * 4)
        alphas = bild[3::4]
        self.assertTrue(max(alphas) > 200)
        self.assertTrue(min(alphas) == 0)
        png = m.png_bytes(32, 32, bild)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        with self.assertRaises(m.BildFehler):
            m.svg_lesen(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
                '<text x="8" y="32">Hi</text></svg>'
            )
        with self.assertRaises(m.BildFehler):
            m.svg_lesen('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"></svg>')

    def test_alle_quellen_lassen_sich_lesen(self):
        m = self.modul
        for name, text, _wurzel in m.icons_sammeln():
            prims = m.svg_lesen(text)
            self.assertGreaterEqual(len(prims), 2, name)


if __name__ == "__main__":
    unittest.main()
