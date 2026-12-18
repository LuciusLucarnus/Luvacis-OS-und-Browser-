"""GTK-Fenster des Tagesplans. GTK wird erst in run() geladen.

Die Logik steht in lucavis_core.tagesplan: drei Prioritaeten, freie Liste,
abhaken, verschieben, loeschen, Tageswechsel.
"""

from __future__ import annotations

import subprocess
import sys

from lucavis_core import model, tagesplan


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Der Tagesplan braucht GTK. Ohne Bildschirm: lucavis-tagesplan --text",
            file=sys.stderr,
        )
        return 2

    datum = tagesplan.heute()
    halter = {"p": tagesplan.load()}

    fenster = Gtk.Window(title=f"Tagesplan {model.TAGESPLAN_VERSION}")
    fenster.set_wmclass("lucavis-tagesplan", "Lucavis")
    fenster.set_default_size(780, 660)
    fenster.set_position(Gtk.WindowPosition.CENTER)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    rahmen.set_margin_top(22)
    rahmen.set_margin_bottom(18)
    rahmen.set_margin_start(24)
    rahmen.set_margin_end(24)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<big>Tagesplan</big>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    datums_label = Gtk.Label()
    datums_label.set_xalign(0.0)
    rahmen.pack_start(datums_label, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rahmen.pack_start(rollen, True, True, 0)

    inhalt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    rollen.add(inhalt)

    hinweis = Gtk.Label()
    hinweis.set_xalign(0.0)
    hinweis.set_line_wrap(True)
    rahmen.pack_start(hinweis, False, False, 0)

    def plan() -> tagesplan.Plan:
        wert = halter["p"]
        assert isinstance(wert, tagesplan.Plan)
        return wert

    def speichern() -> None:
        tagesplan.save(plan())

    def uebernehmen(neu: tagesplan.Plan, meldung: str) -> None:
        halter["p"] = neu
        speichern()
        hinweis.set_text(meldung)
        aufbauen()

    def leeren(box) -> None:
        for kind in box.get_children():
            box.remove(kind)

    def zeile(text: str, erledigt: bool, art: str, index: int, bearbeitbar: bool) -> object:
        zeile_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        haken = Gtk.CheckButton()
        # Erst setzen, dann verbinden: sonst loest set_active() ein Neuladen aus.
        haken.set_active(erledigt)
        haken.set_sensitive(bool(text))
        haken.connect("toggled", haken_geaendert, art, index)
        beschriftung = Gtk.Label()
        escaped = (
            text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if text
            else "(leer)"
        )
        if erledigt and text:
            beschriftung.set_markup(f"<s>{escaped}</s>")
        else:
            beschriftung.set_text(text or "(leer)")
        beschriftung.set_xalign(0.0)
        beschriftung.set_hexpand(True)
        beschriftung.set_line_wrap(True)
        zeile_box.pack_start(haken, False, False, 0)
        zeile_box.pack_start(beschriftung, False, True, 0)
        if text:
            jetzt = Gtk.Button(label="Jetzt")
            jetzt.connect("clicked", jetzt_geklickt, text)
            zeile_box.pack_end(jetzt, False, False, 0)
            morgen = Gtk.Button(label="Morgen")
            morgen.connect("clicked", morgen_geklickt, art, index)
            zeile_box.pack_end(morgen, False, False, 0)
            weg = Gtk.Button(label="Loeschen" if art == "liste" else "Leeren")
            weg.connect("clicked", loeschen_geklickt, art, index)
            zeile_box.pack_end(weg, False, False, 0)
        if bearbeitbar:
            aendern = Gtk.Button(label="Aendern")
            aendern.connect("clicked", aendern_geklickt, art, index, text)
            zeile_box.pack_end(aendern, False, False, 0)
        return zeile_box

    # ---- Rueckrufe ---------------------------------------------------

    def haken_geaendert(knopf, art: str, index: int) -> None:
        if art == "prioritaet":
            neu, meldung = tagesplan.prioritaet_abhaken(plan(), datum, index, knopf.get_active())
        else:
            neu, meldung = tagesplan.aufgabe_abhaken(plan(), datum, index, knopf.get_active())
        uebernehmen(neu, meldung)

    def jetzt_geklickt(_knopf, text: str) -> None:
        befehl = tagesplan.jetzt_befehl(text)
        try:
            subprocess.Popen(befehl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as fehler:
            hinweis.set_text(f"Ruhe-Ecke startet nicht: {fehler}")
            return
        hinweis.set_text(
            f"Ruhe-Ecke laeuft: {tagesplan.JETZT_MINUTEN} Minuten fuer '{text}'."
        )

    def morgen_geklickt(_knopf, art: str, index: int) -> None:
        neu, meldung = tagesplan.verschieben(plan(), datum, art, index)
        uebernehmen(neu, meldung)

    def loeschen_geklickt(_knopf, art: str, index: int) -> None:
        neu, meldung = tagesplan.loeschen(plan(), datum, art, index)
        uebernehmen(neu, meldung)

    def aendern_geklickt(_knopf, art: str, index: int, alt: str) -> None:
        dialog = Gtk.Dialog(title="Aendern", parent=fenster, flags=0)
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Speichern", Gtk.ResponseType.OK)
        feld = Gtk.Entry()
        feld.set_text(alt)
        feld.set_width_chars(40)
        dialog.get_content_area().add(feld)
        dialog.show_all()
        antwort = dialog.run()
        text = feld.get_text()
        dialog.destroy()
        if antwort != Gtk.ResponseType.OK:
            return
        if art == "prioritaet":
            neu, meldung = tagesplan.prioritaet_setzen(plan(), datum, index, text)
        else:
            neu, meldung = tagesplan.aufgabe_aendern(plan(), datum, index, text)
        uebernehmen(neu, meldung)

    def neue_aufgabe(_knopf) -> None:
        text = eingabe.get_text()
        neu, meldung = tagesplan.aufgabe_hinzufuegen(plan(), datum, text)
        if neu is not plan():
            eingabe.set_text("")
        uebernehmen(neu, meldung)

    def start_fertig(_knopf) -> None:
        neu = plan()
        for nummer, feld in enumerate(start_felder):
            text = feld.get_text()
            if tagesplan.sauber(text):
                neu, _ = tagesplan.prioritaet_setzen(neu, datum, nummer, text)
        neu, meldung = tagesplan.start_ansicht_fertig(neu, datum)
        uebernehmen(neu, meldung)

    def start_ueberspringen(_knopf) -> None:
        neu, meldung = tagesplan.start_ansicht_fertig(plan(), datum)
        uebernehmen(neu, meldung)

    # ---- Aufbau ------------------------------------------------------

    start_felder: list[object] = []
    eingabe = Gtk.Entry()
    eingabe.set_placeholder_text("Neue Aufgabe ...")
    eingabe.connect("activate", neue_aufgabe)

    def aufbauen() -> None:
        leeren(inhalt)
        datums_label.set_text(f"Heute, {tagesplan.datum_text(datum)}")
        tag = tagesplan.tag_holen(plan(), datum)

        if tagesplan.start_ansicht_offen(plan(), datum):
            frage = Gtk.Label()
            frage.set_markup("<big>Was sind deine drei fuer heute?</big>")
            frage.set_xalign(0.0)
            inhalt.pack_start(frage, False, False, 0)
            erklaerung = Gtk.Label(
                label="Drei Zeilen reichen. Leere Zeilen bleiben offen, du kannst sie spaeter fuellen."
            )
            erklaerung.set_xalign(0.0)
            erklaerung.set_line_wrap(True)
            inhalt.pack_start(erklaerung, False, False, 0)
            start_felder.clear()
            for nummer in range(tagesplan.PRIORITAETEN):
                feld = Gtk.Entry()
                feld.set_placeholder_text(f"Prioritaet {nummer + 1}")
                feld.set_width_chars(40)
                inhalt.pack_start(feld, False, False, 0)
                start_felder.append(feld)
            knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            los = Gtk.Button(label="Liste oeffnen")
            spaeter = Gtk.Button(label="Startansicht ueberspringen")
            los.connect("clicked", start_fertig)
            spaeter.connect("clicked", start_ueberspringen)
            knoepfe.pack_start(los, False, False, 0)
            knoepfe.pack_start(spaeter, False, False, 0)
            inhalt.pack_start(knoepfe, False, False, 0)
            inhalt.show_all()
            return

        titel_prio = Gtk.Label()
        titel_prio.set_markup("<b>Drei Prioritaeten</b>")
        titel_prio.set_xalign(0.0)
        inhalt.pack_start(titel_prio, False, False, 0)
        for nummer, aufgabe in enumerate(tagesplan.prioritaeten(tag)):
            inhalt.pack_start(
                zeile(aufgabe.text, aufgabe.erledigt, "prioritaet", nummer, True), False, False, 0
            )

        titel_liste = Gtk.Label()
        titel_liste.set_markup("<b>Liste</b>")
        titel_liste.set_xalign(0.0)
        inhalt.pack_start(titel_liste, False, False, 0)
        if not tag.liste:
            leer = Gtk.Label(label="Noch keine Aufgaben in der Liste.")
            leer.set_xalign(0.0)
            inhalt.pack_start(leer, False, False, 0)
        for nummer, aufgabe in enumerate(tag.liste):
            inhalt.pack_start(
                zeile(aufgabe.text, aufgabe.erledigt, "liste", nummer, False), False, False, 0
            )
        hinzufuegen = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hinzufuegen.pack_start(eingabe, False, True, 0)
        knopf = Gtk.Button(label="Hinzufuegen")
        knopf.connect("clicked", neue_aufgabe)
        hinzufuegen.pack_start(knopf, False, False, 0)
        inhalt.pack_start(hinzufuegen, False, False, 0)
        inhalt.show_all()

    fenster.connect("destroy", lambda _fenster: (speichern(), Gtk.main_quit()))
    aufbauen()
    fenster.show_all()
    Gtk.main()
    return 0
