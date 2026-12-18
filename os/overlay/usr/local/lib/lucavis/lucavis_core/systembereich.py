"""Systembereich der Taskleiste: WLAN, Lautstaerke, Benachrichtigungen.

Runde 29. Die drei Knoepfe rechts in der Taskleiste zeigen Status und setzen
Werte. Alles bleibt lokal: nmcli, pactl/amixer und xfconf-query sind die
vorhandenen Debian-Werkzeuge. Fehlt eines, sagt das Programm es klar und
stuerzt nicht ab.

Die Befehle laufen ueber einen austauschbaren Runner, damit Tests keinen
echten Netzwerkdienst und keine Tonausgabe brauchen.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Callable

Runner = Callable[[list[str]], "tuple[int, str]"]


def standard_runner(befehl: list[str]) -> tuple[int, str]:
    """Fuehrt einen Befehl aus und gibt (Rueckgabe, Ausgabe) zurueck."""
    if shutil.which(befehl[0]) is None:
        return 127, ""
    try:
        ergebnis = subprocess.run(
            befehl, capture_output=True, text=True, timeout=3, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return 126, ""
    ausgabe = (ergebnis.stdout or "") + (ergebnis.stderr or "")
    return ergebnis.returncode, ausgabe


# --------------------------------------------------------------------------
# WLAN
# --------------------------------------------------------------------------


def wlan_status(runner: Runner = standard_runner) -> str:
    """Kurzer Text zum WLAN-Zustand. Startet keine Verbindung."""
    rc, ausgabe = runner(
        ["nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi"]
    )
    if rc != 0 or not ausgabe.strip():
        return "WLAN: keine WLAN-Verwaltung gefunden."
    gesehen = False
    for zeile in ausgabe.splitlines():
        teile = zeile.strip().split(":", 1)
        if len(teile) != 2:
            continue
        gesehen = True
        aktiv, ssid = teile[0].strip().lower(), teile[1].strip()
        if aktiv in ("yes", "ja") and ssid:
            return f"WLAN: verbunden mit {ssid}"
    if gesehen:
        return "WLAN: nicht verbunden."
    return "WLAN: kein WLAN in Reichweite."


# --------------------------------------------------------------------------
# Lautstaerke
# --------------------------------------------------------------------------


def _prozent_aus_text(text: str) -> int | None:
    treffer = re.search(r"(\d{1,3})%", text)
    if not treffer:
        return None
    wert = int(treffer.group(1))
    return max(0, min(100, wert))


def lautstaerke_lesen(runner: Runner = standard_runner) -> tuple[int | None, str]:
    """Gibt (Prozent oder None, Mischer) zurueck. Mischer ist pactl oder amixer."""
    rc, ausgabe = runner(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
    if rc == 0:
        wert = _prozent_aus_text(ausgabe)
        if wert is not None:
            return wert, "pactl"
    rc, ausgabe = runner(["amixer", "get", "Master"])
    if rc == 0:
        wert = _prozent_aus_text(ausgabe)
        if wert is not None:
            return wert, "amixer"
    return None, ""


def lautstaerke_setzen(
    wert: int, runner: Runner = standard_runner
) -> tuple[bool, str]:
    """Setzt die Lautstaerke zwischen 0 und 100 Prozent."""
    try:
        zahl = int(wert)
    except (TypeError, ValueError):
        return False, "Die Lautstaerke muss eine Zahl sein."
    zahl = max(0, min(100, zahl))
    _alt, mischer = lautstaerke_lesen(runner)
    if mischer == "pactl":
        rc, _ = runner(
            ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{zahl}%"]
        )
    elif mischer == "amixer":
        rc, _ = runner(["amixer", "-q", "sset", "Master", f"{zahl}%"])
    else:
        return False, "Keine Lautstaerke-Steuerung gefunden."
    if rc != 0:
        return False, "Die Lautstaerke liess sich nicht setzen."
    return True, f"Lautstaerke {zahl} Prozent."


# --------------------------------------------------------------------------
# Benachrichtigungen (Nicht stoeren)
# --------------------------------------------------------------------------


def dnd_lesen(runner: Runner = standard_runner) -> bool:
    """True, wenn Benachrichtigungen still sind."""
    rc, ausgabe = runner(
        ["xfconf-query", "-c", "xfce4-notifyd", "-p", "/do-not-disturb"]
    )
    return rc == 0 and ausgabe.strip().lower().startswith("true")


def dnd_setzen(an: bool, runner: Runner = standard_runner) -> tuple[bool, str]:
    """Schaltet Benachrichtigungen still (an=True) oder wieder frei."""
    wert = "true" if an else "false"
    rc, _ = runner(
        [
            "xfconf-query",
            "-c",
            "xfce4-notifyd",
            "-p",
            "/do-not-disturb",
            "-n",
            "-t",
            "bool",
            "-s",
            wert,
        ]
    )
    if rc != 0:
        return False, "Benachrichtigungen liessen sich nicht umstellen."
    return True, "Benachrichtigungen sind still." if an else "Benachrichtigungen sind an."


def text_status(modus: str, runner: Runner = standard_runner) -> str:
    """Textausgabe fuer --text."""
    if modus == "wlan":
        return wlan_status(runner)
    if modus == "lautstaerke":
        wert, _mischer = lautstaerke_lesen(runner)
        if wert is None:
            return "Lautstaerke: nicht verfuegbar."
        return f"Lautstaerke: {wert} Prozent."
    if modus == "benachrichtigungen":
        return (
            "Benachrichtigungen: still." if dnd_lesen(runner)
            else "Benachrichtigungen: an."
        )
    return "Unbekannter Bereich."
