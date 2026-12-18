"""GTK-Fenster des Lucavis-Pruefberichts. GTK wird erst in run() geladen."""

from __future__ import annotations

import sys

from lucavis_core import model, pruefbericht

FARBEN: dict[str, str] = {
    pruefbericht.GRUEN: "#2e7d32",
    pruefbericht.GELB: "#b26a00",
    pruefbericht.ROT: "#c62828",
}


def _punkt_markup(punkt: pruefbericht.Punkt) -> str:
    farbe = FARBEN.get(punkt.status, "#555555")
    return f"<span foreground='{farbe}' weight='bold'>&#9679;</span>"


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Der Pruefbericht braucht GTK. Ohne Bildschirm: lucavis-pruefbericht --text",
            file=sys.stderr,
        )
        return 2

    halter = {"b": pruefbericht.pruefen()}

    fenster = Gtk.Window(title=f"Pruefbericht {model.PRUEFBERICHT_VERSION}")
    fenster.set_wmclass("lucavis-pruefbericht", "Lucavis")
    fenster.set_default_size(860, 640)
    fenster.set_position(Gtk.WindowPosition.CENTER)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    rahmen.set_margin_top(22)
    rahmen.set_margin_bottom(18)
    rahmen.set_margin_start(24)
    rahmen.set_margin_end(24)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<big>Lucavis-Pruefbericht</big>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    zusammenfassung = Gtk.Label()
    zusammenfassung.set_xalign(0.0)
    rahmen.pack_start(zusammenfassung, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rahmen.pack_start(rollen, True, True, 0)

    gitter = Gtk.Grid()
    gitter.set_row_spacing(12)
    gitter.set_column_spacing(12)
    gitter.set_margin_end(8)
    rollen.add(gitter)

    status = Gtk.Label()
    status.set_xalign(0.0)
    status.set_line_wrap(True)
    rahmen.pack_start(status, False, False, 0)

    knopfreihe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    neu = Gtk.Button(label="Neu pruefen")
    speichern = Gtk.Button(label="Bericht speichern")
    schliessen = Gtk.Button(label="Schliessen")
    autostart = Gtk.CheckButton(label="Beim Anmelden pruefen")
    knopfreihe.pack_start(neu, False, False, 0)
    knopfreihe.pack_start(speichern, False, False, 0)
    knopfreihe.pack_start(autostart, False, False, 0)
    knopfreihe.pack_end(schliessen, False, False, 0)
    rahmen.pack_start(knopfreihe, False, False, 0)

    still = {"an": False}

    def anzeigen() -> None:
        bericht = halter["b"]
        assert isinstance(bericht, pruefbericht.Bericht)
        for kind in gitter.get_children():
            gitter.remove(kind)
        for nummer, punkt in enumerate(bericht.punkte):
            ampel = Gtk.Label()
            ampel.set_markup(_punkt_markup(punkt))
            ampel.set_valign(Gtk.Align.START)
            titel = Gtk.Label()
            titel.set_markup(f"<b>{punkt.titel}</b>")
            titel.set_xalign(0.0)
            text = Gtk.Label(label=punkt.text)
            text.set_xalign(0.0)
            text.set_line_wrap(True)
            text.set_max_width_chars(70)
            gitter.attach(ampel, 0, nummer, 1, 1)
            gitter.attach(titel, 1, nummer, 1, 1)
            gitter.attach(text, 2, nummer, 1, 1)
        zusammenfassung.set_text(bericht.zusammenfassung())
        still["an"] = True
        autostart.set_active(pruefbericht.autostart_an())
        still["an"] = False
        gitter.show_all()

    def neu_geklickt(_knopf) -> None:
        halter["b"] = pruefbericht.pruefen()
        anzeigen()
        status.set_text("Neu geprueft.")

    def speichern_geklickt(_knopf) -> None:
        bericht = halter["b"]
        assert isinstance(bericht, pruefbericht.Bericht)
        try:
            pfad = pruefbericht.speichern(bericht)
        except OSError as fehler:
            status.set_text(f"Speichern fehlgeschlagen: {fehler}")
            return
        status.set_text(f"Gespeichert: {pfad}")

    def autostart_geschaltet(knopf) -> None:
        if still["an"]:
            return
        pruefbericht.set_autostart(bool(knopf.get_active()))
        status.set_text(
            "Der Pruefbericht laeuft beim Anmelden."
            if knopf.get_active()
            else "Der Pruefbericht laeuft beim Anmelden nicht."
        )

    neu.connect("clicked", neu_geklickt)
    speichern.connect("clicked", speichern_geklickt)
    schliessen.connect("clicked", lambda _knopf: fenster.destroy())
    autostart.connect("toggled", autostart_geschaltet)
    fenster.connect("destroy", lambda _fenster: Gtk.main_quit())
    fenster.connect("key-press-event", _escape)

    anzeigen()
    fenster.show_all()
    Gtk.main()
    return 0


def _escape(_fenster, ereignis) -> bool:
    """Escape schliesst das Fenster."""
    try:
        from gi.repository import Gdk

        if ereignis.keyval == Gdk.KEY_Escape:
            _fenster.destroy()
            return True
    except (ImportError, ValueError):
        return False
    return False
