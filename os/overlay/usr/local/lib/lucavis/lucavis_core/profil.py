"""Lucavis-Profil: Arbeitsplatz oder Feierabend. Kein GTK.

Ein Klick wechselt das Profil. Arbeitsplatz blendet Ablenkungen aus:
Benachrichtigungen stumm, Ruhe-Ecke und Quest aus dem Menue, Licht auf 100
Prozent. Feierabend macht Benachrichtigungen frei, zeigt die Freizeit-Apps
wieder, startet die Ruhe-Ecke und dimmt das Licht auf 80 Prozent.

Das Profil liegt in einer eigenen Datei und ist nach einem Neustart wieder da.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Mapping

from . import effects, model
from .config import Config

STATE_RELPATH = ".config/lucavis/profil.json"
STATE_ENV = "LUCAVIS_PROFIL"
STATE_VERSION = 1

ARBEIT_MELDUNG = "Arbeitsplatz: Benachrichtigungen stumm, Ablenkungen ausgeblendet."
FEIERABEND_MELDUNG = (
    "Feierabend: Benachrichtigungen frei, Ruhe-Ecke startet, Licht auf 80 Prozent."
)


@dataclass(frozen=True)
class Zustand:
    version: int = STATE_VERSION
    profile: str = model.PROFILE_DEFAULT
    changed_at: float | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Zustand":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()
        profil = normalize_profile(data.get("profile")) or model.PROFILE_DEFAULT
        zeit = data.get("changed_at")
        geaendert = (
            float(zeit)
            if isinstance(zeit, (int, float)) and not isinstance(zeit, bool)
            else None
        )
        return cls(profile=profil, changed_at=geaendert)


def normalize_profile(raw: object) -> str | None:
    if isinstance(raw, str):
        wert = raw.strip().lower()
        if wert in model.PROFILE_KEYS:
            return wert
        # Deutsche Namen auch erlauben.
        for schluessel, label in model.PROFILES:
            if wert == label.lower():
                return schluessel
    return None


def label(profile: str) -> str:
    return model.PROFILE_LABELS.get(profile, model.PROFILE_LABELS[model.PROFILE_DEFAULT])


def is_arbeit(profile: str) -> bool:
    return profile == "arbeit"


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
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Zustand()
    except OSError:
        return Zustand()
    try:
        return Zustand.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Zustand()


def save(z: Zustand, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(z.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".profil-", suffix=".json", dir=str(ziel.parent))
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


def set_profile(z: Zustand, raw: object, now: float = 0.0) -> tuple[Zustand, str]:
    wert = normalize_profile(raw)
    if wert is None:
        return z, f"Profil '{raw}' ist unbekannt. Es bleibt bei {label(z.profile)}."
    if wert == z.profile:
        return z.with_(changed_at=now), f"Profil ist schon {label(wert)}."
    neu = z.with_(profile=wert, changed_at=now)
    return neu, ARBEIT_MELDUNG if is_arbeit(wert) else FEIERABEND_MELDUNG


def toggle(z: Zustand, now: float = 0.0) -> tuple[Zustand, str]:
    naechstes = "feierabend" if is_arbeit(z.profile) else "arbeit"
    return set_profile(z, naechstes, now)


def effects_for(z: Zustand, cfg: Config) -> list[effects.Effect]:
    """Was der Profilwechsel im System aendert."""
    arbeit = is_arbeit(z.profile)
    helligkeit = (
        model.ARBEIT_HELLIGKEIT if arbeit else model.FEIERABEND_HELLIGKEIT
    )
    ergebnis = [
        effects.Effect(effects.NOTIFYD, "/do-not-disturb", "true" if arbeit else "false"),
        effects.Effect(effects.HELLIGKEIT, "bildschirm", f"{helligkeit:.2f}"),
    ]
    ergebnis.extend(effects.app_entries(cfg, z.profile))
    if not arbeit:
        ergebnis.append(effects.Effect(effects.START, "lucavis-ruhe-ecke", ""))
    return ergebnis


def summary(z: Zustand) -> list[str]:
    if is_arbeit(z.profile):
        return [
            f"Profil: {label(z.profile)}",
            "Benachrichtigungen: stumm (xfce4-notifyd, Nicht stoeren an)",
            "Menue: Quest und Ruhe-Ecke ausgeblendet",
            "Licht: 100 Prozent",
        ]
    return [
        f"Profil: {label(z.profile)}",
        "Benachrichtigungen: frei",
        "Menue: Quest und Ruhe-Ecke sichtbar",
        "Licht: 80 Prozent, Ruhe-Ecke startet",
    ]
