"""Aenderungen als Daten beschreiben und dann anwenden.

Der Erststart, die Einstellungen und der Profil-Umschalter entscheiden nur,
welche Aenderungen noetig sind. Diese Datei schreibt sie. Tests pruefen die
Liste der Aenderungen, ohne etwas auf dem System zu aendern.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from . import model
from .config import CONFIG_RELPATH, Config

FILE = "datei"
MIME = "mime"
XFCONF = "xfconf"
CONFIG = "config"
NOTIFYD = "notifyd"
START = "start"
HELLIGKEIT = "helligkeit"

# Noto Sans ist im Debian-Live-Image vorhanden, Inter nicht.
FONT_NAME = "Noto Sans 10"
GTK_INI_PATH = ".config/gtk-3.0/settings.ini"
GTK4_INI_PATH = ".config/gtk-4.0/settings.ini"
XSETTINGS_PATH = ".config/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
QUEST_DESKTOP_PATH = ".local/share/applications/" + model.QUEST_DESKTOP_ID
RUHE_DESKTOP_PATH = ".local/share/applications/" + model.RUHE_DESKTOP_ID
TAGESPLAN_DESKTOP_PATH = ".local/share/applications/" + model.TAGESPLAN_DESKTOP_ID
SUCHE_DESKTOP_PATH = ".local/share/applications/" + model.SUCHE_DESKTOP_ID
AKTUALISIERUNG_DESKTOP_PATH = ".local/share/applications/" + model.AKTUALISIERUNG_DESKTOP_ID
ZETTEL_DESKTOP_PATH = ".local/share/applications/" + model.ZETTEL_DESKTOP_ID
FOKUS_DESKTOP_PATH = ".local/share/applications/" + model.FOKUS_DESKTOP_ID
KLANGRAUM_DESKTOP_PATH = ".local/share/applications/" + model.KLANGRAUM_DESKTOP_ID
EVE_DESKTOP_PATH = ".local/share/applications/" + model.EVE_DESKTOP_ID
SITZUNG_DESKTOP_PATH = ".local/share/applications/" + model.SITZUNG_DESKTOP_ID
ABLAGE_DESKTOP_PATH = ".local/share/applications/" + model.ABLAGE_DESKTOP_ID
BILDERRAHMEN_DESKTOP_PATH = ".local/share/applications/" + model.BILDERRAHMEN_DESKTOP_ID
ZWISCHENABLAGE_DESKTOP_PATH = ".local/share/applications/" + model.ZWISCHENABLAGE_DESKTOP_ID
KREATIV_DESKTOP_PATH = ".local/share/applications/" + model.KREATIV_DESKTOP_ID

# Welches Programm gehoert zu welchem Profil? Die Sitzung nutzt diese Tabelle.
PROGRAMM_PROFILE: dict[str, dict[str, object]] = {
    "firefox-esr": {"klassen": ("navigator.firefox", "firefox"), "profil": "beide",
                    "name": "Firefox"},
    "thunar": {"klassen": ("thunar.thunar",), "profil": "beide", "name": "Dateien"},
    "xfce4-terminal": {"klassen": ("xfce4-terminal", "terminal"), "profil": "beide",
                       "name": "Terminal"},
    "lucavis-zettel": {"klassen": ("lucavis-zettel",), "profil": "beide",
                      "name": "Notizzettel"},
    "lucavis-fokus": {"klassen": ("lucavis-fokus",), "profil": "beide",
                     "name": "Fokus-Modus"},
    "lucavis-eve": {"klassen": ("lucavis-eve",), "profil": "arbeit", "name": "EVE"},
    "lucavis-tagesplan": {"klassen": ("lucavis-tagesplan",), "profil": "arbeit",
                         "name": "Tagesplan"},
    "libreoffice-writer": {"klassen": ("libreoffice", "soffice"), "profil": "arbeit",
                           "name": "LibreOffice"},
    "lucavis-klangraum": {"klassen": ("lucavis-klangraum",), "profil": "feierabend",
                         "name": "Klangraum"},
    "lucavis-ruhe-ecke": {"klassen": ("lucavis-ruhe-ecke",), "profil": "feierabend",
                         "name": "Ruhe-Ecke"},
    "lucavis-medien-ecke": {"klassen": ("lucavis-medien-ecke",), "profil": "feierabend",
                           "name": "Medien-Ecke"},
}


def programm_erlaubt(befehl: str, profil: str) -> bool:
    """Gehoert das Programm in dieses Profil? Unbekanntes bleibt draussen."""
    regeln = PROGRAMM_PROFILE.get(str(befehl))
    if regeln is None:
        return False
    art = str(regeln.get("profil", "beide"))
    return art == "beide" or art == profil


@dataclass(frozen=True)
class Effect:
    """Eine einzelne Aenderung. kind sagt, wer sie ausfuehrt."""

    kind: str
    target: str
    value: str
    note: str = ""


def gtk_ini(theme_key: str) -> str:
    thema = model.theme(theme_key)
    dunkel = "1" if thema.variant == "dark" else "0"
    return (
        "[Settings]\n"
        f"gtk-theme-name={thema.gtk_theme}\n"
        f"gtk-icon-theme-name={thema.icon_theme}\n"
        f"gtk-font-name={FONT_NAME}\n"
        f"gtk-application-prefer-dark-theme={dunkel}\n"
        "gtk-cursor-theme-name=Adwaita\n"
        "gtk-cursor-theme-size=24\n"
        "gtk-xft-antialias=1\n"
        "gtk-xft-hinting=1\n"
        "gtk-xft-hintstyle=hintslight\n"
    )


def xsettings_xml(theme_key: str) -> str:
    thema = model.theme(theme_key)
    rgba = "1" if thema.variant == "dark" else "0"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="string" value="{thema.gtk_theme}"/>
    <property name="IconThemeName" type="string" value="{thema.icon_theme}"/>
  </property>
  <property name="Xft" type="empty">
    <property name="DPI" type="int" value="96"/>
    <property name="Antialias" type="int" value="1"/>
    <property name="HintStyle" type="string" value="hintslight"/>
    <property name="RGBA" type="int" value="{rgba}"/>
  </property>
  <property name="Gtk" type="empty">
    <property name="FontName" type="string" value="{FONT_NAME}"/>
    <property name="DecorationLayout" type="string" value="menu:minimize,maximize,close"/>
  </property>
</channel>
"""


