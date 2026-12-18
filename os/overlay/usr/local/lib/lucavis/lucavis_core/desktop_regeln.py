"""Feste Regeln fuer LucavisOS: windows-nah, ohne die Nachteile von Windows.

Diese Regeln gelten fuer Runde 29 und alle weiteren Runden. Die Tests in
tests/test_runde29.py pruefen die Konfiguration im Overlay dagegen.
"""

from __future__ import annotations

REGELN: tuple[str, ...] = (
    "Keine Werbung, keine Empfehlungen, keine Tipps im Startmenue und in der Suche.",
    "Kein Konto-Zwang, keine Anmeldung, keine Cloud-Bindung.",
    "Kein Tracking, keine Telemetrie, keine Aufzeichnung im Hintergrund.",
    "Keine Bloatware, keine vorinstallierten Werbeprogramme, keine Spiele.",
    "Keine erzwungenen Updates und keine Neustart-Hinweise.",
    "Keine Microsoft-Logos, Namen oder Dateien; nur das Bedienmuster.",
    "Schnell, lokal, ruhig und kostenlos.",
)

# Schluessel in .desktop-Dateien, die auf Werbung, Telemetrie oder Bindung
# an einen Dienst hindeuten. Sie duerfen in keinem Lucavis-Eintrag stehen.
VERBOTENE_SCHLUESSEL: tuple[str, ...] = (
    "telemetry",
    "tracking",
    "recall",
    "ads",
    "ad-url",
    "sponsored",
    "recommend",
    "empfehlung",
    "werbung",
    "cloud",
)

# Texte, die im Startmenue und in Eintraegen nichts zu suchen haben.
VERBOTENE_TEXTE: tuple[str, ...] = (
    "werbung",
    "empfehlung",
    "empfohlen",
    "telemetrie",
    "tracking",
    "recall",
    "jetzt kaufen",
    "kostenlos testen",
    "abonnement",
)

# Befehle, die ein Programm-Eintrag nicht aus dem Netz holen darf.
VERBOTENE_BEFEHLE: tuple[str, ...] = (
    "curl ",
    "wget ",
    "http://",
    "https://",
    "gnome-online-accounts",
)


def eintrag_pruefen(text: str) -> list[str]:
    """Prueft den Text einer .desktop-Datei. Leere Liste heisst: in Ordnung."""
    fehler: list[str] = []
    for zeile in text.splitlines():
        roh = zeile.strip()
        if not roh or roh.startswith("#") or roh.startswith("[") or "=" not in roh:
            continue
        schluessel, wert = roh.split("=", 1)
        schluessel_klein = schluessel.strip().lower()
        if schluessel_klein.startswith("x-"):
            for verboten in VERBOTENE_SCHLUESSEL:
                if verboten in schluessel_klein:
                    fehler.append(f"verbotener Schluessel: {schluessel.strip()}")
        if schluessel_klein in ("name", "comment", "genericname", "x-lucavis-hinweis"):
            klein = wert.casefold()
            for verboten in VERBOTENE_TEXTE:
                if verboten in klein:
                    fehler.append(f"verbotener Text in {schluessel.strip()}: {verboten}")
        if schluessel_klein == "exec":
            klein = wert.casefold()
            for verboten in VERBOTENE_BEFEHLE:
                if verboten in klein:
                    fehler.append(f"Netzbefehl in Exec: {verboten.strip()}")
        if schluessel_klein == "categories":
            for teil in wert.split(";"):
                if teil.strip().lower() == "game":
                    fehler.append("Spiel-Eintrag ist nicht erlaubt")
    return fehler


def autostart_pruefen(dateiname: str, text: str) -> list[str]:
    """Prueft eine Autostart-Datei: kein Update-Zwang, kein Netz im Hintergrund."""
    fehler: list[str] = []
    klein_name = dateiname.casefold()
    if "aktualisier" in klein_name or "update" in klein_name:
        fehler.append("Aktualisieren darf nicht automatisch starten")
    for zeile in text.splitlines():
        if zeile.strip().lower().startswith("exec="):
            befehl = zeile.split("=", 1)[1].casefold()
            if "aktualisieren" in befehl and "--autostart" not in befehl:
                fehler.append("Update-Befehl im Autostart")
            for verboten in VERBOTENE_BEFEHLE:
                if verboten in befehl:
                    fehler.append(f"Netzbefehl im Autostart: {verboten.strip()}")
    return fehler
