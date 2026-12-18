"""GTK-Fenster des Zwischenablage-Verlaufs. GTK wird erst in run() geladen.

Das Fenster erscheint mittig. Das Suchfeld hat sofort den Fokus; tippen
filtert. Pfeiltasten waehlen, Enter kopiert zurueck und schliesst, Esc
schliesst ohne Aenderung. Ctrl+1 bis Ctrl+9 waehlen den Eintrag direkt.

Jede Zeile hat vier Knoepfe: Kopieren, EVE, Pin, Entfernen. Oben rechts steht
"Alles loeschen". Der Verlauf liegt in ``lucavis_core.zwischenablage``.
"""

from __future__ import annotations

import base64
import sys

from lucavis_core import model, profil, zwischenablage as zw

FENSTER_BREITE = 620
FENSTER_HOEHE = 620
BILD_VORSCHAU = 96


def fenster_titel() -> str:
    return f"Zwischenablage {model.ZWISCHENABLAGE_VERSION}"


def kopf_text(verlauf: zw.Verlauf) -> str:
    daten = verlauf.als_dict()
    return (f"{daten['anzahl']} von {zw.MAX_EINTRAEGE} Kopien, "
            f"{daten['pins']} angepinnt. Tippen filtert.")


def fuss_text() -> str:
    return "Enter kopiert, Esc schliesst, Ctrl+1..9 direkt. Nichts geht ins Netz."


def zeilen_text(verlauf: zw.Verlauf, suche: str = "") -> list[str]:
    """Die Liste als Text. Gleiche Reihenfolge wie im Fenster."""
    zeilen = []
    for nummer, eintrag in enumerate(verlauf.filtern(suche), start=1):
        pin = "*" if eintrag.angepinnt else ""
        zeilen.append(f"{nummer}{pin} {eintrag.titel()}")
    return zeilen


def bild_laden(GdkPixbuf, eintrag: zw.Eintrag, groesse: int = BILD_VORSCHAU):
    """Kleines Vorschaubild aus dem gespeicherten base64. None, wenn es nicht geht."""
    if eintrag.art != zw.ART_BILD or not eintrag.bild:
        return None
    try:
        roh = base64.b64decode(eintrag.bild)
        lader = GdkPixbuf.PixbufLoader()
        lader.write(roh)
        lader.close()
        pixbuf = lader.get_pixbuf()
    except Exception:  # noqa: BLE001 - ein Bild darf den Start nie stoeren
        return None
    if pixbuf is None:
        return None
    breite, hoehe = pixbuf.get_width(), pixbuf.get_height()
    if not breite or not hoehe:
        return None
    faktor = min(groesse / breite, groesse / hoehe, 1.0)
    return pixbuf.scale_simple(int(breite * faktor), int(hoehe * faktor), 2)