def quest_desktop(cfg: Config, profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag fuer Quest. Aus blendet den Eintrag nur aus."""
    from .quest import desktop_entry

    return desktop_entry(cfg, profil)


def ruhe_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag fuer die Ruhe-Ecke. Arbeitsplatz blendet sie aus."""
    aus = profil == "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name=Ruhe-Ecke\n"
        f"Comment=Timer, Umgebungsklaenge und Nicht stoeren. Ohne Netzwerk.\n"
        f"Exec=lucavis-ruhe-ecke\n"
        f"Icon=lucavis-ruhe-ecke\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
        f"X-Lucavis-Profil={'arbeit' if aus else 'feierabend'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def tagesplan_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag fuer den Tagesplan. Feierabend blendet ihn aus."""
    aus = profil != "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Tagesplan\n"
        "Comment=Drei Prioritaeten und eine freie Liste. Nur lokal.\n"
        "Exec=lucavis-tagesplan\n"
        "Icon=lucavis-tagesplan\n"
        "Terminal=false\n"
        "Categories=Office;Utility;GTK;\n"
        f"X-Lucavis-Profil={'feierabend' if aus else 'arbeit'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def suche_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Suche. Sie bleibt in beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Lucavis-Suche\n"
        "Comment=Programme, Aufgaben, Dateien und Aktionen finden. Ohne Netzwerk.\n"
        "Exec=lucavis-suche\n"
        "Icon=lucavis-suche\n"
        "Terminal=false\n"
        "Categories=Utility;GTK;\n"
        f"X-Lucavis-Profil=alle ({profil})\n"
        "Hidden=false\n"
    )


