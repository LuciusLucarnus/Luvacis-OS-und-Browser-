"""GTK-Fenster der Ablage: ein schmaler Rand fuer Dateien und Text.

GTK wird erst in run() geladen. Die Ablage liegt nur in diesem Fenster; beim
Abmelden ist sie leer. Ein zweiter Aufruf legt seine Dateien in der
Anfrage-Datei ab, das offene Fenster nimmt sie auf.
"""

from __future__ import annotations

import fcntl
import subprocess
import sys
import time
from pathlib import Path

from lucavis_core import ablage, model, profil


def titel() -> str:
    return f"Lucavis-Ablage {model.ABLAGE_VERSION}"


def zeilen(eintraege) -> list[str]:
    """Text der Ablage. Reine Funktion, ohne GTK."""
    return ablage.zeilen(eintraege)


def felder(eintrag: ablage.Eintrag) -> tuple[str, str, str, str]:
    """Spalten fuer die Liste: Name, Art, Groesse, Marke."""
    stand = ablage.frisch(eintrag)
    marke = ""
    if stand.fehlt:
        marke = "Quelle fehlt"
    elif stand.gross:
        marke = "nur Verweis"
    return (
        stand.name,
        ablage.ART_LABELS.get(stand.art, stand.art),
        ablage.groesse_text(stand.groesse),
        marke,
    )


