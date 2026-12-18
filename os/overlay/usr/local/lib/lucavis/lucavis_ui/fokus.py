"""GTK-Fenster des Fokus-Modus. GTK wird erst in run() geladen.

Der Schalter sichert vor dem Abschalten alle Werte (lucavis_core.fokus), zeigt
einen Countdown und schreibt nach dem Ende in die Tagesstatistik. Im Profil
Feierabend ist der Schalter gesperrt; die Statistik bleibt lesbar.

Bleibt eine Sitzung nach einem Absturz haengen, fragt das Fenster beim Start,
ob es die alten Werte zurueckholen soll.
"""

from __future__ import annotations

import subprocess
import sys
import time

from lucavis_core import fokus, model, profil


def _hinweis(Gtk, fenster, text: str, frage: bool = False) -> bool:
    dialog = Gtk.MessageDialog(
        transient_for=fenster,
        modal=True,
        message_type=Gtk.MessageType.QUESTION if frage else Gtk.MessageType.INFO,
        buttons=Gtk.ButtonsType.YES_NO if frage else Gtk.ButtonsType.OK,
        text=text,
    )
    antwort = dialog.run()
    dialog.destroy()
    return antwort == Gtk.ResponseType.YES


def _ton_abspielen() -> str:
    """Kurzer Zweiklang. Ohne Abspieler bleibt es still; das wird gemeldet."""
    ziel = fokus.state_path().parent / "fokus-ende.wav"
    try:
        fokus.ton_schreiben(ziel)
    except OSError:
        return "Kein Ton: Datei nicht schreibbar."
    befehl = fokus.ton_befehl(ziel)
    if not befehl:
        return "Kein Ton: paplay und aplay fehlen."
    try:
        subprocess.Popen(befehl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as fehler:
        return f"Kein Ton: {fehler}"
    return "Ton gespielt."


def _melden(text: str) -> None:
    try:
        subprocess.Popen(
            ["notify-send", "Fokus-Modus", text],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return


def run() -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-fokus --kurz, --aus, --statistik",
            file=sys.stderr,
        )
        return 2

    def runner(cmd: list[str]) -> tuple[int, str]:
        try:
            ergebnis = subprocess.run(cmd, check=False, capture_output=True, text=True)
        except (FileNotFoundError, PermissionError, OSError):
            return 127, "Befehl nicht gefunden"
        return ergebnis.returncode, ergebnis.stdout

    zustand = fokus.load()
    profil_key = profil.load().profile
    erlaubt, sperr_hinweis = fokus.profil_erlaubt(profil_key)

    fenster = Gtk.Window(title=f"Lucavis-Fokus {model.FOKUS_VERSION}")
    fenster.set_default_size(560, 460)
    fenster.set_border_width(20)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    kopf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    fenster.add(kopf)

    titel = Gtk.Label()
    titel.set_markup("<big><b>Fokus-Modus</b></big>")
    titel.set_xalign(0)
    kopf.pack_start(titel, False, False, 0)

    hinweis = Gtk.Label(label=model.FOKUS_HINWEIS)
    hinweis.set_line_wrap(True)
    hinweis.set_xalign(0)
    kopf.pack_start(hinweis, False, False, 0)

    if not erlaubt:
        sperre = Gtk.Label()
        sperre.set_markup(f"<b>{GLib.markup_escape_text(sperr_hinweis)}</b>")
        sperre.set_line_wrap(True)
        sperre.set_xalign(0)
        kopf.pack_start(sperre, False, False, 0)

    # Reiter: Fokus und Statistik.
    reiter = Gtk.Notebook()
    kopf.pack_start(reiter, True, True, 6)

    seite = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    seite.set_border_width(12)
    reiter.append_page(seite, Gtk.Label(label="Fokus"))

    gruppe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    wahl: dict[str, object] = {}
    beschriftung = {
        "kurz": "Kurz, 25 Min.",
        "tief": "Tief, 50 Min.",
        "frei": "Frei, ohne Ende",
    }
    for key, _minuten in fokus.LAENGEN:
        knopf = Gtk.RadioButton.new_with_label_from_widget(
            wahl.get("kurz"), beschriftung.get(key, key)
        )
        knopf.set_sensitive(erlaubt)
        gruppe.pack_start(knopf, False, False, 0)
        wahl[key] = knopf
    seite.pack_start(gruppe, False, False, 0)

    status = Gtk.Label(label=fokus.kurz_stand(zustand, time.time()))
    status.set_xalign(0)
    status.set_line_wrap(True)
    seite.pack_start(status, False, False, 0)

    knoepfe = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    seite.pack_start(knoepfe, False, False, 0)

    start_knopf = Gtk.Button(label="Fokus starten")
    start_knopf.set_sensitive(erlaubt and zustand.start is None)
    knoepfe.pack_start(start_knopf, False, False, 0)

    stopp_knopf = Gtk.Button(label="Fokus beenden")
    stopp_knopf.set_sensitive(zustand.start is not None)
    knoepfe.pack_start(stopp_knopf, False, False, 0)

    protokoll = Gtk.Label(label="")
    protokoll.set_xalign(0)
    protokoll.set_line_wrap(True)
    seite.pack_start(protokoll, False, False, 0)

    stat_seite = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    stat_seite.set_border_width(12)
    reiter.append_page(stat_seite, Gtk.Label(label="Statistik"))

    stat_text = Gtk.TextView()
    stat_text.set_editable(False)
    stat_text.set_monospace(True)
    stat_text.set_cursor_visible(False)
    rahmen = Gtk.ScrolledWindow()
    rahmen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    rahmen.add(stat_text)
    stat_seite.pack_start(rahmen, True, True, 0)

    def statistik_zeigen() -> None:
        puffer = stat_text.get_buffer()
        puffer.set_text("\n".join(fokus.statistik_text(zustand)))

    def anzeigen(meldung: str = "") -> None:
        nicht_mehr = zustand.start is None
        start_knopf.set_sensitive(erlaubt and nicht_mehr)
        stopp_knopf.set_sensitive(not nicht_mehr)
        for knopf in wahl.values():
            knopf.set_sensitive(erlaubt and nicht_mehr)
        status.set_text(fokus.kurz_stand(zustand, time.time()))
        if meldung:
            protokoll.set_text(meldung)
        statistik_zeigen()

    def speichern() -> None:
        try:
            fokus.save(zustand)
        except OSError as fehler:
            protokoll.set_text(f"Speichern gescheitert: {fehler}")

    def tick() -> bool:
        nonlocal zustand
        neu, fertig, protokoll_zeilen = fokus.ablauf(zustand, runner, time.time())
        if fertig:
            zustand = neu
            speichern()
            ton = _ton_abspielen()
            _melden(f"Sitzung beendet. {fokus.statistik_text(zustand)[-1]}")
            anzeigen("Sitzung beendet.\n" + "\n".join(protokoll_zeilen) + f"\n{ton}")
            _hinweis(Gtk, fenster, "Die Fokus-Sitzung ist zu Ende. Der alte Zustand ist zurueck.")
        else:
            zustand = neu
            status.set_text(fokus.kurz_stand(zustand, time.time()))
        return True

    def starten(knopf) -> None:
        nonlocal zustand
        laenge = "kurz"
        for key, objekt in wahl.items():
            if objekt.get_active():
                laenge = key
        zustand, zeilen = fokus.start(zustand, laenge, runner, time.time())
        speichern()
        anzeigen("\n".join(zeilen))

    def beenden(knopf) -> None:
        nonlocal zustand
        zustand, zeilen = fokus.stop(zustand, runner, time.time())
        speichern()
        anzeigen("\n".join(zeilen))

    start_knopf.connect("clicked", starten)
    stopp_knopf.connect("clicked", beenden)

    # Nach einem Absturz: alte Werte anbieten, bevor etwas Neues passiert.
    if fokus.angebot(zustand):
        if _hinweis(Gtk, fenster, fokus.angebot(zustand), frage=True):
            zustand, zeilen = fokus.wiederherstellen(zustand, runner, time.time())
            speichern()
            anzeigen("\n".join(zeilen))

    anzeigen()
    fenster.show_all()
    GLib.timeout_add(1000, tick)
    Gtk.main()
    return 0
