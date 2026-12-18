"""Sitzung merken und wiederherstellen. Kein GTK, kein echter Fenstermanager.

Beim Abmelden liest ``lucavis-sitzung --merken`` die offenen Fenster ueber
``wmctrl`` und legt sie getrennt nach Profil in
``~/.local/state/lucavis/sitzung.json`` ab. Beim naechsten Anmelden oeffnet
``--wiederherstellen`` sie in der gespeicherten Reihenfolge.

Sicherungen:

* hoechstens zehn Programme, Doppelte zaehlen einmal
* unbekannte Fensterklassen und fehlende Programme werden still uebersprungen
* nach einem Absturz (kein sauberes Merken) wird nicht automatisch
  wiederhergestellt; das Menue bietet „Letzte Sitzung wiederherstellen“ an

Das Profil entscheidet, was geoeffnet wird. Die Regel steht in
``lucavis_core.effects`` (``programm_erlaubt``), wie bei Fokus und Klangraum.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from . import effects

STATE_RELPATH = ".local/state/lucavis/sitzung.json"
STATE_ENV = "LUCAVIS_SITZUNG"
STATE_VERSION = 1
MAX_PROGRAMME = 10
MAX_TITEL = 200

Runner = Callable[[list[str]], "tuple[int, str]"]


@dataclass(frozen=True)
class Programm:
    """Ein Programm der Sitzung: Befehl und der Fenstertitel von damals."""

    befehl: str
    titel: str = ""
    klasse: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> "Programm | None":
        if not isinstance(data, dict):
            return None
        befehl = data.get("befehl")
        if not isinstance(befehl, str) or not befehl.strip():
            return None
        titel = data.get("titel")
        klasse = data.get("klasse")
        return cls(
            befehl=befehl.strip()[:120],
            titel=titel.strip()[:MAX_TITEL] if isinstance(titel, str) else "",
            klasse=klasse.strip()[:120] if isinstance(klasse, str) else "",
        )


@dataclass(frozen=True)
class Zustand:
    version: int = STATE_VERSION
    max_programme: int = MAX_PROGRAMME
    sauber: bool = True
    offen: bool = False
    zeit: float | None = None
    profile: dict[str, tuple[Programm, ...]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "max_programme": self.max_programme,
            "sauber": self.sauber,
            "offen": self.offen,
            "zeit": self.zeit,
            "profile": {
                name: [programm.to_dict() for programm in liste]
                for name, liste in self.profile.items()
            },
        }

    def with_(self, **changes: object) -> "Zustand":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()
        grenze = _zahl(data.get("max_programme"), MAX_PROGRAMME, 1, 50)
        profile: dict[str, tuple[Programm, ...]] = {}
        roh = data.get("profile")
        if isinstance(roh, dict):
            for name in ("arbeit", "feierabend"):
                liste = roh.get(name)
                if not isinstance(liste, (list, tuple)):
                    continue
                programme: list[Programm] = []
                for eintrag in liste:
                    programm = Programm.from_dict(eintrag)
                    if programm is not None:
                        programme.append(programm)
                profile[name] = tuple(_entdoppeln(programme)[:grenze])
        zeit = data.get("zeit")
        return cls(
            version=STATE_VERSION,
            max_programme=grenze,
            sauber=_bool(data.get("sauber"), True),
            offen=_bool(data.get("offen"), False),
            zeit=float(zeit) if isinstance(zeit, (int, float)) and not isinstance(zeit, bool) else None,
            profile=profile,
        )


def _zahl(raw: object, fallback: int, klein: int, gross: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    return max(klein, min(gross, int(raw)))


def _bool(raw: object, standard: bool) -> bool:
    """Nur ein echtes Ja/Nein zaehlt. Alles andere bleibt beim Standard."""
    return raw if isinstance(raw, bool) else standard


def _entdoppeln(programme: Iterable[Programm]) -> list[Programm]:
    """Doppelte zusammenfassen: der erste Eintrag bleibt, die Reihenfolge auch."""
    gesehen: set[str] = set()
    ergebnis: list[Programm] = []
    for programm in programme:
        if programm.befehl in gesehen:
            continue
        gesehen.add(programm.befehl)
        ergebnis.append(programm)
    return ergebnis


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Zustand:
    ziel = state_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Zustand()
    try:
        return Zustand.from_dict(json.loads(roh))
    except json.JSONDecodeError:
        return Zustand()


def save(z: Zustand, path: str | Path | None = None,
         env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(z.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".sitzung-", suffix=".json", dir=str(ziel.parent))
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


# --------------------------------------------------------------------------
# Fenster lesen
# --------------------------------------------------------------------------


def programm_fuer_klasse(klasse: object) -> str:
    """Fensterklasse zu Befehl. Unbekanntes gibt einen leeren Text."""
    if not isinstance(klasse, str):
        return ""
    text = klasse.strip().lower()
    for befehl, regeln in effects.PROGRAMM_PROFILE.items():
        for muster in regeln.get("klassen", ()):
            if muster in text:
                return befehl
    return ""


def fenster_lesen(run: Runner | None = None) -> list[Programm]:
    """Liest die offenen Fenster ueber wmctrl. Doppelte zaehlen einmal."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(["wmctrl", "-lx"])
    if code != 0:
        return []
    programme: list[Programm] = []
    for zeile in (ausgabe or "").splitlines():
        teile = zeile.split(None, 4)
        if len(teile) < 5:
            continue
        desktop, klasse, titel = teile[1], teile[2], teile[4].strip()
        if desktop == "-1" or not titel:
            continue
        befehl = programm_fuer_klasse(klasse)
        if not befehl:
            continue
        programme.append(Programm(befehl=befehl, titel=titel, klasse=klasse))
    return _entdoppeln(programme)


