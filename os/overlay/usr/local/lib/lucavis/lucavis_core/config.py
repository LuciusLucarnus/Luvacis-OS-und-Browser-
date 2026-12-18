"""Liest und schreibt ~/.config/lucavis/config.json. Kein GTK.

Die Datei ist die einzige Quelle fuer die Entscheidungen des Erststarts und
der Lucavis-Einstellungen. Fehlerhafte Dateien geben sichere Standardwerte.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Mapping

from . import model

CONFIG_VERSION = 1
CONFIG_RELPATH = ".config/lucavis/config.json"
CONFIG_ENV = "LUCAVIS_CONFIG"


@dataclass(frozen=True)
class Config:
    version: int = CONFIG_VERSION
    name: str = model.NAME_FALLBACK
    language: str = model.DEFAULT_LANGUAGE
    theme: str = model.DEFAULT_THEME
    browser: str = model.DEFAULT_BROWSER
    quest_enabled: bool = True
    quest_url: str = model.QUEST_URL_DEFAULT
    first_run_done: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Config":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Config":
        if not isinstance(data, dict):
            return cls()

        def text(key: str, default: str) -> str:
            wert = data.get(key)
            if isinstance(wert, str) and wert.strip():
                return wert.strip()
            return default

        theme = model.normalize_theme(text("theme", model.DEFAULT_THEME)) or model.DEFAULT_THEME
        language = model.normalize_language(text("language", model.DEFAULT_LANGUAGE)) or model.DEFAULT_LANGUAGE
        browser = model.normalize_browser(text("browser", model.DEFAULT_BROWSER)) or model.DEFAULT_BROWSER

        quest = data.get("quest_enabled")
        quest_enabled = quest if isinstance(quest, bool) else True

        fertig = data.get("first_run_done")
        first_run_done = fertig if isinstance(fertig, bool) else False

        return cls(
            name=model.normalize_name(text("name", model.NAME_FALLBACK)),
            language=language,
            theme=theme,
            browser=browser,
            quest_enabled=quest_enabled,
            quest_url=model.normalize_url(text("quest_url", model.QUEST_URL_DEFAULT)),
            first_run_done=first_run_done,
        )


def home_dir(env: Mapping[str, str] | None = None) -> Path:
    werte = os.environ if env is None else env
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim)


def config_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    """Pfad der Konfiguration. Reihenfolge: Argument, LUCAVIS_CONFIG, HOME."""
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(CONFIG_ENV)
    if aus_env:
        return Path(aus_env)
    return home_dir(werte) / CONFIG_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Config:
    ziel = config_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Config()
    except OSError:
        return Config()
    try:
        daten = json.loads(roh)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Config()
    return Config.from_dict(daten)


def save(cfg: Config, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    """Schreibt die Konfiguration atomar und gibt den Pfad zurueck."""
    ziel = config_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".config-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp_name, ziel)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return ziel
