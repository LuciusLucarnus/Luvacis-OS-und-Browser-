"""GTK-Oberflaeche der Lucavis-Einstellungen. GTK wird erst in run() geladen."""

from __future__ import annotations

import shutil
import subprocess
import sys
import time

from lucavis_core import config, effects, einstellungen, model
from lucavis_core import profil as profil_modul
from lucavis_core import zettel as zettel_modul
from lucavis_ui import common

LAUNCHER = "/usr/local/bin/lucavis-erststart"


def _erststart_starten() -> str:
    """Startet den Erststart neu. Gibt einen Hinweis zurueck, wenn das scheitert."""
    ziel = shutil.which("lucavis-erststart") or LAUNCHER
    try:
        if ziel and shutil.which("lucavis-erststart"):
            subprocess.Popen([ziel, "--force"])
            return "Erststart gestartet."
        subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import sys; sys.path.insert(0, '/usr/local/lib/lucavis'); "
                "from lucavis_cli.erststart import main; sys.exit(main(['--force']))",
            ]
        )
        return "Erststart gestartet."
    except OSError as fehler:
        return f"Erststart konnte nicht starten: {fehler}"


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Die Einstellungen brauchen GTK. Der Erststart laeuft auch ohne Bildschirm.",
            file=sys.stderr,
        )
        return 2

    cfg = config.load()
    common.install_theme(Gtk, cfg.theme)

    fenster = Gtk.Window(title=f"Lucavis-Einstellungen {model.APP_VERSION}")
    fenster.set_default_size(560, 480)
    fenster.set_border_width(24)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<b>Lucavis-Einstellungen</b>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    gitter = Gtk.Grid()
    gitter.set_row_spacing(12)
    gitter.set_column_spacing(16)
    rahmen.pack_start(gitter, False, False, 0)

    theme_combo = Gtk.ComboBoxText()
    for eintrag in model.THEMES:
        theme_combo.append(eintrag.key, eintrag.label)
    theme_combo.set_active_id(cfg.theme)

    browser_combo = Gtk.ComboBoxText()
    for key, label in model.BROWSERS:
        browser_combo.append(key, label)
    browser_combo.set_active_id(cfg.browser)

    quest_schalter = Gtk.Switch()
    quest_schalter.set_active(cfg.quest_enabled)

    quest_url = Gtk.Entry()
    quest_url.set_text(cfg.quest_url)
    quest_url.set_width_chars(36)
    quest_url.set_placeholder_text(model.QUEST_URL_DEFAULT)

    profil_zustand = {"z": profil_modul.load()}
    arbeit_radio = Gtk.RadioButton.new_with_label_from_widget(None, "Arbeitsplatz")
    feierabend_radio = Gtk.RadioButton.new_with_label_from_widget(arbeit_radio, "Feierabend")
    if profil_zustand["z"].profile == "arbeit":
        arbeit_radio.set_active(True)
    else:
        feierabend_radio.set_active(True)
    profil_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    profil_box.pack_start(arbeit_radio, False, False, 0)
    profil_box.pack_start(feierabend_radio, False, False, 0)

    zettel_schalter = Gtk.Switch()
    zettel_schalter.set_active(zettel_modul.autostart_an())

    zeilen = [
        ("Aussehen", theme_combo),
        ("Standardbrowser", browser_combo),
        ("Quest", quest_schalter),
        ("Quest-Adresse", quest_url),
        ("Notizzettel beim Anmelden", zettel_schalter),
        ("Profil", profil_box),
    ]
    for nummer, (bezeichnung, widget) in enumerate(zeilen):
        label = Gtk.Label(label=bezeichnung)
        label.set_xalign(0.0)
        gitter.attach(label, 0, nummer, 1, 1)
        gitter.attach(widget, 1, nummer, 1, 1)

    quest_hinweis = Gtk.Label(label=model.QUEST_LOGIN_HINT)
    quest_hinweis.set_xalign(0.0)
    quest_hinweis.set_line_wrap(True)
    rahmen.pack_start(quest_hinweis, False, False, 0)

    version = Gtk.Label(
        label="\n".join(
            einstellungen.version_info(cfg, profil_zustand["z"].profile)
        )
    )
    version.set_xalign(0.0)
    version.set_selectable(True)
    rahmen.pack_start(version, False, False, 0)

    status = Gtk.Label()
    status.set_xalign(0.0)
    status.set_line_wrap(True)
    rahmen.pack_start(status, False, False, 0)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    uebernehmen = Gtk.Button(label="Uebernehmen")
    erststart_button = Gtk.Button(label="Erststart erneut starten")
    schliessen = Gtk.Button(label="Schliessen")
    knoepfe.pack_end(schliessen, False, False, 0)
    knoepfe.pack_end(erststart_button, False, False, 0)
    knoepfe.pack_end(uebernehmen, False, False, 0)
    rahmen.pack_start(knoepfe, False, False, 0)

    zustand = {"cfg": cfg}
    still = {"an": False}

    def uebernehmen_geklickt(_button) -> None:
        alt = zustand["cfg"]
        neu = alt
        meldungen: list[str] = []
        schritte = (
            (einstellungen.set_theme, theme_combo.get_active_id()),
            (einstellungen.set_browser, browser_combo.get_active_id()),
            (einstellungen.set_quest, quest_schalter.get_active()),
            (einstellungen.set_quest_url, quest_url.get_text()),
        )
        for funktion, wert in schritte:
            ergebnis = funktion(neu, wert)
            neu = ergebnis.config
            if ergebnis.meldung:
                meldungen.append(ergebnis.meldung)
        common.apply_and_install(Gtk, neu, alt, profil_zustand["z"].profile)
        zustand["cfg"] = neu
        quest_url.set_text(neu.quest_url)
        version.set_text(
            "\n".join(einstellungen.version_info(neu, profil_zustand["z"].profile))
        )
        status.set_text("\n".join(meldungen))

    def profil_gewaehlt(_knopf) -> None:
        if still["an"]:
            return
        alt = profil_zustand["z"]
        wert = "arbeit" if arbeit_radio.get_active() else "feierabend"
        neu, meldung = profil_modul.set_profile(alt, wert, time.time())
        profil_zustand["z"] = neu
        profil_modul.save(neu)
        if neu.profile != alt.profile:
            effects.apply(
                profil_modul.effects_for(neu, zustand["cfg"]), config.home_dir()
            )
        version.set_text(
            "\n".join(einstellungen.version_info(zustand["cfg"], neu.profile))
        )
        status.set_text(meldung)

    def zettel_geschaltet(knopf) -> None:
        zettel_modul.set_autostart(bool(knopf.get_active()))
        status.set_text(
            "Notizzettel starten beim Anmelden."
            if knopf.get_active()
            else "Notizzettel starten beim Anmelden nicht."
        )

    def erststart_geklickt(_button) -> None:
        alt = zustand["cfg"]
        ergebnis = einstellungen.reset_first_run(alt)
        effects.apply(ergebnis.effects, config.home_dir())
        zustand["cfg"] = ergebnis.config
        status.set_text(_erststart_starten())
        fenster.destroy()

    uebernehmen.connect("clicked", uebernehmen_geklickt)
    arbeit_radio.connect("toggled", profil_gewaehlt)
    feierabend_radio.connect("toggled", profil_gewaehlt)
    erststart_button.connect("clicked", erststart_geklickt)
    zettel_schalter.connect("notify::active", zettel_geschaltet)
    schliessen.connect("clicked", lambda _button: fenster.destroy())
    fenster.set_default(uebernehmen)

    fenster.show_all()
    Gtk.main()
    return 0