def _run_standard(cmd: Sequence[str]) -> tuple[int, str]:
    import subprocess

    try:
        ergebnis = subprocess.run(list(cmd), check=False, capture_output=True, text=True)
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


# --------------------------------------------------------------------------
# Merken, wiederherstellen, vergessen
# --------------------------------------------------------------------------


def merken(
    z: Zustand,
    programme: Iterable[Programm],
    profil: str,
    jetzt: float,
    max_programme: int | None = None,
) -> tuple[Zustand, list[str]]:
    """Speichert die Liste fuer ein Profil. Das andere Profil bleibt."""
    grenze = max(1, min(int(max_programme or z.max_programme), 50))
    liste = _entdoppeln(
        p for p in programme if isinstance(p, Programm) and p.befehl
    )[:grenze]
    profile = dict(z.profile)
    profile[profil] = tuple(liste)
    neu = z.with_(
        profile=profile,
        max_programme=grenze,
        sauber=True,
        offen=True,
        zeit=jetzt,
    )
    zeilen = [f"{len(liste)} Programm(e) fuer {_profil_label(profil)} gemerkt."]
    if len(liste) >= grenze:
        zeilen.append(f"Grenze erreicht: hoechstens {grenze} Programme.")
    return neu, zeilen


def _profil_label(profil: str) -> str:
    return "Arbeitsplatz" if profil == "arbeit" else "Feierabend"


def automatisch(z: Zustand) -> bool:
    """Automatisch nur nach einem sauberen Merken, nicht nach einem Absturz."""
    return bool(z.offen and z.sauber and any(z.profile.values()))


def angebot(z: Zustand) -> str:
    """Text fuer das Menue, wenn eine alte Sitzung bereitliegt."""
    anzahl = sum(len(liste) for liste in z.profile.values())
    if not anzahl:
        return ""
    if automatisch(z):
        return "Letzte Sitzung wiederherstellen"
    return "Letzte Sitzung wiederherstellen (nach einem Absturz)"


def _vorhanden(befehl: str) -> bool:
    return shutil.which(befehl) is not None


