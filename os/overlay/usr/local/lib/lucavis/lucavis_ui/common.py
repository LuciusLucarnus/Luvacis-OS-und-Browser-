"""Gemeinsame GTK-Helfer. Dieses Modul importiert GTK nicht selbst."""

from __future__ import annotations

from pathlib import Path

from lucavis_core import config, effects, model

APP_ID_ERSTSTART = "de.lucavis.erststart"
APP_ID_EINSTELLUNGEN = "de.lucavis.einstellungen"


def install_theme(Gtk, theme_key: str) -> None:
    """Theme auf die laufende Sitzung anwenden, ohne Neuanmeldung."""
    einstellungen = Gtk.Settings.get_default()
    if einstellungen is None:
        return
    thema = model.theme(theme_key)
    try:
        einstellungen.set_property("gtk-theme-name", thema.gtk_theme)
        einstellungen.set_property("gtk-icon-theme-name", thema.icon_theme)
        einstellungen.set_property("gtk-application-prefer-dark-theme", thema.variant == "dark")
    except (TypeError, AttributeError):
        return


def apply_and_install(Gtk, cfg, old_cfg=None, profil: str = model.PROFILE_DEFAULT) -> list[str]:
    """Aenderungen schreiben und sofort anzeigen. Gibt das Protokoll zurueck."""
    if old_cfg is None:
        aenderungen = effects.full_effects(cfg, profil)
    else:
        aenderungen = effects.changes_between(old_cfg, cfg, profil)
    protokoll = effects.apply(aenderungen, config.home_dir())
    install_theme(Gtk, cfg.theme)
    return protokoll


def load_css(Gtk, Gdk, path: str | Path) -> None:
    """Kleine Zusatz-CSS-Datei laden, wenn sie da ist. Fehler sind nicht toedlich."""
    datei = Path(path)
    if not datei.is_file():
        return
    anbieter = Gtk.CssProvider()
    try:
        anbieter.load_from_path(str(datei))
        bildschirm = Gdk.Screen.get_default()
        if bildschirm is not None:
            Gtk.StyleContext.add_provider_for_screen(
                bildschirm, anbieter, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
    except Exception:  # noqa: BLE001 - falsches CSS darf den Start nicht stoppen
        return