def _melden(text: str) -> None:
    try:
        subprocess.Popen(
            ["notify-send", "Ablage", text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return


def _sperre(pfad: Path):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    datei = pfad.open("a+b")
    try:
        fcntl.flock(datei.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        datei.close()
        return None
    datei.seek(0)
    datei.truncate()
    datei.write(str(id(datei)).encode("ascii"))
    datei.flush()
    return datei


def run(start: list[str] | None = None, eve_frage: str | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GdkPixbuf, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-ablage --liste, --json, --version",
            file=sys.stderr,
        )
        return 2

    quellen = list(start or [])
    sperre = _sperre(ablage.lock_pfad())
    if sperre is None:
        for quelle in quellen:
            ablage.anfrage_schreiben(ablage.befehl_bauen("hinzufuegen", quellen=[quelle]))
        return 0

    erlaubt, sperr_hinweis = ablage.profil_erlaubt(profil.load().profile)
    spiegel = ablage.spiegel_pfad()
    eintraege: list[ablage.Eintrag] = []
    if quellen:
        eintraege, _ = ablage.aufnehmen_viele(eintraege, quellen, time.time())

    fenster = Gtk.Window(title=titel())
    fenster.set_default_size(340, 620)
    fenster.set_border_width(10)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    fenster.add(aussen)

    kopf = Gtk.Label()
    kopf.set_markup(f"<big><b>Ablage {model.ABLAGE_VERSION}</b></big>")
    kopf.set_xalign(0)
    aussen.pack_start(kopf, False, False, 0)

    hinweis = Gtk.Label(label=model.ABLAGE_HINWEIS if erlaubt else sperr_hinweis)
    hinweis.set_line_wrap(True)
    hinweis.set_xalign(0)
    aussen.pack_start(hinweis, False, False, 0)

    liste = Gtk.ListStore(str, str, str, str, str)
    baum = Gtk.TreeView(model=liste)
    baum.set_headers_visible(True)
    for nummer, spalte in enumerate(("Name", "Art", "Groesse", "Marke")):
        zelle = Gtk.CellRendererText()
        zelle.set_property("ellipsize", 3)
        baum.append_column(Gtk.TreeViewColumn(spalte, zelle, text=nummer))
    baum.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
    rahmen = Gtk.ScrolledWindow()
    rahmen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    rahmen.add(baum)
    aussen.pack_start(rahmen, True, True, 0)

    vorschau = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    bild = Gtk.Image()
    vorschau.pack_start(bild, False, False, 0)
    vorschau_text = Gtk.Label(label="Keine Vorschau.")
    vorschau_text.set_line_wrap(True)
    vorschau_text.set_xalign(0)
    vorschau.pack_start(vorschau_text, False, False, 0)
    aussen.pack_start(vorschau, False, False, 0)

    frage = Gtk.Entry()
    frage.set_placeholder_text("Frage an EVE (optional)")
    aussen.pack_start(frage, False, False, 0)

    status = Gtk.Label(label="")
    status.set_line_wrap(True)
    status.set_xalign(0)
    aussen.pack_start(status, False, False, 0)

    def kennungen() -> list[str]:
        modell, pfade = baum.get_selection().get_selected_rows()
        return [modell[pfad][4] for pfad in pfade]

    def markierte() -> list[ablage.Eintrag]:
        gewaehlt = set(kennungen())
        return [eintrag for eintrag in eintraege if eintrag.kennung in gewaehlt]

    def zeichnen(meldung: str = "") -> None:
        nonlocal eintraege
        eintraege = ablage.frisch_alle(eintraege)
        liste.clear()
        for eintrag in eintraege:
            name, art, groesse, marke = felder(eintrag)
            liste.append([name, art, groesse, marke, eintrag.kennung])
        try:
            ablage.spiegel_schreiben(eintraege, spiegel)
        except OSError:
            pass
        if meldung:
            status.set_text(meldung)

    def vorschau_zeigen(*_a) -> None:
        gewaehlt = markierte()
        bild.clear()
        if len(gewaehlt) != 1:
            vorschau_text.set_text(
                f"{len(gewaehlt)} Eintraege markiert." if gewaehlt else "Keine Vorschau."
            )
            return
        eintrag = gewaehlt[0]
        pfad = ablage.bild_pfad(eintrag)
        if pfad:
            try:
                bild.set_from_pixbuf(
                    GdkPixbuf.Pixbuf.new_from_file_at_scale(pfad, 300, 180, True)
                )
            except (GLib.Error, OSError):
                bild.clear()
        vorschau_text.set_text("\n".join(ablage.vorschau(eintrag)))

    baum.get_selection().connect("changed", vorschau_zeigen)

    def aufnehmen(quellen_liste: list[str]) -> None:
        nonlocal eintraege
        if not erlaubt:
            status.set_text(sperr_hinweis)
            return
        eintraege, meldungen = ablage.aufnehmen_viele(eintraege, quellen_liste, time.time())
        zeichnen(" ".join(meldungen))

    def entfernen_alle(kennungen_liste: list[str]) -> str:
        nonlocal eintraege
        meldung = ""
        for kennung in kennungen_liste:
            eintraege, meldung = ablage.entfernen(eintraege, kennung)
        return meldung

    def mit_auswahl(funktion) -> None:
        gewaehlt = markierte()
        if not gewaehlt:
            status.set_text("Nichts markiert.")
            return
        texte = [funktion(eintrag)[1] for eintrag in gewaehlt]
        zeichnen(" ".join(texte))

    def kopieren(_knopf) -> None:
        gewaehlt = markierte()
        if not gewaehlt:
            status.set_text("Nichts markiert.")
            return
        texte = [ablage.kopieren(eintrag) for eintrag in gewaehlt]
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text("\n".join(texte), -1)
        status.set_text(f"{len(texte)} Eintrag/Eintraege in der Zwischenablage.")

    def entfernen(_knopf) -> None:
        gewaehlt = kennungen()
        if not gewaehlt:
            status.set_text("Nichts markiert.")
            return
        zeichnen(entfernen_alle(gewaehlt))

    def leeren(_knopf) -> None:
        nonlocal eintraege
        eintraege, meldung = ablage.leeren(eintraege)
        zeichnen(meldung)

    def an_eve(_knopf) -> None:
        ok, meldung = ablage.uebergabe(markierte(), frage.get_text())
        status.set_text(meldung)
        if ok:
            _melden(meldung)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    aussen.pack_start(knoepfe, False, False, 0)
    for beschriftung, funktion in (
        ("Oeffnen", lambda _k: mit_auswahl(ablage.oeffnen)),
        ("Zeigen", lambda _k: mit_auswahl(ablage.im_dateimanager)),
        ("Kopieren", kopieren),
        ("Entfernen", entfernen),
        ("Leeren", leeren),
    ):
        knopf = Gtk.Button(label=beschriftung)
        knopf.set_sensitive(erlaubt)
        knopf.connect("clicked", funktion)
        knoepfe.pack_start(knopf, False, False, 0)

    eve_knopf = Gtk.Button(label="EVE zu diesen Dateien fragen")
    eve_knopf.set_sensitive(erlaubt)
    eve_knopf.connect("clicked", an_eve)
    aussen.pack_start(eve_knopf, False, False, 0)

    def abgelegt(_w, _k, _x, _y, daten, _i, _z) -> bool:
        uris = daten.get_uris()
        text = daten.get_text()
        quellen_liste = list(uris) if uris else ([text] if text else [])
        if quellen_liste:
            aufnehmen([str(quelle) for quelle in quellen_liste if str(quelle).strip()])
        return True

    fenster.drag_dest_set(
        Gtk.DestDefaults.ALL,
        [Gtk.TargetEntry.new("text/uri-list", 0, 0), Gtk.TargetEntry.new("text/plain", 0, 1)],
        Gdk.DragAction.COPY,
    )
    fenster.connect("drag-data-received", abgelegt)

    def auftrag_ausfuehren() -> bool:
        nonlocal eintraege
        roh = ablage.anfrage_nehmen()
        if not roh:
            return True
        auftrag = ablage.befehl_lesen(roh)
        befehl = auftrag.get("befehl")
        if befehl == "hinzufuegen":
            quellen_liste = auftrag.get("quellen")
            aufnehmen([str(q) for q in quellen_liste] if isinstance(quellen_liste, list) else [])
        elif befehl == "entfernen":
            zeichnen(entfernen_alle([str(auftrag.get("kennung"))]))
        elif befehl == "leeren":
            eintraege, meldung = ablage.leeren(eintraege)
            zeichnen(meldung)
        elif befehl == "eve":
            ok, meldung = ablage.uebergabe(eintraege, auftrag.get("frage", ""))
            status.set_text(meldung)
            if ok:
                _melden(meldung)
        elif befehl == "zeigen":
            fenster.present()
        elif roh:
            aufnehmen([roh])
        return True

    def bei_ende(*_a) -> None:
        ablage.spiegel_entfernen(spiegel)
        Gtk.main_quit()

    fenster.connect("destroy", bei_ende)

    zeichnen()
    fenster.show_all()
    bildschirm = Gdk.Screen.get_default()
    if bildschirm is not None:
        fenster.move(max(0, bildschirm.get_width() - 380), 80)

    if eve_frage is not None and eintraege:
        ok, meldung = ablage.uebergabe(eintraege, eve_frage)
        status.set_text(meldung)

    GLib.timeout_add(1500, auftrag_ausfuehren)
    Gtk.main()
    ablage.spiegel_entfernen(spiegel)
    return 0
