"""GTK-Fenster von EVE. GTK wird erst in run() geladen.

EVE fragt ein Modell auf diesem Rechner (Ollama) oder einen eigenen
OpenAI-kompatiblen Endpoint. Antworten kommen im Fluss. Ist kein Modell
erreichbar, sagt das Fenster klar, was fehlt, und bleibt bedienbar.

Kontext kommt nur auf Knopfdruck: Zwischenablage, abgelegte Dateien und
getippter Text. Nichts wird automatisch mitgeschnitten.

Nur ein Fenster laeuft. Ein zweiter Aufruf (`lucavis-eve --frage ...` oder
`--toggle`) schreibt eine Anfrage in eine Datei; das offene Fenster liest sie
alle anderthalb Sekunden.
"""

from __future__ import annotations

import sys
import threading

from lucavis_core import eve, eve_einrichten, model, profil

POLL_MS = 1500
MAX_ANZEIGE = 60


def titel() -> str:
    return f"Lucavis-EVE {model.EVE_VERSION}"


def verlauf_zeilen(verlauf) -> list[str]:
    """Der Verlauf als Text. Leer heisst: noch kein Gespraech."""
    zeilen = []
    for nachricht in list(verlauf)[-MAX_ANZEIGE:]:
        wer = "Du" if nachricht.rolle == "user" else "EVE"
        zeilen.append(f"{wer}: {nachricht.text}")
    return zeilen


def kontext_zeilen(zwischenablage: str = "", dateien=(), notiz: str = "") -> list[str]:
    """Kurze Beschriftung fuer den Kontext, ohne den ganzen Inhalt."""
    teile = []
    if zwischenablage.strip():
        teile.append(f"Zwischenablage: {len(zwischenablage)} Zeichen")
    for pfad in dateien:
        teile.append(f"Datei: {pfad}")
    if notiz.strip():
        teile.append(f"Text: {len(notiz)} Zeichen")
    return teile


def _sperre(pfad):
    """Sperrdatei wie bei den Notizzetteln. Gibt (datei, lage)."""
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


def _key_holen() -> str:
    key, _ = eve.schluessel_holen()
    return key


