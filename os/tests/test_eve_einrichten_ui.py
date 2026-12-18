"""Tests fuer das Fenster "EVE einrichten". Ohne GTK, ohne Netz."""

import io
import unittest
from contextlib import redirect_stderr

import _bootstrap  # noqa: F401
from lucavis_core import eve, eve_einrichten as kern
from lucavis_ui import eve_einrichten as fenster


def zustand(schritt: str) -> kern.Zustand:
    cfg = eve.Konfiguration()
    if schritt == kern.SCHRITT_OLLAMA:
        return kern.Zustand(cfg=cfg, erreichbar=False)
    if schritt == kern.SCHRITT_MODELL:
        return kern.Zustand(cfg=cfg, erreichbar=True, modell_da=False,
                            modelle=("qwen2.5:7b",), empfohlen_da=False)
    return kern.Zustand(cfg=cfg, erreichbar=True, modell_da=True,
                        modelle=("llama3.1:8b",), empfohlen_da=True)


class TextTest(unittest.TestCase):
    def test_titel(self):
        self.assertIn("EVE einrichten", fenster.fenster_titel())
        self.assertIn("Lucavis", fenster.fenster_titel())

    def test_schritt_titel(self):
        self.assertIn("Ollama fehlt", fenster.schritt_titel(zustand(kern.SCHRITT_OLLAMA)))
        self.assertIn("Modell fehlt", fenster.schritt_titel(zustand(kern.SCHRITT_MODELL)))
        self.assertIn("EVE ist bereit", fenster.schritt_titel(zustand(kern.SCHRITT_FERTIG)))
        self.assertIn("Schritt 1 von 3", fenster.schritt_titel(zustand(kern.SCHRITT_OLLAMA)))
        self.assertIn("Schritt 3 von 3", fenster.schritt_titel(zustand(kern.SCHRITT_FERTIG)))

    def test_modell_zeilen_markiert_die_empfehlung(self):
        zeilen = fenster.modell_zeilen(zustand(kern.SCHRITT_MODELL))
        self.assertEqual(zeilen, ["qwen2.5:7b"])
        zeilen = fenster.modell_zeilen(zustand(kern.SCHRITT_FERTIG))
        self.assertEqual(zeilen, ["llama3.1:8b (empfohlen)"])

    def test_kosten_text_nennt_groesse_und_abbruch(self):
        text = fenster.kosten_text(zustand(kern.SCHRITT_MODELL))
        self.assertIn("4,9 GB", text)
        self.assertIn("abbrechen", text)

    def test_fortschritt_text(self):
        self.assertEqual(fenster.fortschritt_text("  pulling 3%  "), "pulling 3%")
        self.assertEqual(fenster.fortschritt_text(None or ""), "")
        self.assertLessEqual(len(fenster.fortschritt_text("x" * 500)), 200)


class GtkFehltTest(unittest.TestCase):
    def test_ohne_gtk_exit_2(self):
        with redirect_stderr(io.StringIO()) as fehler:
            code = fenster.run()
        self.assertEqual(code, 2)
        self.assertIn("GTK 3 ist nicht verfuegbar", fehler.getvalue())
        self.assertIn("--pruefen", fehler.getvalue())


class AufbauTest(unittest.TestCase):
    def test_gtk_wird_nur_in_run_geladen(self):
        text = (fenster.__file__ and open(fenster.__file__, encoding="utf-8").read()) or ""
        vor_run = text.split("def run()", 1)[0]
        self.assertNotIn("import gi", vor_run)

    def test_fenster_hat_alle_schritte(self):
        quelle = open(fenster.__file__, encoding="utf-8").read()
        self.assertIn("baue_ollama", quelle)
        self.assertIn("baue_modell", quelle)
        self.assertIn("baue_fertig", quelle)
        self.assertIn("schluessel_dialog", quelle)
        self.assertIn("abbrechen", quelle)
        self.assertIn("Befehl kopieren", quelle)
        self.assertIn("Erneut pruefen", quelle)
        self.assertIn("eigenen Schluessel", quelle)

    def test_abbrechen_ist_verdrahtet(self):
        quelle = open(fenster.__file__, encoding="utf-8").read()
        self.assertIn(".abbrechen()", quelle)
        self.assertIn("ProgressBar", quelle)


class EveStartTest(unittest.TestCase):
    def test_eve_oeffnet_die_einrichtung_bei_bedarf(self):
        text = open(
            __import__("lucavis_ui.eve", fromlist=["eve"]).__file__, encoding="utf-8"
        ).read()
        self.assertIn("braucht_einrichtung", text)
        self.assertIn("eve_einrichten", text)


if __name__ == "__main__":
    unittest.main()
