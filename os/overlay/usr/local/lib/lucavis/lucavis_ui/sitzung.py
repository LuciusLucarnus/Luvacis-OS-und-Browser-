"""GTK-Fenster der Sitzung. GTK wird erst in run() geladen.

Das Fenster zeigt die gemerkten Programme je Profil, bietet Merken,
Wiederherstellen und Vergessen an und erklaert den Unterschied zwischen einem
sauberen Abmelden und einem Absturz.
"""

from __future__ import annotations

import subprocess
import sys
import time

from lucavis_core import model, profil, sitzung


def titel() -> str:
    return f"Lucavis-Sitzung {model.SITZUNG_VERSION}"


def zeilen(z, name: str = "") -> list[str]:
    """Text fuer das Fenster. Reine Funktion, ohne GTK."""
    teile: list[str] = []
    for zeile in sitzung.liste(z, name or None):
        teile.append(zeile)
    if sitzung.angebot(z):
        teile.append("")
        teile.append(sitzung.angebot(z))
    return teile


def _melden(text: str) -> None:
    try:
        subprocess.Popen(
            ["notify-send", "Sitzung", text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return


def run(profil_name: str = "") -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-sitzung --liste, --merken, --wiederherstellen",
            file=sys.stderr,
        )
        return 2

    name = sitzung.profil_erlaubt(profil_name or profil.load().profile)
    zustand = sitzung.load()

    fenster = Gtk.Window(title=titel())
    fenster.set_default_size(560, 460)
    fenster.set_border_width(18)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    fenster.add(aussen)

    kopf = Gtk.Label()
    kopf.set_markup(f"<big><b>Sitzung {model.SITZUNG_VERSION}</b></big>")
    kopf.set_xalign(0)
    aussen.pack_start(kopf, False, False, 0)

    hinweis = Gtk.Label(label=model.SITZUNG_HINWEIS)
    hinweis.set_line_wrap(True)
    hinweis.set_xalign(0)
    aussen.pack_start(hinweis, False, False, 0)

    profil_zeile = Gtk.Label(label=f"Profil: {'Arbeitsplatz' if name == 'arbeit' else 'Feierabend'}")
    profil_zeile.set_xalign(0)
    aussen.pack_start(profil_zeile, False, False, 0)

    rahmen = Gtk.ScrolledWindow()
    rahmen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    text = Gtk.TextView()
    text.set_editable(False)
    text.set_monospace(True)
    text.set_cursor_visible(False)
    rahmen.add(text)
    aussen.pack_start(rahmen, True, True, 0)

    status = Gtk.Label(label="")
    status.set_xalign(0)
    status.set_line_wrap(True)
    aussen.pack_start(status, False, False, 0)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    aussen.pack_start(knoepfe, False, False, 0)

    def zeichnen(meldung: str = "") -> None:
        text.get_buffer().set_text("\n".join(zeilen(zustand, name)))
        if meldung:
            status.set_text(meldung)

    def speichern() -> None:
        try:
            sitzung.save(zustand)
        except OSError as fehler:
            status.set_text(f"Speichern gescheitert: {fehler}")

    def merken(_knopf) -> None:
        nonlocal zustand
        programme = sitzung.fenster_lesen()
        zustand, zeilen_text = sitzung.merken(zustand, programme, name, time.time())
        speichern()
        zeichnen(" ".join(zeilen_text))

    def wiederherstellen(_knopf) -> None:
        nonlocal zustand
        zustand, programme, merkmale = sitzung.wiederherstellen(
            zustand, name, time.time()
        )
        speichern()
        anzahl, fehler = sitzung.starten(programme)
        text_zeile = sitzung.hinweis(anzahl)
        _melden(text_zeile)
        zeichnen(" ".join([text_zeile, *merkmale, *fehler]))

    def vergessen(_knopf) -> None:
        nonlocal zustand
        zustand, meldung = sitzung.vergessen(zustand)
        speichern()
        zeichnen(meldung)

    for beschriftung, funktion in (
        ("Offene Fenster jetzt merken", merken),
        ("Letzte Sitzung wiederherstellen", wiederherstellen),
        ("Vergessen", vergessen),
    ):
        knopf = Gtk.Button(label=beschriftung)
        knopf.connect("clicked", funktion)
        knoepfe.pack_start(knopf, False, False, 0)

    schliessen = Gtk.Button(label="Schliessen")
    schliessen.connect("clicked", lambda _b: fenster.destroy())
    knoepfe.pack_end(schliessen, False, False, 0)

    zeichnen()
    fenster.show_all()
    Gtk.main()
    return 0
