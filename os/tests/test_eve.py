"""Tests fuer EVE ohne Netz: Konfiguration, Schluessel, Modell, Kontext, Kuerzel."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path

import _bootstrap  # noqa: F401
from lucavis_core import eve, model

KONFIG_TEXT = "[eve]\nversion = 1\nendpoint = http://localhost:11434\nmodell = llama3.1:8b\nart = ollama\n"


def fake_transport(antworten):
    """Transport-Stub: URL -> (Code, Text). Merkt sich alle Aufrufe."""
    aufrufe = []

    def transport(url, payload, headers, timeout):
        aufrufe.append((url, payload, dict(headers)))
        for ende, antwort in antworten.items():
            if url.endswith(ende):
                return antwort
        return 0, "kein Endpunkt"

    transport.aufrufe = aufrufe
    return transport


class KonfigurationTest(unittest.TestCase):
    def test_standardwerte(self):
        cfg = eve.Konfiguration()
        self.assertEqual(cfg.endpoint, eve.ENDPOINT_STANDARD)
        self.assertEqual(cfg.modell, eve.MODELL_STANDARD)
        self.assertEqual(cfg.art, eve.ART_OLLAMA)
        self.assertEqual(cfg.endpoint, model.EVE_ENDPOINT)
        self.assertEqual(cfg.modell, model.EVE_MODELL)

    def test_fehlende_datei(self):
        cfg = eve.load("/tmp/gibt-es-nicht-eve.conf")
        self.assertEqual(cfg.endpoint, eve.ENDPOINT_STANDARD)

    def test_speichern_und_laden(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            eve.save(eve.Konfiguration(endpoint="http://192.168.1.5:11434",
                                      modell="mistral:7b"), ziel)
            cfg = eve.load(ziel)
            self.assertEqual(cfg.endpoint, "http://192.168.1.5:11434")
            self.assertEqual(cfg.modell, "mistral:7b")

    def test_datei_hat_abschnitt_eve(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            eve.save(eve.Konfiguration(), ziel)
            text = ziel.read_text(encoding="utf-8")
            self.assertIn("[eve]", text)
            self.assertIn("modell = llama3.1:8b", text)

    def test_key_steht_nie_in_der_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            eve.save(eve.Konfiguration(), ziel)
            text = ziel.read_text(encoding="utf-8").lower()
            self.assertNotIn("key", text)
            self.assertNotIn("token", text)
            self.assertNotIn("secret", text)

    def test_kaputte_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            ziel.write_text("kein ini", encoding="utf-8")
            self.assertEqual(eve.load(ziel).modell, eve.MODELL_STANDARD)

    def test_ohne_abschnitt(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve.conf"
            ziel.write_text("[andere]\nx = 1\n", encoding="utf-8")
            self.assertEqual(eve.load(ziel).endpoint, eve.ENDPOINT_STANDARD)

    def test_endpoint_pruefen(self):
        self.assertEqual(eve.normalisiere_endpoint("ftp://x"), eve.ENDPOINT_STANDARD)
        self.assertEqual(eve.normalisiere_endpoint("javascript:alert(1)"), eve.ENDPOINT_STANDARD)
        self.assertEqual(eve.normalisiere_endpoint(None), eve.ENDPOINT_STANDARD)
        self.assertEqual(eve.normalisiere_endpoint(" https://api.example.com/v1/ "),
                         "https://api.example.com/v1")

    def test_modell_pruefen(self):
        self.assertEqual(eve.normalisiere_modell("   "), eve.MODELL_STANDARD)
        self.assertEqual(eve.normalisiere_modell("qwen2.5  7b"), "qwen2.5 7b")
        self.assertEqual(eve.normalisiere_modell(None), eve.MODELL_STANDARD)

    def test_art_aus_v1(self):
        self.assertEqual(eve.normalisiere_art("", "https://x/v1"), eve.ART_OPENAI)
        self.assertEqual(eve.normalisiere_art("OLLAMA", "https://x/v1"), eve.ART_OLLAMA)

    def test_pfad_aus_env(self):
        pfad = eve.config_path(None, {"LUCAVIS_EVE_CONFIG": "/tmp/e.conf", "HOME": "/tmp/x"})
        self.assertEqual(pfad, Path("/tmp/e.conf"))

    def test_pfad_aus_home(self):
        pfad = eve.config_path(None, {"HOME": "/tmp/heim"})
        self.assertEqual(pfad, Path("/tmp/heim/.config/lucavis/eve.conf"))


class SchluesselTest(unittest.TestCase):
    def _runner(self, code=0, ausgabe="", merken=None):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append((list(cmd), eingabe))
            if merken is not None:
                merken.append(eingabe)
            return code, ausgabe

        run.aufrufe = aufrufe
        return run

    def test_setzen_nutzt_secret_tool(self):
        run = self._runner()
        ok, text = eve.schluessel_setzen("sk-123", run)
        self.assertTrue(ok)
        self.assertIn("Schluesselbund", text)
        self.assertEqual(run.aufrufe[0][0][0], "secret-tool")
        self.assertIn("store", run.aufrufe[0][0])
        self.assertEqual(run.aufrufe[0][1], "sk-123")

    def test_leerer_key(self):
        run = self._runner()
        ok, text = eve.schluessel_setzen("   ", run)
        self.assertFalse(ok)
        self.assertEqual(run.aufrufe, [])

    def test_setzen_scheitert_ohne_secret_tool(self):
        ok, text = eve.schluessel_setzen("sk-123", self._runner(code=127))
        self.assertFalse(ok)
        self.assertIn("secret-tool", text)

    def test_holen(self):
        key, fehler = eve.schluessel_holen(self._runner(ausgabe="sk-9\n"))
        self.assertEqual(key, "sk-9")
        self.assertEqual(fehler, "")

    def test_holen_ohne_key(self):
        key, fehler = eve.schluessel_holen(self._runner(code=1))
        self.assertEqual(key, "")
        self.assertIn("kein Schluessel", fehler)

    def test_loeschen(self):
        ok, text = eve.schluessel_loeschen(self._runner())
        self.assertTrue(ok)
        self.assertIn("geloescht", text)

    def test_loeschen_scheitert(self):
        ok, _ = eve.schluessel_loeschen(self._runner(code=1))
        self.assertFalse(ok)

    def test_status_mit_key(self):
        self.assertIn("im Schluesselbund", eve.schluessel_status(self._runner(ausgabe="sk-1")))

    def test_status_ohne_key(self):
        self.assertIn("keiner", eve.schluessel_status(self._runner(code=1)))


class LageTest(unittest.TestCase):
    def test_bereit(self):
        transport = fake_transport({
            "/api/tags": (200, json.dumps({"models": [{"name": "llama3.1:8b"},
                                                      {"name": "qwen2.5:7b"}]})),
        })
        lage = eve.lage(eve.Konfiguration(), transport)
        self.assertTrue(lage.erreichbar)
        self.assertTrue(lage.modell_da)
        self.assertIn("bereit", lage.als_text()[0])

    def test_modell_fehlt(self):
        transport = fake_transport({
            "/api/tags": (200, json.dumps({"models": [{"name": "qwen2.5:7b"}]})),
        })
        lage = eve.lage(eve.Konfiguration(), transport)
        self.assertTrue(lage.erreichbar)
        self.assertFalse(lage.modell_da)
        self.assertIn("ollama pull", lage.hinweis)

    def test_endpoint_aus(self):
        lage = eve.lage(eve.Konfiguration(), fake_transport({}))
        self.assertFalse(lage.erreichbar)
        texte = "\n".join(lage.als_text())
        self.assertIn("Kein Modell erreichbar", texte)
        self.assertIn("ollama serve", texte)

    def test_http_fehler(self):
        transport = fake_transport({"/api/tags": (500, "kaputt")})
        lage = eve.lage(eve.Konfiguration(), transport)
        self.assertFalse(lage.erreichbar)
        self.assertIn("500", lage.fehler)

    def test_kurz_stand(self):
        cfg = eve.Konfiguration()
        self.assertIn("llama3.1:8b", eve.kurz_stand(cfg))
        self.assertIn("nicht erreichbar", eve.kurz_stand(cfg, eve.Lage(erreichbar=False, fehler="x")))

    def test_openai_liste(self):
        cfg = eve.Konfiguration(endpoint="https://api.example.com/v1", art=eve.ART_OPENAI)
        transport = fake_transport({
            "/v1/models": (200, json.dumps({"data": [{"id": "llama3.1:8b"}]})),
        })
        lage = eve.lage(cfg, transport)
        self.assertTrue(lage.modell_da)
        self.assertEqual(transport.aufrufe[0][0], "https://api.example.com/v1/models")


class FrageTest(unittest.TestCase):
    def test_ollama_antwort(self):
        transport = fake_transport({
            "/api/chat": (200, json.dumps({"message": {"content": "Hallo Testperson"}})),
        })
        antwort = eve.frage(eve.Konfiguration(), (), "Hallo", transport=transport)
        self.assertTrue(antwort.ok)
        self.assertEqual(antwort.text, "Hallo Testperson")

    def test_anfrage_hat_modell_und_system(self):
        transport = fake_transport({
            "/api/chat": (200, json.dumps({"message": {"content": "ok"}})),
        })
        eve.frage(eve.Konfiguration(), (), "Hallo", transport=transport)
        url, koerper, kopf = transport.aufrufe[0]
        self.assertEqual(url, "http://localhost:11434/api/chat")
        self.assertEqual(koerper["model"], "llama3.1:8b")
        self.assertEqual(koerper["messages"][0]["role"], "system")
        self.assertIn("EVE", koerper["messages"][0]["content"])
        self.assertNotIn("Authorization", kopf)

    def test_openai_mit_key(self):
        cfg = eve.Konfiguration(endpoint="https://api.example.com/v1", art=eve.ART_OPENAI)
        transport = fake_transport({
            "/v1/chat/completions": (200, json.dumps({
                "choices": [{"message": {"content": "Servus"}}],
            })),
        })
        antwort = eve.frage(cfg, (), "Hallo", transport=transport, key="sk-1")
        self.assertEqual(antwort.text, "Servus")
        self.assertEqual(transport.aufrufe[0][2].get("Authorization"), "Bearer sk-1")

    def test_ohne_key_kein_header(self):
        cfg = eve.Konfiguration(endpoint="https://api.example.com/v1", art=eve.ART_OPENAI)
        transport = fake_transport({"/v1/chat/completions": (200, "{}")})
        eve.frage(cfg, (), "Hallo", transport=transport)
        self.assertNotIn("Authorization", transport.aufrufe[0][2])

    def test_http_fehler(self):
        transport = fake_transport({"/api/chat": (500, "Modell fehlt")})
        antwort = eve.frage(eve.Konfiguration(), (), "Hallo", transport=transport)
        self.assertFalse(antwort.ok)
        self.assertIn("HTTP 500", antwort.fehler)
        self.assertIn("Modell fehlt", antwort.hinweis)

    def test_endpoint_aus(self):
        antwort = eve.frage(eve.Konfiguration(), (), "Hallo", transport=fake_transport({}))
        self.assertFalse(antwort.ok)
        self.assertIn("antwortet nicht", antwort.fehler)
        self.assertIn("ollama serve", antwort.hinweis)

    def test_leere_antwort(self):
        transport = fake_transport({"/api/chat": (200, "{}")})
        antwort = eve.frage(eve.Konfiguration(), (), "Hallo", transport=transport)
        self.assertFalse(antwort.ok)
        self.assertIn("leer", antwort.fehler)

    def test_leere_frage_sendet_nichts(self):
        transport = fake_transport({})
        antwort = eve.frage(eve.Konfiguration(), (), "   ", transport=transport)
        self.assertFalse(antwort.ok)
        self.assertEqual(transport.aufrufe, [])

    def test_kontext_steht_im_system(self):
        transport = fake_transport({
            "/api/chat": (200, json.dumps({"message": {"content": "ok"}})),
        })
        eve.frage(eve.Konfiguration(), (), "Was ist das?", "Zwischenablage:\nHallo Welt",
                  transport=transport)
        system = transport.aufrufe[0][1]["messages"][0]["content"]
        self.assertIn("Hallo Welt", system)

    def test_verlauf_geht_mit(self):
        transport = fake_transport({
            "/api/chat": (200, json.dumps({"message": {"content": "ok"}})),
        })
        verlauf = (eve.Nachricht("user", "Erste Frage"), eve.Nachricht("assistant", "Erste Antwort"))
        eve.frage(eve.Konfiguration(), verlauf, "Zweite", transport=transport)
        rollen = [n["role"] for n in transport.aufrufe[0][1]["messages"]]
        self.assertEqual(rollen, ["system", "user", "assistant", "user"])

    def test_openai_antwort_aus_text(self):
        cfg = eve.Konfiguration(art=eve.ART_OPENAI)
        self.assertEqual(eve.antwort_lesen(cfg, json.dumps({
            "choices": [{"text": "Alt"}],
        })), "Alt")

    def test_kaputte_antwort(self):
        self.assertEqual(eve.antwort_lesen(eve.Konfiguration(), "kein json"), "")


class FlussTest(unittest.TestCase):
    def test_ollama_stuecke(self):
        zeilen = [
            json.dumps({"message": {"content": "Hal"}}),
            json.dumps({"message": {"content": "lo"}}),
            json.dumps({"done": True}),
        ]
        self.assertEqual(list(eve.stream_texte(zeilen)), ["Hal", "lo"])

    def test_openai_stuecke(self):
        zeilen = [
            json.dumps({"choices": [{"delta": {"content": "Hal"}}]}),
            json.dumps({"choices": [{"delta": {"content": "lo"}}]}),
        ]
        self.assertEqual(list(eve.stream_texte(zeilen, eve.ART_OPENAI)), ["Hal", "lo"])

    def test_kaputte_zeilen_werden_uebersprungen(self):
        self.assertEqual(list(eve.stream_texte(["kein json", "", "{}"])), [])

    def test_frage_stream_mit_zeilen(self):
        cfg = eve.Konfiguration()
        stuecke = list(eve.frage_stream(
            cfg, (), "Hallo", zeilen=[json.dumps({"message": {"content": "Hi"}})]
        ))
        self.assertEqual(stuecke, ["Hi"])

    def test_frage_stream_leer(self):
        with self.assertRaises(eve.EveFehler):
            list(eve.frage_stream(eve.Konfiguration(), (), " "))


class KontextTest(unittest.TestCase):
    def test_zwischenablage_und_notiz(self):
        text = eve.kontext_text("Kopiert", [], "Getippt")
        self.assertIn("Zwischenablage", text)
        self.assertIn("Kopiert", text)
        self.assertIn("Getippter Text", text)

    def test_leerer_kontext(self):
        self.assertEqual(eve.kontext_text(), "")

    def test_datei_lesen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "notiz.txt"
            ziel.write_text("Zeile eins", encoding="utf-8")
            text, fehler = eve.datei_lesen(ziel)
            self.assertEqual(text, "Zeile eins")
            self.assertEqual(fehler, "")

    def test_fehlende_datei(self):
        text, fehler = eve.datei_lesen("/tmp/gibt-es-nicht.txt")
        self.assertEqual(text, "")
        self.assertIn("keine Datei", fehler)

    def test_binaere_datei(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "bild.png"
            ziel.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
            text, fehler = eve.datei_lesen(ziel)
            self.assertEqual(text, "")
            self.assertIn("binaer", fehler)

    def test_datei_im_kontext(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "a.txt"
            ziel.write_text("Inhalt A", encoding="utf-8")
            text = eve.kontext_text("", [str(ziel)])
        self.assertIn("Datei 1", text)
        self.assertIn("Inhalt A", text)

    def test_hoechstens_drei_dateien(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfade = []
            for nummer in range(5):
                ziel = Path(tmp) / f"{nummer}.txt"
                ziel.write_text(f"Inhalt {nummer}", encoding="utf-8")
                pfade.append(str(ziel))
            text = eve.kontext_text("", pfade)
        self.assertIn("Datei 3", text)
        self.assertNotIn("Datei 4", text)

    def test_verlauf_anhaengen(self):
        verlauf = eve.verlauf_anhaengen((), "user", "Hallo")
        self.assertEqual(verlauf[0].rolle, "user")
        self.assertEqual(eve.verlauf_anhaengen(verlauf, "system", "x"), verlauf)

    def test_verlauf_wird_kurz_gehalten(self):
        verlauf = ()
        for nummer in range(60):
            verlauf = eve.verlauf_anhaengen(verlauf, "user", str(nummer))
        self.assertEqual(len(verlauf), eve.MAX_VERLAUF)
        self.assertEqual(verlauf[-1].text, "59")


class KuerzelTest(unittest.TestCase):
    def test_setzen(self):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append(list(cmd))
            return 0, ""

        ok, text = eve.kurzbefehl_setzen(run)
        self.assertTrue(ok)
        self.assertIn("Ctrl+Alt+A", text)
        befehl = aufrufe[0]
        self.assertEqual(befehl[0], "xfconf-query")
        self.assertIn("xfce4-keyboard-shortcuts", befehl)
        self.assertIn(eve.XFCONF_BEFEHL, befehl)
        self.assertIn(eve.TOGGLE_BEFEHL, befehl)

    def test_setzen_scheitert(self):
        def run(cmd, eingabe=None):
            return 127, ""

        ok, text = eve.kurzbefehl_setzen(run)
        self.assertFalse(ok)
        self.assertIn("xfconf-query", text)

    def test_lesen(self):
        def run(cmd, eingabe=None):
            return 0, "lucavis-eve --toggle\n"

        wert, fehler = eve.kurzbefehl_lesen(run)
        self.assertEqual(wert, "lucavis-eve --toggle")
        self.assertEqual(fehler, "")

    def test_lesen_ohne_wert(self):
        def run(cmd, eingabe=None):
            return 1, ""

        wert, fehler = eve.kurzbefehl_lesen(run)
        self.assertEqual(wert, "")
        self.assertIn("nicht gesetzt", fehler)

    def test_kuerzel_ist_ctrl_alt_a(self):
        self.assertEqual(eve.KURZBEFEHL, "Ctrl+Alt+A")
        self.assertTrue(eve.XFCONF_BEFEHL.endswith("<Primary><Alt>a"))


class AnfrageDateiTest(unittest.TestCase):
    def test_schreiben_und_nehmen(self):
        with tempfile.TemporaryDirectory() as tmp:
            ziel = Path(tmp) / "eve-anfrage"
            eve.anfrage_schreiben("Was ist Lucavis?", ziel)
            self.assertEqual(eve.anfrage_nehmen(ziel), "Was ist Lucavis?")
            self.assertFalse(ziel.exists())

    def test_nehmen_ohne_datei(self):
        self.assertEqual(eve.anfrage_nehmen(Path("/tmp/gibt-es-nicht-anfrage")), "")


class ProfilTest(unittest.TestCase):
    def test_arbeitsplatz_erlaubt(self):
        erlaubt, text = eve.profil_erlaubt("arbeit")
        self.assertTrue(erlaubt)
        self.assertIn("Arbeitsplatz", text)

    def test_feierabend_gesperrt(self):
        erlaubt, text = eve.profil_erlaubt("feierabend")
        self.assertFalse(erlaubt)
        self.assertIn("gesperrt", text)


if __name__ == "__main__":
    unittest.main()