def aktualisierung_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Aktualisierung. In beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Lucavis-Aktualisierung\n"
        "Comment=Aktualisierungen pruefen und installieren.\n"
        "Exec=lucavis-aktualisieren\n"
        "Icon=lucavis-aktualisieren\n"
        "Terminal=false\n"
        "Categories=System;Utility;GTK;\n"
        f"X-Lucavis-Profil=alle ({profil})\n"
        "Hidden=false\n"
    )


def zettel_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Notizzettel. In beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Notizzettel\n"
        "Comment=Kleine Zettel auf dem Bildschirm. Nur lokal.\n"
        "Exec=lucavis-zettel\n"
        "Icon=lucavis-zettel\n"
        "Terminal=false\n"
        "Categories=Utility;GTK;\n"
        f"X-Lucavis-Profil=alle ({profil})\n"
        "Hidden=false\n"
    )


def fokus_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag des Fokus-Modus. In beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Fokus-Modus\n"
        "Comment=Stoerungen aus, Timer, Tagesstatistik. Ohne Netzwerk.\n"
        "Exec=lucavis-fokus\n"
        "Icon=lucavis-fokus\n"
        "Terminal=false\n"
        "Categories=Utility;GTK;\n"
        f"X-Lucavis-Profil=alle ({profil})\n"
        "Hidden=false\n"
    )


def klangraum_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag des Klangraums. Arbeitsplatz blendet ihn aus."""
    aus = profil == "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Klangraum\n"
        "Comment=Ruhige Klaenge, im Programm erzeugt. Mit Einschlaf-Timer.\n"
        "Exec=lucavis-klangraum\n"
        "Icon=lucavis-klangraum\n"
        "Terminal=false\n"
        "Categories=Audio;AudioVideo;GTK;\n"
        f"X-Lucavis-Profil={'feierabend' if aus else 'arbeit'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def eve_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag von EVE. Feierabend blendet ihn aus."""
    aus = profil != "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=EVE\n"
        "Comment=Assistent auf diesem Rechner. Ohne Konto, ohne Telemetrie.\n"
        "Exec=lucavis-eve\n"
        "Icon=lucavis-eve\n"
        "Terminal=false\n"
        "Categories=Utility;Office;GTK;\n"
        f"X-Lucavis-Profil={'feierabend' if aus else 'arbeit'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def sitzung_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Sitzung. In beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Sitzung wiederherstellen\n"
        "Comment=Offene Fenster merken und beim naechsten Anmelden wieder oeffnen.\n"
        "Exec=lucavis-sitzung\n"
        "Icon=lucavis-sitzung\n"
        "Terminal=false\n"
        "Categories=Utility;System;GTK;\n"
        f"X-Lucavis-Profil=alle ({profil})\n"
        "Hidden=false\n"
    )


def ablage_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Ablage. Feierabend blendet sie aus."""
    aus = profil != "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Ablage\n"
        "Comment=Dateien und Text kurz ablegen. Nur fuer die Sitzung.\n"
        "Exec=lucavis-ablage\n"
        "Icon=lucavis-ablage\n"
        "Terminal=false\n"
        "Categories=Utility;GTK;\n"
        f"X-Lucavis-Profil={'feierabend' if aus else 'arbeit'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def bilderrahmen_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag des Bilderrahmens. Arbeitsplatz blendet ihn aus."""
    aus = profil == "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Bilderrahmen\n"
        "Comment=Eigene Fotos nach einer Ruhezeit. Nur lesen, ohne Netz.\n"
        "Exec=lucavis-bilderrahmen\n"
        "Icon=lucavis-bilderrahmen\n"
        "Terminal=false\n"
        "Categories=Graphics;Utility;GTK;\n"
        f"X-Lucavis-Profil={'arbeit' if aus else 'feierabend'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def zwischenablage_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag des Zwischenablage-Verlaufs. Feierabend blendet ihn aus."""
    aus = profil != "arbeit"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Zwischenablage-Verlauf\n"
        "Comment=Die letzten 30 Kopien. Nur lokal, ohne Netz.\n"
        "Exec=lucavis-zwischenablage\n"
        "Icon=lucavis-zwischenablage\n"
        "Terminal=false\n"
        "Categories=Utility;GTK;\n"
        f"X-Lucavis-Profil={'feierabend' if aus else 'arbeit'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def kreativ_desktop(profil: str = model.PROFILE_DEFAULT) -> str:
    """Startmenue-Eintrag der Kreativ-Seite. In beiden Profilen sichtbar."""
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Kreativ\n"
        "Comment=ArtCraft: Malen, Zeichnen, Film, Ton und Gestalten.\n"
        "Exec=lucavis-kreativ\n"
        "Icon=lucavis-kreativ\n"
        "Terminal=false\n"
        "Categories=Graphics;AudioVideo;Utility;GTK;\n"
        f"X-Lucavis-Profil={'arbeit' if profil == 'arbeit' else 'feierabend'}\n"
        "Hidden=false\n"
    )


