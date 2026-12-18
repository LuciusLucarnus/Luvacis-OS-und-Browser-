"""GTK-Oberflaeche des Erststarts. GTK wird erst in run() geladen."""

from __future__ import annotations

import sys

from lucavis_core import config, erststart, model
from lucavis_ui import common


def run(argv: list[str] | None = None) -> int:
    """Startet den Assistenten. Gibt einen Exit-Code zurueck."""
    argumente = [arg for arg in (argv or []) if arg]

    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Der Erststart laeuft ohne Bildschirm: lucavis-erststart --non-interactive",
            file=sys.stderr,
        )
        return 2

    cfg = config.load()
    if cfg.first_run_done and "--force" not in argumente:
        print("Lucavis: Der Erststart ist schon erledigt. --force startet ihn neu.")
        return 0

    ass = erststart.Erststart(cfg)
    common.install_theme(Gtk, cfg.theme)

    fenster = Gtk.Window(title="Lucavis Erststart")
    fenster.set_default_size(640, 520)
    fenster.set_border_width(28)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    fenster.add(rahmen)

    marke = Gtk.Label()
    marke.set_markup("<b>Lucavis</b>  <small>Version " + model.LUCAVIS_VERSION + "</small>")
    marke.set_xalign(0.0)
    rahmen.pack_start(marke, False, False, 0)

    stapel = Gtk.Stack()
    stapel.set_hexpand(True)
    stapel.set_vexpand(True)
    rahmen.pack_start(stapel, True, True, 0)

    def seite(schluessel: str, ueberschrift: str, text: str, widget=None):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        titel = Gtk.Label()
        titel.set_markup("<big>" + ueberschrift + "</big>")
        titel.set_xalign(0.0)
        titel.set_line_wrap(True)
        box.pack_start(titel, False, False, 0)
        if text:
            erlaeuterung = Gtk.Label(label=text)
            erlaeuterung.set_xalign(0.0)
            erlaeuterung.set_line_wrap(True)
            box.pack_start(erlaeuterung, False, False, 0)
        if widget is not None:
            box.pack_start(widget, False, False, 0)
        stapel.add_named(box, schluessel)

    seite("willkommen", "Willkommen", "Lucavis einrichten: Name, Sprache, Aussehen, Browser und Quest.")

    name_eingabe = Gtk.Entry()
    name_eingabe.set_text("" if cfg.name == model.NAME_FALLBACK else cfg.name)
    name_eingabe.set_placeholder_text(model.NAME_FALLBACK)
    name_eingabe.set_activates_default(True)
    seite("name", "Wie heisst du?", "Der Name erscheint auf dem Anmeldebildschirm.", name_eingabe)

    sprache_combo = Gtk.ComboBoxText()
    for code, label in model.LANGUAGES:
        sprache_combo.append(code, label)
    sprache_combo.set_active_id(cfg.language)
    seite("sprache", "Sprache", "Sprache der Lucavis-Programme.", sprache_combo)

    theme_combo = Gtk.ComboBoxText()
    for eintrag in model.THEMES:
        theme_combo.append(eintrag.key, eintrag.label)
    theme_combo.set_active_id(cfg.theme)
    seite("theme", "Aussehen", "Themes fuer Fenster, Knoepfe und Symbole.", theme_combo)

    browser_combo = Gtk.ComboBoxText()
    for key, label in model.BROWSERS:
        browser_combo.append(key, label)
    browser_combo.set_active_id(cfg.browser)
    seite(
        "browser",
        "Standardbrowser",
        "Dieser Browser oeffnet http, https und HTML-Dateien. Ohne den neuen Browser bleibt Firefox der Platzhalter.",
        browser_combo,
    )

    quest_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    quest_schalter = Gtk.Switch()
    quest_schalter.set_active(cfg.quest_enabled)
    quest_label = Gtk.Label(label="Quest anzeigen")
    quest_box.pack_start(quest_label, False, False, 0)
    quest_box.pack_start(quest_schalter, False, False, 0)
    seite("quest", "Quest", model.QUEST_LOGIN_HINT, quest_box)

    fertig_anzeige = Gtk.Label()
    fertig_anzeige.set_xalign(0.0)
    fertig_anzeige.set_line_wrap(True)
    seite("fertig", "Fertig", "", fertig_anzeige)

    meldung = Gtk.Label()
    meldung.set_xalign(0.0)
    meldung.set_line_wrap(True)
    rahmen.pack_start(meldung, False, False, 0)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    zurueck_button = Gtk.Button(label="Zurueck")
    weiter_button = Gtk.Button(label="Weiter")
    knoepfe.pack_end(weiter_button, False, False, 0)
    knoepfe.pack_end(zurueck_button, False, False, 0)
    rahmen.pack_start(knoepfe, False, False, 0)

    def anzeigen() -> None:
        stapel.set_visible_child_name(ass.step)
        zurueck_button.set_sensitive(not ass.is_first)
        weiter_button.set_label("Fertig" if ass.is_last else "Weiter")
        if ass.step == "fertig":
            fertig_anzeige.set_text("\n".join(f"{key}: {wert}" for key, wert in ass.summary().items()))

    def aktueller_wert():
        if ass.step == "name":
            return name_eingabe.get_text()
        if ass.step == "sprache":
            return sprache_combo.get_active_id()
        if ass.step == "theme":
            return theme_combo.get_active_id()
        if ass.step == "browser":
            return browser_combo.get_active_id()
        if ass.step == "quest":
            return quest_schalter.get_active()
        return None

    def weiter_geklickt(_button) -> None:
        if ass.step in erststart.VALUE_STEPS:
            antwort = ass.set_value(ass.step, aktueller_wert())
            meldung.set_text(antwort.meldung)
            if antwort.ok and ass.step == "theme":
                common.install_theme(Gtk, str(antwort.wert))
        if ass.is_last:
            fertig = ass.finish()
            common.apply_and_install(Gtk, fertig)
            fenster.destroy()
            return
        ass.next()
        anzeigen()

    def zurueck_geklickt(_button) -> None:
        meldung.set_text("")
        if ass.back():
            anzeigen()

    weiter_button.connect("clicked", weiter_geklickt)
    zurueck_button.connect("clicked", zurueck_geklickt)
    fenster.set_default(weiter_button)

    anzeigen()
    fenster.show_all()
    Gtk.main()
    return 0
