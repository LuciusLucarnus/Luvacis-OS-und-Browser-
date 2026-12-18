"""GTK-Fenster der Schnell-Suche: schmal, mittig, nur Tastatur.

Die Logik steht in :mod:`lucavis_core.schnell` und
:mod:`lucavis_core.suche`. Hier ist nur das Fenster: ein Eingabefeld, darunter
die Treffer, unten eine Fusszeile. GTK wird erst in ``run()`` geladen.
"""

from __future__ import annotations

import sys

from lucavis_core import model, schnell as kern

FENSTER_BREITE = 640
FENSTER_HOEHE = 360
FUSSZEILE = "Pfeile waehlen   Enter startet   Esc schliesst"
PLATZHALTER = "Programme, Dateien, Einstellungen, 12*8 ..."


def titel() -> str:
    return f"Schnell-Suche {model.SCHNELL_VERSION}"


def run(startfrage: str | None = None, argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Die Schnell-Suche braucht GTK. Ohne Bildschirm: "
            "lucavis-schnell-suche --text \"ruhe\"",
            file=sys.stderr,
        )
        return 2

    fenster = Gtk.Window(title=titel())
    fenster.set_wmclass("lucavis-schnell-suche", "Lucavis")
    fenster.set_decorated(False)
    fenster.set_skip_taskbar_hint(True)
    fenster.set_skip_pager_hint(True)
    fenster.set_keep_above(True)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.set_default_size(FENSTER_BREITE, FENSTER_HOEHE)
    fenster.get_style_context().add_class("lucavis-schnell")

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for rand in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
        getattr(rahmen, rand)(14)
    fenster.add(rahmen)

    eingabe = Gtk.Entry()
    eingabe.set_placeholder_text(PLATZHALTER)
    eingabe.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search")
    eingabe.get_style_context().add_class("lucavis-schnell-feld")
    rahmen.pack_start(eingabe, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rahmen.pack_start(rollen, True, True, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.SINGLE)
    liste.set_activate_on_single_click(False)
    rollen.add(liste)

    fuss = Gtk.Label()
    fuss.set_xalign(0.0)
    fuss.get_style_context().add_class("dim-label")
    fuss.set_text(FUSSZEILE)
    rahmen.pack_start(fuss, False, False, 0)

    stand = {"treffer": (), "zeilen": []}

    def leeren() -> None:
        for kind in liste.get_children():
            liste.remove(kind)
        stand["zeilen"] = []
        stand["treffer"] = ()

    def zeile_bauen(treffer) -> object:
        reihe = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_margin_top(3)
        box.set_margin_bottom(3)
        box.set_margin_start(4)
        box.set_margin_end(4)
        titel_label = Gtk.Label()
        titel_label.set_markup(f"<b>{GLib.markup_escape_text(treffer.titel)}</b>")
        titel_label.set_xalign(0.0)
        titel_label.set_hexpand(True)
        box.pack_start(titel_label, True, True, 0)
        if treffer.untertitel:
            unten = Gtk.Label()
            unten.set_markup(f"<small>{GLib.markup_escape_text(treffer.untertitel[:48])}</small>")
            unten.set_xalign(1.0)
            box.pack_start(unten, False, False, 0)
        marke = Gtk.Label()
        marke.set_markup(f"<small>{GLib.markup_escape_text(treffer.gruppe)}</small>")
        marke.get_style_context().add_class("dim-label")
        box.pack_start(marke, False, False, 0)
        reihe.add(box)
        reihe.set_tooltip_text(treffer.begruendung)
        return reihe

    def suchen() -> None:
        ergebnis = kern.schnell_suche(eingabe.get_text())
        leeren()
        letzte = ""
        for treffer in ergebnis.treffer:
            if treffer.gruppe != letzte:
                kopf = Gtk.ListBoxRow()
                kopf.set_selectable(False)
                kopf.set_activatable(False)
                marke = Gtk.Label()
                marke.set_markup(f"<b>{GLib.markup_escape_text(treffer.gruppe)}</b>")
                marke.set_xalign(0.0)
                marke.set_margin_top(6)
                kopf.add(marke)
                liste.add(kopf)
                letzte = treffer.gruppe
            reihe = zeile_bauen(treffer)
            liste.add(reihe)
            stand["zeilen"].append((treffer, reihe))
        stand["treffer"] = ergebnis.treffer
        if ergebnis.treffer:
            fuss.set_text(ergebnis.hinweis or f"{len(ergebnis.treffer)} Treffer   {FUSSZEILE}")
        else:
            fuss.set_text(ergebnis.hinweis or FUSSZEILE)
        if stand["zeilen"]:
            liste.select_row(stand["zeilen"][0][1])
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
        liste.select_row(stand["zeilen"][nummer][1])

    def schliessen(_objekt=None) -> None:
        fenster.destroy()

    def starten(_objekt=None) -> None:
        nummer = markierte_nummer()
        if nummer < 0:
            fuss.set_text("Kein Treffer ausgewaehlt.")
            return
        treffer = stand["zeilen"][nummer][0]
        erfolg, meldung = kern.starte(treffer)
        if not erfolg:
            fuss.set_text(meldung)
            return
        fenster.destroy()

    def taste(_widget, ereignis) -> bool:
        name = Gdk.keyval_name(ereignis.keyval) or ""
        aktion = kern.taste_aktion(name)
        if aktion == "schliessen":
            schliessen()
            return True
        if aktion == "weiter":
            waehlen(markierte_nummer() + 1)
            return True
        if aktion == "zurueck":
            waehlen(markierte_nummer() - 1)
            return True
        if aktion == "starten":
            starten()
            return True
        return False

    eingabe.connect("changed", lambda _e: suchen())
    eingabe.connect("key-press-event", taste)
    liste.connect("key-press-event", taste)
    liste.connect("row-activated", lambda _l, _r: starten())
    fenster.connect("key-press-event", taste)
    fenster.connect("destroy", lambda _f: Gtk.main_quit())

    if argv and "--rechnen" in argv:
        stelle = argv.index("--rechnen")
        if stelle + 1 < len(argv):
            eingabe.set_text(argv[stelle + 1])
            suchen()
    if startfrage:
        eingabe.set_text(startfrage)
    suchen()
    fenster.show_all()
    eingabe.grab_focus()
    Gtk.main()
    return 0
