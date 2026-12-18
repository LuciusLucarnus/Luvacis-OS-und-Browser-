"""GTK-Fenster des Bilderrahmens. GTK wird erst in run() geladen.

Bildschirmfuellend, schwarzer Grund, ein Foto mit langsamem Ueberblenden, Uhr
in einer Ecke. Jede Eingabe beendet den Rahmen sofort. Ohne Bilder bleibt das
Fenster ruhig und zeigt einen Hinweis.
"""

from __future__ import annotations

import sys
import time

from lucavis_core import bilderrahmen, model


def titel() -> str:
    return f"Lucavis-Bilderrahmen {model.BILDERRAHMEN_VERSION}"


def hinweis_zeilen(cfg: bilderrahmen.Konfiguration) -> list[str]:
    """Text fuer das leere Fenster. Reine Funktion, ohne GTK."""
    return bilderrahmen.hinweis(cfg)


def uhr(cfg: bilderrahmen.Konfiguration, zeit: object = None) -> str:
    """Uhrtext oder leer, wenn die Uhr aus ist."""
    if not cfg.uhr:
        return ""
    return bilderrahmen.uhr_text(time.time() if zeit is None else zeit)


def run(cfg: bilderrahmen.Konfiguration | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-bilderrahmen --status, --json, --ordner, --ruhe",
            file=sys.stderr,
        )
        return 2

    if cfg is None:
        cfg = bilderrahmen.load()
    ordner = bilderrahmen.ordner_pfad(cfg)
    liste = bilderrahmen.bilder(ordner) if ordner else []

    fenster = Gtk.Window(title=titel())
    fenster.set_decorated(False)
    fenster.set_keep_above(True)
    fenster.fullscreen()
    fenster.connect("destroy", Gtk.main_quit)

    flaeche = Gtk.Overlay()
    fenster.add(flaeche)

    grund = Gtk.EventBox()
    grund.modify_bg(Gtk.StateType.NORMAL, Gdk.Color(0, 0, 0))
    flaeche.add(grund)

    bild = Gtk.Image()
    grund.add(bild)

    if not liste:
        statt = Gtk.Label()
        statt.set_markup(
            "<span size='large'>" + GLib.markup_escape_text("\n".join(hinweis_zeilen(cfg)))
            + "</span>"
        )
        statt.set_justify(Gtk.Justification.CENTER)
        statt.set_line_wrap(True)
        grund.add(statt)

    uhr_label = Gtk.Label()
    uhr_label.set_halign(Gtk.Align.END)
    uhr_label.set_valign(Gtk.Align.START)
    uhr_label.set_margin_top(28)
    uhr_label.set_margin_end(36)
    uhr_label.set_opacity(0.55)
    uhr_label.set_markup(
        "<span size='xx-large' foreground='#e8f0fa'>" + uhr(cfg) + "</span>"
    )
    uhr_label.set_no_show_all(not cfg.uhr)
    flaeche.add_overlay(uhr_label)

    zustand: dict[str, object] = {"letzter": None, "bild": None}

    def zeigen(pfad: str) -> None:
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(pfad)
        except (GLib.Error, OSError):
            return
        bildschirm = Gdk.Screen.get_default()
        breite = bildschirm.get_width() if bildschirm is not None else 1280
        hoehe = bildschirm.get_height() if bildschirm is not None else 800
        skala = min(breite / max(1, pixbuf.get_width()), hoehe / max(1, pixbuf.get_height()))
        neu = pixbuf.scale_simple(
            max(1, int(pixbuf.get_width() * skala)),
            max(1, int(pixbuf.get_height() * skala)),
            GdkPixbuf.InterpType.BILINEAR,
        )
        zustand["bild"] = neu

    def ueberblenden() -> None:
        schritte = max(1, bilderrahmen.UEBERBLEND_SEKUNDEN * 10)
        zaehler = {"n": 0}

        def schritt() -> bool:
            zaehler["n"] += 1
            wert = zaehler["n"] / schritte
            bild.set_opacity(0.15 + 0.85 * wert)
            if zaehler["n"] >= schritte:
                bild.set_opacity(1.0)
                return False
            return True

        bild.set_opacity(0.15)
        GLib.timeout_add(100, schritt)

    def naechstes() -> bool:
        pfad = bilderrahmen.naechstes_bild(liste, zustand["letzter"])
        if pfad is None:
            return True
        zeigen(pfad)
        pixbuf = zustand["bild"]
        if pixbuf is not None:
            bild.set_from_pixbuf(pixbuf)
            ueberblenden()
        zustand["letzter"] = pfad
        return True

    def zeit_aktualisieren() -> bool:
        if cfg.uhr:
            uhr_label.set_markup(
                "<span size='xx-large' foreground='#e8f0fa'>" + uhr(cfg) + "</span>"
            )
        return True

    def beenden(*_a) -> bool:
        fenster.destroy()
        return True

    fenster.add_events(
        Gdk.EventMask.KEY_PRESS_MASK
        | Gdk.EventMask.BUTTON_PRESS_MASK
        | Gdk.EventMask.POINTER_MOTION_MASK
        | Gdk.EventMask.SCROLL_MASK
    )
    fenster.connect("key-press-event", beenden)
    fenster.connect("button-press-event", beenden)
    fenster.connect("scroll-event", beenden)
    fenster.connect("motion-notify-event", beenden)

    fenster.show_all()
    if liste:
        naechstes()
        GLib.timeout_add_seconds(bilderrahmen.BILD_SEKUNDEN, naechstes)
    GLib.timeout_add_seconds(20, zeit_aktualisieren)
    Gtk.main()
    return 0