def run() -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-zwischenablage --liste, --json, --status",
            file=sys.stderr,
        )
        return 2

    erlaubt, hinweis = zw.profil_erlaubt(profil.load().profile)
    if not erlaubt:
        print(hinweis, file=sys.stderr)
        return 1

    verlauf = zw.laden()
    # Beim Oeffnen einmal nachsehen, was gerade kopiert wurde.
    if zw.aufnehmen(verlauf)[0]:
        zw.speichern(verlauf)

    fenster = Gtk.Window(title=fenster_titel())
    fenster.set_wmclass("lucavis-zwischenablage", "Lucavis")
    fenster.set_default_size(FENSTER_BREITE, FENSTER_HOEHE)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    aussen.set_margin_top(16)
    aussen.set_margin_bottom(12)
    aussen.set_margin_start(18)
    aussen.set_margin_end(18)
    fenster.add(aussen)

    kopf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    aussen.pack_start(kopf, False, False, 0)

    stand = Gtk.Label(label=kopf_text(verlauf))
    stand.set_xalign(0)
    stand.set_hexpand(True)
    kopf.pack_start(stand, True, True, 0)

    suche = Gtk.SearchEntry()
    suche.set_placeholder_text("Suchen")
    aussen.pack_start(suche, False, False, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.SINGLE)
    liste.set_activate_on_single_click(False)
    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.add(liste)
    aussen.pack_start(rollen, True, True, 0)

    fuss = Gtk.Label(label=fuss_text())
    fuss.set_xalign(0)
    aussen.pack_start(fuss, False, False, 0)

    sichtbar: list[zw.Eintrag] = []

    def schliessen() -> None:
        fenster.destroy()

    def kopieren(eintrag: zw.Eintrag) -> None:
        ok, text = zw.text_kopieren(eintrag.als_text())
        if ok:
            fenster.destroy()
        else:
            stand.set_text(text)

    def an_eve(eintrag: zw.Eintrag) -> None:
        ok, text = zw.an_eve(eintrag)
        stand.set_text(text)
        if ok:
            try:
                import subprocess

                subprocess.Popen(["lucavis-eve", "--toggle"])
            except OSError:
                pass
            fenster.destroy()

    def pinnen(eintrag: zw.Eintrag) -> None:
        verlauf.pinnen(eintrag.id)
        zw.speichern(verlauf)
        fuellen(suche.get_text())

    def entfernen(eintrag: zw.Eintrag) -> None:
        verlauf.entfernen(eintrag.id)
        zw.speichern(verlauf)
        fuellen(suche.get_text())

    def alles_loeschen() -> None:
        dialog = Gtk.MessageDialog(
            transient_for=fenster, modal=True, message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="Alle Eintraege loeschen?",
        )
        dialog.format_secondary_text("Auch angepinnte Eintraege verschwinden.")
        antwort = dialog.run()
        dialog.destroy()
        if antwort == Gtk.ResponseType.OK:
            verlauf.leeren()
            zw.speichern(verlauf)
            fuellen("")

    def zeile(eintrag: zw.Eintrag) -> "Gtk.ListBoxRow":
        reihe = Gtk.ListBoxRow()
        reihe.eintrag = eintrag  # type: ignore[attr-defined]
        kasten = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        kasten.set_margin_top(6)
        kasten.set_margin_bottom(6)
        kasten.set_margin_start(6)
        kasten.set_margin_end(6)
        reihe.add(kasten)

        if eintrag.art == zw.ART_BILD:
            pixbuf = bild_laden(GdkPixbuf, eintrag)
            if pixbuf is not None:
                kasten.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
        if eintrag.angepinnt:
            pin = Gtk.Label(label="*")
            pin.set_tooltip_text("Angepinnt")
            kasten.pack_start(pin, False, False, 0)

        texte = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        titel = Gtk.Label(label=eintrag.titel())
        titel.set_xalign(0)
        titel.set_ellipsize(3)
        texte.pack_start(titel, False, False, 0)
        unten = Gtk.Label(label=eintrag.vorschau())
        unten.set_xalign(0)
        unten.set_ellipsize(3)
        unten.get_style_context().add_class("dim-label")
        texte.pack_start(unten, False, False, 0)
        kasten.pack_start(texte, True, True, 0)

        for beschriftung, aktion, tip in (
            ("Kopieren", lambda: kopieren(eintrag), "Enter"),
            ("EVE", lambda: an_eve(eintrag), "EVE dazu fragen"),
            ("Pin", lambda: pinnen(eintrag), "oben halten"),
            ("Entfernen", lambda: entfernen(eintrag), "Eintrag entfernen"),
        ):
            knopf = Gtk.Button(label=beschriftung)
            knopf.set_tooltip_text(tip)
            knopf.connect("clicked", lambda *_a, f=aktion: f())
            kasten.pack_start(knopf, False, False, 0)
        return reihe

    def fuellen(text: str) -> None:
        for kind in liste.get_children():
            liste.remove(kind)
        sichtbar.clear()
        sichtbar.extend(verlauf.filtern(text))
        for eintrag in sichtbar:
            liste.add(zeile(eintrag))
        stand.set_text(kopf_text(verlauf))
        liste.show_all()
        if sichtbar:
            liste.select_row(liste.get_row_at_index(0))

    def gewaehlt() -> zw.Eintrag | None:
        reihe = liste.get_selected_row()
        if reihe is None:
            return None
        return getattr(reihe, "eintrag", None)

    def taste(_widget, ereignis):
        from gi.repository import Gdk

        name = Gdk.keyval_name(ereignis.keyval) or ""
        zustand = ereignis.state
        ctrl = bool(zustand & Gdk.ModifierType.CONTROL_MASK)
        if name == "Escape":
            schliessen()
            return True
        if name in ("Return", "KP_Enter"):
            eintrag = gewaehlt()
            if eintrag is not None:
                kopieren(eintrag)
            return True
        if ctrl and name in tuple(f"KP_{i}" for i in range(1, 10)) + tuple(str(i) for i in range(1, 10)):
            ziffer = int(name.replace("KP_", ""))
            if 1 <= ziffer <= len(sichtbar):
                kopieren(sichtbar[ziffer - 1])
            return True
        return False

    def auswahl_geaendert(_liste, _reihe) -> None:
        reihe = liste.get_selected_row()
        if reihe is not None:
            reihe.grab_focus()

    suche.connect("search-changed", lambda *_a: fuellen(suche.get_text()))
    schliessen_knopf = Gtk.Button(label="Alles loeschen")
    schliessen_knopf.connect("clicked", lambda *_a: alles_loeschen())
    kopf.pack_start(schliessen_knopf, False, False, 0)

    fenster.connect("key-press-event", taste)
    liste.connect("row-selected", auswahl_geaendert)
    liste.connect("row-activated", lambda *_a: (kopieren(gewaehlt()) if gewaehlt() else None))

    fuellen("")
    fenster.show_all()
    suche.grab_focus()
    # Der Fokus soll auch nach dem Fuellen im Suchfeld bleiben.
    GLib.idle_add(lambda: suche.grab_focus() and False)
    Gtk.main()
    return 0
