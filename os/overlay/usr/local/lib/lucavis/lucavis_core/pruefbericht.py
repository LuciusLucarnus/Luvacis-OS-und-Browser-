"""Lucavis-Pruefbericht: prueft das laufende System und schreibt ein Ergebnis.

Jede Regel fragt nur ueber die Sonde ``System`` nach Dateien, Programmen und
Speicher. Damit laufen alle Regeln ohne Bildschirm, ohne root und ohne echtes
ISO in den Tests. Das Fenster liegt in ``lucavis_ui.pruefbericht``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from . import model, profil
from .config import Config, home_dir

GRUEN = "gruen"
GELB = "gelb"
ROT = "rot"
STATUS_LABELS: dict[str, str] = {GRUEN: "gruen", GELB: "gelb", ROT: "rot"}
STATUS_RANG: dict[str, int] = {GRUEN: 0, GELB: 1, ROT: 2}

STATE_RELPATH = ".local/state/lucavis/pruefbericht.json"
STATE_ENV = "LUCAVIS_PRUEFBERICHT"
STATE_VERSION = 1
AUTOSTART_RELPATH = ".config/autostart/" + model.PRUEFBERICHT_DESKTOP_ID

LIGHTDM_PATHS: tuple[str, ...] = (
    "/etc/lightdm/lightdm.conf",
    "/etc/lightdm/lightdm.conf.d/50-lucavis.conf",
)
GTK_INI_RELPATH = ".config/gtk-3.0/settings.ini"
PLYMOUTH_PATH = "/etc/plymouth/plymouthd.conf"
VERSION_PATH = "/usr/share/lucavis/version"
CORE_DIR = "/usr/local/lib/lucavis/lucavis_core"

SPEICHER_GRUEN = 5 * 1024**3
SPEICHER_GELB = 1 * 1024**3

AUTOLOGIN_MUSTER = re.compile(r"^\s*autologin-user\s*=\s*(\S+)\s*$", re.MULTILINE)
THEME_MUSTER = re.compile(r"^\s*gtk-theme-name\s*=\s*(.+?)\s*$", re.MULTILINE)
PLYMOUTH_MUSTER = re.compile(r"^\s*Theme\s*=\s*(\S+)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Punkt:
    """Ein Ergebnis: Schluessel, Titel, Ampel und ein Satz Erklaerung."""

    key: str
    titel: str
    status: str
    text: str
    wert: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "key": self.key,
            "titel": self.titel,
            "status": self.status,
            "text": self.text,
            "wert": self.wert,
        }

    def line(self) -> str:
        return f"[{self.status}] {self.titel}: {self.text}"


@dataclass(frozen=True)
class System:
    """Alles, was die Regeln vom System wissen duerfen. In Tests ersetzbar."""

    heim: Path
    lesen: Callable[[Path], str | None]
    gibt_es: Callable[[Path], bool]
    befehl: Callable[[str], bool]
    mime: Callable[[str], str | None]
    speicher: Callable[[Path], tuple[int, int] | None]
    benutzer: Callable[[], str | None]


def _lesen(pfad: Path) -> str | None:
    try:
        return Path(pfad).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _gibt_es(pfad: Path) -> bool:
    return Path(pfad).exists()


def _befehl(name: str) -> bool:
    return shutil.which(name) is not None


def _mime(typ: str) -> str | None:
    try:
        ergebnis = subprocess.run(
            ["xdg-mime", "query", "default", typ],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    wert = (ergebnis.stdout or "").strip()
    return wert or None


def _speicher(pfad: Path) -> tuple[int, int] | None:
    try:
        belegung = shutil.disk_usage(str(pfad))
    except OSError:
        return None
    return (belegung.free, belegung.total)


def _benutzer() -> str | None:
    name = os.environ.get("USER") or os.environ.get("LOGNAME")
    if name:
        return name
    try:
        import pwd

        return pwd.getpwuid(os.getuid()).pw_name
    except (ImportError, KeyError, OSError):
        return None


def echtes_system(home: str | Path | None = None) -> System:
    return System(
        heim=Path(home) if home else home_dir(),
        lesen=_lesen,
        gibt_es=_gibt_es,
        befehl=_befehl,
        mime=_mime,
        speicher=_speicher,
        benutzer=_benutzer,
    )


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


# ---- Regeln -----------------------------------------------------------


def pruefe_benutzer(sys: System) -> Punkt:
    name = sys.benutzer()
    if not name:
        return Punkt("benutzer", "Benutzer", ROT, "Kein angemeldeter Benutzer erkennbar.")
    if name == "root":
        return Punkt(
            "benutzer",
            "Benutzer",
            GELB,
            "Du bist als root angemeldet. Fuer den Alltag ist der Nutzer lucavis gedacht.",
            name,
        )
    return Punkt("benutzer", "Benutzer", GRUEN, f"Angemeldet als {name}.", name)


def _autologin_in(sys: System, pfad: str) -> str | None:
    text = sys.lesen(Path(pfad))
    if not text:
        return None
    treffer = AUTOLOGIN_MUSTER.search(text)
    return treffer.group(1).strip() if treffer else None


def pruefe_autologin(sys: System) -> Punkt:
    gelesen = False
    benutzer: str | None = None
    for pfad in LIGHTDM_PATHS:
        if not sys.gibt_es(Path(pfad)):
            continue
        gelesen = True
        name = _autologin_in(sys, pfad)
        if name:
            benutzer = name
            break
    if benutzer == model.LIVE_USERNAME:
        return Punkt(
            "autologin",
            "Autologin",
            GRUEN,
            f"Autologin ist aktiv fuer {benutzer}.",
            benutzer,
        )
    if benutzer:
        return Punkt(
            "autologin",
            "Autologin",
            GELB,
            f"Autologin ist aktiv, aber fuer {benutzer} statt {model.LIVE_USERNAME}.",
            benutzer,
        )
    if gelesen:
        return Punkt(
            "autologin",
            "Autologin",
            GELB,
            "Die Anmelde-Konfiguration da ist, aber ohne Autologin. Du musst dein Passwort eingeben.",
        )
    return Punkt(
        "autologin",
        "Autologin",
        ROT,
        "Keine Anmelde-Konfiguration gefunden. Der Anmeldebildschirm ist nicht eingerichtet.",
    )


def pruefe_theme(sys: System, cfg: Config) -> Punkt:
    erwartet = model.theme(cfg.theme).gtk_theme
    text = sys.lesen(sys.heim / GTK_INI_RELPATH)
    if text is None:
        return Punkt(
            "theme",
            "Theme",
            ROT,
            f"{GTK_INI_RELPATH} fehlt. Das Theme wurde noch nicht gesetzt.",
            erwartet,
        )
    treffer = THEME_MUSTER.search(text)
    gefunden = treffer.group(1).strip() if treffer else ""
    if gefunden == erwartet:
        return Punkt("theme", "Theme", GRUEN, f"Theme {gefunden} ist gesetzt.", gefunden)
    if gefunden:
        return Punkt(
            "theme",
            "Theme",
            GELB,
            f"Theme {gefunden} ist gesetzt, erwartet war {erwartet}.",
            gefunden,
        )
    return Punkt(
        "theme",
        "Theme",
        GELB,
        "Die Theme-Datei nennt kein Theme. Standard-Theme laeuft.",
        erwartet,
    )


def pruefe_plymouth(sys: System) -> Punkt:
    text = sys.lesen(Path(PLYMOUTH_PATH))
    if text is None:
        return Punkt(
            "plymouth",
            "Plymouth-Theme",
            ROT,
            f"{PLYMOUTH_PATH} fehlt. Der Start-Bildschirm ist nicht eingerichtet.",
        )
    treffer = PLYMOUTH_MUSTER.search(text)
    gefunden = treffer.group(1).strip() if treffer else ""
    theme_datei = Path(f"/usr/share/plymouth/themes/{gefunden}/{gefunden}.plymouth")
    if gefunden == "lucavis" and sys.gibt_es(theme_datei):
        return Punkt(
            "plymouth", "Plymouth-Theme", GRUEN, "Das Lucavis-Theme ist der Start-Bildschirm.", gefunden
        )
    if gefunden == "lucavis":
        return Punkt(
            "plymouth",
            "Plymouth-Theme",
            GELB,
            "Das Theme steht in der Konfiguration, seine Datei fehlt aber.",
            gefunden,
        )
    if gefunden:
        return Punkt(
            "plymouth",
            "Plymouth-Theme",
            GELB,
            f"Start-Theme {gefunden} statt lucavis.",
            gefunden,
        )
    return Punkt(
        "plymouth",
        "Plymouth-Theme",
        GELB,
        "Die Konfiguration nennt kein Theme. Debian-Standard laeuft.",
    )


def _programm_punkt(sys: System, key: str, titel: str, befehl: str, modul: str) -> Punkt:
    hat_befehl = sys.befehl(befehl)
    hat_modul = sys.gibt_es(Path(CORE_DIR) / modul)
    if hat_befehl and hat_modul:
        return Punkt(key, titel, GRUEN, f"{befehl} ist vorhanden und startbar.", befehl)
    if hat_befehl:
        return Punkt(
            key,
            titel,
            GELB,
            f"{befehl} ist da, aber {modul} fehlt im Programmordner.",
            befehl,
        )
    if hat_modul:
        return Punkt(
            key,
            titel,
            GELB,
            f"{modul} ist da, aber der Startbefehl {befehl} fehlt.",
            befehl,
        )
    return Punkt(key, titel, ROT, f"Weder {befehl} noch {modul} wurden gefunden.")


def pruefe_ruhe_ecke(sys: System) -> Punkt:
    return _programm_punkt(sys, "ruhe", "Ruhe-Ecke", "lucavis-ruhe-ecke", "ruhe.py")


def pruefe_einstellungen(sys: System) -> Punkt:
    return _programm_punkt(
        sys, "einstellungen", "Einstellungen", "lucavis-einstellungen", "einstellungen.py"
    )


def pruefe_profil(sys: System) -> Punkt:
    pfad = sys.heim / profil.STATE_RELPATH
    text = sys.lesen(pfad)
    if text is None:
        return Punkt(
            "profil",
            "Profil-Datei",
            GELB,
            "Noch keine Profil-Datei. Es gilt der Standard Feierabend.",
            profil.STATE_RELPATH,
        )
    try:
        daten = json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Punkt(
            "profil",
            "Profil-Datei",
            ROT,
            "Die Profil-Datei ist kein gueltiges JSON. Neustart setzt sie auf Standard.",
            profil.STATE_RELPATH,
        )
    wert = profil.normalize_profile(daten.get("profile")) if isinstance(daten, dict) else None
    if wert is None:
        return Punkt(
            "profil",
            "Profil-Datei",
            ROT,
            "Die Profil-Datei nennt kein gueltiges Profil (arbeit oder feierabend).",
            profil.STATE_RELPATH,
        )
    return Punkt(
        "profil",
        "Profil-Datei",
        GRUEN,
        f"Die Profil-Datei ist lesbar. Profil: {profil.label(wert)}.",
        profil.label(wert),
    )


def pruefe_quest(sys: System, cfg: Config) -> Punkt:
    from . import quest

    nativ = quest.native_available(
        vorhanden=lambda name: sys.befehl(name),
        pfad=lambda pfad: sys.gibt_es(Path(pfad)),
    )
    if nativ:
        return Punkt(
            "quest",
            "Quest",
            GRUEN,
            "Quest ist als Paket installiert. Es startet im eigenen Fenster.",
            "Paket",
        )
    if not cfg.quest_enabled:
        return Punkt(
            "quest",
            "Quest",
            ROT,
            "Quest ist ausgeschaltet. Der Menueeintrag ist ausgeblendet.",
            "aus",
        )
    if model.normalize_url(cfg.quest_url) != cfg.quest_url:
        return Punkt(
            "quest",
            "Quest",
            ROT,
            "Die Quest-Adresse ist keine gueltige http- oder https-Adresse.",
            cfg.quest_url,
        )
    return Punkt(
        "quest",
        "Quest",
        GELB,
        "Quest laeuft als Web-App im Browserfenster. Fuer ein eigenes Fenster fehlt das Paket.",
        "Web-App",
    )


def pruefe_browser(sys: System, cfg: Config) -> Punkt:
    erwartet = model.browser_desktop(cfg.browser)
    ergebnisse = {typ: sys.mime(typ) for typ in model.MIME_TYPES}
    passend = [typ for typ, wert in ergebnisse.items() if wert == erwartet]
    gesetzt = {typ: wert for typ, wert in ergebnisse.items() if wert}
    if len(passend) == len(model.MIME_TYPES):
        return Punkt(
            "browser",
            "Standardbrowser",
            GRUEN,
            f"{erwartet} oeffnet http, https und HTML-Dateien.",
            erwartet,
        )
    if not gesetzt:
        return Punkt(
            "browser",
            "Standardbrowser",
            ROT,
            "Kein Link-Typ hat einen Standardbrowser. Links aus fremden Programmen oeffnen nichts.",
            erwartet,
        )
    andere = sorted({wert for wert in gesetzt.values() if wert != erwartet})
    if andere:
        return Punkt(
            "browser",
            "Standardbrowser",
            GELB,
            f"{len(passend)} von {len(model.MIME_TYPES)} Link-Typen zeigen auf {erwartet}, "
            f"andere auf {', '.join(andere)}.",
            erwartet,
        )
    return Punkt(
        "browser",
        "Standardbrowser",
        GELB,
        f"{len(passend)} von {len(model.MIME_TYPES)} Link-Typen zeigen auf {erwartet}.",
        erwartet,
    )


def pruefe_version(sys: System) -> Punkt:
    text = sys.lesen(Path(VERSION_PATH))
    if text is None:
        return Punkt(
            "version",
            "Lucavis-Version",
            ROT,
            f"{VERSION_PATH} fehlt. Die Version ist nicht ablesbar.",
        )
    if model.LUCAVIS_VERSION in text:
        return Punkt(
            "version",
            "Lucavis-Version",
            GRUEN,
            f"Lucavis {model.LUCAVIS_VERSION} ({model.LUCAVIS_CODENAME}) ist installiert.",
            model.LUCAVIS_VERSION,
        )
    erste = text.strip().splitlines()[0] if text.strip() else "leer"
    return Punkt(
        "version",
        "Lucavis-Version",
        GELB,
        f"Die Versionsdatei nennt '{erste}', erwartet war Lucavis {model.LUCAVIS_VERSION}.",
        erste,
    )


def pruefe_speicher(sys: System) -> Punkt:
    werte = sys.speicher(sys.heim)
    if werte is None or werte[0] is None:
        return Punkt(
            "speicher", "Freier Speicher", GELB, "Der freie Speicher ist nicht messbar."
        )
    frei = int(werte[0])
    gib = frei / 1024**3
    text = f"{gib:.1f} GiB frei"
    if frei >= SPEICHER_GRUEN:
        return Punkt("speicher", "Freier Speicher", GRUEN, f"{text}. Das reicht fuer den Alltag.", text)
    if frei >= SPEICHER_GELB:
        return Punkt(
            "speicher",
            "Freier Speicher",
            GELB,
            f"{text}. Bald voll. Raeume Dateien oder Downloads auf.",
            text,
        )
    return Punkt(
        "speicher",
        "Freier Speicher",
        ROT,
        f"{text}. Zu wenig Platz fuer Updates und Downloads.",
        text,
    )


def pruefen(
    sys: System | None = None,
    cfg: Config | None = None,
    now: float | None = None,
) -> "Bericht":
    """Alle Regeln ausfuehren. Ohne Argumente gegen das laufende System."""
    system = sys or echtes_system()
    konfig = cfg
    if konfig is None:
        from . import config as config_modul

        konfig = config_modul.load()
    punkte = (
        pruefe_benutzer(system),
        pruefe_autologin(system),
        pruefe_theme(system, konfig),
        pruefe_plymouth(system),
        pruefe_ruhe_ecke(system),
        pruefe_einstellungen(system),
        pruefe_profil(system),
        pruefe_quest(system, konfig),
        pruefe_browser(system, konfig),
        pruefe_version(system),
        pruefe_speicher(system),
    )
    return Bericht(punkte=punkte, erstellt=time.time() if now is None else now)


@dataclass(frozen=True)
class Bericht:
    punkte: tuple[Punkt, ...]
    erstellt: float = 0.0

    def status(self) -> str:
        rang = max((STATUS_RANG.get(p.status, 1) for p in self.punkte), default=0)
        for key, wert in STATUS_RANG.items():
            if wert == rang:
                return key
        return GELB

    def zaehlen(self) -> dict[str, int]:
        zahlen = {GRUEN: 0, GELB: 0, ROT: 0}
        for punkt in self.punkte:
            zahlen[punkt.status] = zahlen.get(punkt.status, 0) + 1
        return zahlen

    def zusammenfassung(self) -> str:
        zahlen = self.zaehlen()
        return (
            f"Pruefbericht: {zahlen[GRUEN]} gruen, {zahlen[GELB]} gelb, {zahlen[ROT]} rot. "
            f"Gesamt: {STATUS_LABELS.get(self.status(), self.status)}."
        )

    def lines(self) -> list[str]:
        zeilen = [
            model.version_line(),
            time.strftime("%d.%m.%Y %H:%M", time.localtime(self.erstellt)),
            self.zusammenfassung(),
            "",
        ]
        zeilen.extend(punkt.line() for punkt in self.punkte)
        return zeilen

    def to_dict(self) -> dict[str, object]:
        return {
            "version": STATE_VERSION,
            "erstellt": self.erstellt,
            "erstellt_text": time.strftime("%d.%m.%Y %H:%M", time.localtime(self.erstellt)),
            "status": self.status(),
            "zusammenfassung": self.zusammenfassung(),
            "zaehlen": self.zaehlen(),
            "punkte": [punkt.to_dict() for punkt in self.punkte],
            "text": self.lines(),
        }

    def json_text(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"

    def punkt(self, key: str) -> Punkt | None:
        for eintrag in self.punkte:
            if eintrag.key == key:
                return eintrag
        return None


def speichern(
    bericht: Bericht,
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    """Schreibt Text und JSON in eine Datei. Gibt den Pfad zurueck."""
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pruefbericht-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(bericht.json_text())
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp, ziel)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return ziel


def lade(
    path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> dict[str, object] | None:
    ziel = state_path(path, env)
    try:
        return json.loads(ziel.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def autostart_pfad(
    path: str | Path | None = None, env: Mapping[str, str] | None = None
) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / AUTOSTART_RELPATH


def autostart_an(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> bool:
    """True, wenn der Pruefbericht beim Anmelden laeuft (kein Aus-Schalter)."""
    datei = autostart_pfad(path, env)
    try:
        text = datei.read_text(encoding="utf-8")
    except OSError:
        return True
    return "Hidden=true" not in text


def set_autostart(
    an: bool,
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path | None:
    """Aus schreibt einen Aus-Schalter, An loescht ihn wieder."""
    datei = autostart_pfad(path, env)
    if an:
        try:
            datei.unlink()
        except OSError:
            return None
        return datei
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Lucavis-Pruefbericht\n"
        "Exec=lucavis-pruefbericht --autostart\n"
        "Hidden=true\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=false\n",
        encoding="utf-8",
    )
    return datei


def autostart_schreiben(
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    now: float | None = None,
) -> tuple[Path, bool]:
    """Beim ersten Anmelden einmal schreiben. Vorhandener Bericht bleibt stehen."""
    ziel = state_path(path, env)
    if ziel.is_file():
        return ziel, False
    bericht = pruefen(now=now)
    speichern(bericht, ziel)
    return ziel, True