def run(frage: str = "", toggle: bool = False) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-eve --status, --endpoint, --modell",
            file=sys.stderr,
        )
        return 2

    cfg = eve.load()
    erlaubt, sperr_hinweis = eve.profil_erlaubt(profil.load().profile)

    # Erster Start ohne Modell: erst einrichten, dann normal weiter. Ein
    # zweiter Aufruf (--toggle, --frage) holt nur das offene Fenster nach vorn.
    if erlaubt and not toggle and not frage and eve_einrichten.braucht_einrichtung(cfg):
        from lucavis_ui import eve_einrichten as einrichten

        if einrichten.run() == 2:
            return 2
        cfg = eve.load()

    sperrdatei, lage = _sperre(eve.anfrage_pfad().parent / "eve.lock")
    if lage == "besetzt":
        if frage:
            eve.anfrage_schreiben(frage)
        elif toggle:
            eve.anfrage_schreiben(eve.TOGGLE_TEXT)
        return 0

    zustand = {"verlauf": (), "dateien": [], "notiz": "", "ablage": "", "laeuft": False}

    fenster = Gtk.Window(title=titel())
    fenster.set_default_size(780, 640)
    fenster.set_border_width(16)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    fenster.add(aussen)

    kopf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    aussen.pack_start(kopf, False, False, 0)
    name = Gtk.Label()
    name.set_markup(f"<big><b>EVE {model.EVE_VERSION}</b></big>")
    name.set_xalign(0)
    kopf.pack_start(name, False, False, 0)
    status = Gtk.Label(label="Modell wird geprueft ...")
    status.set_xalign(1)
    status.set_ellipsize(3)
    kopf.pack_end(status, True, True, 0)

    banner = Gtk.InfoBar()
    banner.set_message_type(Gtk.MessageType.WARNING)
    banner.set_show_close_button(False)
    banner_text = Gtk.Label(label="")
    banner_text.set_line_wrap(True)
    banner_text.set_xalign(0)
    banner.get_content_area().add(banner_text)
    banner.add_button("Erneut pruefen", Gtk.ResponseType.OK)
    banner.set_no_show_all(True)
    aussen.pack_start(banner, False, False, 0)

    if not erlaubt:
        gesperrt = Gtk.Label()
        gesperrt.set_markup(f"<b>{GLib.markup_escape_text(sperr_hinweis)}</b>")
        gesperrt.set_line_wrap(True)
        gesperrt.set_xalign(0)
        aussen.pack_start(gesperrt, False, False, 0)

    rahmen = Gtk.ScrolledWindow()
    rahmen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    verlauf = Gtk.TextView()
    verlauf.set_editable(False)
    verlauf.set_cursor_visible(False)
    verlauf.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    rahmen.add(verlauf)
    aussen.pack_start(rahmen, True, True, 0)

    kontext_label = Gtk.Label(label="Kein Kontext.")
    kontext_label.set_xalign(0)
    kontext_label.set_line_wrap(True)
    aussen.pack_start(kontext_label, False, False, 0)

    eingabe = Gtk.Entry()
    eingabe.set_placeholder_text("Frage an EVE ...")
    eingabe.set_sensitive(erlaubt)
    aussen.pack_start(eingabe, False, False, 0)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    aussen.pack_start(knoepfe, False, False, 0)

    senden_knopf = Gtk.Button(label="Senden")
    senden_knopf.set_sensitive(erlaubt)
    knoepfe.pack_start(senden_knopf, False, False, 0)

    ablage_knopf = Gtk.Button(label="Zwischenablage einfuegen")
    ablage_knopf.set_sensitive(erlaubt)
    knoepfe.pack_start(ablage_knopf, False, False, 0)

    datei_knopf = Gtk.Button(label="Datei waehlen")
    datei_knopf.set_sensitive(erlaubt)
    knoepfe.pack_start(datei_knopf, False, False, 0)

    kontext_knopf = Gtk.Button(label="Kontext loeschen")
    knoepfe.pack_start(kontext_knopf, False, False, 0)

    neu_knopf = Gtk.Button(label="Verlauf loeschen")
    knoepfe.pack_start(neu_knopf, False, False, 0)

    einstellungen_knopf = Gtk.Button(label="Einstellungen")
    einstellungen_knopf.set_sensitive(erlaubt)
    knoepfe.pack_end(einstellungen_knopf, False, False, 0)

    puffer = verlauf.get_buffer()
    begruessung = (
        "EVE ist bereit. Frage etwas, oder gib Kontext mit dem Knopf dazu.\n"
        if erlaubt
        else "EVE ist hier gesperrt.\n"
    )

    def anzeigen() -> None:
        zeilen = verlauf_zeilen(zustand["verlauf"])
        puffer.set_text("\n\n".join(zeilen) if zeilen else begruessung)
        ende = puffer.get_end_iter()
        verlauf.scroll_to_iter(ende, 0.0, False, 0.0, 1.0)
        kontext = kontext_zeilen(zustand["ablage"], zustand["dateien"], zustand["notiz"])
        kontext_label.set_text(" | ".join(kontext) if kontext else "Kein Kontext.")

    def status_setzen(lage_obj) -> None:
        status.set_text(eve.kurz_stand(cfg, lage_obj))
        if lage_obj is None or lage_obj.erreichbar and lage_obj.modell_da:
            banner.set_visible(False)
            return
        texte = lage_obj.als_text()
        banner_text.set_text("\n".join(texte))
        banner.set_visible(True)

    def pruefen() -> None:
        def arbeit() -> None:
            lage_obj = eve.lage(cfg, key=_key_holen())
            GLib.idle_add(status_setzen, lage_obj)

        threading.Thread(target=arbeit, daemon=True).start()

    def senden(*_args) -> None:
        if not erlaubt or zustand["laeuft"]:
            return
        text = eingabe.get_text().strip()
        if not text:
            return
        eingabe.set_text("")
        kontext = eve.kontext_text(zustand["ablage"], zustand["dateien"], zustand["notiz"])
        zustand["verlauf"] = eve.verlauf_anhaengen(zustand["verlauf"], "user", text)
        zustand["laeuft"] = True
        senden_knopf.set_sensitive(False)
        anzeigen()

        def stueck_zeigen(gesamt: str) -> bool:
            bisher = zustand["verlauf"]
            if bisher and bisher[-1].rolle == "assistant":
                bisher = bisher[:-1]
            zustand["verlauf"] = eve.verlauf_anhaengen(bisher, "assistant", gesamt)
            anzeigen()
            return False

        def fertig(meldung: str, ok: bool) -> None:
            zustand["laeuft"] = False
            senden_knopf.set_sensitive(True)
            if not ok:
                zustand["verlauf"] = eve.verlauf_anhaengen(
                    zustand["verlauf"], "assistant", meldung
                )
            anzeigen()
            eingabe.grab_focus()

        def arbeit() -> None:
            gesammelt: list[str] = []
            try:
                key = _key_holen()
                for stueck in eve.frage_stream(cfg, zustand["verlauf"][:-1], text, kontext, key):
                    gesammelt.append(stueck)
                    GLib.idle_add(stueck_zeigen, "".join(gesammelt))
                if not gesammelt:
                    antwort = eve.frage(cfg, zustand["verlauf"][:-1], text, kontext, key=key)
                    if not antwort.ok:
                        GLib.idle_add(fertig, _fehler_text(antwort.fehler, antwort.hinweis), False)
                        return
                    GLib.idle_add(stueck_zeigen, antwort.text)
                GLib.idle_add(fertig, "", True)
            except eve.EveFehler as fehler:
                GLib.idle_add(fertig, _fehler_text(fehler.text, fehler.hinweis), False)
            except Exception as fehler:  # noqa: BLE001 - das Fenster darf nicht sterben
                GLib.idle_add(fertig, _fehler_text(f"Unerwarteter Fehler: {fehler}", ""), False)

        threading.Thread(target=arbeit, daemon=True).start()

    def ablage_holen(_knopf) -> None:
        zwische = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        zustand["ablage"] = (zwische.wait_for_text() or "")[:eve.MAX_KONTEXT // 3]
        zustand["notiz"] = eingabe.get_text().strip()
        anzeigen()

    def datei_waehlen(_knopf) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Datei fuer EVE", transient_for=fenster,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Hinzufuegen", Gtk.ResponseType.OK)
        if dialog.run() == Gtk.ResponseType.OK:
            pfad = dialog.get_filename()
            if pfad and pfad not in zustand["dateien"]:
                zustand["dateien"].append(pfad)
        dialog.destroy()
        anzeigen()

    def kontext_leeren(_knopf) -> None:
        zustand["ablage"] = ""
        zustand["dateien"] = []
        zustand["notiz"] = ""
        anzeigen()

    def verlauf_leeren(_knopf) -> None:
        zustand["verlauf"] = ()
        anzeigen()

    def einstellungen(_knopf) -> None:
        nonlocal cfg

        dialog = Gtk.Dialog(title="EVE-Einstellungen", transient_for=fenster, modal=True)
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Speichern", Gtk.ResponseType.OK)
        rasten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        rasten.set_border_width(12)
        dialog.get_content_area().add(rasten)

        def feld(beschriftung: str, wert: str, geheim: bool = False):
            zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            label = Gtk.Label(label=beschriftung)
            label.set_size_request(120, -1)
            label.set_xalign(0)
            zeile.pack_start(label, False, False, 0)
            eintrag = Gtk.Entry()
            eintrag.set_text(wert)
            eintrag.set_visibility(not geheim)
            eintrag.set_hexpand(True)
            zeile.pack_start(eintrag, True, True, 0)
            rasten.pack_start(zeile, False, False, 0)
            return eintrag

        endpoint_feld = feld("Endpoint", cfg.endpoint)
        modell_feld = feld("Modell", cfg.modell)
        key_feld = feld("Key (optional)", "" , geheim=True)
        art_feld = Gtk.ComboBoxText()
        for art in eve.ARTEN:
            art_feld.append(art, art)
        art_feld.set_active_id(cfg.art)
        art_zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        art_label = Gtk.Label(label="Art")
        art_label.set_size_request(120, -1)
        art_label.set_xalign(0)
        art_zeile.pack_start(art_label, False, False, 0)
        art_zeile.pack_start(art_feld, False, False, 0)
        rasten.pack_start(art_zeile, False, False, 0)
        rasten.pack_start(Gtk.Label(label=eve.schluessel_status()), False, False, 0)

        antwort = dialog.run()
        if antwort == Gtk.ResponseType.OK:
            neu = eve.Konfiguration(
                endpoint=eve.normalisiere_endpoint(endpoint_feld.get_text()),
                modell=eve.normalisiere_modell(modell_feld.get_text()),
                art=eve.normalisiere_art(art_feld.get_active_id() or "",
                                         endpoint_feld.get_text()),
            )
            eve.save(neu)
            key_text = key_feld.get_text().strip()
            if key_text:
                ok, meldung = eve.schluessel_setzen(key_text)
                status.set_text(meldung if not ok else "Key im Schluesselbund gespeichert.")
            cfg = neu
            pruefen()
        dialog.destroy()

    einstellungen_knopf.connect("clicked", einstellungen)
    senden_knopf.connect("clicked", senden)
    eingabe.connect("activate", senden)
    ablage_knopf.connect("clicked", ablage_holen)
    datei_knopf.connect("clicked", datei_waehlen)
    kontext_knopf.connect("clicked", kontext_leeren)
    neu_knopf.connect("clicked", verlauf_leeren)
    banner.connect("response", lambda *_a: pruefen())

    # Dateien ins Fenster ziehen.
    def abgelegt(_widget, _kontext, _x, _y, daten, _info, _zeit) -> bool:
        for pfad in daten.splitlines():
            pfad = pfad.strip()
            if pfad.startswith("file://"):
                pfad = pfad[len("file://"):]
            if pfad and pfad not in zustand["dateien"]:
                zustand["dateien"].append(pfad[:400])
        anzeigen()
        return True

    fenster.drag_dest_set(
        Gtk.DestDefaults.ALL, [Gtk.TargetEntry.new("text/uri-list", 0, 0)], Gdk.DragAction.COPY
    )
    fenster.connect("drag-data-received", abgelegt)

    def poll() -> bool:
        text = eve.anfrage_nehmen()
        if text == eve.TOGGLE_TEXT:
            fenster.present()
        elif text:
            fenster.present()
            eingabe.set_text(text)
            senden()
        return True

    anzeigen()
    if frage:
        eingabe.set_text(frage)
    fenster.show_all()
    if not erlaubt:
        banner_text.set_text(sperr_hinweis)
        banner.set_visible(True)
    pruefen()
    if frage:
        GLib.idle_add(senden)
    GLib.timeout_add(POLL_MS, poll)
    Gtk.main()
    return 0


def _fehler_text(fehler: str, hinweis: str) -> str:
    teile = ["EVE konnte nicht antworten."]
    if fehler:
        teile.append(fehler)
    if hinweis:
        teile.append(hinweis)
    return "\n".join(teile)
