"""GTK-Fenster "EVE einrichten". GTK wird erst in run() geladen.

Drei Schritte, einer nach dem anderen:

1. Ollama fehlt: Erklaerung, der genaue Befehl, "Befehl kopieren", "Erneut
   pruefen".
2. Ollama laeuft, Modell fehlt: Modelle zeigen, Empfehlung hervorheben,
   ``ollama pull`` mit Fortschritt und Abbrechen (Groesse vorher).
3. Fertig: "EVE ist bereit" mit Modell und Beispielsatz.

Dazu der zweite Weg: eigener Endpoint, Modellname und Key. Der Key geht in den
Schluesselbund; danach ein echter Testaufruf, dessen Antwort im Klartext steht.

Die Logik liegt in ``lucavis_core.eve_einrichten``. Diese Datei zeichnet nur.
"""

from __future__ import annotations

import sys
import threading

from lucavis_core import eve, eve_einrichten, profil

TITEL = "EVE einrichten"


def fenster_titel() -> str:
    return f"{TITEL} – Lucavis"


def schritt_titel(zustand: eve_einrichten.Zustand) -> str:
    """Die Ueberschrift des aktuellen Schritts."""
    if zustand.schritt() == eve_einrichten.SCHRITT_OLLAMA:
        return "Schritt 1 von 3: Ollama fehlt"
    if zustand.schritt() == eve_einrichten.SCHRITT_MODELL:
        return "Schritt 2 von 3: Modell fehlt"
    return "Schritt 3 von 3: EVE ist bereit"


def modell_zeilen(zustand: eve_einrichten.Zustand) -> list[str]:
    """Die Modelle als Text, die Empfehlung zuerst und markiert."""
    zeilen = []
    for name in zustand.modelle:
        marke = " (empfohlen)" if eve_einrichten.empfohlen(name) else ""
        zeilen.append(f"{name}{marke}")
    return zeilen


def kosten_text(zustand: eve_einrichten.Zustand) -> str:
    """Was der Download kostet, bevor er startet."""
    return (
        f"{zustand.cfg.modell}: {eve_einrichten.groesse_text(zustand.cfg.modell)}. "
        "Der Download laeuft nur nach einem Klick und laesst sich abbrechen."
    )


def fortschritt_text(zeile: str) -> str:
    """Eine Zeile Ausgabe fuer die Anzeige. Leer bleibt leer."""
    return (zeile or "").strip()[:200]


