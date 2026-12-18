"""Aufruf des Zwischenablage-Verlaufs: Hotkey, Liste, Beobachter.

Das Fenster ``Super+V`` ist 680x420, ohne Dekoration und mittig. Es zeigt die
letzten 20 kopierten Texte; Pfeiltasten waehlen, Enter setzt den Text wieder
in die Zwischenablage, Esc schliesst. Die Logik steht in
:mod:`lucavis_core.verlauf`. Ohne GTK gibt es die Liste auf der Konsole.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from lucavis_core import model
from lucavis_core import verlauf as kern

FENSTER_BREITE = 680
FENSTER_HOEHE = 420
FUSSZEILE = "Pfeile waehlen   Enter setzt in die Zwischenablage   Esc schliesst"


def titel() -> str:
    return f"Zwischenablage-Verlauf {kern.VERSION}"


def _pid_pfad() -> Path:
    heim = Path(os.environ.get("HOME") or "~").expanduser()
    return heim / ".local" / "state" / "lucavis" / "verlauf-beobachter.pid"


def beobachter_laeuft() -> bool:
    try:
        nummer = int(_pid_pfad().read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    if nummer <= 1:
        return False
    try:
        os.kill(nummer, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def beobachter_starten() -> bool:
    """Startet den Beobachter, wenn er nicht laeuft."""
    if beobachter_laeuft():
        return True
    for kandidat in (Path("/usr/local/bin") / kern.BEFEHL, Path(sys.argv[0]).resolve()):
        if not kandidat.is_file():
            continue
        try:
            prozess = subprocess.Popen(
                [sys.executable, str(kandidat), "--beobachten"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except (OSError, ValueError):
            return False
        time.sleep(0.2)
        if prozess.poll() is not None:
            return False
        try:
            ziel = _pid_pfad()
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text(str(prozess.pid), encoding="utf-8")
        except OSError:
            return True
        return True
    return False


# --------------------------------------------------------------------------
# Fenster
# --------------------------------------------------------------------------


def run(argv: list[str] | None = None) -> int:
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
    except (ImportError, ValueError):
        print(
            "Lucavis: GTK 3 ist nicht verfuegbar. Ohne Bildschirm: "
            "lucavis-zwischenablage-verlauf --liste",
            file=sys.stderr,
        )
        return 2

    liste_roh = kern.lesen()
    fenster = Gtk.Window(title=titel())
    fenster.set_wmclass("lucavis-zwischenablage-verlauf", "Lucavis")
    fenster.set_decorated(False)
    fenster.set_skip_taskbar_hint(True)
    fenster.set_skip_pager_hint(True)
    fenster.set_keep_above(True)
    fenster.set_position(Gtk.WindowPosition.CENTER)
    fenster.set_default_size(FENSTER_BREITE, FENSTER_HOEHE)

    rahmen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    for rand in ("set_margin_top", "set_margin_bottom", "set_margin_start", "set_margin_end"):
        getattr(rahmen, rand)(12)
    fenster.add(rahmen)

    kopf = Gtk.Label()
    kopf.set_markup("<b>Zwischenablage</b>")
    kopf.set_xalign(0.0)
    rahmen.pack_start(kopf, False, False, 0)

    rollen = Gtk.ScrolledWindow()
    rollen.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    rollen.set_vexpand(True)
    rahmen.pack_start(rollen, True, True, 0)

    liste = Gtk.ListBox()
    liste.set_selection_mode(Gtk.SelectionMode.SINGLE)
    liste.set_activate_on_single_click(False)
    rollen.add(liste)

    fuss = Gtk.Label()
    fuss.set_xalign(0.0)
    fuss.get_style_context().add_class("dim-label")
    fuss.set_text(FUSSZEILE if liste_roh else "Der Verlauf ist leer.")
    rahmen.pack_start(fuss, False, False, 0)

    zeilen: list[object] = []
    for eintrag in liste_roh:
        reihe = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(3)
        box.set_margin_bottom(3)
        oben = Gtk.Label()
        oben.set_xalign(0.0)
        oben.set_text(eintrag.vorschau or kern.vorschau(eintrag.text))
        box.pack_start(oben, False, False, 0)
        if eintrag.zeit:
            wann = time.strftime("%d.%m. %H:%M", time.localtime(eintrag.zeit))
            unten = Gtk.Label()
            unten.set_markup(f"<small>{wann}</small>")
            unten.set_xalign(0.0)
            unten.get_style_context().add_class("dim-label")
            box.pack_start(unten, False, False, 0)
        reihe.add(box)
        liste.add(reihe)
        zeilen.append(reihe)
    if zeilen:
        liste.select_row(zeilen[0])

    def markiert() -> int:
        reihe = liste.get_selected_row()
        for nummer, kandidat in enumerate(zeilen):
            if kandidat is reihe:
                return nummer
        return -1

    def waehlen(nummer: int) -> None:
        if not zeilen:
            return
        nummer = max(0, min(nummer, len(zeilen) - 1))
        liste.select_row(zeilen[nummer])

    def einsetzen(_objekt=None) -> None:
        nummer = markiert()
        if nummer < 0:
            fuss.set_text("Kein Eintrag ausgewaehlt.")
            return
        ok, meldung = kern.eintrag_setzen(nummer)
        if not ok:
            fuss.set_text(meldung)
            return
        print(f"VERLAUF ok eintraege={len(zeilen)}")
        fenster.destroy()

    def taste(_widget, ereignis) -> bool:
        name = Gdk.keyval_name(ereignis.keyval) or ""
        aktion = kern.taste_aktion(name)
        if aktion == "schliessen":
            fenster.destroy()
            return True
        if aktion == "weiter":
            waehlen(markiert() + 1)
            return True
        if aktion == "zurueck":
            waehlen(markiert() - 1)
            return True
        if aktion == "einsetzen":
            einsetzen()
            return True
        return False

    liste.connect("key-press-event", taste)
    liste.connect("row-activated", lambda _l, _r: einsetzen())
    fenster.connect("key-press-event", taste)
    fenster.connect("destroy", lambda _f: Gtk.main_quit())

    fenster.show_all()
    liste.grab_focus()
    Gtk.main()
    return 0


# --------------------------------------------------------------------------
# Kommandozeile
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=kern.BEFEHL,
        description="Zeigt die letzten 20 kopierten Texte und setzt sie zurueck.",
    )
    parser.add_argument("--beobachten", action="store_true", help="Im Hintergrund die Zwischenablage lesen")
    parser.add_argument("--liste", action="store_true", help="Verlauf auf der Konsole zeigen")
    parser.add_argument("--setzen-index", type=int, default=None, help="Eintrag wieder einsetzen")
    parser.add_argument("--leeren", action="store_true", help="Verlauf loeschen")
    parser.add_argument("--sekunden", type=float, default=2.0, help="Abstand der Runden")
    parser.add_argument("--version", action="store_true", help="Version ausgeben")
    return parser


def beobachte(sekunden: float = 2.0) -> int:
    beobachter = kern.Beobachter()
    try:
        while True:
            eintrag = beobachter.runde()
            if eintrag is not None:
                print(f"VERLAUF ok eintraege={len(kern.lesen())}")
                sys.stdout.flush()
            time.sleep(max(0.2, sekunden))
    except KeyboardInterrupt:
        return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(model.version_line())
        print(titel())
        return 0

    if args.beobachten:
        return beobachte(args.sekunden)

    if args.leeren:
        kern.leeren()
        print("VERLAUF liste=leer")
        return 0

    if args.setzen_index is not None:
        ok, meldung = kern.eintrag_setzen(args.setzen_index)
        print(meldung)
        return 0 if ok else 1

    if args.liste:
        eintraege = kern.lesen()
        if not eintraege:
            print("VERLAUF nein grund=keine liste")
            return 1
        for nummer, eintrag in enumerate(eintraege):
            print(f"{nummer}: {eintrag.vorschau or kern.vorschau(eintrag.text)}")
        print(f"VERLAUF ok eintraege={len(eintraege)}")
        return 0

    if not beobachter_laeuft():
        beobachter_starten()
    return run(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
