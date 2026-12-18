"""GTK-Fenster der Notizzettel. GTK wird erst in run() geladen.

Jeder Zettel ist ein eigenes kleines Fenster: verschieben und Groesse aendern
macht der Fenstermanager, Text, Farbe, Anheften und Loeschen stehen im Kopf.
Die Logik liegt in lucavis_core.zettel.

Nur ein Prozess zeigt die Zettel (Sperrdatei). Ein zweiter Aufruf mit
``--zeigen`` oder ``--neu`` legt einen Wunsch in eine Datei; der laufende
Prozess liest ihn alle zwei Sekunden und holt den Zettel nach vorn oder legt
einen neuen an.
"""

from __future__ import annotations

import subprocess
import sys

from lucavis_core import zettel


def _sperre(pfad):
    """Sperrdatei. Gibt (datei, lage) zurueck; lage ist frei, besetzt oder fehler."""
    import fcntl

    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        datei = open(pfad, "a+", encoding="utf-8")
    except OSError:
        return None, "fehler"
    try:
        fcntl.flock(datei.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        datei.close()
        return None, "besetzt"
    datei.seek(0)
    datei.truncate()
    datei.write(str(id(datei)))
    datei.flush()
    return datei, "frei"


def run(zeigen: str | None = None, autostart: bool = False, neu: bool = True) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-zettel --text",
            file=sys.stderr,
        )
        return 2

    state = zettel.state_path()
    sperre, lage = _sperre(state.parent / "zettel.lock")
    if lage == "besetzt":
        wunsch = zeigen
        if wunsch is None and neu and not autostart:
            wunsch = zettel.NEU_TOKEN
        if wunsch:
            zettel.anfrage_schreiben(wunsch)
            print(f"Notizzettel laufen schon. Wunsch '{wunsch}' ist vorgemerkt.")
            return 0
        print("Notizzettel laufen schon.")
        return 0

    halter = {"b": zettel.load()}
    fenster: dict[str, object] = {}

    if neu and not autostart and zeigen is None:
        halter["b"], _neuer, _meldung = zettel.anlegen(halter["b"])
        zettel.save(halter["b"])
    if autostart and not halter["b"].zettel:
        return 0

    def speichern() -> None:
        try:
            zettel.save(halter["b"])
        except OSError as fehler:
            print(f"Speichern fehlgeschlagen: {fehler}", file=sys.stderr)

    def melden(text: str, ueber=None) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=ueber,
            flags=0,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=text,
        )
        dialog.run()
        dialog.destroy()

    def oeffnen(kennung: str):
        zettel_daten = zettel.holen(halter["b"], kennung)
        if zettel_daten is None:
            return None
        if kennung in fenster:
            fenster[kennung].present()
            return fenster[kennung]

        w = Gtk.Window(title=f"Zettel {kennung}")
        w.set_wmclass("lucavis-zettel", "Lucavis")
        w.set_default_size(zettel_daten.breite, zettel_daten.hoehe)
        w.move(zettel_daten.x, zettel_daten.y)
        w.set_keep_above(zettel_daten.angeheftet)

        kopf = Gtk.HeaderBar()
        kopf.set_show_close_button(True)
        w.set_titlebar(kopf)

        knopf_neu = Gtk.Button(label="+")
        knopf_neu.set_tooltip_text("Neuer Zettel")
        knopf_neu.connect("clicked", lambda _b: neuer_zettel())
        kopf.pack_start(knopf_neu)

        knopf_pin = Gtk.Button(label="Anheften" if not zettel_daten.angeheftet else "Geloest")
        knopf_pin.set_tooltip_text("Immer im Vordergrund")
        kopf.pack_start(knopf_pin)

        knopf_farbe = Gtk.MenuButton(label="Farbe")
        farb_menue = Gtk.Popover()
        farb_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        farb_box.set_margin_top(10)
        farb_box.set_margin_bottom(10)
        farb_box.set_margin_start(10)
        farb_box.set_margin_end(10)
        farb_menue.add(farb_box)
        knopf_farbe.set_popover(farb_menue)
        kopf.pack_start(knopf_farbe)

        knopf_kurz = Gtk.Button(label="Tastenkuerzel")
        knopf_kurz.set_tooltip_text("Zettel auf Strg+Alt+Zahl legen")
        kopf.pack_start(knopf_kurz)

        text = Gtk.TextView()
        text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        text.set_left_margin(10)
        text.set_right_margin(10)
        text.set_top_margin(8)
        text.set_bottom_margin(8)
        rollen = Gtk.ScrolledWindow()
        rollen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        rollen.add(text)
        w.add(rollen)

        zeiten = {"text": 0, "lage": 0}
        bereit = {"an": False}

        def faerben() -> None:
            aktuell = zettel.holen(halter["b"], kennung)
            farbe = zettel.FARBE_WERTE.get(
                aktuell.farbe if aktuell else zettel.FARBE_STANDARD, "#fff3a3"
            )
            rgba = Gdk.RGBA()
            if rgba.parse(farbe):
                w.override_background_color(Gtk.StateFlags.NORMAL, rgba)
                text.override_background_color(Gtk.StateFlags.NORMAL, rgba)

        def text_gespeichert() -> bool:
            zeiten["text"] = 0
            puffer = text.get_buffer()
            inhalt = puffer.get_text(puffer.get_start_iter(), puffer.get_end_iter(), False)
            halter["b"], _meldung = zettel.text_setzen(halter["b"], kennung, inhalt)
            speichern()
            return False

        def text_geaendert(_puffer) -> None:
            if not bereit["an"]:
                return
            if zeiten["text"]:
                GLib.source_remove(zeiten["text"])
            zeiten["text"] = GLib.timeout_add(700, text_gespeichert)

        def lage_gespeichert() -> bool:
            zeiten["lage"] = 0
            x, y = w.get_position()
            breite, hoehe = w.get_size()
            halter["b"], _ = zettel.bewegen(halter["b"], kennung, x, y)
            halter["b"], _ = zettel.groesse(halter["b"], kennung, breite, hoehe)
            speichern()
            return False

        def lage_geaendert(_w, _ereignis) -> bool:
            if not bereit["an"]:
                return False
            if zeiten["lage"]:
                GLib.source_remove(zeiten["lage"])
            zeiten["lage"] = GLib.timeout_add(600, lage_gespeichert)
            return False

        def farbe_geklickt(_knopf, key: str) -> None:
            halter["b"], _ = zettel.farbe_setzen(halter["b"], kennung, key)
            speichern()
            faerben()
            farb_menue.popdown()

        def pin_geklickt(_knopf) -> None:
            halter["b"], _ = zettel.anheften(halter["b"], kennung)
            speichern()
            aktuell = zettel.holen(halter["b"], kennung)
            w.set_keep_above(bool(aktuell and aktuell.angeheftet))
            knopf_pin.set_label("Geloest" if aktuell and aktuell.angeheftet else "Anheften")
            if aktuell:
                w.present()

        def kurz_geklickt(_knopf) -> None:
            ergebnis = zettel.kurzschlussel(halter["b"], kennung)
            if ergebnis is None:
                melden("Zu viele Zettel fuer einen Kurzbefehl. Es gibt Strg+Alt+1 bis 9.", w)
                return
            pfad, befehl = ergebnis
            nummer = pfad.rsplit("<Primary><Alt>", 1)[-1]
            try:
                subprocess.run(
                    [
                        "xfconf-query",
                        "-c",
                        "xfce4-keyboard-shortcuts",
                        "-p",
                        pfad,
                        "-s",
                        befehl,
                    ],
                    check=False,
                    capture_output=True,
                )
            except OSError as fehler:
                melden(f"Tastenkuerzel nicht gesetzt: {fehler}", w)
                return
            melden(f"Strg+Alt+{nummer} holt Zettel {kennung} nach vorn.", w)

        def schliessen(_w, _ereignis=None) -> bool:
            dialog = Gtk.MessageDialog(
                transient_for=w,
                flags=0,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL,
                text=f"Zettel {kennung} loeschen?",
            )
            dialog.format_secondary_text("Der Text dieses Zettels ist danach weg.")
            antwort = dialog.run()
            dialog.destroy()
            if antwort != Gtk.ResponseType.OK:
                return True
            halter["b"], _meldung = zettel.loeschen(halter["b"], kennung)
            speichern()
            fenster.pop(kennung, None)
            w.destroy()
            if not fenster:
                Gtk.main_quit()
            return True

        for key, label, _wert in zettel.FARBEN:
            eintrag = Gtk.Button(label=label)
            eintrag.connect("clicked", farbe_geklickt, key)
            farb_box.pack_start(eintrag, False, False, 0)
        farb_menue.show_all()

        puffer = text.get_buffer()
        puffer.set_text(zettel_daten.text)
        puffer.connect("changed", text_geaendert)
        knopf_pin.connect("clicked", pin_geklickt)
        knopf_kurz.connect("clicked", kurz_geklickt)
        w.connect("configure-event", lage_geaendert)
        w.connect("delete-event", schliessen)

        fenster[kennung] = w
        faerben()
        w.show_all()
        bereit["an"] = True
        return w

    def neuer_zettel() -> None:
        halter["b"], neuer, meldung = zettel.anlegen(halter["b"])
        if neuer is None:
            melden(meldung)
            return
        speichern()
        w = oeffnen(neuer.id)
        if w is not None:
            w.present()

    def pruefe_anfrage() -> bool:
        wunsch = zettel.anfrage_lesen()
        if wunsch == zettel.NEU_TOKEN:
            neuer_zettel()
        elif wunsch:
            w = oeffnen(wunsch)
            if w is not None:
                w.present()
        return True

    for zettel_daten in zettel.sichtbare(halter["b"]):
        oeffnen(zettel_daten.id)

    if not fenster:
        return 0

    if zeigen:
        w = oeffnen(zeigen)
        if w is not None:
            w.present()

    GLib.timeout_add_seconds(2, pruefe_anfrage)
    halter["sperre"] = sperre
    Gtk.main()
    return 0
