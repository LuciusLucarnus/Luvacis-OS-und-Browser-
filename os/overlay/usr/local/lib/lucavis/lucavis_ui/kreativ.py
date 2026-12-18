"""Kreativ-Seite: was jede App macht, wie gross sie ist, wie sie sich aktualisiert.

Die Seite ist rein lokal. Sie laedt keine Web-Ressource, keine Web-Ansicht,
kein Bild aus dem Netz. Nur der Knopf "Web-App oeffnen" startet den Browser, und
nur wenn du ihn drueckst.

Der Launcher liegt im Image. Die drei grossen Apps sind es nicht: zusammen
396,9 MB Download und rund 1,2 GB installiert, dazu die Laufzeitumgebung.
Darum oeffnet "Kreativ-Apps installieren" zuerst einen Plan mit Groessen und
laedt erst nach einem deutlichen Ja.
"""

from __future__ import annotations

import sys
import threading

from lucavis_core import kreativ, model


def fenster_titel() -> str:
    return f"Kreativ {model.KREATIV_VERSION}"


def kopf_text() -> str:
    return ("Malen, zeichnen, schneiden, gestalten. Alles laeuft auf diesem Rechner. "
            "Kein Konto, keine Anmeldung, keine Messdaten von Lucavis.")


def launcher_text() -> str:
    ok, text = kreativ.launcher_geprueft()
    if ok:
        return (f"ArtCraft Launcher {kreativ.LAUNCHER_VERSION} ist dabei "
                f"({kreativ.mb(kreativ.LAUNCHER_BYTES)}). Er startet ohne Netz; "
                "Apps holt er nur auf deinen Klick.")
    return text


def studio_text() -> str:
    return kreativ.STUDIO_TEXT


def app_zeile(app: kreativ.App) -> str:
    marke = "mitgeliefert" if app.mitgeliefert else "ueber den Launcher"
    reif = f", {app.reifegrad}" if app.reifegrad else ""
    return f"{app.name}: {app.macht} {app.groesse_text()} ({marke}{reif})."


def gruppen_zeilen() -> list[tuple[str, list[str]]]:
    return [(gruppe, [app_zeile(app) for app in apps])
            for gruppe, apps in kreativ.gruppen().items()]


def plan_zeilen() -> list[str]:
    return [str(zeile) for zeile in kreativ.installationsplan()["zeilen"]]


def plan_summe() -> str:
    plan = kreativ.installationsplan()
    return (f"Zusammen {plan['download_text']} Download, "
            f"{plan['installiert_text']} installiert. " + str(plan["hinweis"]))


def run() -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-kreativ --liste, --status, --studio, --json",
            file=sys.stderr,
        )
        return 2

    fenster = Gtk.Window(title=fenster_titel())
    fenster.set_wmclass("lucavis-kreativ", "Lucavis")
    fenster.set_default_size(820, 700)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    aussen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    aussen.set_margin_top(18)
    aussen.set_margin_bottom(14)
    aussen.set_margin_start(20)
    aussen.set_margin_end(20)
    fenster.add(aussen)

    titel = Gtk.Label()
    titel.set_markup("<b>Kreativ</b>")
    titel.set_xalign(0)
    aussen.pack_start(titel, False, False, 0)

    kopf = Gtk.Label(label=kopf_text())
    kopf.set_xalign(0)
    kopf.set_line_wrap(True)
    aussen.pack_start(kopf, False, False, 0)

    seiten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.add(seiten)
    aussen.pack_start(rollen, True, True, 0)

    def abschnitt(text: str) -> None:
        marke = Gtk.Label()
        marke.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
        marke.set_xalign(0)
        marke.set_margin_top(8)
        seiten.pack_start(marke, False, False, 0)

    def zeile(text: str, klein: bool = False) -> None:
        label = Gtk.Label(label=text)
        label.set_xalign(0)
        label.set_line_wrap(True)
        if klein:
            label.get_style_context().add_class("dim-label")
        seiten.pack_start(label, False, False, 0)

    def starte_launcher(_knopf) -> None:
        ok, text = kreativ.launcher_starten()
        stand.set_text(text if ok else text)

    abschnitt("ArtCraft Launcher")
    zeile(launcher_text())
    kasten = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    seiten.pack_start(kasten, False, False, 0)
    launcher_knopf = Gtk.Button(label="ArtCraft Launcher oeffnen")
    launcher_knopf.connect("clicked", starte_launcher)
    kasten.pack_start(launcher_knopf, False, False, 0)
    pruef_knopf = Gtk.Button(label="Pruefen")
    pruef_knopf.connect("clicked", lambda *_a: stand.set_text(kreativ.launcher_geprueft()[1]))
    kasten.pack_start(pruef_knopf, False, False, 0)

    for gruppe, zeilen in gruppen_zeilen():
        abschnitt(gruppe)
        for text in zeilen:
            zeile(text)

    abschnitt("Kreativ-Apps installieren")
    for text in plan_zeilen():
        zeile(text)
    zeile(plan_summe(), klein=True)

    def dialog() -> None:
        dlg = Gtk.Dialog(title="Kreativ-Apps installieren", transient_for=fenster, modal=True)
        dlg.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Installieren", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.CANCEL)
        kasten2 = dlg.get_content_area()
        kasten2.set_spacing(8)
        kasten2.set_margin_top(12)
        kasten2.set_margin_bottom(12)
        kasten2.set_margin_start(14)
        kasten2.set_margin_end(14)
        for text in plan_zeilen():
            label = Gtk.Label(label=text)
            label.set_xalign(0)
            kasten2.add(label)
        summe = Gtk.Label(label=plan_summe())
        summe.set_xalign(0)
        summe.set_line_wrap(True)
        kasten2.add(summe)
        dlg.show_all()
        antwort = dlg.run()
        dlg.destroy()
        if antwort != Gtk.ResponseType.OK:
            stand.set_text("Nichts geladen.")
            return
        stand.set_text("Download laeuft. Das kann einige Minuten dauern ...")

        def arbeite() -> None:
            ok, text = kreativ.installieren(kreativ.empfohlene(), ja=True)
            GLib.idle_add(lambda: stand.set_text(text) and False)

        threading.Thread(target=arbeite, daemon=True).start()

    install_knopf = Gtk.Button(label="Kreativ-Apps installieren ...")
    install_knopf.connect("clicked", lambda *_a: dialog())
    seiten.pack_start(install_knopf, False, False, 0)

    abschnitt("ArtCraft Studio")
    zeile(studio_text())

    def web_app(_knopf) -> None:
        import webbrowser

        webbrowser.open(kreativ.STUDIO_URL)

    web_knopf = Gtk.Button(label="Web-App im Browser oeffnen")
    web_knopf.set_tooltip_text(kreativ.STUDIO_URL)
    web_knopf.connect("clicked", web_app)
    seiten.pack_start(web_knopf, False, False, 0)

    abschnitt("Aktualisieren")
    zeile("Der Launcher fragt nach Updates, aber nur wenn du ihn startest. "
          "Lucavis selbst prueft hier nichts und sendet nichts.")

    stand = Gtk.Label(label="")
    stand.set_xalign(0)
    stand.set_line_wrap(True)
    stand.get_style_context().add_class("dim-label")
    aussen.pack_start(stand, False, False, 0)

    fenster.show_all()
    Gtk.main()
    return 0
