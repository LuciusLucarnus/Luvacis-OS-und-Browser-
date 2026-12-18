"""Quest starten: erst als installiertes Paket, sonst als Web-App. Kein GTK.

Quest gibt es als offizielles Linux-Paket (Debian/Ubuntu, amd64). Ist es
installiert, startet /usr/bin/quest. Sonst oeffnet die Web-App
https://web.quest.app/?lang=de ein eigenes Browserfenster. Ein Tab bleibt die
letzte Moeglichkeit, und das wird ehrlich gesagt.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import model

# Reihenfolge: Browser, der ein eigenes App-Fenster oeffnen kann, zuerst.
KANDIDATEN: tuple[tuple[str, str | None], ...] = (
    ("lucavis-browser", "--app"),
    ("chromium", "--app"),
    ("chromium-browser", "--app"),
    ("google-chrome", "--app"),
    ("firefox", None),
    ("firefox-esr", None),
)


@dataclass(frozen=True)
class Startbefehl:
    argv: list[str] = field(default_factory=list)
    app_window: bool = False
    hinweis: str = ""
    gefunden: bool = False
    nativ: bool = False


def _ist_datei(pfad: str) -> bool:
    return Path(pfad).is_file()


def native_command(
    vorhanden=shutil.which, pfad=_ist_datei
) -> list[str] | None:
    """Pfad des installierten Quest-Pakets oder None."""
    im_pfad = vorhanden(model.QUEST_NATIVE_BIN)
    if im_pfad:
        return [im_pfad]
    for kandidat in model.QUEST_NATIVE_PATHS:
        if pfad(kandidat):
            return [kandidat]
    return None


def native_available(vorhanden=shutil.which, pfad=_ist_datei) -> bool:
    return native_command(vorhanden, pfad) is not None


def available_browsers(which=shutil.which) -> list[str]:
    return [name for name, _ in KANDIDATEN if which(name)]


def launcher_for(
    url: str,
    preferred: str = model.DEFAULT_BROWSER,
    available: list[str] | None = None,
    native: bool | None = None,
    native_pfad: list[str] | None = None,
) -> Startbefehl:
    """Waehlt den Startbefehl. native=True heisst: das Paket ist installiert."""
    ist_nativ = native_available() if native is None else bool(native)
    if ist_nativ:
        befehl = native_pfad or native_command() or [model.QUEST_NATIVE_BIN]
        return Startbefehl(
            argv=list(befehl),
            app_window=True,
            hinweis="Quest laeuft als installiertes Paket im eigenen Fenster. Anmeldung in Quest ist noetig.",
            gefunden=True,
            nativ=True,
        )

    vorhanden = available_browsers() if available is None else list(available)
    if not vorhanden:
        return Startbefehl(
            hinweis=(
                "Kein Browser und kein Quest-Paket gefunden. Quest kann nicht starten. "
                "Installiere das Quest-Paket mit /usr/local/share/lucavis/pakete/quest-installieren.sh "
                "oder setze den neuen Browser mit os/scripts/neutralen-browser-ersetzen.sh."
            )
        )

    reihenfolge = list(KANDIDATEN)
    if preferred == "firefox":
        reihenfolge.sort(key=lambda paar: 0 if paar[0].startswith("firefox") else 1)

    for name, flag in reihenfolge:
        if name not in vorhanden:
            continue
        if flag:
            return Startbefehl(
                argv=[name, f"{flag}={url}"],
                app_window=True,
                hinweis=(
                    "Quest startet als Web-App im eigenen Browserfenster. "
                    "Anmeldung in Quest ist noetig."
                ),
                gefunden=True,
            )
        return Startbefehl(
            argv=[name, url],
            app_window=False,
            hinweis=(
                f"{name} kann kein eigenes App-Fenster oeffnen. "
                "Quest startet als Tab. Anmeldung in Quest ist noetig."
            ),
            gefunden=True,
        )

    return Startbefehl(hinweis="Kein passender Browser gefunden.")


def desktop_entry(cfg, profil: str = model.PROFILE_DEFAULT) -> str:
    """Eintrag im Startmenue. Hidden haengt von Quest-Schalter und Profil ab."""
    aus = (not cfg.quest_enabled) or profil == "arbeit"
    if native_available():
        art = "natives Paket"
    else:
        art = "Web-App"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={model.QUEST_NAME}\n"
        "GenericName=Web-App\n"
        f"Comment=Quest ({art}). Anmeldung in Quest ist noetig.\n"
        "Exec=lucavis-quest\n"
        "Icon=lucavis-quest\n"
        "Terminal=false\n"
        "Categories=Network;Utility;\n"
        "StartupNotify=true\n"
        f"X-Lucavis-WebApp={'false' if native_available() else 'true'}\n"
        f"X-Lucavis-Quest-URL={cfg.quest_url}\n"
        f"X-Lucavis-Quest-Paket={'nativ' if native_available() else 'web'}\n"
        f"Hidden={'true' if aus else 'false'}\n"
    )


def desktop_path(home: str | Path) -> Path:
    return Path(home) / ".local/share/applications" / model.QUEST_DESKTOP_ID
