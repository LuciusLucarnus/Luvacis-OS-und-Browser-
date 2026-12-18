"""GTK-Fenster der Aktualisierung. GTK wird erst in run() geladen.

Zwei Reiter: Aktualisierungen (pruefen und installieren) und System (Version,
Bau-Set, Knopf fuer ein neues ISO). Befehle laufen in einem Faden, damit das
Fenster nicht stehen bleibt; die Arbeit selbst steht in lucavis_core.
"""

from __future__ import annotations

import sys
import threading

from lucavis_core import aktualisierung as kern, model


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-aktualisieren --pruefen",
            file=sys.stderr,
        )
        return 2

    stand = {"pruefung": None, "lauf": kern.load()}
    info = kern.system_info()

    fenster = Gtk.Window(title=f"Lucavis-Aktualisierung {model.AKTUALISIERUNG_VERSION}")
    fenster.set_wmclass("lucavis-aktualisieren", "Lucavis")
    fenster.set_default_size(780, 640)
    fenster.set_position(Gtk.WindowPosition.CENTER)

    notizbuch = Gtk.Notebook()
    fenster.add(notizbuch)

    # ---------------- Reiter 1: Aktualisierungen ----------------
    seite = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    seite.set_margin_top(20)
    seite.set_margin_bottom(16)
    seite.set_margin_start(20)
    seite.set_margin_end(20)

    kopf = Gtk.Label()
    kopf.set_markup("<big>Aktualisierungen</big>")
    kopf.set_xalign(0.0)
    seite.pack_start(kopf, False, False, 0)

    stand_label = Gtk.Label()
    stand_label.set_xalign(0.0)
    stand_label.set_line_wrap(True)
    seite.pack_start(stand_label, False, False, 0)

    quellen_label = Gtk.Label()
    quellen_label.set_xalign(0.0)
    quellen_label.set_line_wrap(True)
    seite.pack_start(quellen_label, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    seite.pack_start(rollen, True, True, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.NONE)
    rollen.add(liste)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    knopf_pruefen = Gtk.Button(label="Pruefen")
    knopf_installieren = Gtk.Button(label="Installieren")
    knopf_installieren.set_sensitive(False)
    knoepfe.pack_start(knopf_pruefen, False, False, 0)
    knoepfe.pack_start(knopf_installieren, False, False, 0)
    seite.pack_start(knoepfe, False, False, 0)

    status = Gtk.Label()
    status.set_xalign(0.0)
    status.set_line_wrap(True)
    seite.pack_start(status, False, False, 0)

    verlauf_titel = Gtk.Label()
    verlauf_titel.set_markup("<b>Letzte Laeufe</b>")
    verlauf_titel.set_xalign(0.0)
    seite.pack_start(verlauf_titel, False, False, 0)

    verlauf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    seite.pack_start(verlauf, False, False, 0)

    notizbuch.append_page(seite, Gtk.Label(label="Aktualisierungen"))

    # ---------------- Reiter 2: System ----------------
    system_seite = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    system_seite.set_margin_top(20)
    system_seite.set_margin_bottom(16)
    system_seite.set_margin_start(20)
    system_seite.set_margin_end(20)

    system_kopf = Gtk.Label()
    system_kopf.set_markup("<big>System</big>")
    system_kopf.set_xalign(0.0)
    system_seite.pack_start(system_kopf, False, False, 0)

    version_label = Gtk.Label()
    version_label.set_xalign(0.0)
    version_label.set_line_wrap(True)
    system_seite.pack_start(version_label, False, False, 0)

    pfad_label = Gtk.Label()
    pfad_label.set_xalign(0.0)
    pfad_label.set_line_wrap(True)
    system_seite.pack_start(pfad_label, False, False, 0)

    bau_knopf = Gtk.Button(label="Neues ISO bauen")
    system_seite.pack_start(bau_knopf, False, False, 0)

    bau_status = Gtk.Label()
    bau_status.set_xalign(0.0)
    bau_status.set_line_wrap(True)
    system_seite.pack_start(bau_status, False, False, 0)

    notizbuch.append_page(system_seite, Gtk.Label(label="System"))

    # ---------------- Anzeige ----------------

    def leeren(box) -> None:
        for kind in box.get_children():
            box.remove(kind)

    def verlauf_anzeigen() -> None:
        leeren(verlauf)
        laeufe = stand["lauf"].laeufe
        if not laeufe:
            leer = Gtk.Label(label="Noch kein Lauf gespeichert.")
            leer.set_xalign(0.0)
            verlauf.pack_start(leer, False, False, 0)
        for lauf in reversed(laeufe):
            text = (
                f"{kern.zeit_text(lauf.zeit)}: {lauf.art}, "
                f"{'ok' if lauf.ok else 'Fehler'}, {lauf.anzahl} Pakete"
            )
            zeile = Gtk.Label(label=text)
            zeile.set_xalign(0.0)
            verlauf.pack_start(zeile, False, False, 0)
        verlauf.show_all()

    def pakete_anzeigen() -> None:
        leeren(liste)
        pruefung = stand["pruefung"]
        if pruefung is None:
            hinweis = Gtk.Label(label="Druecke 'Pruefen', um nach Aktualisierungen zu suchen.")
            hinweis.set_xalign(0.0)
            liste.add(hinweis)
        elif not pruefung.pakete:
            hinweis = Gtk.Label(label=pruefung.hinweis or "Keine Pakete gemeldet.")
            hinweis.set_xalign(0.0)
            liste.add(hinweis)
        for paket in (pruefung.pakete if pruefung else ()):
            zeile = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            box.set_margin_top(3)
            box.set_margin_bottom(3)
            name = Gtk.Label()
            name.set_markup(f"<b>{GLib.markup_escape_text(paket.name)}</b>")
            name.set_xalign(0.0)
            name.set_hexpand(True)
            box.pack_start(name, True, True, 0)
            version = Gtk.Label(label=f"{paket.alt} -> {paket.neu}" if paket.alt else paket.neu)
            version.set_xalign(1.0)
            box.pack_start(version, False, False, 0)
            quelle = Gtk.Label(label=paket.quelle)
            quelle.get_style_context().add_class("dim-label")
            box.pack_start(quelle, False, False, 0)
            zeile.add(box)
            liste.add(zeile)
        liste.show_all()

    def alles_anzeigen() -> None:
        stand_label.set_text(kern.kurz_stand(stand["lauf"]))
        quellen_label.set_text(quellen_text())
        pakete_anzeigen()
        verlauf_anzeigen()
        pruefung = stand["pruefung"]
        bereit = bool(pruefung and pruefung.ok and pruefung.anzahl > 0)
        knopf_installieren.set_sensitive(bereit)

    def quellen_text() -> str:
        gefunden = kern.quellen()
        return "Quellen: " + ", ".join(gefunden)

    def system_anzeigen() -> None:
        version_label.set_text(
            f"Version: {info.version}\nBuild: {info.build}"
        )
        if info.skript:
            pfad_label.set_text(f"Bau-Set: {info.bausatz}\nSkript: {info.skript}")
            bau_knopf.set_sensitive(True)
            bau_status.set_text("")
        else:
            pfad_label.set_text(info.hinweis)
            bau_knopf.set_sensitive(False)

    def im_faden(arbeit, fertig) -> None:
        def lauf() -> None:
            ergebnis = arbeit()
            GLib.idle_add(fertig, ergebnis)

        threading.Thread(target=lauf, daemon=True).start()

    def pruefen_geklickt(_knopf) -> None:
        knopf_pruefen.set_sensitive(False)
        knopf_installieren.set_sensitive(False)
        status.set_text("Pruefe ohne root: apt-get -s upgrade ...")

        def arbeit():
            pruefung = kern.pruefen()
            lauf = kern.Lauf(
                art=kern.PRUEFEN,
                zeit=pruefung.zeit,
                ok=pruefung.ok,
                anzahl=pruefung.anzahl,
                hinweis=pruefung.hinweis,
                pakete=tuple(paket.name for paket in pruefung.pakete),
            )
            return pruefung, kern.lauf_speichern(lauf)

        def fertig(ergebnis) -> bool:
            pruefung, gespeichert = ergebnis
            stand["pruefung"] = pruefung
            stand["lauf"] = gespeichert
            status.set_text(pruefung.hinweis)
            knopf_pruefen.set_sensitive(True)
            alles_anzeigen()
            return False

        im_faden(arbeit, fertig)

    def installieren_geklickt(_knopf) -> None:
        pruefung = stand["pruefung"]
        if pruefung is None or not pruefung.anzahl:
            status.set_text("Nichts zu installieren. Erst pruefen.")
            return
        befehl, weg = kern.install_befehl()
        if not befehl:
            status.set_text(
                "Kein root: pkexec und sudo fehlen. Im Terminal: sudo apt-get upgrade"
            )
            return
        dialog = Gtk.MessageDialog(
            transient_for=fenster,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text=f"{pruefung.anzahl} Aktualisierungen installieren?",
        )
        dialog.format_secondary_text(
            f"Der Befehl laeuft {weg}: apt-get -y upgrade. Das kann einige Minuten dauern."
        )
        antwort = dialog.run()
        dialog.destroy()
        if antwort != Gtk.ResponseType.OK:
            status.set_text("Abgebrochen. Nichts installiert.")
            return

        knopf_pruefen.set_sensitive(False)
        knopf_installieren.set_sensitive(False)
        status.set_text("Installiere ...")

        def arbeit():
            lauf = kern.installieren(pruefung, bestaetigt=True)
            return lauf, kern.lauf_speichern(lauf)

        def fertig(ergebnis) -> bool:
            lauf, gespeichert = ergebnis
            stand["lauf"] = gespeichert
            stand["pruefung"] = None
            status.set_text(lauf.hinweis)
            knopf_pruefen.set_sensitive(True)
            alles_anzeigen()
            return False

        im_faden(arbeit, fertig)

    def bauen_geklickt(_knopf) -> None:
        ok, meldung = kern.bau_starten(info.bausatz or None)
        bau_status.set_text(meldung)
        if ok:
            bau_status.set_text(meldung + " Das Fenster bleibt offen.")

    knopf_pruefen.connect("clicked", pruefen_geklickt)
    knopf_installieren.connect("clicked", installieren_geklickt)
    bau_knopf.connect("clicked", bauen_geklickt)
    fenster.connect("destroy", lambda _f: Gtk.main_quit())

    alles_anzeigen()
    system_anzeigen()
    fenster.show_all()
    Gtk.main()
    return 0
