"""GTK-Fenster der Medien-Ecke. GTK wird erst in run() geladen.

Die Wiedergabe uebernimmt ein fremdes Programm (mpv, ffplay, parole oder
gst-play-1.0), weil im Debian-Live-Image die Python-Bindung fuer GStreamer
fehlt. Liste, Zufall, Wiederholen, Lautstaerke und Position liegen in
lucavis_core.medien und sind dort getestet.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

from lucavis_core import medien, model


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0).\n"
            "Die Medien-Ecke braucht GTK. Ohne Bildschirm: lucavis-medien-ecke --text",
            file=sys.stderr,
        )
        return 2

    zustand = medien.load()
    liste = medien.Liste(
        lautstaerke=zustand.lautstaerke,
        zufall=zustand.zufall,
        wiederholen=zustand.wiederholen,
    )

    fenster = Gtk.Window(title=f"Medien-Ecke {model.MEDIEN_VERSION}")
    fenster.set_wmclass("lucavis-medien-ecke", "Lucavis")
    fenster.set_default_size(820, 600)
    fenster.set_position(Gtk.WindowPosition.CENTER)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    rahmen.set_margin_top(20)
    rahmen.set_margin_bottom(18)
    rahmen.set_margin_start(22)
    rahmen.set_margin_end(22)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<big>Medien-Ecke</big>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    titel_label = Gtk.Label()
    titel_label.set_xalign(0.0)
    rahmen.pack_start(titel_label, False, False, 0)

    speicher = Gtk.ListStore(str, str, str)
    sicht = Gtk.TreeView(model=speicher)
    for nummer, bezeichnung in enumerate(("Titel", "Dauer", "Art")):
        rendern = Gtk.CellRendererText()
        spalte = Gtk.TreeViewColumn(bezeichnung, rendern, text=nummer)
        spalte.set_resizable(True)
        sicht.append_column(spalte)
    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rollen.add(sicht)
    rahmen.pack_start(rollen, True, True, 0)

    steuerung = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    zurueck_knopf = Gtk.Button(label="Zurueck")
    abspielen_knopf = Gtk.Button(label="Abspielen")
    stopp_knopf = Gtk.Button(label="Stopp")
    weiter_knopf = Gtk.Button(label="Weiter")
    zufall_knopf = Gtk.ToggleButton(label="Zufall")
    wiederhol_knopf = Gtk.Button(label="Wiederholen: Aus")
    steuerung.pack_start(zurueck_knopf, False, False, 0)
    steuerung.pack_start(abspielen_knopf, False, False, 0)
    steuerung.pack_start(stopp_knopf, False, False, 0)
    steuerung.pack_start(weiter_knopf, False, False, 0)
    steuerung.pack_start(zufall_knopf, False, False, 0)
    steuerung.pack_start(wiederhol_knopf, False, False, 0)
    rahmen.pack_start(steuerung, False, False, 0)

    laut_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    laut_label = Gtk.Label(label="Lautstaerke")
    anpassung = Gtk.Adjustment(
        value=float(liste.lautstaerke),
        lower=float(medien.LAUTSTAERKE_MIN),
        upper=float(medien.LAUTSTAERKE_MAX),
        step_increment=float(medien.LAUTSTAERKE_STEP),
        page_increment=10,
        page_size=0,
    )
    skala = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=anpassung)
    skala.set_digits(0)
    skala.set_size_request(240, -1)
    probe = Gtk.Label(label="")
    laut_box.pack_start(laut_label, False, False, 0)
    laut_box.pack_start(skala, False, False, 0)
    laut_box.pack_start(probe, False, False, 0)
    rahmen.pack_start(laut_box, False, False, 0)

    datei_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    ordner_knopf = Gtk.Button(label="Ordner hinzufuegen")
    datei_knopf = Gtk.Button(label="Dateien hinzufuegen")
    datei_box.pack_start(ordner_knopf, False, False, 0)
    datei_box.pack_start(datei_knopf, False, False, 0)
    rahmen.pack_start(datei_box, False, False, 0)

    hinweis = Gtk.Label()
    hinweis.set_xalign(0.0)
    hinweis.set_line_wrap(True)
    rahmen.pack_start(hinweis, False, False, 0)

    halter: dict[str, object] = {
        "liste": liste,
        "z": zustand,
        "p": None,
        "start": 0.0,
        "basis": 0.0,
        "titel": None,
        "weiter": 0.0,
    }
    still = {"an": False}

    def jetzige_liste() -> medien.Liste:
        wert = halter["liste"]
        assert isinstance(wert, medien.Liste)
        return wert

    def jetziger_zustand() -> medien.Zustand:
        wert = halter["z"]
        assert isinstance(wert, medien.Zustand)
        return wert

    def engine() -> str | None:
        return medien.engine_for([key for key in medien.ENGINE_KEYS if shutil.which(key)])

    def mixer() -> str | None:
        return medien.mixer_for([key for key, _ in medien.MIXER if shutil.which(key)])

    def dauer_text(titel: medien.Titel) -> str:
        z = jetziger_zustand()
        wert = z.dauer_von(titel.pfad)
        if wert is None:
            wert = medien.dauer(titel.pfad)
            if wert is None:
                return "--:--"
            halter["z"] = z.mit_dauer(titel.pfad, wert)
            medien.save(jetziger_zustand())
        return medien.format_dauer(wert)

    def position_jetzt() -> float:
        prozess = halter["p"]
        basis = float(halter["basis"])  # type: ignore[arg-type]
        if prozess is None:
            return basis
        if prozess.poll() is not None:  # type: ignore[union-attr]
            return basis
        return basis + max(0.0, time.time() - float(halter["start"]))  # type: ignore[arg-type]

    def anzeigen_aktuell() -> None:
        liste_jetzt = jetzige_liste()
        titel = medien.aktuell(liste_jetzt)
        if titel is None:
            titel_label.set_text("Keine Dateien. Waehle einen Ordner oder Dateien.")
            return
        dauer_txt = dauer_text(titel)
        titel_label.set_text(
            f"{titel.label()}: {titel.name} - {dauer_txt} "
            f"({liste_jetzt.index + 1} von {len(liste_jetzt.titel)})"
        )
        rest = float(halter["weiter"])  # type: ignore[arg-type]
        abspielen_knopf.set_label(
            f"Weiterhoeren bei {medien.format_dauer(rest)}" if rest > 0 else "Abspielen"
        )

    def liste_fuellen() -> None:
        liste_jetzt = jetzige_liste()
        speicher.clear()
        for eintrag in liste_jetzt.titel:
            speicher.append(
                [
                    eintrag.name,
                    dauer_text(eintrag),
                    "Video" if eintrag.art == "video" else "Musik",
                ]
            )
        still["an"] = True
        zufall_knopf.set_active(liste_jetzt.zufall)
        still["an"] = False
        wiederhol_knopf.set_label(
            f"Wiederholen: {medien.wiederholen_label(liste_jetzt.wiederholen)}"
        )
        if liste_jetzt.titel:
            pfad = Gtk.TreePath.new_from_indices([liste_jetzt.index])
            sicht.get_selection().select_path(pfad)
            sicht.scroll_to_cell(pfad, None, False, 0.0, 0.0)
        anzeigen_aktuell()

    def stoppen(merken: bool = True) -> None:
        prozess = halter["p"]
        if prozess is None:
            return
        position = position_jetzt()
        halter["p"] = None
        try:
            prozess.terminate()  # type: ignore[union-attr]
        except OSError:
            pass
        if merken and halter["titel"] is not None:
            z = jetziger_zustand().mit_position(Path(str(halter["titel"])), position, time.time())
            halter["z"] = z
            medien.save(z)
        halter["basis"] = position

    def spielen(position: float | None = None) -> bool:
        liste_jetzt = jetzige_liste()
        titel = medien.aktuell(liste_jetzt)
        if titel is None:
            hinweis.set_text("Keine Dateien. Waehle zuerst einen Ordner oder Dateien.")
            return False
        programm = engine()
        if programm is None:
            hinweis.set_text(medien.HINWEIS_OHNE_ENGINE)
            return False
        if position is None:
            rest = float(halter["weiter"])  # type: ignore[arg-type]
            position = rest if rest > 0 else 0.0
        stoppen(merken=True)
        try:
            prozess = subprocess.Popen(
                medien.befehl(programm, titel, position, liste_jetzt.lautstaerke),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as fehler:
            hinweis.set_text(f"Das Abspielprogramm startet nicht: {fehler}")
            return False
        halter["p"] = prozess
        halter["start"] = time.time()
        halter["basis"] = float(position)
        halter["titel"] = str(titel.pfad)
        halter["weiter"] = 0.0
        z = jetziger_zustand().mit_position(titel.pfad, position, time.time())
        halter["z"] = z.mit_schaltern(liste_jetzt.zufall, liste_jetzt.wiederholen)
        medien.save(jetziger_zustand())
        if position > 0 and medien.engine_kann_position(programm):
            hinweis.set_text(
                f"{medien.engine_label(programm)} spielt {titel.name} ab {medien.format_dauer(position)}. "
                "Ohne Netzwerk."
            )
        else:
            hinweis.set_text(f"{medien.engine_label(programm)} spielt {titel.name}. Ohne Netzwerk.")
        anzeigen_aktuell()
        return True

    def liste_setzen(neu: medien.Liste, meldung: str = "") -> None:
        stoppen(merken=True)
        nummer, position, resume = medien.weiterhoeren(neu, jetziger_zustand())
        halter["liste"] = medien.set_index(neu, nummer)
        halter["weiter"] = position
        liste_fuellen()
        if resume:
            hinweis.set_text(resume)
        elif meldung:
            hinweis.set_text(meldung)

    def neue_liste(titel: list[medien.Titel], meldung: str) -> None:
        alt = jetzige_liste()
        neu = medien.Liste(
            titel=tuple(titel),
            lautstaerke=alt.lautstaerke,
            zufall=alt.zufall,
            wiederholen=alt.wiederholen,
        )
        liste_setzen(medien.reihenfolge_erneuern(neu), meldung)

    def ordner_gewaehlt(ordner: str) -> None:
        titel = medien.sammeln([ordner])
        if not titel:
            hinweis.set_text(f"Keine Musik oder Videos in {ordner} gefunden.")
            return
        neue_liste(titel, f"{len(titel)} Dateien geladen.")

    def dateien_gewaehlt(pfade: list[str]) -> None:
        titel = medien.sammeln(pfade)
        if not titel:
            hinweis.set_text("Keine Musik oder Videos in der Auswahl gefunden.")
            return
        neue_liste(titel, f"{len(titel)} Dateien geladen.")

    def ordner_dialog(_knopf) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Ordner waehlen",
            parent=fenster,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Hinzufuegen", Gtk.ResponseType.OK)
        antwort = dialog.run()
        pfad = dialog.get_filename()
        dialog.destroy()
        if antwort == Gtk.ResponseType.OK and pfad:
            ordner_gewaehlt(pfad)

    def dateien_dialog(_knopf) -> None:
        dialog = Gtk.FileChooserDialog(
            title="Dateien waehlen",
            parent=fenster,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons("Abbrechen", Gtk.ResponseType.CANCEL, "Hinzufuegen", Gtk.ResponseType.OK)
        dialog.set_select_multiple(True)
        filter_medien = Gtk.FileFilter()
        filter_medien.set_name("Musik und Video")
        for endung in medien.ENDUNGEN:
            filter_medien.add_pattern(f"*{endung}")
            filter_medien.add_pattern(f"*{endung.upper()}")
        dialog.add_filter(filter_medien)
        antwort = dialog.run()
        pfade = list(dialog.get_filenames())
        dialog.destroy()
        if antwort == Gtk.ResponseType.OK and pfade:
            dateien_gewaehlt(pfade)

    def zufall_geschaltet(knopf) -> None:
        if still["an"]:
            return
        neu = medien.set_zufall(jetzige_liste(), knopf.get_active())
        halter["liste"] = neu
        halter["z"] = jetziger_zustand().mit_schaltern(neu.zufall, neu.wiederholen)
        medien.save(jetziger_zustand())
        hinweis.set_text(
            "Zufall ist an: jeder Titel kommt einmal." if neu.zufall else "Zufall ist aus."
        )
        anzeigen_aktuell()

    def wiederholen_geklickt(_knopf) -> None:
        neu_key = medien.naechste_wiederholung(jetzige_liste().wiederholen)
        neu, meldung = medien.set_wiederholen(jetzige_liste(), neu_key)
        halter["liste"] = neu
        halter["z"] = jetziger_zustand().mit_schaltern(neu.zufall, neu.wiederholen)
        medien.save(jetziger_zustand())
        wiederhol_knopf.set_label(f"Wiederholen: {medien.wiederholen_label(neu.wiederholen)}")
        hinweis.set_text(meldung)

    def abspielen_geklickt(_knopf) -> None:
        spielen()

    def stoppen_geklickt(_knopf) -> None:
        stoppen(merken=True)
        halter["weiter"] = 0.0
        hinweis.set_text(f"Gestoppt bei {medien.format_dauer(float(halter['basis']))}.")  # type: ignore[arg-type]
        anzeigen_aktuell()

    def weiter_geklickt(_knopf) -> None:
        neu, meldung, spielt = medien.weiter(jetzige_liste())
        halter["liste"] = neu
        liste_fuellen()
        if spielt:
            spielen(0.0)
        else:
            stoppen(merken=True)
            hinweis.set_text(meldung)

    def zurueck_geklickt(_knopf) -> None:
        neu, meldung = medien.zurueck(jetzige_liste())
        halter["liste"] = neu
        liste_fuellen()
        hinweis.set_text(meldung)
        if jetzige_liste().titel:
            spielen(0.0)

    def zeile_aktiviert(_sicht, pfad, _spalte) -> None:
        if pfad is None:
            return
        indizes = pfad.get_indices()
        index = indizes[0] if indizes else -1
        if index < 0:
            return
        neu, meldung = medien.springen(jetzige_liste(), index)
        halter["liste"] = neu
        liste_fuellen()
        hinweis.set_text(meldung)
        spielen(0.0)

    def lautstaerke_geaendert(skala_widget) -> None:
        alt = jetzige_liste().lautstaerke
        neu, meldung = medien.set_lautstaerke(jetzige_liste(), skala_widget.get_value())
        halter["liste"] = neu
        probe.set_text(f"{neu.lautstaerke} Prozent")
        if neu.lautstaerke == alt:
            return
        halter["z"] = jetziger_zustand().mit_lautstaerke(neu.lautstaerke)
        medien.save(jetziger_zustand())
        kandidat = mixer()
        if kandidat:
            try:
                subprocess.run(
                    medien.mixer_befehl(kandidat, neu.lautstaerke),
                    check=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                pass
            hinweis.set_text(f"{meldung} Der Mischpult-Wert ist gesetzt.")
        else:
            hinweis.set_text(f"{meldung} Er gilt ab dem naechsten Start.")

    def tick() -> bool:
        prozess = halter["p"]
        if prozess is not None and prozess.poll() is not None:  # type: ignore[union-attr]
            pfad = halter["titel"]
            halter["p"] = None
            halter["basis"] = 0.0
            if pfad is not None:
                z = jetziger_zustand().mit_position(Path(str(pfad)), 0.0, time.time())
                halter["z"] = z
                medien.save(z)
            neu, meldung, spielt = medien.weiter(jetzige_liste())
            halter["liste"] = neu
            liste_fuellen()
            if spielt:
                spielen(0.0)
            else:
                hinweis.set_text(meldung)
        return True

    def beenden(_fenster=None) -> None:
        stoppen(merken=True)
        medien.save(jetziger_zustand())
        Gtk.main_quit()

    ordner_knopf.connect("clicked", ordner_dialog)
    datei_knopf.connect("clicked", dateien_dialog)
    zurueck_knopf.connect("clicked", zurueck_geklickt)
    abspielen_knopf.connect("clicked", abspielen_geklickt)
    stopp_knopf.connect("clicked", stoppen_geklickt)
    weiter_knopf.connect("clicked", weiter_geklickt)
    zufall_knopf.connect("toggled", zufall_geschaltet)
    wiederhol_knopf.connect("clicked", wiederholen_geklickt)
    skala.connect("value-changed", lautstaerke_geaendert)
    sicht.connect("row-activated", zeile_aktiviert)
    fenster.connect("destroy", beenden)

    probe.set_text(f"{liste.lautstaerke} Prozent")
    if engine() is None:
        hinweis.set_text(medien.HINWEIS_OHNE_ENGINE)
    else:
        hinweis.set_text(
            f"Bereit. Wiedergabe mit {medien.engine_label(engine())}. "
            "Nur lokale Dateien, kein Netzwerk."
        )
    liste_fuellen()
    GLib.timeout_add(1000, tick)
    fenster.show_all()
    Gtk.main()
    return 0
