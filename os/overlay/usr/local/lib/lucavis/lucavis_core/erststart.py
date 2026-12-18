"""Erststart-Assistent: die Entscheidungen, ohne GTK.

Der Assistent ist eine kleine Schrittmaschine. Jeder Schritt prueft seine
Eingabe und schreibt den Wert in einen Entwurf. Der interaktive Pfad (GTK)
und der Pfad ohne Bildschirm benutzen genau diese Schritte. So wird der
Pfad ohne Bildschirm nicht uebersprungen, sondern durchlaufen.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import effects, model
from .config import Config, load, save

STEPS: tuple[str, ...] = (
    "willkommen",
    "name",
    "sprache",
    "theme",
    "browser",
    "quest",
    "fertig",
)
VALUE_STEPS: tuple[str, ...] = ("name", "sprache", "theme", "browser", "quest")

STEP_TITLES: dict[str, str] = {
    "willkommen": "Willkommen bei Lucavis",
    "name": "Wie heisst du?",
    "sprache": "Sprache",
    "theme": "Aussehen",
    "browser": "Standardbrowser",
    "quest": "Quest",
    "fertig": "Fertig",
}


@dataclass(frozen=True)
class Antwort:
    """Ergebnis einer Eingabe. wert ist immer ein brauchbarer Wert."""

    ok: bool
    wert: object
    meldung: str = ""


class Erststart:
    """Schrittmaschine des Erststarts. Alle Methoden sind ohne GTK testbar."""

    def __init__(self, basis: Config | None = None) -> None:
        self.basis = basis or Config()
        self.draft = self.basis.with_(first_run_done=False)
        self.index = 0
        self.visited: list[str] = [STEPS[0]]
        self.hinweise: list[str] = []

    # ---- Schritte -----------------------------------------------------
    @property
    def step(self) -> str:
        return STEPS[self.index]

    @property
    def is_last(self) -> bool:
        return self.index >= len(STEPS) - 1

    @property
    def is_first(self) -> bool:
        return self.index == 0

    def next(self) -> bool:
        """Einen Schritt vor. False heisst: schon am Ende."""
        if self.is_last:
            return False
        self.index += 1
        if STEPS[self.index] not in self.visited:
            self.visited.append(STEPS[self.index])
        return True

    def back(self) -> bool:
        if self.index == 0:
            return False
        self.index -= 1
        return True

    def go_to(self, name: str) -> bool:
        if name not in STEPS:
            return False
        self.index = STEPS.index(name)
        if name not in self.visited:
            self.visited.append(name)
        return True

    # ---- Eingaben -----------------------------------------------------
    def set_name(self, raw: object) -> Antwort:
        geputzt = model.normalize_name(raw)
        leer = not str(raw or "").strip()
        self.draft = self.draft.with_(name=geputzt)
        if leer:
            return Antwort(True, geputzt, f"Leerer Name. Lucavis nutzt '{model.NAME_FALLBACK}'.")
        if len(" ".join(str(raw).split())) > model.NAME_MAX_LENGTH:
            return Antwort(True, geputzt, f"Name gekuerzt auf {model.NAME_MAX_LENGTH} Zeichen.")
        return Antwort(True, geputzt)

    def set_language(self, raw: object) -> Antwort:
        code = model.normalize_language(raw)
        if code is None:
            self.draft = self.draft.with_(language=model.DEFAULT_LANGUAGE)
            return Antwort(
                False,
                model.DEFAULT_LANGUAGE,
                f"Sprache '{raw}' ist unbekannt. Lucavis nutzt {model.language_label(model.DEFAULT_LANGUAGE)}.",
            )
        self.draft = self.draft.with_(language=code)
        return Antwort(True, code)

    def set_theme(self, raw: object) -> Antwort:
        key = model.normalize_theme(raw)
        if key is None:
            self.draft = self.draft.with_(theme=model.DEFAULT_THEME)
            return Antwort(
                False,
                model.DEFAULT_THEME,
                f"Theme '{raw}' ist unbekannt. Lucavis nutzt {model.theme_label(model.DEFAULT_THEME)}.",
            )
        self.draft = self.draft.with_(theme=key)
        return Antwort(True, key)

    def set_browser(self, raw: object) -> Antwort:
        key = model.normalize_browser(raw)
        if key is None:
            self.draft = self.draft.with_(browser=model.DEFAULT_BROWSER)
            return Antwort(
                False,
                model.DEFAULT_BROWSER,
                f"Browser '{raw}' ist unbekannt. Lucavis nutzt {model.DEFAULT_BROWSER}.",
            )
        self.draft = self.draft.with_(browser=key)
        return Antwort(True, key)

    def set_quest(self, raw: object) -> Antwort:
        wert = model.normalize_bool(raw)
        if wert is None:
            self.draft = self.draft.with_(quest_enabled=True)
            return Antwort(False, True, f"Quest-Schalter '{raw}' ist unklar. Quest bleibt an.")
        self.draft = self.draft.with_(quest_enabled=wert)
        return Antwort(True, wert)

    def set_value(self, step: str, raw: object) -> Antwort:
        """Setzt einen Schritt per Name. Unbekannte Schritte geben eine Antwort."""
        funktionen = {
            "name": self.set_name,
            "sprache": self.set_language,
            "theme": self.set_theme,
            "browser": self.set_browser,
            "quest": self.set_quest,
        }
        funktion = funktionen.get(step)
        if funktion is None:
            return Antwort(False, None, f"Schritt '{step}' nimmt keinen Wert.")
        return funktion(raw)

    # ---- Abschluss ----------------------------------------------------
    def summary(self) -> dict[str, str]:
        return {
            "name": self.draft.name,
            "sprache": model.language_label(self.draft.language),
            "theme": model.theme_label(self.draft.theme),
            "browser": dict(model.BROWSERS).get(self.draft.browser, self.draft.browser),
            "quest": "an" if self.draft.quest_enabled else "aus",
            "quest_url": self.draft.quest_url,
            "version": f"Lucavis {model.LUCAVIS_VERSION}",
        }

    def finish(self, path: str | Path | None = None) -> Config:
        """Schreibt die Konfiguration. Danach ist der Erststart erledigt."""
        fertig = self.draft.with_(first_run_done=True)
        save(fertig, path)
        self.draft = fertig
        return fertig

    def finish_effects(self, path: str | Path | None = None) -> list[effects.Effect]:
        return effects.full_effects(self.draft.with_(first_run_done=True)) + [
            effects.config_effect(self.draft.with_(first_run_done=True))
        ]


def default_values() -> dict[str, object]:
    return {
        "name": "",
        "sprache": model.DEFAULT_LANGUAGE,
        "theme": model.DEFAULT_THEME,
        "browser": model.DEFAULT_BROWSER,
        "quest": True,
    }


def run_noninteractive(
    values: dict[str, object] | None = None,
    path: str | Path | None = None,
) -> tuple[Config, list[str]]:
    """Durchlaeuft alle Schritte ohne Bildschirm und schreibt die Konfiguration.

    Der Pfad ist kurz, aber er ueberspringt nichts: jeder Schritt wird
    aufgerufen, geprueft und protokolliert.
    """
    werte = default_values()
    if values:
        for schluessel, wert in values.items():
            if schluessel in werte and wert is not None:
                werte[schluessel] = wert

    ass = Erststart(load(path))
    protokoll: list[str] = []

    for nummer, schritt in enumerate(STEPS):
        ass.index = nummer
        if schritt in VALUE_STEPS:
            antwort = ass.set_value(schritt, werte[schritt])
            zustand = "ok" if antwort.ok else "hinweis"
            protokoll.append(f"Schritt {schritt}: {antwort.wert} ({zustand})")
            if antwort.meldung:
                ass.hinweise.append(antwort.meldung)
                protokoll.append(f"  Hinweis: {antwort.meldung}")
        else:
            protokoll.append(f"Schritt {schritt}: angezeigt")

    fertig = ass.finish(path)
    protokoll.append(f"Fertig: {fertig.name}, {model.language_label(fertig.language)}, "
                     f"{model.theme_label(fertig.theme)}, {fertig.browser}, "
                     f"Quest {'an' if fertig.quest_enabled else 'aus'}")
    return fertig, protokoll
