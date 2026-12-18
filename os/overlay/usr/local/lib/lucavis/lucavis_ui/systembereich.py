"""GTK-Fenster des Systembereichs (Runde 29). GTK wird erst in run() geladen."""

from __future__ import annotations

import sys

from lucavis_core import systembereich as kern

TITEL = {
    "wlan": "WLAN",
    "lautstaerke": "Lautstärke",
    "benachrichtigungen": "Benachrichtigungen",
}


def run(modus: str) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-systembereich wlan --text",
            file=sys.stderr,
        )
        return 2
    if modus not in TITEL:
        print(f"FEHLER: Unbekannter Bereich: {modus}", file=sys.stderr)
        return 2

    fenster = Gtk.Window(title=TITEL[modus])
    fenster.set_wmclass("lucavis-systembereich", "Lucavis")
    fenster.set_default_size(380, 170)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.set_keep_above(True)
    try:
        fenster.set_icon_from_icon_name(f"lucavis-{modus}")
    except Exception:  # noqa: BLE001
        pass

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    rahmen.set_margin_top(16)
    rahmen.set_margin_bottom(14)
    rahmen.set_margin_start(16)
    rahmen.set_margin_end(16)
    fenster.add(rahmen)

    haupt = Gtk.Label()
    haupt.set_xalign(0.0)
    haupt.set_line_wrap(True)
    rahmen.pack_start(haupt, False, False, 0)

    meldung = Gtk.Label()
    meldung.set_xalign(0.0)
    meldung.get_style_context().add_class("dim-label")
    rahmen.pack_start(meldung, False, False, 0)

    def schliessen(*_args) -> None:
        fenster.destroy()

    if modus == "wlan":
        def laden() -> None:
            haupt.set_text(kern.wlan_status())

        laden()
        knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        neu = Gtk.Button(label="Aktualisieren")
        neu.connect("clicked", lambda _k: laden())
        zu = Gtk.Button(label="Schliessen")
        zu.connect("clicked", schliessen)
        knoepfe.pack_start(neu, True, True, 0)
        knoepfe.pack_start(zu, True, True, 0)
        rahmen.pack_start(knoepfe, False, False, 0)

    elif modus == "lautstaerke":
        wert, mischer = kern.lautstaerke_lesen()
        if wert is None:
            haupt.set_text("Keine Lautstaerke-Steuerung gefunden.")
            zu = Gtk.Button(label="Schliessen")
            zu.connect("clicked", schliessen)
            rahmen.pack_start(zu, False, False, 0)
        else:
            haupt.set_text(f"Lautstärke: {wert} Prozent")
            regler = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
            regler.set_value(wert)
            regler.set_hexpand(True)

            def geaendert(skala) -> None:
                zahl = int(skala.get_value())
                erfolg, text = kern.lautstaerke_setzen(zahl)
                haupt.set_text(f"Lautstärke: {zahl} Prozent")
                meldung.set_text("" if erfolg else text)

            regler.connect("value-changed", geaendert)
            rahmen.pack_start(regler, False, False, 0)
            zu = Gtk.Button(label="Schliessen")
            zu.connect("clicked", schliessen)
            rahmen.pack_start(zu, False, False, 0)

    else:
        haupt.set_text("Benachrichtigungen still")
        schalter = Gtk.Switch()
        schalter.set_active(kern.dnd_lesen())
        schalter.set_halign(Gtk.Align.START)

        def umgeschaltet(knopf, _zustand) -> None:
            erfolg, text = kern.dnd_setzen(knopf.get_active())
            meldung.set_text(text if erfolg else text)

        schalter.connect("notify::active", umgeschaltet)
        rahmen.pack_start(schalter, False, False, 0)
        zu = Gtk.Button(label="Schliessen")
        zu.connect("clicked", schliessen)
        rahmen.pack_start(zu, False, False, 0)

    def taste(_widget, ereignis) -> bool:
        from gi.repository import Gdk

        if (Gdk.keyval_name(ereignis.keyval) or "") == "Escape":
            fenster.destroy()
            return True
        return False

    fenster.connect("key-press-event", taste)
    fenster.connect("destroy", Gtk.main_quit)
    fenster.show_all()
    Gtk.main()
    return 0
