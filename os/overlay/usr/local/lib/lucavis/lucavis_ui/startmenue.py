"""GTK-Fenster des Lucavis-Startmenues (Runde 29). GTK wird erst in run() geladen.

Oben die Suche, darunter angeheftete Programme und die alphabetische Liste
aller installierten Programme. Unten eine kurze Leiste mit Einstellungen,
Profil, Aktualisieren und Sperren. Kein Konto, keine Werbung, keine Tipps.
"""

from __future__ import annotations

import sys
from pathlib import Path

from lucavis_core import startmenue as kern


def run(ordner: list[Path] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk, Pango
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-startmenue --liste",
            file=sys.stderr,
        )
        return 2

    fenster = Gtk.Window(title="Start")
    fenster.set_wmclass("lucavis-startmenue", "Lucavis")
    fenster.set_default_size(560, 680)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.set_keep_above(True)
    fenster.get_style_context().add_class("startmenue")
    try:
        fenster.set_icon_from_icon_name("lucavis-start")
    except Exception:  # noqa: BLE001 - fehlendes Icon darf nicht stoppen
        pass

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    aussen.set_margin_top(14)
    aussen.set_margin_bottom(0)
    aussen.set_margin_start(14)
    aussen.set_margin_end(14)
    fenster.add(aussen)

    suchfeld = Gtk.Entry()
    suchfeld.set_placeholder_text("Programme suchen")
    suchfeld.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "lucavis-suche")
    aussen.pack_start(suchfeld, False, False, 0)

    angeheftet_titel = Gtk.Label(label="Angeheftet")
    angeheftet_titel.set_xalign(0.0)
    angeheftet_titel.get_style_context().add_class("startmenue-titel")
    aussen.pack_start(angeheftet_titel, False, False, 0)

    angeheftet_raster = Gtk.Grid()
    angeheftet_raster.set_column_spacing(8)
    angeheftet_raster.set_row_spacing(8)
    angeheftet_raster.set_halign(Gtk.Align.START)
    aussen.pack_start(angeheftet_raster, False, False, 0)

    liste_titel = Gtk.Label(label="Alle Programme")
    liste_titel.set_xalign(0.0)
    liste_titel.get_style_context().add_class("startmenue-titel")
    aussen.pack_start(liste_titel, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    aussen.pack_start(rollen, True, True, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.SINGLE)
    liste.set_activate_on_single_click(True)
    rollen.add(liste)

    hinweis = Gtk.Label()
    hinweis.set_xalign(0.0)
    hinweis.get_style_context().add_class("dim-label")
    aussen.pack_start(hinweis, False, False, 0)

    leiste = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    leiste.get_style_context().add_class("startmenue-leiste")
    leiste.set_margin_start(-14)
    leiste.set_margin_end(-14)
    leiste.set_margin_bottom(-0)
    leiste.set_margin_top(4)
    aussen.pack_start(leiste, False, False, 0)

    stand = {"zeilen": [], "fertig": False}

    def bild(icon: str, groesse: int):
        bilder = Gtk.Image.new_from_icon_name(icon or "lucavis-dateien", Gtk.IconSize.DIALOG)
        try:
            bilder.set_pixel_size(groesse)
        except Exception:  # noqa: BLE001
            pass
        return bilder

    def schliessen_und_starten(programm: kern.Programm) -> None:
        erfolg, meldung = kern.starten(programm)
        if erfolg:
            fenster.destroy()
        else:
            hinweis.set_text(meldung)

    def id_starten(kennung: str) -> None:
        alle = kern.sammeln(ordner)
        if kennung in alle:
            schliessen_und_starten(alle[kennung])
        else:
            erfolg, meldung = kern.befehl_starten(["lucavis-profil", "--toggle"])
            if erfolg:
                fenster.destroy()
            else:
                hinweis.set_text(meldung)

    def sperren() -> None:
        erfolg, meldung = kern.befehl_starten(["xflock4"])
        if erfolg:
            fenster.destroy()
        else:
            hinweis.set_text("Sperren nicht verfuegbar.")

    # Angeheftete Programme als grosse Knopfe.
    for nummer, programm in enumerate(kern.angeheftet(ordner)):
        knopf = Gtk.Button()
        knopf.set_relief(Gtk.ReliefStyle.NONE)
        innen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        innen.pack_start(bild(programm.icon, 48), False, False, 0)
        name = Gtk.Label(label=programm.name)
        name.set_line_wrap(True)
        name.set_max_width_chars(11)
        name.set_justify(Gtk.Justification.CENTER)
        innen.pack_start(name, False, False, 0)
        knopf.add(innen)
        knopf.set_tooltip_text(programm.comment or programm.name)
        knopf.connect("clicked", lambda _k, p=programm: schliessen_und_starten(p))
        angeheftet_raster.attach(knopf, nummer % 5, nummer // 5, 1, 1)

    # Leiste unten: Einstellungen, Profil, Aktualisieren, Sperren.
    for kennung, titel in kern.LEISTE:
        knopf = Gtk.Button()
        knopf.set_relief(Gtk.ReliefStyle.NONE)
        innen = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        alle = kern.sammeln(ordner)
        icon = alle[kennung].icon if kennung in alle else "lucavis-einstellungen"
        innen.pack_start(bild(icon, 18), False, False, 0)
        innen.pack_start(Gtk.Label(label=titel), False, False, 0)
        knopf.add(innen)
        knopf.connect("clicked", lambda _k, k=kennung: id_starten(k))
        leiste.pack_start(knopf, True, True, 0)
    sperr_knopf = Gtk.Button()
    sperr_knopf.set_relief(Gtk.ReliefStyle.NONE)
    sperr_innen = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
    sperr_innen.pack_start(bild("lucavis-sperren", 18), False, False, 0)
    sperr_innen.pack_start(Gtk.Label(label="Sperren"), False, False, 0)
    sperr_knopf.add(sperr_innen)
    sperr_knopf.connect("clicked", lambda _k: sperren())
    leiste.pack_start(sperr_knopf, True, True, 0)

    def leeren() -> None:
        for kind in liste.get_children():
            liste.remove(kind)
        stand["zeilen"] = []

    def zeile_bauen(programm: kern.Programm):
        reihe = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_top(5)
        box.set_margin_bottom(5)
        box.set_margin_start(6)
        box.set_margin_end(6)
        box.pack_start(bild(programm.icon, 24), False, False, 0)
        texte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        titel = Gtk.Label(label=programm.name)
        titel.set_xalign(0.0)
        texte.pack_start(titel, False, False, 0)
        if programm.comment:
            unten = Gtk.Label(label=programm.comment)
            unten.set_xalign(0.0)
            unten.set_ellipsize(Pango.EllipsizeMode.END)
            unten.get_style_context().add_class("dim-label")
            texte.pack_start(unten, False, False, 0)
        box.pack_start(texte, True, True, 0)
        reihe.add(box)
        return reihe

    def aktualisieren(*_args) -> None:
        frage = suchfeld.get_text()
        treffer = kern.suchen(ordner, frage)
        leeren()
        gesucht = bool(frage.strip())
        angeheftet_titel.set_visible(not gesucht)
        angeheftet_raster.set_visible(not gesucht)
        liste_titel.set_text("Treffer" if gesucht else "Alle Programme")
        for programm in treffer:
            reihe = zeile_bauen(programm)
            liste.add(reihe)
            stand["zeilen"].append((programm, reihe))
        if not treffer:
            hinweis.set_text("Kein Programm gefunden.")
        elif gesucht:
            hinweis.set_text(f"{len(treffer)} Treffer. Enter startet den ersten.")
        else:
            hinweis.set_text("Tippen filtert. Escape schliesst.")
        liste.show_all()
        if stand["zeilen"]:
            liste.select_row(stand["zeilen"][0][1])

    def zeile_aktiv(_liste, reihe) -> None:
        for programm, kandidat in stand["zeilen"]:
            if kandidat is reihe:
                schliessen_und_starten(programm)
                return

    def taste(_widget, ereignis) -> bool:
        name = Gdk.keyval_name(ereignis.keyval) or ""
        if name == "Escape":
            fenster.destroy()
            return True
        if name in ("Return", "KP_Enter"):
            reihe = liste.get_selected_row()
            if reihe is not None:
                zeile_aktiv(liste, reihe)
            return True
        if name in ("Down", "KP_Down"):
            reihe = liste.get_selected_row()
            if reihe is not None:
                naechste = reihe.get_next_sibling()
                if naechste is not None:
                    liste.select_row(naechste)
            return True
        if name in ("Up", "KP_Up"):
            reihe = liste.get_selected_row()
            if reihe is not None:
                vorige = reihe.get_previous_sibling()
                if vorige is not None:
                    liste.select_row(vorige)
            return True
        return False

    suchfeld.connect("changed", aktualisieren)
    liste.connect("row-activated", zeile_aktiv)
    fenster.connect("key-press-event", taste)
    fenster.connect("destroy", Gtk.main_quit)
    aktualisieren()
    fenster.show_all()
    suchfeld.grab_focus()
    Gtk.main()
    return 0
