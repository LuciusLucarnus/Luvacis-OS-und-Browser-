"""ArtCraft in Lucavis: Katalog, Launcher, Installationsplan. Ohne GTK, ohne Netz.

Was hier fest steht, ist am 9.12.2026 aus offiziellen Quellen gelesen:

* Launcher: github.com/storytold/craft-launcher, Release v0.20.9.
  AppImage fuer x86_64: 24.095.224 Bytes,
  SHA-256 0e9bf194af1dc111e50720d25cabcb6a9b303cfb4160e1e26aa1e3262fd9465c.
  Die Pruefsumme steht auch in den GitHub-Release-Daten und stimmt mit der
  heruntergeladenen Datei ueberein. Zusaetzlich gibt es .deb und .flatpak.
* Flatpak-OCI-Remote: https://getartcraft.com/artcraft-oci.flatpakrepo
* Apps: ai.storyteller.<name>, Branch stable. Groessen aus den offiziellen
  GitHub-Release-Paketen (linux-x86_64.flatpak) und aus dem OCI-Index
  (org.flatpak.installed-size).
* ArtCraft Studio: KI-Bilder und -Videos, rechnet ueber Cloud-Modelle. Linux
  gibt es laut ArtCraft nur als Quellcode; darum nicht dabei.

Der Launcher liegt als AppImage im Image. Die drei grossen Apps sind bewusst
nicht dabei: zusammen 396,9 MB Download und rund 1,2 GB installiert, dazu die
Laufzeitumgebung. Sie kommen ueber den Schritt "Kreativ-Apps installieren",
der die Groesse vor dem Download nennt.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

LAUNCHER_VERSION = "0.20.9"
LAUNCHER_BYTES = 24_095_224
LAUNCHER_SHA256 = "0e9bf194af1dc111e50720d25cabcb6a9b303cfb4160e1e26aa1e3262fd9465c"
LAUNCHER_URL = (
    "https://github.com/storytold/craft-launcher/releases/download/"
    f"v{LAUNCHER_VERSION}/artcraft-launcher-{LAUNCHER_VERSION}-linux-x86_64.AppImage"
)
LAUNCHER_SEITE = f"https://github.com/storytold/craft-launcher/releases/tag/v{LAUNCHER_VERSION}"
LAUNCHER_PFAD = "/usr/local/lib/lucavis/artcraft/artcraft-launcher.AppImage"
LAUNCHER_DIR_ENV = "LUCAVIS_ARTCRAFT_DIR"
FUSE_PFAD = "/dev/fuse"

FLATPAK_REMOTE = "artcraft-oci"
FLATPAK_REMOTE_URL = "https://getartcraft.com/artcraft-oci.flatpakrepo"
FLATPAK_HINWEIS = (
    "flatpak fehlt. Einmalig installieren (braucht das Passwort):\n"
    "  sudo apt-get install -y flatpak\n"
    "Danach in Lucavis erneut auf Installieren druecken."
)

STUDIO_URL = "https://app.getartcraft.com/"
STUDIO_QUELLE = "https://github.com/storytold/artcraft"
STUDIO_GRUND = (
    "ArtCraft Studio rechnet Bilder und Videos ueber Cloud-Modelle. Es braucht "
    "also Netz, ein Konto und ein Guthaben. Fuer Linux gibt ArtCraft nur den "
    "Quellcode heraus, kein fertiges Paket. Darum ist es nicht dabei."
)
STUDIO_TEXT = (
    "ArtCraft Studio ist nicht vorinstalliert. " + STUDIO_GRUND +
    f" Im Browser: {STUDIO_URL}"
)

MITGELIEFERT = ("photocraft", "vectorcraft", "filmcraft")

Runner = Callable[..., "tuple[int, str]"]


@dataclass(frozen=True)
class App:
    """Eine Craft-App. Groessen sind Bytes; 0 heisst "zeigt der Launcher"."""

    slug: str
    name: str
    macht: str
    gruppe: str
    flatpak: str = ""
    download: int = 0
    installiert: int = 0
    reifegrad: str = ""
    seite: str = ""

    @property
    def mitgeliefert(self) -> bool:
        return self.slug in MITGELIEFERT

    def groesse_text(self) -> str:
        if not self.download:
            return "Groesse zeigt der Launcher"
        text = f"{mb(self.download)} Download"
        if self.installiert:
            text += f", {mb(self.installiert)} installiert"
        return text

    def to_dict(self) -> dict[str, object]:
        return {
            "slug": self.slug,
            "name": self.name,
            "macht": self.macht,
            "gruppe": self.gruppe,
            "flatpak": self.flatpak,
            "download": self.download,
            "installiert": self.installiert,
            "mitgeliefert": self.mitgeliefert,
            "reifegrad": self.reifegrad,
            "seite": self.seite,
        }


APPS: tuple[App, ...] = (
    App("photocraft", "PhotoCraft", "Bilder bearbeiten: Ebenen, Auswahl, Farbe, Filter.",
        "Bild und Film", "ai.storyteller.photocraft", 140_220_216, 443_587_584,
        "fruehe Alpha", "https://getartcraft.com/apps/photocraft"),
    App("vectorcraft", "VectorCraft", "Vektorgrafik, SVG und PDF zeichnen und bearbeiten.",
        "Bild und Film", "ai.storyteller.vectorcraft", 168_357_024, 535_257_600,
        "in Entwicklung", "https://getartcraft.com/apps/vectorcraft"),
    App("filmcraft", "FilmCraft", "Video schneiden, Farbe und Ton bearbeiten.",
        "Bild und Film", "ai.storyteller.filmcraft", 88_343_880, 235_005_952,
        "in Entwicklung", "https://getartcraft.com/apps/filmcraft"),
    App("lightcraft", "LightCraft", "Fotos ordnen und RAW-Bilder entwickeln.",
        "Bild und Film", "ai.storyteller.lightcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/lightcraft"),
    App("pdfcraft", "PdfCraft", "PDF lesen, ordnen, teilen, zusammenfuegen, sichern.",
        "Bild und Film", "ai.storyteller.pdfcraft",
        reifegrad="fruehe Alpha", seite="https://getartcraft.com/apps/pdfcraft"),
    App("effectcraft", "EffectCraft", "Bewegte Grafik und Effekte fuer Film.",
        "Bild und Film", "ai.storyteller.effectcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/effectcraft"),
    App("anicraft", "AniCraft", "2D-Animation mit Zeitleiste und Zwischenbildern.",
        "Bild und Film", "ai.storyteller.anicraft",
        reifegrad="fruehe Alpha", seite="https://getartcraft.com/apps/anicraft"),
    App("designcraft", "DesignCraft", "Seiten layouten: Magazine, Buecher, Flyer.",
        "Gestalten", "ai.storyteller.designcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/designcraft"),
    App("figcraft", "FigCraft", "Oberflaechen entwerfen und klickbar machen.",
        "Gestalten", "ai.storyteller.figcraft",
        reifegrad="fruehe Alpha", seite="https://getartcraft.com/apps/figcraft"),
    App("texturecraft", "TextureCraft", "3D-Modelle mit Texturen bemalen.",
        "Gestalten", "ai.storyteller.texturecraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/texturecraft"),
    App("materialcraft", "MaterialCraft", "Materialien als Knotengraph bauen.",
        "Gestalten", "ai.storyteller.materialcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/materialcraft"),
    App("soundcraft", "SoundCraft", "Ton aufnehmen, schneiden und mischen.",
        "Schreiben und Ton", "ai.storyteller.soundcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/soundcraft"),
    App("wordcraft", "WordCraft", "Texte schreiben und formatieren.",
        "Schreiben und Ton", "ai.storyteller.wordcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/wordcraft"),
    App("deckcraft", "DeckCraft", "Vortraege bauen und zeigen.",
        "Schreiben und Ton", "ai.storyteller.deckcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/deckcraft"),
    App("cadcraft", "CADCraft", "Technische Zeichnungen und Grundrisse.",
        "Technik", "ai.storyteller.cadcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/cadcraft"),
    App("gridcraft", "GridCraft", "Tabellen und kleine Auswertungen.",
        "Technik", "ai.storyteller.gridcraft",
        reifegrad="in Entwicklung", seite="https://getartcraft.com/apps/gridcraft"),
)

NACH_SLUG: dict[str, App] = {app.slug: app for app in APPS}


def mb(bytes_: int) -> str:
    """Dezimal, wie Paketgroessen ueblicherweise stehen."""
    if bytes_ >= 1_000_000_000:
        return f"{bytes_ / 1_000_000_000:.1f} GB".replace(".", ",")
    if bytes_ >= 1_000_000:
        wert = bytes_ / 1_000_000
        text = f"{wert:.0f}" if wert >= 100 else f"{wert:.1f}"
        return f"{text} MB".replace(".", ",")
    return f"{bytes_ / 1000:.0f} kB".replace(".", ",")


def katalog() -> list[App]:
    return list(APPS)


def gruppen() -> dict[str, list[App]]:
    aus: dict[str, list[App]] = {}
    for app in APPS:
        aus.setdefault(app.gruppe, []).append(app)
    return aus


def empfohlene() -> list[App]:
    return [NACH_SLUG[slug] for slug in MITGELIEFERT]


def download_summe(apps: Iterable[App] = ()) -> int:
    return sum(app.download for app in apps)


def installiert_summe(apps: Iterable[App] = ()) -> int:
    return sum(app.installiert for app in apps)


def launcher_pfad(env: Mapping[str, str] | None = None) -> Path:
    werte = os.environ if env is None else env
    ordner = werte.get(LAUNCHER_DIR_ENV)
    if ordner:
        return Path(ordner) / Path(LAUNCHER_PFAD).name
    return Path(LAUNCHER_PFAD)


def launcher_da(env: Mapping[str, str] | None = None) -> bool:
    return launcher_pfad(env).is_file()


def launcher_sha256(pfad: Path | None = None, env: Mapping[str, str] | None = None) -> str:
    ziel = pfad or launcher_pfad(env)
    h = hashlib.sha256()
    try:
        with ziel.open("rb") as datei:
            for block in iter(lambda: datei.read(262_144), b""):
                h.update(block)
    except OSError:
        return ""
    return h.hexdigest()


def launcher_geprueft(env: Mapping[str, str] | None = None) -> tuple[bool, str]:
    """Ist der mitgelieferte Launcher da und unveraendert?"""
    pfad = launcher_pfad(env)
    if not pfad.is_file():
        return False, (
            "Der ArtCraft Launcher liegt nicht im Image. "
            f"Er kommt aus {LAUNCHER_SEITE}."
        )
    wert = launcher_sha256(pfad)
    if wert != LAUNCHER_SHA256:
        return False, (
            f"Der Launcher hat die falsche Pruefsumme ({wert or 'unlesbar'}). "
            "Nicht starten. Neu bauen."
        )
    return True, f"ArtCraft Launcher {LAUNCHER_VERSION}, {mb(LAUNCHER_BYTES)}, Pruefsumme stimmt."


def braucht_entpacken(env: Mapping[str, str] | None = None) -> bool:
    """Ohne FUSE laeuft das AppImage ueber --appimage-extract-and-run."""
    werte = os.environ if env is None else env
    if werte.get("LUCAVIS_ARTCRAFT_EXTRACT") == "1":
        return True
    return not Path(FUSE_PFAD).exists()


def launcher_befehl(extra: Sequence[str] = (),
                    env: Mapping[str, str] | None = None) -> list[str]:
    befehl = [str(launcher_pfad(env))]
    if braucht_entpacken(env):
        befehl.append("--appimage-extract-and-run")
    befehl.extend(extra)
    return befehl


def launcher_starten(run: Runner | None = None,
                     env: Mapping[str, str] | None = None) -> tuple[bool, str]:
    """Startet den Launcher. Ohne Netz startet er trotzdem; Apps fehlen dann."""
    ok, text = launcher_geprueft(env)
    if not ok:
        return False, text
    ausfuehren = run or _run_roh
    try:
        code, _ = ausfuehren(launcher_befehl((), env))
    except OSError as fehler:
        return False, f"Der Launcher liess sich nicht starten: {fehler}"
    if code != 0:
        return False, f"Der Launcher endete mit Code {code}."
    return True, "ArtCraft Launcher gestartet."


def _run_roh(cmd: Sequence[str], eingabe: str | None = None) -> tuple[int, str]:
    try:
        ergebnis = subprocess.run(list(cmd), input=eingabe, check=False,
                                  capture_output=True, text=True)
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


# --------------------------------------------------------------------------
# Installieren
# --------------------------------------------------------------------------


def flatpak_da(run: Runner | None = None) -> bool:
    ausfuehren = run or _run_roh
    code, _ = ausfuehren(["flatpak", "--version"])
    return code == 0


def remote_befehl() -> list[str]:
    return ["flatpak", "remote-add", "--user", "--if-not-exists",
            FLATPAK_REMOTE, FLATPAK_REMOTE_URL]


def install_befehl(app: App) -> list[str]:
    return ["flatpak", "install", "--user", "-y", FLATPAK_REMOTE, app.flatpak]


def installationsplan(apps: Sequence[App] | None = None) -> dict[str, object]:
    """Groesse vor dem Download. Ohne Netz, nur Zahlen."""
    auswahl = list(apps) if apps is not None else empfohlene()
    return {
        "apps": [app.slug for app in auswahl],
        "download": download_summe(auswahl),
        "installiert": installiert_summe(auswahl),
        "download_text": mb(download_summe(auswahl)),
        "installiert_text": mb(installiert_summe(auswahl)),
        "zeilen": [f"{app.name}: {app.groesse_text()}" for app in auswahl],
        "hinweis": (
            "Dazu kommt die Flatpak-Laufzeit (org.freedesktop.Platform), "
            "etwa 400 bis 600 MB. Der Download braucht Netz."
        ),
    }


def plan_text(apps: Sequence[App] | None = None) -> str:
    plan = installationsplan(apps)
    zeilen = ["Kreativ-Apps installieren", ""]
    zeilen.extend(f"  {zeile}" for zeile in plan["zeilen"])
    zeilen.append("")
    zeilen.append(f"Zusammen: {plan['download_text']} Download, "
                  f"{plan['installiert_text']} installiert.")
    zeilen.append(str(plan["hinweis"]))
    zeilen.append("Nichts wird ohne dein Ja geladen.")
    return "\n".join(zeilen)


def installieren(apps: Sequence[App] | None = None, run: Runner | None = None,
                 ja: bool = False) -> tuple[bool, str]:
    """Erst Groesse zeigen, dann (mit ja) installieren."""
    auswahl = list(apps) if apps is not None else empfohlene()
    if not auswahl:
        return False, "Keine App ausgewaehlt."
    text = plan_text(auswahl)
    if not ja:
        return False, text + "\n\nZum Starten: --installieren ... --ja"
    if not flatpak_da(run):
        return False, text + "\n\n" + FLATPAK_HINWEIS
    ausfuehren = run or _run_roh
    code, _ = ausfuehren(remote_befehl())
    if code != 0:
        return False, "Die ArtCraft-Quelle liess sich nicht eintragen (flatpak remote-add)."
    for app in auswahl:
        code, _ = ausfuehren(install_befehl(app))
        if code != 0:
            return False, f"{app.name} liess sich nicht installieren."
    return True, "Fertig. Die Apps stehen im Startmenue unter Kreativ."


# --------------------------------------------------------------------------
# Seite, Profil, Zusammenfassung
# --------------------------------------------------------------------------


def studio_eintrag() -> dict[str, str]:
    return {
        "name": "ArtCraft Studio",
        "url": STUDIO_URL,
        "quelle": STUDIO_QUELLE,
        "grund": STUDIO_GRUND,
        "dabei": "nein",
    }


def profil_erlaubt(profil: str) -> tuple[bool, str]:
    """Kreativ ist Arbeit und Erholung: in beiden Profilen da."""
    return True, "Kreativ ist in beiden Profilen da."


def kurzfassung() -> str:
    plan = installationsplan()
    return (
        f"Launcher: {'da' if launcher_da() else 'fehlt'} "
        f"({mb(LAUNCHER_BYTES)}). "
        f"Mitgeliefert: {', '.join(app.name for app in empfohlene())}. "
        f"Zum Installieren: {plan['download_text']} Download."
    )


def als_dict() -> dict[str, object]:
    return {
        "launcher": {
            "version": LAUNCHER_VERSION,
            "bytes": LAUNCHER_BYTES,
            "sha256": LAUNCHER_SHA256,
            "url": LAUNCHER_URL,
            "da": launcher_da(),
        },
        "apps": [app.to_dict() for app in APPS],
        "mitgeliefert": list(MITGELIEFERT),
        "plan": installationsplan(),
        "studio": studio_eintrag(),
    }
