"""GTK-Fenster der Ruhe-Ecke. GTK wird erst in run() geladen."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from lucavis_core import config, effects, model, ruhe, ruhe_audio

CSS = b"""
window.lucavis-ruhe {
  background-image: linear-gradient(160deg, #070b14 0%, #16243d 55%, #2a1f3d 100%);
}
window.lucavis-ruhe label { color: #e6edf7; }
.lucavis-uhr { font-size: 64px; font-weight: 300; }
.lucavis-klein { color: #9fb2cc; }
button.lucavis-wahl:checked { background-image: linear-gradient(#4f9dff, #2f7de0); color: #0b1220; }
"""


def _css_laden(Gtk, Gdk) -> None:
    anbieter = Gtk.CssProvider()
    try:
        anbieter.load_from_data(CSS)
        bildschirm = Gdk.Screen.get_default()
        if bildschirm is not None:
            Gtk.StyleContext.add_provider_for_screen(
                bildschirm, anbieter, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
    except Exception:  # noqa: BLE001 - falsches CSS darf den Start nicht stoppen
        return


def _bildschirm_dimmen(faktor: float) -> bool:
    """Bildschirm ueber xrandr dimmen. Gibt False zurueck, wenn das nicht geht."""
    if shutil.which("xrandr") is None:
        return False
    try:
        ausgabe = subprocess.run(
            ["xrandr", "--query"], check=False, capture_output=True, text=True
        ).stdout
    except OSError:
        return False
    for zeile in ausgabe.splitlines():
        if " connected" in zeile:
            name = zeile.split()[0]
            try:
                subprocess.run(
                    ["xrandr", "--output", name, "--brightness", f"{faktor:.2f}"],
                    check=False,
                    capture_output=True,
                    text=True,
                )
            except OSError:
                return False
            return True
    return False


def _cache_pfad(sound: str) -> Path:
    basis = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(basis) / "lucavis" / f"ruhe-{sound}.wav"


def _wav_pfad(sound: str) -> Path:
    ziel = _cache_pfad(sound)
    if not ziel.is_file():
        ruhe_audio.write_wav(ziel, sound)
    return ziel


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Die Ruhe-Ecke braucht GTK. Ohne Bildschirm: lucavis-ruhe-ecke --status",
            file=sys.stderr,
        )
        return 2

    _css_laden(Gtk, Gdk)

    zustand = ruhe.load()
    zustand, hinweis_text = ruhe.resume_after_restart(zustand, time.time())
    halter: dict[str, object] = {"z": zustand, "prozess": None, "blende": None}
    still = {"an": False}

    fenster = Gtk.Window(title=f"Ruhe-Ecke {model.RUHE_VERSION}")
    fenster.set_wmclass("lucavis-ruhe-ecke", "Lucavis")
    fenster.get_style_context().add_class("lucavis-ruhe")
    fenster.set_default_size(760, 600)
    fenster.set_position(Gtk.WindowPosition.CENTER)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    rahmen.set_margin_top(28)
    rahmen.set_margin_bottom(28)
    rahmen.set_margin_start(32)
    rahmen.set_margin_end(32)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<big>Ruhe-Ecke</big>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    aufgabe_label = Gtk.Label()
    aufgabe_label.get_style_context().add_class("lucavis-klein")
    aufgabe_label.set_xalign(0.0)
    aufgabe_label.set_line_wrap(True)
    rahmen.pack_start(aufgabe_label, False, False, 0)

    uhr = Gtk.Label(label="")
    uhr.get_style_context().add_class("lucavis-uhr")
    uhr.set_xalign(0.0)
    rahmen.pack_start(uhr, False, False, 0)

    presets = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    preset_knoepfe: dict[int, object] = {}
    for minuten in ruhe.PRESET_MINUTES:
        knopf = Gtk.Button(label=f"{minuten} min")
        knopf.get_style_context().add_class("lucavis-wahl")
        presets.pack_start(knopf, False, False, 0)
        preset_knoepfe[minuten] = knopf
    rahmen.pack_start(presets, False, False, 0)

    lauf_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    start_knopf = Gtk.Button(label="Start")
    stop_knopf = Gtk.Button(label="Stop")
    aufwachen_knopf = Gtk.Button(label="Aufwachen")
    medien_knopf = Gtk.Button(label="Musik zur Ruhe-Ecke")
    lauf_box.pack_start(start_knopf, False, False, 0)
    lauf_box.pack_start(stop_knopf, False, False, 0)
    lauf_box.pack_start(medien_knopf, False, False, 0)
    lauf_box.pack_end(aufwachen_knopf, False, False, 0)
    rahmen.pack_start(lauf_box, False, False, 0)

    klang_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    klang_knoepfe: dict[str, object] = {}
    for key, label in ruhe.SOUNDS:
        knopf = Gtk.ToggleButton(label=label)
        knopf.get_style_context().add_class("lucavis-wahl")
        klang_box.pack_start(knopf, False, False, 0)
        klang_knoepfe[key] = knopf
    rahmen.pack_start(klang_box, False, False, 0)

    laut_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    laut_label = Gtk.Label(label="Lautstaerke")
    laut_label.get_style_context().add_class("lucavis-klein")
    anpassung = Gtk.Adjustment(value=float(zustand.volume), lower=0, upper=100,
                               step_increment=ruhe.VOLUME_STEP, page_increment=10, page_size=0)
    lautst_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=anpassung)
    lautst_scale.set_digits(0)
    lautst_scale.set_size_request(260, -1)
    laut_box.pack_start(laut_label, False, False, 0)
    laut_box.pack_start(lautst_scale, False, False, 0)
    rahmen.pack_start(laut_box, False, False, 0)

    schalter_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=24)
    klang_schalter = Gtk.Switch()
    klang_schalter.set_valign(Gtk.Align.CENTER)
    klang_label = Gtk.Label(label="Klang an")
    fokus_schalter = Gtk.Switch()
    fokus_schalter.set_valign(Gtk.Align.CENTER)
    fokus_label = Gtk.Label(label="Nicht stoeren")
    schalter_box.pack_start(klang_label, False, False, 0)
    schalter_box.pack_start(klang_schalter, False, False, 0)
    schalter_box.pack_start(fokus_label, False, False, 0)
    schalter_box.pack_start(fokus_schalter, False, False, 0)
    rahmen.pack_start(schalter_box, False, False, 0)

    hinweis = Gtk.Label(label=hinweis_text or model.RUHE_HINWEIS)
    hinweis.get_style_context().add_class("lucavis-klein")
    hinweis.set_xalign(0.0)
    hinweis.set_line_wrap(True)
    rahmen.pack_start(hinweis, False, False, 0)

    def speichern() -> None:
        ruhe.save(halter["z"])  # type: ignore[arg-type]

    def fokus_anwenden(z: ruhe.Zustand) -> None:
        effects.apply([ruhe.focus_effect(z)], config.home_dir())

    def anzeigen() -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        jetzt = time.time()
        still["an"] = True
        if z.timer_ends_at is not None:
            uhr.set_text(ruhe.format_remaining(ruhe.remaining_seconds(z, jetzt)))
        elif z.finished:
            uhr.set_text("Zeit ist um")
        else:
            uhr.set_text(ruhe.minutes_label(z.minutes))
        start_knopf.set_sensitive(not ruhe.timer_running(z, jetzt))
        stop_knopf.set_sensitive(z.timer_ends_at is not None)
        klang_schalter.set_active(z.sound_on)
        fokus_schalter.set_active(z.focus_on)
        if z.titel:
            aufgabe_label.set_text(f"Aufgabe: {z.titel}")
            aufgabe_label.show()
        else:
            aufgabe_label.hide()
        for key, knopf in klang_knoepfe.items():
            knopf.set_active(key == z.sound)
        for minuten, knopf in preset_knoepfe.items():
            knopf.set_sensitive(z.timer_ends_at is None)
        still["an"] = False

    def klang_stoppen() -> None:
        prozess = halter["prozess"]
        halter["prozess"] = None
        if prozess is None:
            return
        try:
            prozess.terminate()  # type: ignore[union-attr]
        except OSError:
            pass

    def klang_starten() -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        if not z.sound_on or z.volume <= 0:
            return
        spieler = ruhe.player_for([k for k in ruhe.PLAYERS if shutil.which(k)])
        if spieler is None:
            hinweis.set_text("Kein Abspielprogramm fuer Klang gefunden (paplay oder aplay).")
            return
        try:
            pfad = _wav_pfad(z.sound)
        except OSError as fehler:
            hinweis.set_text(f"Klangdatei konnte nicht erzeugt werden: {fehler}")
            return
        try:
            halter["prozess"] = subprocess.Popen(
                ruhe.player_command(spieler, pfad, z.volume),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as fehler:
            hinweis.set_text(f"Klang startet nicht: {fehler}")

    def klang_neu() -> None:
        klang_stoppen()
        klang_starten()

    def uebernehmen(neu: ruhe.Zustand, meldung: str = "") -> None:
        alt = halter["z"]
        assert isinstance(alt, ruhe.Zustand)
        halter["z"] = neu
        speichern()
        if alt.focus_on != neu.focus_on:
            fokus_anwenden(neu)
        if meldung:
            hinweis.set_text(meldung)
        anzeigen()

    def aufwachen(*_args) -> bool:
        halter["blende"] = None
        fenster.set_opacity(1.0)
        _bildschirm_dimmen(1.0)
        return False

    def blenden() -> None:
        if halter["blende"] is not None:
            return
        schritte = ruhe.fade_schedule()
        halter["blende"] = schritte
        _bildschirm_dimmen(0.35)

        def schritt() -> bool:
            liste = halter["blende"]
            if not liste:
                halter["blende"] = None
                return False
            fenster.set_opacity(liste.pop(0))
            return True

        GLib.timeout_add(ruhe.fade_interval_ms(), schritt)

    def medien_oeffnen(_knopf) -> None:
        try:
            subprocess.Popen(
                ["lucavis-medien-ecke"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            hinweis.set_text("Medien-Ecke ist offen. Nur lokale Dateien.")
        except OSError as fehler:
            hinweis.set_text(f"Medien-Ecke startet nicht: {fehler}")

    def preset_geklickt(knopf, minuten: int) -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        uebernehmen(*ruhe.set_minutes(z, minuten))

    def start_geklickt(_knopf) -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        neu, meldung = ruhe.start_timer(z, time.time())
        uebernehmen(neu, meldung)
        fokus_anwenden(neu)
        klang_neu()

    def stop_geklickt(_knopf) -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        neu, meldung = ruhe.stop_timer(z, time.time())
        uebernehmen(neu, meldung)
        fokus_anwenden(neu)
        klang_stoppen()
        aufwachen()

    def klang_geklickt(knopf, key: str) -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        if not knopf.get_active():
            anzeigen()
            return
        neu, meldung = ruhe.set_sound(z, key)
        uebernehmen(neu, meldung)
        klang_neu()

    def lautst_geaendert(skala) -> None:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        neu, meldung = ruhe.set_volume(z, skala.get_value())
        if neu.volume == z.volume:
            return
        uebernehmen(neu, meldung)
        klang_neu()

    def klang_geschaltet(schalter, _zustand) -> None:
        if still["an"]:
            return
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        neu, meldung = ruhe.toggle_sound(z)
        uebernehmen(neu, meldung)
        klang_neu()

    def fokus_geschaltet(schalter, _zustand) -> None:
        if still["an"]:
            return
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        neu, meldung = ruhe.set_focus(z, schalter.get_active())
        uebernehmen(neu, meldung)

    def tick() -> bool:
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        jetzt = time.time()
        neu, meldung = ruhe.tick(z, jetzt)
        if meldung:
            halter["z"] = neu
            speichern()
            klang_stoppen()
            fokus_anwenden(neu)
            hinweis.set_text(meldung)
            anzeigen()
            blenden()
        elif neu != z:
            halter["z"] = neu
            speichern()
            anzeigen()
        else:
            anzeigen()
        prozess = halter["prozess"]
        if neu.sound_on and prozess is not None and prozess.poll() is not None:  # type: ignore[union-attr]
            klang_starten()
        return True

    def beenden(*_args) -> None:
        klang_stoppen()
        _bildschirm_dimmen(1.0)
        z = halter["z"]
        assert isinstance(z, ruhe.Zustand)
        ruhe.save(z)
        Gtk.main_quit()

    for minuten, knopf in preset_knoepfe.items():
        knopf.connect("clicked", preset_geklickt, minuten)
    start_knopf.connect("clicked", start_geklickt)
    stop_knopf.connect("clicked", stop_geklickt)
    aufwachen_knopf.connect("clicked", aufwachen)
    medien_knopf.connect("clicked", medien_oeffnen)
    for key, knopf in klang_knoepfe.items():
        knopf.connect("toggled", klang_geklickt, key)
    lautst_scale.connect("value-changed", lautst_geaendert)
    klang_schalter.connect("notify::active", klang_geschaltet)
    fokus_schalter.connect("notify::active", fokus_geschaltet)
    fenster.connect("destroy", beenden)
    fenster.connect("button-press-event", aufwachen)
    fenster.connect("key-press-event", aufwachen)

    anzeigen()
    fokus_anwenden(zustand)
    if zustand.sound_on:
        klang_starten()
    GLib.timeout_add(1000, tick)
    fenster.show_all()
    Gtk.main()
    return 0