def run() -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-eve-einrichten --pruefen, --json, --befehl",
            file=sys.stderr,
        )
        return 2

    cfg = eve.load()
    erlaubt, sperr_hinweis = eve_einrichten.profil_ok(profil.load().profile)

    fenster = Gtk.Window(title=fenster_titel())
    fenster.set_wmclass("lucavis-eve-einrichten", "Lucavis")
    fenster.set_default_size(640, 560)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    aussen.set_margin_top(22)
    aussen.set_margin_bottom(18)
    aussen.set_margin_start(24)
    aussen.set_margin_end(24)
    fenster.add(aussen)

    if not erlaubt:
        hinweis = Gtk.Label(label=sperr_hinweis)
        hinweis.set_line_wrap(True)
        hinweis.set_xalign(0)
        aussen.pack_start(hinweis, False, False, 0)
        knopf = Gtk.Button(label="Schliessen")
        knopf.connect("clicked", lambda *_a: fenster.destroy())
        aussen.pack_start(knopf, False, False, 0)
        fenster.show_all()
        Gtk.main()
        return 1

    kopf = Gtk.Label()
    kopf.set_markup("<big><b>EVE einrichten</b></big>")
    kopf.set_xalign(0)
    aussen.pack_start(kopf, False, False, 0)

    stand = Gtk.Label()
    stand.set_xalign(0)
    stand.set_line_wrap(True)
    aussen.pack_start(stand, False, False, 0)

    inhalt = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    aussen.pack_start(inhalt, True, True, 0)

    cfg_halter = {"cfg": cfg}

    def leeren() -> None:
        for kind in inhalt.get_children():
            inhalt.remove(kind)

    def zeige_lage(neu: eve_einrichten.Zustand | None = None) -> None:
        zustand = neu or eve_einrichten.zustand(cfg_halter["cfg"])
        leeren()
        kopf.set_markup(f"<big><b>{schritt_titel(zustand)}</b></big>")
        stand.set_text("")
        if zustand.schritt() == eve_einrichten.SCHRITT_OLLAMA:
            baue_ollama(zustand)
        elif zustand.schritt() == eve_einrichten.SCHRITT_MODELL:
            baue_modell(zustand)
        else:
            baue_fertig(zustand)

    def knopf(text: str, aktion, stil: str = "") -> "Gtk.Button":
        neu = Gtk.Button(label=text)
        if stil == "vorschlag":
            neu.get_style_context().add_class("suggested-action")
        neu.connect("clicked", lambda *_a: aktion())
        return neu

    def baue_ollama(zustand: eve_einrichten.Zustand) -> None:
        for zeile in eve_einrichten.installations_text():
            label = Gtk.Label(label=zeile)
            label.set_xalign(0)
            label.set_line_wrap(True)
            if zeile.strip().startswith("curl") or zeile.strip().startswith("ollama"):
                label.set_selectable(True)
            inhalt.pack_start(label, False, False, 0)
        zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        def kopieren() -> None:
            ablage = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            ablage.set_text(eve_einrichten.befehl_kopieren(), -1)
            ablage.store()
            stand.set_text("Befehl kopiert. Im Terminal einsetzen und ausfuehren.")

        zeile.pack_start(knopf("Befehl kopieren", kopieren), False, False, 0)
        zeile.pack_start(knopf("Erneut pruefen", lambda: zeige_lage()), False, False, 0)
        inhalt.pack_start(zeile, False, False, 0)
        seite = Gtk.Label()
        seite.set_markup(
            f'<a href="{eve_einrichten.download_seite()}">'
            f"{eve_einrichten.download_seite()}</a>"
        )
        seite.set_xalign(0)
        inhalt.pack_start(seite, False, False, 0)
        inhalt.pack_start(knopf("Ich habe einen eigenen Schluessel", schluessel_dialog),
                          False, False, 0)

    def baue_modell(zustand: eve_einrichten.Zustand) -> None:
        # Auswahl: das fehlende Modell zum Herunterladen, die vorhandenen zum
        # direkten Benutzen. Beides steht zur Wahl, die Empfehlung zuerst.
        ziel = zustand.cfg.modell
        kandidaten = [ziel] + [n for n in zustand.modelle if n != ziel]
        wahl = {"name": ziel}
        kasten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        gruppe = None
        for name in kandidaten:
            vorhanden = name in zustand.modelle
            beschriftung = name + (" (vorhanden)" if vorhanden else
                                   f" (herunterladen, {eve_einrichten.MODELL_GROESSE})")
            knopf_ = Gtk.RadioButton.new_with_label_from_widget(gruppe, beschriftung)
            if gruppe is None:
                gruppe = knopf_
                knopf_.set_active(True)
            if eve_einrichten.empfohlen(name):
                knopf_.set_markup(f"<b>{beschriftung}</b>")
            knopf_.connect("toggled",
                           lambda k, n=name: wahl.__setitem__("name", n) if k.get_active() else None)
            kasten.pack_start(knopf_, False, False, 0)
        inhalt.pack_start(kasten, False, False, 0)
        groesse = Gtk.Label(label=kosten_text(zustand))
        groesse.set_xalign(0)
        groesse.set_line_wrap(True)
        inhalt.pack_start(groesse, False, False, 0)

        balken = Gtk.ProgressBar()
        inhalt.pack_start(balken, False, False, 0)
        ausgabe = Gtk.Label(label="")
        ausgabe.set_xalign(0)
        ausgabe.set_line_wrap(True)
        ausgabe.set_ellipsize(3)
        inhalt.pack_start(ausgabe, False, False, 0)

        lauf_halter: dict[str, eve_einrichten.PullLauf | None] = {"lauf": None}
        knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        def starten() -> None:
            name = wahl["name"]
            if name in zustand.modelle:
                # Schon da: nur merken und weiterpruefen, kein Download.
                neue_cfg = zustand.cfg.with_(modell=eve.normalisiere_modell(name))
                eve.save(neue_cfg)
                cfg_halter["cfg"] = neue_cfg
                zeige_lage()
                return
            if name != zustand.cfg.modell:
                neue_cfg = zustand.cfg.with_(modell=eve.normalisiere_modell(name))
                eve.save(neue_cfg)
                cfg_halter["cfg"] = neue_cfg
            lauf = eve_einrichten.PullLauf(name)
            lauf_halter["lauf"] = lauf
            try:
                lauf.starten()
            except (FileNotFoundError, OSError):
                ausgabe.set_text("ollama ist nicht installiert. Zurueck zu Schritt 1.")
                return
            starten_knopf.set_sensitive(False)
            abbrechen_knopf.set_sensitive(True)
            ausgabe.set_text("Download laeuft ...")

            def lesen() -> None:
                for zeile in lauf.zeilen():
                    wert = eve_einrichten.prozent(zeile)
                    GLib.idle_add(_fortschritt, balken, ausgabe, zeile, wert)
                GLib.idle_add(_ende, lauf, balken, ausgabe, starten_knopf, abbrechen_knopf)

            threading.Thread(target=lesen, daemon=True).start()

        def abbrechen() -> None:
            lauf = lauf_halter["lauf"]
            if lauf is not None:
                lauf.abbrechen()
            ausgabe.set_text("Abgebrochen. Das Modell ist nicht fertig geladen.")
            starten_knopf.set_sensitive(True)
            abbrechen_knopf.set_sensitive(False)

        starten_knopf = knopf("Weiter", starten, "vorschlag")
        abbrechen_knopf = knopf("Abbrechen", abbrechen)
        abbrechen_knopf.set_sensitive(False)
        knoepfe.pack_start(starten_knopf, False, False, 0)
        knoepfe.pack_start(abbrechen_knopf, False, False, 0)
        inhalt.pack_start(knoepfe, False, False, 0)
        inhalt.pack_start(knopf("Ich habe einen eigenen Schluessel", schluessel_dialog),
                          False, False, 0)

        def _fortschritt(balken_, ausgabe_, zeile: str, wert: int | None) -> bool:
            text = fortschritt_text(zeile)
            if text:
                ausgabe_.set_text(text)
            if wert is not None:
                balken_.set_fraction(wert / 100.0)
            return False

        def _ende(lauf, balken_, ausgabe_, starten_, abbrechen_) -> bool:
            balken_.set_fraction(1.0 if lauf.fertig() else 0.0)
            starten_.set_sensitive(True)
            abbrechen_.set_sensitive(False)
            if lauf.abgebrochen:
                return False
            if lauf.fertig():
                ausgabe_.set_text("Modell geladen. EVE prueft ...")
                zeige_lage()
            else:
                ausgabe_.set_text("Der Download ist nicht durchgelaufen. Nochmal versuchen?")
            return False

    def baue_fertig(zustand: eve_einrichten.Zustand) -> None:
        for zeile in eve_einrichten.bereit_text(zustand.cfg):
            label = Gtk.Label(label=zeile)
            label.set_xalign(0)
            label.set_line_wrap(True)
            if zeile.startswith("Zum Ausprobieren"):
                label.set_selectable(True)
            inhalt.pack_start(label, False, False, 0)
        inhalt.pack_start(knopf("Fertig, EVE oeffnen", lambda: fenster.destroy(),
                                "vorschlag"), False, False, 0)
        inhalt.pack_start(knopf("Ich habe einen eigenen Schluessel", schluessel_dialog),
                          False, False, 0)

    def schluessel_dialog() -> None:
        dialog = Gtk.Dialog(title="Eigener Schluessel", transient_for=fenster, modal=True)
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL,
                           "Speichern und testen", Gtk.ResponseType.OK)
        rasten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        rasten.set_border_width(12)
        dialog.get_content_area().add(rasten)

        def feld(beschriftung: str, wert: str, geheim: bool = False) -> "Gtk.Entry":
            zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            label = Gtk.Label(label=beschriftung)
            label.set_size_request(110, -1)
            label.set_xalign(0)
            zeile.pack_start(label, False, False, 0)
            eintrag = Gtk.Entry()
            eintrag.set_text(wert)
            eintrag.set_visibility(not geheim)
            eintrag.set_hexpand(True)
            zeile.pack_start(eintrag, True, True, 0)
            rasten.pack_start(zeile, False, False, 0)
            return eintrag

        aktuell = cfg_halter["cfg"]
        endpoint_feld = feld("Endpoint", aktuell.endpoint)
        modell_feld = feld("Modell", aktuell.modell)
        key_feld = feld("Key", "", geheim=True)
        ergebnis = Gtk.Label(label="")
        ergebnis.set_xalign(0)
        ergebnis.set_line_wrap(True)
        ergebnis.set_selectable(True)
        rasten.pack_start(ergebnis, False, False, 0)
        rasten.show_all()

        antwort = dialog.run()
        if antwort != Gtk.ResponseType.OK:
            dialog.destroy()
            return
        endpoint = eve.normalisiere_endpoint(endpoint_feld.get_text())
        neu = eve.Konfiguration(
            endpoint=endpoint,
            modell=eve.normalisiere_modell(modell_feld.get_text()),
            art=eve.normalisiere_art("", endpoint),
        )
        key = key_feld.get_text().strip()
        ok, datei_text, key_text = eve_einrichten.speichern(neu, key)
        cfg_halter["cfg"] = neu
        dialog.destroy()
        stand.set_text(f"{datei_text} {key_text}")
        leeren()

        warten = Gtk.Label(label="Testaufruf laeuft ...")
        warten.set_xalign(0)
        inhalt.pack_start(warten, False, False, 0)

        def testen() -> None:
            antwort_ = eve_einrichten.key_pruefen(neu, key)
            GLib.idle_add(_test_zeigen, antwort_)

        def _test_zeigen(antwort_: eve.Antwort) -> bool:
            leeren()
            if antwort_.ok:
                titel = Gtk.Label()
                titel.set_markup("<b>Der Endpoint antwortet:</b>")
                titel.set_xalign(0)
                inhalt.pack_start(titel, False, False, 0)
                text = Gtk.Label(label=antwort_.text)
                text.set_xalign(0)
                text.set_line_wrap(True)
                text.set_selectable(True)
                inhalt.pack_start(text, False, False, 0)
            else:
                titel = Gtk.Label()
                titel.set_markup("<b>Der Testaufruf ist gescheitert:</b>")
                titel.set_xalign(0)
                inhalt.pack_start(titel, False, False, 0)
                for teil in (antwort_.fehler, antwort_.hinweis):
                    if teil:
                        label = Gtk.Label(label=teil)
                        label.set_xalign(0)
                        label.set_line_wrap(True)
                        inhalt.pack_start(label, False, False, 0)
            inhalt.pack_start(knopf("Weiter", lambda: zeige_lage()), False, False, 0)
            inhalt.show_all()
            return False

        threading.Thread(target=testen, daemon=True).start()
        inhalt.show_all()
        if not ok:
            stand.set_text(key_text)

    zeige_lage()
    fenster.show_all()
    Gtk.main()
    return 0
