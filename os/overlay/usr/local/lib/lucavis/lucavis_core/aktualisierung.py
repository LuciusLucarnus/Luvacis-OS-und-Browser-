"""Lucavis-Aktualisierung: pruefen ohne root, installieren mit root.

Der Kern kennt keine Fenster. Jeder Systembefehl laeuft ueber einen
austauschbaren ``runner``: ``runner(cmd) -> (code, ausgabe)``. Tests geben eine
eigene Funktion hinein und starten deshalb kein echtes ``apt``.

Befehle:

- pruefen:    ``apt-get -s upgrade`` (Simulation, ohne root, ohne Schloss)
- installieren: ``apt-get -y upgrade``, als root direkt, sonst mit
  ``pkexec`` oder ``sudo``. Fehlt beides, gibt es eine klare Meldung.

Jeder Lauf landet in ``~/.local/state/lucavis/aktualisierung.json``; die letzten
fuenf Laeufe bleiben.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Mapping, Sequence

from . import model

STATE_RELPATH = ".local/state/lucavis/aktualisierung.json"
STATE_ENV = "LUCAVIS_AKTUALISIERUNG"
STATE_VERSION = 1
MAX_LAEUFE = 5

APT_SIMULATION: tuple[str, ...] = ("apt-get", "-s", "upgrade")
APT_INSTALL: tuple[str, ...] = ("apt-get", "-y", "upgrade")
QUEST_SOURCES = "/etc/apt/sources.list.d/quest.sources"
VERSION_PFAD = "/usr/share/lucavis/version"
BAUSATZ_ENV = "LUCAVIS_BAUSATZ"
BAUSATZ_KANDIDATEN: tuple[str, ...] = (
    "/opt/lucavis",
    "~/lucavis",
    "~/Lucavis",
    "/usr/local/share/lucavis/bausatz",
)

PRUEFEN = "pruefen"
INSTALLIEREN = "installieren"

INST_ZEILE = re.compile(
    r"^Inst\s+(?P<name>\S+)\s+\[(?P<alt>[^\]]*)\]\s+\((?P<neu>\S+)\s*(?P<rest>[^)]*)\)"
)
HOCHGEZAEHLT = re.compile(r"(\d+)\s+upgraded")
FEHLER_ZEILE = re.compile(r"^E:\s*(.+)$", re.MULTILINE)

Runner = Callable[[Sequence[str]], tuple[int, str]]


@dataclass(frozen=True)
class Paket:
    name: str
    alt: str = ""
    neu: str = ""
    quelle: str = "Debian"

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "alt": self.alt, "neu": self.neu, "quelle": self.quelle}


@dataclass(frozen=True)
class Pruefung:
    zeit: float = 0.0
    ok: bool = False
    anzahl: int = 0
    pakete: tuple[Paket, ...] = ()
    hinweis: str = ""
    quellen: tuple[str, ...] = ()

    @property
    def aktuell(self) -> bool:
        return self.ok and self.anzahl == 0

    def to_dict(self) -> dict[str, object]:
        return {
            "art": PRUEFEN,
            "zeit": self.zeit,
            "zeit_text": zeit_text(self.zeit),
            "ok": self.ok,
            "aktuell": self.aktuell,
            "anzahl": self.anzahl,
            "hinweis": self.hinweis,
            "quellen": list(self.quellen),
            "pakete": [paket.to_dict() for paket in self.pakete],
        }


@dataclass(frozen=True)
class Lauf:
    art: str
    zeit: float
    ok: bool
    anzahl: int = 0
    hinweis: str = ""
    pakete: tuple[str, ...] = ()
    code: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "art": self.art,
            "zeit": self.zeit,
            "zeit_text": zeit_text(self.zeit),
            "ok": self.ok,
            "anzahl": self.anzahl,
            "hinweis": self.hinweis,
            "pakete": list(self.pakete),
            "code": self.code,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Lauf | None":
        if not isinstance(data, dict):
            return None
        art = data.get("art")
        if art not in (PRUEFEN, INSTALLIEREN):
            return None
        zeit = data.get("zeit")
        if not isinstance(zeit, (int, float)) or isinstance(zeit, bool):
            return None
        anzahl = data.get("anzahl")
        code = data.get("code")
        pakete = data.get("pakete")
        return cls(
            art=str(art),
            zeit=float(zeit),
            ok=bool(data.get("ok")),
            anzahl=int(anzahl) if isinstance(anzahl, int) and not isinstance(anzahl, bool) else 0,
            hinweis=str(data.get("hinweis") or ""),
            pakete=tuple(str(name) for name in pakete) if isinstance(pakete, list) else (),
            code=int(code) if isinstance(code, int) and not isinstance(code, bool) else 0,
        )


@dataclass(frozen=True)
class Stand:
    version: int = STATE_VERSION
    laeufe: tuple[Lauf, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {"version": self.version, "laeufe": [lauf.to_dict() for lauf in self.laeufe]}

    @classmethod
    def from_dict(cls, data: object) -> "Stand":
        if not isinstance(data, dict):
            return cls()
        roh = data.get("laeufe")
        if not isinstance(roh, list):
            return cls()
        laeufe = [Lauf.from_dict(eintrag) for eintrag in roh]
        gut = tuple(lauf for lauf in laeufe if lauf is not None)
        return cls(laeufe=gut[-MAX_LAEUFE:])

    @property
    def letzter(self) -> Lauf | None:
        return self.laeufe[-1] if self.laeufe else None


@dataclass(frozen=True)
class Systeminfo:
    version: str = ""
    build: str = ""
    bausatz: str = ""
    skript: str = ""
    hinweis: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "version": self.version,
            "build": self.build,
            "bausatz": self.bausatz,
            "skript": self.skript,
            "hinweis": self.hinweis,
        }


def zeit_text(zeit: float) -> str:
    try:
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(float(zeit)))
    except (OSError, OverflowError, ValueError):
        return "unbekannt"


# --------------------------------------------------------------------------
# Ausgabe von apt-get lesen
# --------------------------------------------------------------------------


def parse_apt_ausgabe(text: str) -> list[Paket]:
    """Liest 'Inst ...'-Zeilen aus der Ausgabe von ``apt-get -s upgrade``."""
    pakete: list[Paket] = []
    for zeile in str(text or "").splitlines():
        treffer = INST_ZEILE.match(zeile.strip())
        if not treffer:
            continue
        rest = treffer.group("rest") or ""
        quelle = "Quest" if "quest" in rest.lower() else "Debian"
        pakete.append(
            Paket(
                name=treffer.group("name"),
                alt=treffer.group("alt").strip(),
                neu=treffer.group("neu").strip(),
                quelle=quelle,
            )
        )
    return pakete


def fehler_text(text: str) -> str:
    treffer = FEHLER_ZEILE.search(str(text or ""))
    if treffer:
        return treffer.group(1).strip()
    for zeile in str(text or "").splitlines():
        if zeile.strip():
            return zeile.strip()
    return "keine Ausgabe"


def _apt_run(cmd: Sequence[str]) -> tuple[int, str]:
    """Echter Aufruf. LC_ALL=C haelt die Ausgabe lesbar."""
    umgebung = dict(os.environ)
    umgebung.update({"LC_ALL": "C", "LANG": "C", "DEBIAN_FRONTEND": "noninteractive"})
    try:
        ergebnis = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            timeout=300,
            env=umgebung,
            check=False,
        )
    except FileNotFoundError:
        return 127, "apt-get ist nicht installiert."
    except subprocess.TimeoutExpired:
        return 124, "Zeitlimit erreicht."
    except OSError as fehler:
        return 126, str(fehler)
    return ergebnis.returncode, (ergebnis.stdout or "") + (ergebnis.stderr or "")


def quellen(quest_pfad: str | Path = QUEST_SOURCES) -> tuple[str, ...]:
    """Eingetragene Quellen. Quest nur, wenn die Datei da ist."""
    gefunden = ["Debian"]
    try:
        if Path(quest_pfad).is_file():
            gefunden.append("Quest")
    except OSError:
        pass
    return tuple(gefunden)


def pruefen(
    run: Runner | None = None,
    zeit: float | None = None,
    quest_pfad: str | Path = QUEST_SOURCES,
) -> Pruefung:
    """Prueft ohne root, was apt-get installieren wuerde."""
    ausfuehren = run or _apt_run
    jetzt = time.time() if zeit is None else float(zeit)
    gefunden = quellen(quest_pfad)
    try:
        code, ausgabe = ausfuehren(list(APT_SIMULATION))
    except (OSError, ValueError) as fehler:
        return Pruefung(
            zeit=jetzt,
            ok=False,
            hinweis=f"Pruefung nicht moeglich: {fehler}",
            quellen=gefunden,
        )
    if code != 0:
        return Pruefung(
            zeit=jetzt,
            ok=False,
            hinweis=f"apt-get -s upgrade endet mit Code {code}: {fehler_text(ausgabe)}",
            quellen=gefunden,
        )
    pakete = tuple(parse_apt_ausgabe(ausgabe))
    anzahl = len(pakete)
    if not anzahl:
        treffer = HOCHGEZAEHLT.search(str(ausgabe))
        anzahl = int(treffer.group(1)) if treffer else 0
    hinweis = "System ist aktuell." if anzahl == 0 else f"{anzahl} Aktualisierungen verfuegbar."
    return Pruefung(
        zeit=jetzt,
        ok=True,
        anzahl=anzahl,
        pakete=pakete,
        hinweis=hinweis,
        quellen=gefunden,
    )


# --------------------------------------------------------------------------
# Installieren
# --------------------------------------------------------------------------


def install_befehl(
    euid: int | None = None,
    which: Callable[[str], str | None] | None = None,
) -> tuple[list[str], str]:
    """Befehl zum Installieren und wie root entsteht. Leere Liste: kein root."""
    rechte = os.geteuid() if euid is None else int(euid)
    if rechte == 0:
        return list(APT_INSTALL), "als root"
    finden = which or shutil.which
    if finden("pkexec"):
        return ["pkexec", *APT_INSTALL], "mit pkexec"
    if finden("sudo"):
        return ["sudo", *APT_INSTALL], "mit sudo"
    return [], ""


def installieren(
    pruefung: Pruefung | None = None,
    run: Runner | None = None,
    zeit: float | None = None,
    bestaetigt: bool = False,
    euid: int | None = None,
    which: Callable[[str], str | None] | None = None,
) -> Lauf:
    """Installiert nach ausdruecklicher Bestaetigung. Ohne Bestaetigung: nichts."""
    jetzt = time.time() if zeit is None else float(zeit)
    anzahl = pruefung.anzahl if pruefung is not None else 0
    namen = tuple(paket.name for paket in pruefung.pakete) if pruefung is not None else ()
    if not bestaetigt:
        return Lauf(
            art=INSTALLIEREN,
            zeit=jetzt,
            ok=False,
            anzahl=anzahl,
            code=2,
            hinweis="Nicht installiert: die ausdrueckliche Bestaetigung fehlt.",
            pakete=namen,
        )
    befehl, weg = install_befehl(euid, which)
    if not befehl:
        return Lauf(
            art=INSTALLIEREN,
            zeit=jetzt,
            ok=False,
            anzahl=anzahl,
            code=1,
            hinweis=(
                "Kein root: pkexec und sudo fehlen. Starte im Terminal: "
                "sudo apt-get upgrade"
            ),
            pakete=namen,
        )
    ausfuehren = run or _apt_run
    try:
        code, ausgabe = ausfuehren(befehl)
    except (OSError, ValueError) as fehler:
        return Lauf(
            art=INSTALLIEREN,
            zeit=jetzt,
            ok=False,
            anzahl=anzahl,
            code=126,
            hinweis=f"Installation nicht gestartet: {fehler}",
            pakete=namen,
        )
    if code != 0:
        return Lauf(
            art=INSTALLIEREN,
            zeit=jetzt,
            ok=False,
            anzahl=anzahl,
            code=code,
            hinweis=f"apt-get endet mit Code {code}: {fehler_text(ausgabe)}",
            pakete=namen,
        )
    return Lauf(
        art=INSTALLIEREN,
        zeit=jetzt,
        ok=True,
        anzahl=anzahl,
        code=0,
        hinweis=f"Aktualisierung gelaufen ({weg}). Ein Neustart wird empfohlen.",
        pakete=namen,
    )


# --------------------------------------------------------------------------
# Stand: letzte fuenf Laeufe
# --------------------------------------------------------------------------


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Stand:
    ziel = state_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Stand()
    except OSError:
        return Stand()
    try:
        return Stand.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Stand()


def save(stand: Stand, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(stand.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".aktualisierung-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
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


def anhaengen(stand: Stand, lauf: Lauf) -> Stand:
    return replace(stand, laeufe=(stand.laeufe + (lauf,))[-MAX_LAEUFE:])


def lauf_speichern(
    lauf: Lauf,
    path: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Stand:
    stand = anhaengen(load(path, env), lauf)
    save(stand, path, env)
    return stand


def kurz_stand(stand: Stand) -> str:
    """Eine Zeile fuer das Fenster: zuletzt geprueft und Anzahl."""
    if stand.letzter is None:
        return "Noch nicht geprueft. Druecke 'Pruefen'."
    lauf = stand.letzter
    tat = "geprueft" if lauf.art == PRUEFEN else "installiert"
    if not lauf.ok:
        return f"Zuletzt {tat} am {zeit_text(lauf.zeit)}: {lauf.hinweis}"
    if lauf.anzahl == 0:
        return f"Zuletzt {tat} am {zeit_text(lauf.zeit)}: System ist aktuell."
    return (
        f"Zuletzt {tat} am {zeit_text(lauf.zeit)}: "
        f"{lauf.anzahl} Aktualisierungen verfuegbar."
    )


def stand_text(stand: Stand) -> list[str]:
    if stand.letzter is None:
        return ["Noch nicht geprueft."]
    zeilen = [kurz_stand(stand)]
    for lauf in reversed(stand.laeufe[:-1]):
        zeilen.append(
            f"vorher {lauf.art} am {zeit_text(lauf.zeit)}: "
            f"{'ok' if lauf.ok else 'Fehler'}, {lauf.anzahl} Pakete"
        )
    return zeilen


# --------------------------------------------------------------------------
# System-Reiter
# --------------------------------------------------------------------------


def version_lesen(pfad: str | Path = VERSION_PFAD) -> tuple[str, str]:
    """Erste Zeile der Versionsdatei und die Build-Zeile."""
    try:
        text = Path(pfad).read_text(encoding="utf-8")
    except OSError:
        return "", ""
    version = ""
    build = ""
    for zeile in text.splitlines():
        if not zeile.strip():
            continue
        if not version:
            version = zeile.strip()
        if zeile.lower().startswith("build"):
            build = zeile.split(" ", 1)[1].strip() if " " in zeile else ""
    return version, build


def skript_im_ordner(pfad: str | Path) -> str:
    """Pfad zum build.sh, oder leerer Text."""
    basis = Path(pfad).expanduser()
    kandidaten = [basis / "scripts" / "build.sh"]
    try:
        kandidaten.extend(
            kind / "scripts" / "build.sh" for kind in sorted(basis.iterdir()) if kind.is_dir()
        )
    except OSError:
        pass
    for kandidat in kandidaten:
        try:
            if kandidat.is_file():
                return str(kandidat)
        except OSError:
            continue
    return ""


def bausatz_finden(
    kandidaten: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> tuple[str, str]:
    """Ordner des Bau-Sets und Pfad zu build.sh. Beides leer, wenn nichts da ist."""
    werte = os.environ if env is None else env
    liste: list[str] = []
    aus_env = werte.get(BAUSATZ_ENV)
    if aus_env:
        liste.append(aus_env)
    liste.extend(kandidaten if kandidaten is not None else BAUSATZ_KANDIDATEN)
    for eintrag in liste:
        skript = skript_im_ordner(eintrag)
        if skript:
            return str(Path(eintrag).expanduser()), skript
    return "", ""


def bau_befehl(skript: str) -> list[str]:
    return ["bash", skript] if skript else []


def system_info(
    version_pfad: str | Path = VERSION_PFAD,
    bausatz: str | None = None,
    env: Mapping[str, str] | None = None,
) -> Systeminfo:
    version, build = version_lesen(version_pfad)
    if bausatz is None:
        gefunden, skript = bausatz_finden(env=env)
    elif not str(bausatz).strip():
        gefunden, skript = "", ""
    else:
        gefunden, skript = str(Path(bausatz).expanduser()), skript_im_ordner(bausatz)
    hinweis = ""
    if not skript:
        hinweis = (
            "Kein Bau-Set gefunden. Setze LUCAVIS_BAUSATZ auf den Ordner mit "
            "<Projektordner>/scripts/build.sh."
        )
    return Systeminfo(
        version=version or model.version_line(),
        build=build or model.BUILD_ID,
        bausatz=gefunden,
        skript=skript,
        hinweis=hinweis,
    )


def bau_starten(
    pfad: str | Path | None,
    run: Callable[[list[str]], object] | None = None,
) -> tuple[bool, str]:
    """Startet den ISO-Bau in einem Terminal. Ohne Pfad: Hinweis statt Absturz."""
    if not pfad:
        return False, (
            "Kein Bau-Set gefunden. Setze LUCAVIS_BAUSATZ auf den Ordner mit "
            "<Projektordner>/scripts/build.sh."
        )
    skript = skript_im_ordner(pfad)
    if not skript:
        return False, f"Im Ordner '{pfad}' fehlt <Projektordner>/scripts/build.sh."
    befehl = bau_befehl(skript)
    terminal = ["xfce4-terminal", "--hold", "--command", f"bash {skript}"]
    ausfuehren = run or _popen
    try:
        ausfuehren(terminal)
    except (OSError, ValueError) as fehler:
        return False, f"Terminal startet nicht: {fehler}"
    return True, f"Bau gestartet: {' '.join(befehl)}"


def _popen(befehl: list[str]) -> object:
    return subprocess.Popen(
        befehl,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