def theme_effects(theme_key: str) -> list[Effect]:
    thema = model.theme(theme_key)
    return [
        Effect(FILE, GTK_INI_PATH, gtk_ini(thema.key)),
        Effect(FILE, GTK4_INI_PATH, gtk_ini(thema.key)),
        Effect(FILE, XSETTINGS_PATH, xsettings_xml(thema.key)),
        Effect(XFCONF, "Net/ThemeName", thema.gtk_theme),
        Effect(XFCONF, "Net/IconThemeName", thema.icon_theme),
    ]


def browser_effects(browser_key: str) -> list[Effect]:
    desktop = model.browser_desktop(browser_key)
    return [Effect(MIME, mime, desktop) for mime in model.MIME_TYPES]


def quest_effects(cfg: Config, profil: str = model.PROFILE_DEFAULT) -> list[Effect]:
    return [Effect(FILE, QUEST_DESKTOP_PATH, quest_desktop(cfg, profil))]


def app_entries(cfg: Config, profil: str = model.PROFILE_DEFAULT) -> list[Effect]:
    """Menueeintraege der Freizeit-Apps, je nach Profil sichtbar oder versteckt."""
    return [
        Effect(FILE, QUEST_DESKTOP_PATH, quest_desktop(cfg, profil)),
        Effect(FILE, RUHE_DESKTOP_PATH, ruhe_desktop(profil)),
        Effect(FILE, TAGESPLAN_DESKTOP_PATH, tagesplan_desktop(profil)),
        Effect(FILE, SUCHE_DESKTOP_PATH, suche_desktop(profil)),
        Effect(FILE, AKTUALISIERUNG_DESKTOP_PATH, aktualisierung_desktop(profil)),
        Effect(FILE, ZETTEL_DESKTOP_PATH, zettel_desktop(profil)),
        Effect(FILE, FOKUS_DESKTOP_PATH, fokus_desktop(profil)),
        Effect(FILE, KLANGRAUM_DESKTOP_PATH, klangraum_desktop(profil)),
        Effect(FILE, EVE_DESKTOP_PATH, eve_desktop(profil)),
        Effect(FILE, SITZUNG_DESKTOP_PATH, sitzung_desktop(profil)),
        Effect(FILE, ABLAGE_DESKTOP_PATH, ablage_desktop(profil)),
        Effect(FILE, BILDERRAHMEN_DESKTOP_PATH, bilderrahmen_desktop(profil)),
        Effect(FILE, ZWISCHENABLAGE_DESKTOP_PATH, zwischenablage_desktop(profil)),
        Effect(FILE, KREATIV_DESKTOP_PATH, kreativ_desktop(profil)),
    ]


def config_effect(cfg: Config) -> Effect:
    inhalt = json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False) + "\n"
    return Effect(CONFIG, CONFIG_RELPATH, inhalt)