def wiederherstellen(
    z: Zustand,
    profil: str,
    jetzt: float,
    vorhandene: Iterable[str] | None = None,
) -> tuple[Zustand, list[Programm], list[str]]:
    """Oeffnet die Programme eines Profils in der gespeicherten Reihenfolge.

    Gibt den neuen Zustand, die Liste und Meldungen zurueck. Der Aufrufer
    startet die Programme. Unbekannte Programme fehlen einfach.
    """
    bekannt = set(vorhandene) if vorhandene is not None else None
    merkmale: list[str] = []
    gewaehlt: list[Programm] = []
    for programm in z.profile.get(profil, ()):
        if not effects.programm_erlaubt(programm.befehl, profil):
            merkmale.append(f"{programm.befehl}: nicht im Profil {_profil_label(profil)}")
            continue
        if bekannt is not None:
            da = programm.befehl in bekannt
        else:
            da = _vorhanden(programm.befehl)
        if not da:
            merkmale.append(f"{programm.befehl}: nicht installiert")
            continue
        if len(gewaehlt) >= z.max_programme:
            merkmale.append(f"{programm.befehl}: ueber der Grenze von {z.max_programme}")
            continue
        gewaehlt.append(programm)
    neu = z.with_(offen=False, sauber=True, zeit=jetzt)
    return neu, gewaehlt, merkmale


def starten(
    programme: Sequence[Programm],
    run: Callable[[list[str]], object] | None = None,
) -> tuple[int, list[str]]:
    """Startet die Programme. Gibt Anzahl und Meldungen zurueck."""
    ausfuehren = run or _popen
    gestartet = 0
    meldungen: list[str] = []
    for programm in programme:
        try:
            ausfuehren([programm.befehl])
        except (OSError, ValueError) as fehler:
            meldungen.append(f"{programm.befehl}: startet nicht ({fehler})")
            continue
        gestartet += 1
    return gestartet, meldungen


def _popen(befehl: list[str]) -> object:
    import subprocess

    return subprocess.Popen(
        befehl,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def hinweis(anzahl: int) -> str:
    if anzahl <= 0:
        return "Keine Fenster wiederhergestellt."
    if anzahl == 1:
        return "1 Fenster wiederhergestellt."
    return f"{anzahl} Fenster wiederhergestellt."


def grenze_setzen(z: Zustand, zahl: object) -> tuple[Zustand, str]:
    """Setzt die Grenze und kuertzt vorhandene Listen. Marken bleiben."""
    try:
        wert = int(zahl)
    except (TypeError, ValueError):
        return z, "Die Grenze muss eine Zahl sein."
    grenze = max(1, min(wert, 50))
    profile = {name: tuple(liste[:grenze]) for name, liste in z.profile.items()}
    return (
        z.with_(max_programme=grenze, profile=profile),
        f"Grenze: hoechstens {grenze} Programme.",
    )


def vergessen(z: Zustand) -> tuple[Zustand, str]:
    return (
        z.with_(profile={}, offen=False, sauber=True, zeit=None),
        "Gemerkte Sitzung geloescht.",
    )


def liste(z: Zustand, profil: str | None = None) -> list[str]:
    """Die gespeicherten Programme als Text, je nach Profil."""
    zeilen: list[str] = []
    namen = [profil] if profil in ("arbeit", "feierabend") else ["arbeit", "feierabend"]
    for name in namen:
        programme = z.profile.get(name, ())
        zeilen.append(f"{_profil_label(name)}: {len(programme)} Programm(e)")
        for nummer, programm in enumerate(programme, start=1):
            titel = f" — {programm.titel}" if programm.titel else ""
            zeilen.append(f"  {nummer}. {programm.befehl}{titel}")
    if z.zeit:
        zeilen.append(f"Gemerkt am {_zeit_text(z.zeit)}.")
    if not any(z.profile.values()):
        zeilen.append("Noch keine Sitzung gemerkt.")
    return zeilen


def _zeit_text(zeit: float) -> str:
    from datetime import datetime

    return datetime.fromtimestamp(zeit).strftime("%d.%m.%Y %H:%M")


def als_json(z: Zustand, profil: str | None = None) -> str:
    daten = z.to_dict()
    if profil in ("arbeit", "feierabend"):
        daten["profile"] = {profil: daten["profile"].get(profil, [])}
    daten["automatisch"] = automatisch(z)
    daten["angebot"] = angebot(z)
    return json.dumps(daten, ensure_ascii=False, indent=2)


def profil_erlaubt(profil: object) -> str:
    """Unbekanntes Profil wird zu Feierabend, wie im Rest von Lucavis."""
    return profil if profil in ("arbeit", "feierabend") else "feierabend"
