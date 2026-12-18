"""Lucavis-Einstellungen: die Entscheidungen, ohne GTK."""

from __future__ import annotations

from dataclasses import dataclass

from . import effects, model, zettel
from .config import Config


@dataclass(frozen=True)
class Ergebnis:
    """Neue Konfiguration, Aenderungen und eine Meldung fuer den Bildschirm."""

    config: Config
    effects: list[effects.Effect]
    meldung: str = ""
    ok: bool = True


@dataclass(frozen=True)
class Schalter:
    """Ein Schalter ausserhalb der Konfiguration, zum Beispiel Autostart."""

    ok: bool
    an: bool
    meldung: str = ""


def set_theme(cfg: Config, raw: object) -> Ergebnis:
    key = model.normalize_theme(raw)
    if key is None:
        return Ergebnis(cfg, [], f"Theme '{raw}' ist unbekannt. Nichts geaendert.", ok=False)
    neu = cfg.with_(theme=key)
    if key == cfg.theme:
        return Ergebnis(neu, effects.changes_between(cfg, neu), f"{model.theme_label(key)} ist schon gesetzt.")
    return Ergebnis(neu, effects.changes_between(cfg, neu), f"Theme: {model.theme_label(key)}.")


def set_browser(cfg: Config, raw: object) -> Ergebnis:
    key = model.normalize_browser(raw)
    if key is None:
        return Ergebnis(cfg, [], f"Browser '{raw}' ist unbekannt. Nichts geaendert.", ok=False)
    neu = cfg.with_(browser=key)
    desktop = model.browser_desktop(key)
    if key == cfg.browser:
        return Ergebnis(neu, effects.changes_between(cfg, neu), f"{desktop} ist schon Standard.")
    return Ergebnis(neu, effects.changes_between(cfg, neu), f"Standardbrowser: {desktop}.")


def set_quest(cfg: Config, raw: object) -> Ergebnis:
    wert = model.normalize_bool(raw)
    if wert is None:
        return Ergebnis(cfg, [], f"Quest-Schalter '{raw}' ist unklar. Nichts geaendert.", ok=False)
    neu = cfg.with_(quest_enabled=wert)
    if wert == cfg.quest_enabled:
        return Ergebnis(neu, effects.changes_between(cfg, neu), "Quest ist schon so eingestellt.")
    meldung = "Quest ist an. Anmeldung in Quest ist noetig." if wert else "Quest ist aus. Der Menueeintrag ist ausgeblendet."
    return Ergebnis(neu, effects.changes_between(cfg, neu), meldung)


def set_quest_url(cfg: Config, raw: object) -> Ergebnis:
    url = model.normalize_url(raw)
    neu = cfg.with_(quest_url=url)
    if url == cfg.quest_url:
        return Ergebnis(neu, effects.changes_between(cfg, neu), "Die Quest-Adresse ist schon gesetzt.")
    return Ergebnis(neu, effects.changes_between(cfg, neu), f"Quest-Adresse: {url}")


def set_zettel_autostart(raw: object) -> Schalter:
    """Notizzettel beim Anmelden an oder aus. Aendert keine Konfiguration."""
    wert = model.normalize_bool(raw)
    if wert is None:
        return Schalter(
            ok=False, an=zettel.autostart_an(), meldung=f"Schalter '{raw}' ist unklar. Nichts geaendert."
        )
    try:
        zettel.set_autostart(wert)
    except OSError as fehler:
        return Schalter(ok=False, an=zettel.autostart_an(), meldung=f"Autostart nicht geschrieben: {fehler}")
    meldung = (
        "Notizzettel starten beim Anmelden."
        if wert
        else "Notizzettel starten beim Anmelden nicht."
    )
    return Schalter(ok=True, an=wert, meldung=meldung)


def reset_first_run(cfg: Config) -> Ergebnis:
    """Knopf 'Erststart erneut starten': Erststart wieder faellig machen."""
    neu = cfg.with_(first_run_done=False)
    return Ergebnis(neu, effects.changes_between(cfg, neu), "Erststart ist wieder faellig.")


def version_info(cfg: Config, profil: str | None = None) -> list[str]:
    """Was die Einstellungen als Version anzeigen."""
    zeilen = [
        model.version_line(),
        f"Benutzer: {cfg.name}",
        f"Sprache: {model.language_label(cfg.language)}",
        f"Theme: {model.theme_label(cfg.theme)}",
        f"Standardbrowser: {model.browser_desktop(cfg.browser)}",
        f"Quest: {'an' if cfg.quest_enabled else 'aus'} ({cfg.quest_url})",
        f"Notizzettel beim Anmelden: {'an' if zettel.autostart_an() else 'aus'}",
    ]
    if profil:
        zeilen.append(f"Profil: {model.PROFILE_LABELS.get(profil, profil)}")
    return zeilen