def full_effects(cfg: Config, profil: str = model.PROFILE_DEFAULT) -> list[Effect]:
    """Alle Aenderungen fuer einen Erststart."""
    return (
        theme_effects(cfg.theme)
        + browser_effects(cfg.browser)
        + app_entries(cfg, profil)
        + [config_effect(cfg)]
    )


def changes_between(
    alt: Config, neu: Config, profil: str = model.PROFILE_DEFAULT
) -> list[Effect]:
    """Nur die Aenderungen, die sich wirklich unterscheiden."""
    ergebnis: list[Effect] = []
    if alt.theme != neu.theme:
        ergebnis.extend(theme_effects(neu.theme))
    if alt.browser != neu.browser:
        ergebnis.extend(browser_effects(neu.browser))
    if alt.quest_enabled != neu.quest_enabled or alt.quest_url != neu.quest_url:
        ergebnis.extend(quest_effects(neu, profil))
    ergebnis.append(config_effect(neu))
    return ergebnis


def _subprocess_run(cmd: list[str]) -> str | None:
    try:
        ergebnis = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except (FileNotFoundError, PermissionError):
        return None
    return ergebnis.stdout


def brightness_line(wert: object, run: Callable[[list[str]], str | None], dry_run: bool) -> str:
    """Setzt die Bildschirmhelligkeit ueber xrandr. Gibt eine Protokollzeile zurueck."""
    try:
        faktor = float(str(wert))
    except (TypeError, ValueError):
        return f"HELLIGKEIT unlesbar: {wert}"
    faktor = max(0.1, min(1.0, faktor))
    if dry_run:
        return f"HELLIGKEIT {faktor:.2f} (dry run)"
    ausgabe = run(["xrandr", "--query"]) or ""
    for zeile in str(ausgabe).splitlines():
        if " connected" in zeile:
            name = zeile.split()[0]
            run(["xrandr", "--output", name, "--brightness", f"{faktor:.2f}"])
            return f"HELLIGKEIT {name}={faktor:.2f}"
    return "HELLIGKEIT: kein Bildschirm gefunden"


def apply(
    effects: Iterable[Effect],
    home: str | Path,
    run: Callable[[list[str]], str | None] | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Fuehrt die Aenderungen aus. Gibt ein Protokoll der Schritte zurueck."""
    basis = Path(home).expanduser()
    ausfuehren = run or _subprocess_run
    protokoll: list[str] = []

    for effekt in effects:
        if effekt.kind == FILE:
            ziel = basis / effekt.target
            protokoll.append(f"DATEI {ziel}")
            if not dry_run:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_text(effekt.value, encoding="utf-8")
        elif effekt.kind == CONFIG:
            ziel = basis / effekt.target
            protokoll.append(f"CONFIG {ziel}")
            if not dry_run:
                ziel.parent.mkdir(parents=True, exist_ok=True)
                ziel.write_text(effekt.value, encoding="utf-8")
        elif effekt.kind == MIME:
            protokoll.append(f"MIME {effekt.target} -> {effekt.value}")
            if not dry_run:
                ausfuehren(["xdg-mime", "default", effekt.value, effekt.target])
        elif effekt.kind == XFCONF:
            protokoll.append(f"XFCONF {effekt.target}={effekt.value}")
            if not dry_run:
                ausfuehren(["xfconf-query", "-c", "xsettings", "-p", f"/{effekt.target}", "-s", effekt.value])
        elif effekt.kind == NOTIFYD:
            protokoll.append(f"NOTIFYD {effekt.target}={effekt.value}")
            if not dry_run:
                ausfuehren(["xfconf-query", "-c", "xfce4-notifyd", "-p", effekt.target, "-s", effekt.value])
        elif effekt.kind == START:
            protokoll.append(f"START {effekt.target}")
            if not dry_run:
                ausfuehren([effekt.target])
        elif effekt.kind == HELLIGKEIT:
            protokoll.append(brightness_line(effekt.value, ausfuehren, dry_run))
        else:
            protokoll.append(f"UNBEKANNT {effekt.kind} {effekt.target}")
    return protokoll
