"""GTK-Fenster der Lucavis-Suche. GTK wird erst in run() geladen.

Die Logik steht in lucavis_core.suche: Bewertung, Grenze, Auswahl. Hier ist nur
das Fenster: ein Feld, darunter die Treffer in Gruppen, Pfeile, Enter, Escape.
"""

from __future__ import annotations

import sys

from lucavis_core import model, suche as kern


def run(startfrage: str | None = None, argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Die Suche braucht GTK. Ohne Bildschirm: lucavis-suche --text \"ruhe\"",
            file=sys.stderr,
        )
        return 2

    fenster = Gtk.Window(title="Lucavis-Suche")
    fenster.set_wmclass("lucavis-suche", "Lucavis")
    fenster.set_default_size(720, 620)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.set_keep_above(True)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    rahmen.set_margin_top(18)
    rahmen.set_margin_bottom(14)
    rahmen.set_margin_start(18)
    rahmen.set_margin_end(18)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup(f"<big>Lucavis-Suche {model.SUCHE_VERSION}</big>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    eingabe = Gtk.Entry()
    eingabe.set_placeholder_text("Programme, Aufgaben, Dateien, Aktionen ...")
    eingabe.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search")
    rahmen.pack_start(eingabe, False, False, 0)

    breite = Gtk.Label()
    breite.get_style_context().add_class("lucavis-klein")
    breite.set_xalign(0.0)
    breite.set_line_wrap(True)
    breite.set_text("Pfeile waehlen, Enter startet, Escape schliesst.")
    rahmen.pack_start(breite, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rahmen.pack_start(rollen, True, True, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.SINGLE)
    liste.set_activate_on_single_click(False)
    rollen.add(liste)

    hinweis = Gtk.Label()
    hinweis.set_xalign(0.0)
    hinweis.set_line_wrap(True)
    rahmen.pack_start(hinweis, False, False, 0)

    stand = {"treffer": (), "zeilen": [], "fertig": False}

    def leeren() -> None:
        for kind in liste.get_children():
            liste.remove(kind)
        stand["zeilen"] = []
        stand["treffer"] = ()

    def zeile_bauen(treffer: kern.Treffer):
        reihe = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_top(4)
        box.set_margin_bottom(4)
        box.set_margin_start(6)
        box.set_margin_end(6)
        titel = Gtk.Label()
        titel.set_markup(f"<b>{GLib.markup_escape_text(treffer.titel)}</b>")
        titel.set_xalign(0.0)
        titel.set_hexpand(True)
        box.pack_start(titel, True, True, 0)
        if treffer.untertitel:
            unten = Gtk.Label()
            unten.set_markup(
                f"<small>{GLib.markup_escape_text(treffer.untertitel)}</small>"
            )
            unten.set_xalign(1.0)
            box.pack_start(unten, False, False, 0)
        marke = Gtk.Label()
        marke.set_markup(f"<small>{GLib.markup_escape_text(treffer.gruppe)}</small>")
        marke.get_style_context().add_class("dim-label")
        box.pack_start(marke, False, False, 0)
        reihe.add(box)
        reihe.set_tooltip_text(treffer.begruendung)
        return reihe

    def kopfzeile(text: str):
        reihe = Gtk.ListBoxRow()
        reihe.set_selectable(False)
        reihe.set_activatable(False)
        marke = Gtk.Label()
        marke.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
        marke.set_xalign(0.0)
        marke.set_margin_top(8)
        marke.set_margin_start(6)
        reihe.add(marke)
        return reihe

    def suchen() -> None:
        ergebnis = kern.suche(eingabe.get_text())
        leeren()
        letzte = ""
        for treffer in ergebnis.treffer:
            if treffer.gruppe != letzte:
                liste.add(kopfzeile(treffer.gruppe))
                letzte = treffer.gruppe
            reihe = zeile_bauen(treffer)
            liste.add(reihe)
            stand["zeilen"].append((treffer, reihe))
        stand["treffer"] = ergebnis.treffer
        hinweis.set_text(ergebnis.hinweis or f"{len(ergebnis.treffer)} Treffer")
        if stand["zeilen"]:
            erste = stand["zeilen"][0][1]
            liste.select_row(erste)
        liste.show_all()

    def markierte_nummer() -> int:
        reihe = liste.get_selected_row()
        for nummer, (_treffer, kandidat) in enumerate(stand["zeilen"]):
            if kandidat is reihe:
                return nummer
        return -1

    def waehlen(nummer: int) -> None:
        if not stand["zeilen"]:
            return
        nummer = max(0, min(nummer, len(stand["zeilen"]) - 1))
        reihe = stand["zeilen"][nummer][1]
        liste.select_row(reihe)

    def starten(_objekt=None) -> None:
        nummer = markierte_nummer()
        if nummer < 0:
            hinweis.set_text("Kein Treffer ausgewaehlt.")
            return
        treffer = stand["zeilen"][nummer][0]
        erfolg, meldung = kern.starte(treffer)
        if not erfolg:
            hinweis.set_text(meldung)
            return
        fenster.destroy()

    def taste(_widget, ereignis) -> bool:
        name = Gdk.keyval_name(ereignis.keyval) or ""
        if name == "Escape":
            fenster.destroy()
            return True
        if name in ("Down", "KP_Down"):
            waehlen(markierte_nummer() + 1)
            return True
        if name in ("Up", "KP_Up"):
            waehlen(markierte_nummer() - 1)
            return True
        if name in ("Return", "KP_Enter", "ISO_Enter"):
            starten()
            return True
        return False

    eingabe.connect("changed", lambda _e: suchen())
    eingabe.connect("key-press-event", taste)
    liste.connect("key-press-event", taste)
    liste.connect("row-activated", lambda _l, _r: starten())
    fenster.connect("key-press-event", taste)
    fenster.connect("destroy", lambda _f: Gtk.main_quit())

    if startfrage:
        eingabe.set_text(startfrage)
    suchen()
    fenster.show_all()
    eingabe.grab_focus()
    Gtk.main()
    return 0
