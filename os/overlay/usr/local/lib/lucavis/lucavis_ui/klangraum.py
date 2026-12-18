"""GTK-Fenster des Klangraums. GTK wird erst in run() geladen.

Sechs Spuren, jede mit eigenem Pegel. Die Klaenge erzeugt
lucavis_core.klangraum im Programm; dieses Fenster mischt sie in kurzen
Stuecken und schreibt die Rohdaten an paplay oder aplay. Kein Netz, keine
Datei, keine Aufnahme.

Der Einschlaf-Timer blendet die letzten 20 Sekunden sanft aus und stoppt dann
die Wiedergabe.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
import time

from lucavis_core import klangraum, model, profil

CHUNK = 0.25
STILLE_NACHLAUF = 0.6


class Spieler(threading.Thread):
    """Schreibt PCM-Stuecke an den Abspieler, bis stop() kommt oder der Timer endet."""

    def __init__(self, befehl: list[str], zustand_holen, fertig_melden):
        super().__init__(daemon=True)
        self.befehl = befehl
        self.zustand_holen = zustand_holen
        self.fertig_melden = fertig_melden
        self.laufen = True
        self.problem = ""
        self.zaehler = 0

    def stop(self) -> None:
        self.laufen = False

    def run(self) -> None:
        try:
            prozess = subprocess.Popen(
                self.befehl,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as fehler:
            self.problem = f"Abspieler startet nicht: {fehler}"
            self.fertig_melden(self.problem)
            return
        try:
            while self.laufen:
                zustand = self.zustand_holen()
                if zustand is None:
                    break
                pegel = klangraum.pegel_mit_fade(zustand, time.time())
                if not any(wert > 0 for wert in pegel.values()):
                    break
                roh = klangraum.pcm_bytes(pegel, CHUNK, seed=1000 + self.zaehler)
                self.zaehler += 1
                try:
                    prozess.stdin.write(roh)
                    prozess.stdin.flush()
                except (BrokenPipeError, ValueError):
                    self.problem = "Der Abspieler hat die Verbindung geschlossen."
                    break
                time.sleep(CHUNK * 0.9)
        finally:
            try:
                prozess.stdin.close()
            except (OSError, AttributeError):
                pass
            try:
                prozess.wait(timeout=2)
            except subprocess.TimeoutExpired:
                prozess.terminate()
        self.fertig_melden(self.problem)


def run() -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Ohne Bildschirm: lucavis-klangraum --status",
            file=sys.stderr,
        )
        return 2

    zustand = klangraum.load()
    im_arbeitsplatz = profil.is_arbeit(profil.load().profile)
    spieler: dict[str, Spieler | None] = {"lauf": None}

    fenster = Gtk.Window(title=f"Lucavis-Klangraum {model.KLANGRAUM_VERSION}")
    fenster.set_default_size(620, 560)
    fenster.set_border_width(20)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.connect("destroy", Gtk.main_quit)

    kopf = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    fenster.add(kopf)

    titel = Gtk.Label()
    titel.set_markup("<big><b>Klangraum</b></big>")
    titel.set_xalign(0)
    kopf.pack_start(titel, False, False, 0)

    hinweis = Gtk.Label(label=model.KLANGRAUM_HINWEIS)
    hinweis.set_line_wrap(True)
    hinweis.set_xalign(0)
    kopf.pack_start(hinweis, False, False, 0)

    if im_arbeitsplatz:
        arbeit = Gtk.Label()
        arbeit.set_markup(
            "<b>Im Arbeitsplatz ausgeblendet. Wechsle zum Feierabend.</b>"
        )
        arbeit.set_xalign(0)
        kopf.pack_start(arbeit, False, False, 0)

    # Presets
    preset_zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    kopf.pack_start(preset_zeile, False, False, 0)
    preset_zeile.pack_start(Gtk.Label(label="Preset:"), False, False, 0)

    # Spuren
    rasten = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    kopf.pack_start(rasten, False, False, 0)

    regler: dict[str, object] = {}
    werte_labels: dict[str, object] = {}

    def speichern() -> None:
        try:
            klangraum.save(zustand)
        except OSError as fehler:
            status.set_text(f"Speichern gescheitert: {fehler}")

    def setzen(key, wert) -> None:
        nonlocal zustand
        zustand, _ = klangraum.set_pegel(zustand, key, int(round(wert)))
        werte_labels[key].set_text(f"{int(round(wert))}%")

    def regler_geaendert(skala, key) -> None:
        setzen(key, skala.get_value())
        aktualisieren()

    def regler_losgelassen(skala, _event, key) -> bool:
        setzen(key, skala.get_value())
        speichern()
        aktualisieren()
        return False

    for key, label in klangraum.SPUREN:
        zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        rasten.pack_start(zeile, False, False, 0)
        name = Gtk.Label(label=label)
        name.set_size_request(150, -1)
        name.set_xalign(0)
        zeile.pack_start(name, False, False, 0)
        skala = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        skala.set_draw_value(False)
        skala.set_value(klangraum.pegel(zustand, key))
        skala.connect("value-changed", regler_geaendert, key)
        skala.connect("button-release-event", regler_losgelassen, key)
        zeile.pack_start(skala, True, True, 0)
        wert = Gtk.Label(label=f"{klangraum.pegel(zustand, key)}%")
        wert.set_size_request(50, -1)
        zeile.pack_start(wert, False, False, 0)
        regler[key] = skala
        werte_labels[key] = wert

    # Preset-Knoepfe und eigener Mix
    for key in klangraum.PRESET_KEYS:
        knopf = Gtk.Button(label=klangraum.PRESETS[key][0])
        knopf.connect("clicked", lambda _b, k=key: preset_anwenden(k))
        preset_zeile.pack_start(knopf, False, False, 0)

    mix_zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    kopf.pack_start(mix_zeile, False, False, 0)

    def preset_anwenden(key: str) -> None:
        nonlocal zustand
        zustand, _ = klangraum.preset_anwenden(zustand, key)
        speichern()
        aktualisieren()

    def mix_sichern(_knopf) -> None:
        nonlocal zustand
        zustand, meldung = klangraum.mix_speichern(zustand)
        speichern()
        status.set_text(meldung)

    def mix_holen(_knopf) -> None:
        nonlocal zustand
        zustand, meldung = klangraum.mix_laden(zustand)
        speichern()
        status.set_text(meldung)
        aktualisieren()

    speichern_knopf = Gtk.Button(label="Eigenen Mix speichern")
    speichern_knopf.connect("clicked", mix_sichern)
    mix_zeile.pack_start(speichern_knopf, False, False, 0)
    holen_knopf = Gtk.Button(label="Eigenen Mix laden")
    holen_knopf.connect("clicked", mix_holen)
    mix_zeile.pack_start(holen_knopf, False, False, 0)

    # Timer
    timer_zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    kopf.pack_start(timer_zeile, False, False, 0)
    timer_zeile.pack_start(Gtk.Label(label="Einschlaf-Timer:"), False, False, 0)
    for minuten in klangraum.TIMER_MINUTEN:
        knopf = Gtk.Button(label=f"{minuten} Min.")
        knopf.connect("clicked", lambda _b, m=minuten: timer_setzen(m))
        timer_zeile.pack_start(knopf, False, False, 0)
    timer_aus = Gtk.Button(label="Aus")
    timer_aus.connect("clicked", lambda _b: timer_setzen(0))
    timer_zeile.pack_start(timer_aus, False, False, 0)

    def timer_setzen(minuten) -> None:
        nonlocal zustand
        zustand, meldung = klangraum.timer_setzen(zustand, minuten, time.time())
        speichern()
        status.set_text(meldung)
        aktualisieren()

    # Wiedergabe
    abspiel_zeile = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    kopf.pack_start(abspiel_zeile, False, False, 0)
    spiel_knopf = Gtk.Button(label="Klang starten")
    abspiel_zeile.pack_start(spiel_knopf, False, False, 0)
    status = Gtk.Label(label="\n".join(klangraum.text(zustand, time.time())))
    status.set_xalign(0)
    status.set_line_wrap(True)
    kopf.pack_start(status, True, True, 0)

    def spieler_finden() -> str | None:
        return klangraum.player_finden([name for name in ("paplay", "aplay") if shutil.which(name)])

    def aktualisieren(meldung: str = "") -> None:
        for key, skala in regler.items():
            wert = klangraum.pegel(zustand, key)
            if int(round(skala.get_value())) != wert:
                skala.set_value(wert)
            werte_labels[key].set_text(f"{wert}%")
        zeilen = klangraum.text(zustand, time.time())
        if meldung:
            zeilen.insert(0, meldung)
        laeuft = spieler["lauf"] is not None and spieler["lauf"].is_alive()
        zeilen.append("Wiedergabe: an." if laeuft else "Wiedergabe: aus.")
        status.set_text("\n".join(zeilen))
        spiel_knopf.set_label("Klang stoppen" if laeuft else "Klang starten")
        spiel_knopf.set_sensitive(not im_arbeitsplatz and (laeuft or spieler_finden() is not None))

    def fertig(meldung: str) -> None:
        def zurueck() -> bool:
            spieler["lauf"] = None
            if meldung:
                aktualisieren(meldung)
            else:
                aktualisieren()
            return False

        GLib.idle_add(zurueck)

    def umschalten(_knopf) -> None:
        lauf = spieler["lauf"]
        if lauf is not None and lauf.is_alive():
            lauf.stop()
            spieler["lauf"] = None
            aktualisieren("Wiedergabe gestoppt.")
            return
        player = spieler_finden()
        if player is None:
            aktualisieren("Kein Abspieler gefunden (paplay oder aplay).")
            return
        if not klangraum.hoerbar(zustand):
            aktualisieren("Erst eine Spur lauter stellen.")
            return
        befehl = klangraum.player_befehl(player)
        if not befehl:
            aktualisieren("Der Abspieler wird nicht unterstuetzt.")
            return
        neu = Spieler(befehl, lambda: zustand, fertig)
        spieler["lauf"] = neu
        neu.start()
        aktualisieren("Wiedergabe gestartet.")

    def tick() -> bool:
        nonlocal zustand
        if klangraum.timer_abgelaufen(zustand, time.time()):
            zustand, _ = klangraum.timer_setzen(zustand, 0, time.time())
            speichern()
            aktualisieren("Einschlaf-Timer: abgelaufen.")
            return True
        if not spieler["lauf"]:
            status.set_text("\n".join(klangraum.text(zustand, time.time())
                                      + ["Wiedergabe: aus."]))
        return True

    spiel_knopf.connect("clicked", umschalten)
    fenster.show_all()
    aktualisieren()
    GLib.timeout_add(1000, tick)
    Gtk.main()
    return 0
