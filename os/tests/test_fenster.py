"""Tests fuer Fenster-Zurueck, ohne echtes X und ohne echte Werkzeuge."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import fenster as fw
from lucavis_core import schnell
from lucavis_ui import fenster as ui


def fenster(kennung="0x1", klasse="mousepad", titel="Notiz", x=10, y=20, breite=800, hoehe=600):
    return fw.Fenster(kennung, klasse, titel, x, y, breite, hoehe)


class Uhr:
    """Feste Uhr: jede Pause zaehlt, ohne zu warten."""

    def __init__(self) -> None:
        self.t = 0.0

    def jetzt(self) -> float:
        return self.t

    def schlafen(self, sekunden: float) -> None:
        self.t += sekunden


def wmctrl_lauf(fenster_liste):
    """Stub fuer wmctrl -lGx. Gibt (code, ausgabe) wie das echte Werkzeug."""
    aufrufe: list[list[str]] = []

    def run(cmd):
        aufrufe.append(list(cmd))
        if cmd[0] == "wmctrl":
            zeilen = [
                f"{e.kennung} 0 {e.x} {e.y} {e.breite} {e.hoehe} host {e.klasse} {e.titel}"
                for e in fenster_liste() if isinstance(e, fw.Fenster)
            ]
            return 0, "\n".join(zeilen) + ("\n" if zeilen else "")
        if cmd[0] == "xdotool":
            return 0, ""
        return 127, ""

    run.aufrufe = aufrufe  # type: ignore[attr-defined]
    return run


def xdotool_lauf(geometrie, klassen, titel):
    """Stub fuer den xdotool-Weg: wmctrl ist nicht da."""
    aufrufe: list[list[str]] = []

    def run(cmd):
        aufrufe.append(list(cmd))
        if cmd[0] == "wmctrl":
            return 127, ""
        if cmd[0] == "xdotool" and cmd[1] == "search":
            return 0, "\n".join(geometrie) + "\n"
        if cmd[0] == "xdotool" and cmd[1] == "getwindowgeometry":
            werte = geometrie.get(cmd[3], {})
            zeilen = [f"{name}={wert}" for name, wert in werte.items()]
            return (0, "\n".join(zeilen) + "\n") if werte else (1, "")
        if cmd[0] == "xdotool" and cmd[1] == "getwindowclassname":
            return 0, klassen.get(cmd[2], "") + "\n"
        if cmd[0] == "xdotool" and cmd[1] == "getwindowname":
            return 0, titel.get(cmd[2], "") + "\n"
        return 0, ""

    run.aufrufe = aufrufe  # type: ignore[attr-defined]
    return run


class LesenTest(unittest.TestCase):
    def test_wmctrl_zeile_wird_gelesen(self):
        run = wmctrl_lauf(lambda: [fenster()])
        gelesen = fw.fenster_lesen(run)
        self.assertEqual(len(gelesen), 1)
        self.assertEqual(gelesen[0].klasse, "mousepad")
        self.assertEqual(gelesen[0].titel, "Notiz")
        self.assertEqual((gelesen[0].x, gelesen[0].y), (10, 20))
        self.assertEqual((gelesen[0].breite, gelesen[0].hoehe), (800, 600))

    def test_xdotool_fallback_ohne_wmctrl(self):
        run = xdotool_lauf(
            {"123": {"X": 5, "Y": 6, "WIDTH": 640, "HEIGHT": 480}},
            {"123": "mousepad"},
            {"123": "Notiz"},
        )
        gelesen = fw.fenster_lesen(run)
        self.assertEqual(len(gelesen), 1)
        self.assertEqual(gelesen[0].kennung, "123")
        self.assertEqual(gelesen[0].klasse, "mousepad")
        self.assertEqual((gelesen[0].x, gelesen[0].y, gelesen[0].breite), (5, 6, 640))

    def test_ohne_werkzeuge_leer(self):
        def run(cmd):
            return 127, ""

        self.assertEqual(fw.werkzeug(run), "")
        self.assertEqual(fw.fenster_lesen(run), [])

    def test_wmctrl_gemeldet(self):
        self.assertEqual(fw.werkzeug(wmctrl_lauf(lambda: [])), "wmctrl")


class BeobachterTest(unittest.TestCase):
    def test_fenster_verschwindet_erst_nach_einer_runde(self):
        with tempfile.TemporaryDirectory() as tmp:
            beobachter = fw.Beobachter()
            self.assertEqual(beobachter.schritt([fenster()]), [])
            # Zweite Runde: jetzt ist es bestaetigt.
            self.assertEqual(beobachter.schritt([fenster()]), [])
            geschlossen = beobachter.schritt([])
            self.assertEqual(len(geschlossen), 1)
            self.assertEqual(geschlossen[0].klasse, "mousepad")
            fw.geschlossene_merken(geschlossen, tmp)
            self.assertEqual(len(fw.geschlossene_lesen(tmp)), 1)

    def test_kurzer_aufblitzer_zaehlt_nicht(self):
        beobachter = fw.Beobachter()
        beobachter.schritt([fenster(kennung="0x9")])
        self.assertEqual(beobachter.schritt([]), [])

    def test_neueste_zuerst_und_hoechstens_zehn(self):
        with tempfile.TemporaryDirectory() as tmp:
            for nummer in range(13):
                fw.geschlossene_merken(
                    [fw.Geschlossen(klasse=f"klasse{nummer}", titel=f"Titel {nummer}")],
                    tmp,
                )
            liste = fw.geschlossene_lesen(tmp)
            self.assertEqual(len(liste), 10)
            self.assertEqual(liste[0].titel, "Titel 12")
            self.assertEqual(liste[-1].titel, "Titel 3")

    def test_geometrie_wird_uebernommen(self):
        beobachter = fw.Beobachter()
        beobachter.schritt([fenster(x=100, y=200, breite=640, hoehe=480)])
        beobachter.schritt([fenster(x=100, y=200, breite=640, hoehe=480)])
        geschlossen = beobachter.schritt([])[0]
        self.assertEqual((geschlossen.x, geschlossen.y), (100, 200))
        self.assertEqual((geschlossen.breite, geschlossen.hoehe), (640, 480))
        self.assertTrue(geschlossen.hat_geometrie)

    def test_kaputte_datei_ist_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = fw.liste_pfad(tmp)
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text("kein json", encoding="utf-8")
            self.assertEqual(fw.geschlossene_lesen(tmp), [])
            ziel.write_text(json.dumps({"anders": 1}), encoding="utf-8")
            self.assertEqual(fw.geschlossene_lesen(tmp), [])


class ProgrammTest(unittest.TestCase):
    def _ordner(self, tmp: str, name: str, inhalt: str) -> Path:
        ordner = Path(tmp) / "applications"
        ordner.mkdir(exist_ok=True)
        (ordner / name).write_text(inhalt, encoding="utf-8")
        return ordner

    def test_startupwmclass_gewinnt(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(
                tmp,
                "mousepad.desktop",
                "[Desktop Entry]\nName=Mousepad\nExec=mousepad %F\nStartupWMClass=mousepad\n",
            )
            self.assertEqual(fw.programm_fuer("Mousepad", ordner), ["mousepad"])

    def test_dateiname_zweite_stelle(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(
                tmp,
                "xfce4-terminal.desktop",
                "[Desktop Entry]\nName=Terminal\nExec=xfce4-terminal --drop-down %U\n",
            )
            self.assertEqual(
                fw.programm_fuer("xfce4-terminal", ordner),
                ["xfce4-terminal", "--drop-down"],
            )

    def test_programmname_dritte_stelle(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(
                tmp,
                "irgendwas.desktop",
                "[Desktop Entry]\nName=Editor\nExec=mousepad %U\n",
            )
            self.assertEqual(fw.programm_fuer("mousepad", ordner), ["mousepad"])

    def test_fallback_klasse_klein(self):
        with tempfile.TemporaryDirectory() as tmp:
            ordner = self._ordner(
                tmp,
                "anderes.desktop",
                "[Desktop Entry]\nName=Anderes\nExec=anderes\n",
            )
            self.assertEqual(fw.programm_fuer("Blender", ordner), ["blender"])

    def test_leere_klasse_ohne_befehl(self):
        self.assertEqual(fw.programm_fuer(""), [])
        self.assertEqual(fw.programm_fuer(None), [])  # type: ignore[arg-type]


class ZurueckTest(unittest.TestCase):
    def _vorbereiten(self, tmp: str, **werte) -> None:
        eintrag = fw.Geschlossen(
            klasse=werte.get("klasse", "mousepad"),
            titel=werte.get("titel", "Notiz"),
            x=werte.get("x", 120),
            y=werte.get("y", 80),
            breite=werte.get("breite", 900),
            hoehe=werte.get("hoehe", 700),
        )
        fw.geschlossene_schreiben([eintrag], tmp)

    def test_ohne_liste_klar_nein(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, meldung = fw.zurueckholen(heim=tmp, run=wmctrl_lauf(lambda: []))
            self.assertFalse(ok)
            self.assertEqual(meldung, "FENSTER-ZURUECK nein grund=keine liste")

    def test_index_zu_gross(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._vorbereiten(tmp)
            ok, meldung = fw.zurueckholen(3, heim=tmp, run=wmctrl_lauf(lambda: []))
            self.assertFalse(ok)
            self.assertIn("grund=kein eintrag", meldung)

    def test_ohne_fenster_klarer_grund(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._vorbereiten(tmp)
            uhr = Uhr()
            ok, meldung = fw.zurueckholen(
                heim=tmp,
                run=wmctrl_lauf(lambda: []),
                start=lambda befehl: None,
                warte=3.0,
                schlafen=uhr.schlafen,
                jetzt=uhr.jetzt,
            )
            self.assertFalse(ok)
            self.assertEqual(meldung, "FENSTER-ZURUECK nein grund=kein fenster")

    def test_fenster_kommt_mit_geometrie_zurueck(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._vorbereiten(tmp)
            zustand = {"da": False}
            run = wmctrl_lauf(lambda: [fenster()] if zustand["da"] else [])
            gestartet = []

            def start(befehl):
                gestartet.append(list(befehl))
                zustand["da"] = True

            uhr = Uhr()
            ok, meldung = fw.zurueckholen(
                heim=tmp,
                run=run,
                start=start,
                warte=3.0,
                schlafen=uhr.schlafen,
                jetzt=uhr.jetzt,
            )
            self.assertTrue(ok, meldung)
            self.assertEqual(
                meldung,
                "FENSTER-ZURUECK ok titel=Notiz klasse=mousepad "
                "x=120 y=80 breite=900 hoehe=700",
            )
            self.assertEqual(gestartet, [["mousepad"]])
            befehle = [a for a in run.aufrufe if a[0] == "xdotool"]
            self.assertIn(["xdotool", "windowsize", "0x1", "900", "700"], befehle)
            self.assertIn(["xdotool", "windowmove", "0x1", "120", "80"], befehle)


class SchnellTest(unittest.TestCase):
    def _liste(self, tmp: str, *titel: str) -> None:
        fw.geschlossene_schreiben(
            [fw.Geschlossen(klasse="mousepad", titel=name) for name in titel], tmp
        )

    def test_leeres_feld_zeigt_gruppe_geschlossen(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._liste(tmp, "Notiz A", "Notiz B")
            ergebnis = schnell.schnell_suche("", heim=tmp)
            gruppen = [name for name, _anzahl in ergebnis.gruppen]
            self.assertIn("Geschlossen", gruppen)
            geschlossen = [t for t in ergebnis.treffer if t.gruppe == "Geschlossen"]
            self.assertEqual([t.titel for t in geschlossen], ["Notiz A", "Notiz B"])
            self.assertEqual(ergebnis.treffer[0].gruppe, "Zuletzt")

    def test_leeres_feld_ohne_liste_keine_gruppe(self):
        with tempfile.TemporaryDirectory() as tmp:
            ergebnis = schnell.schnell_suche("", heim=tmp)
            self.assertEqual([name for name, _ in ergebnis.gruppen], ["Zuletzt"])

    def test_enter_holt_genau_diesen_eintrag(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._liste(tmp, "Notiz A", "Notiz B")
            ergebnis = schnell.schnell_suche("", heim=tmp)
            geschlossen = [t for t in ergebnis.treffer if t.gruppe == "Geschlossen"]
            self.assertEqual(
                geschlossen[1].befehl,
                ("lucavis-fenster-zurueck", "--index", "1"),
            )
            aufrufe = []
            ok, _ = schnell.starte(geschlossen[1], run=aufrufe.append, heim=tmp)
            self.assertTrue(ok)
            self.assertEqual(aufrufe, [["lucavis-fenster-zurueck", "--index", "1"]])

    def test_titel_wird_bei_eingabe_gefunden(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._liste(tmp, "Rechnung Dezember")
            q = {"programme": lambda: [], "dateien": lambda: []}
            ergebnis = schnell.schnell_suche("rechnung dezember", q, heim=tmp)
            self.assertEqual(ergebnis.treffer[0].gruppe, "Geschlossen")


class AufrufTest(unittest.TestCase):
    def _lauf(self, *args):
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            code = ui.main(list(args))
        return code, puffer.getvalue()

    def test_version(self):
        code, ausgabe = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn(f"Fenster-Zurueck {fw.VERSION}", ausgabe)

    def test_liste_leer(self):
        with tempfile.TemporaryDirectory() as tmp:
            import os
            from unittest import mock

            with mock.patch.dict(os.environ, {"HOME": tmp}):
                code, ausgabe = self._lauf("--liste")
            self.assertEqual(code, 1)
            self.assertIn("liste=leer", ausgabe)

    def test_fusszeile_und_titel(self):
        self.assertIn("Super+Shift+T", ui.fusszeile())
        self.assertIn(fw.VERSION, ui.titel())

    def test_tastenkuerzel_steht_in_der_sitzung(self):
        pfad = Path(_bootstrap.OVERLAY) / "etc" / "skel" / ".config" / "xfce4" / "xfconf" / "xfce-perchannel-xml" / "xfce4-keyboard-shortcuts.xml"
        text = pfad.read_text(encoding="utf-8")
        self.assertEqual(text.count("&lt;Super&gt;&lt;Shift&gt;t"), 2)
        self.assertIn('value="lucavis-fenster-zurueck"', text)


if __name__ == "__main__":
    unittest.main()
