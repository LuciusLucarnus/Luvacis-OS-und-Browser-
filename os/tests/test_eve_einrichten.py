"""Tests fuer die Einrichtung von EVE: Logik, Fake-Ollama, Abbruch.

Der HTTP-Server hier ist ein echter Server auf 127.0.0.1. Geprueft wird der
echte Transport aus lucavis_core.eve, kein Ersatz. Ein echtes Modell braucht es
nicht.
"""

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap
from lucavis_core import eve, eve_einrichten


class OllamaFake(http.server.BaseHTTPRequestHandler):
    """Kleiner Ollama-Ersatz: /api/tags und /api/chat."""

    modelle: list[str] = []
    antwort: str = "EVE ist bereit."
    status_chat: int = 200

    def log_message(self, *_args) -> None:  # leise
        return

    def _json(self, status: int, daten: dict) -> None:
        roh = json.dumps(daten).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(roh)))
        self.end_headers()
        self.wfile.write(roh)

    def do_GET(self) -> None:  # noqa: N802 - Name von http.server
        if self.path == "/api/tags":
            self._json(200, {"models": [{"name": n} for n in self.modelle]})
        else:
            self._json(404, {"error": "nicht da"})

    def do_POST(self) -> None:  # noqa: N802
        laenge = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(laenge)
        if self.path == "/api/chat":
            if self.status_chat != 200:
                self._json(self.status_chat, {"error": "kaputt"})
                return
            self._json(200, {"message": {"role": "assistant", "content": self.antwort}})
        else:
            self._json(404, {"error": "nicht da"})


class Server:
    def __init__(self, modelle=(), antwort="EVE ist bereit.", status_chat=200):
        self.handler = type("Handler", (OllamaFake,), {
            "modelle": list(modelle), "antwort": antwort, "status_chat": status_chat,
        })
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), self.handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    @property
    def adresse(self) -> str:
        host, port = self.httpd.server_address[:2]
        return f"http://{host}:{port}"


def freier_port() -> int:
    """Ein Port, auf dem nichts antwortet."""
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ZustandTest(unittest.TestCase):
    def test_ohne_modell_kein_server(self):
        cfg = eve.Konfiguration(endpoint=f"http://127.0.0.1:{freier_port()}")
        zustand = eve_einrichten.zustand(cfg)
        self.assertEqual(zustand.schritt(), eve_einrichten.SCHRITT_OLLAMA)
        self.assertFalse(zustand.erreichbar)
        text = "\n".join(zustand.als_text())
        self.assertIn(eve_einrichten.INSTALL_BEFEHL, text)
        self.assertIn("Ollama ist nicht erreichbar", text)

    def test_server_ohne_modell(self):
        with Server(["qwen2.5:7b"]) as server:
            cfg = eve.Konfiguration(endpoint=server.adresse, modell="llama3.1:8b")
            zustand = eve_einrichten.zustand(cfg)
        self.assertEqual(zustand.schritt(), eve_einrichten.SCHRITT_MODELL)
        self.assertTrue(zustand.erreichbar)
        self.assertFalse(zustand.modell_da)
        self.assertFalse(zustand.empfohlen_da)
        self.assertEqual(zustand.modelle, ("qwen2.5:7b",))
        self.assertIn("Modell llama3.1:8b fehlt", "\n".join(zustand.als_text()))

    def test_server_mit_modell(self):
        with Server(["llama3.1:8b"]) as server:
            konfig = eve.Konfiguration(endpoint=server.adresse)
            zustand = eve_einrichten.zustand(konfig)
            noetig = eve_einrichten.braucht_einrichtung(konfig)
        self.assertEqual(zustand.schritt(), eve_einrichten.SCHRITT_FERTIG)
        self.assertTrue(zustand.modell_da)
        self.assertTrue(zustand.empfohlen_da)
        self.assertFalse(noetig)
        self.assertIn("EVE ist bereit", "\n".join(zustand.als_text()))

    def test_json_felder(self):
        with Server(["llama3.1:8b", "qwen2.5:7b"]) as server:
            daten = eve_einrichten.zustand(eve.Konfiguration(endpoint=server.adresse)).als_dict()
        self.assertEqual(daten["schritt"], "fertig")
        self.assertEqual(daten["empfehlung"], "llama3.1:8b")
        self.assertEqual(daten["groesse"], "4,9 GB")
        self.assertIn("llama3.1:8b", daten["modelle"])
        json.dumps(daten)  # muss JSON-faehig sein

    def test_modelle_sortiert(self):
        namen = eve_einrichten.modelle_sortiert(["zeta:1b", "llama3.1:8b", "alpha:3b", "llama3.1:8b"])
        self.assertEqual(namen, ["llama3.1:8b", "alpha:3b", "zeta:1b"])

    def test_empfohlen(self):
        self.assertTrue(eve_einrichten.empfohlen("llama3.1:8b"))
        self.assertTrue(eve_einrichten.empfohlen("llama3.1:70b"))
        self.assertFalse(eve_einrichten.empfohlen("qwen2.5:7b"))

    def test_prozent(self):
        self.assertEqual(eve_einrichten.prozent("pulling 42%"), 42)
        self.assertEqual(eve_einrichten.prozent("100% done"), 100)
        self.assertIsNone(eve_einrichten.prozent("pulling manifest"))
        self.assertIsNone(eve_einrichten.prozent(""))

    def test_groesse_text(self):
        self.assertIn("4,9 GB", eve_einrichten.groesse_text("llama3.1:8b"))
        self.assertIn("unbekannt", eve_einrichten.groesse_text("qwen2.5:7b"))


class BefehlTest(unittest.TestCase):
    def test_installationsbefehl(self):
        self.assertEqual(eve_einrichten.befehl_kopieren(),
                         "curl -fsSL ollama.com/install.sh | sh")
        self.assertEqual(eve_einrichten.start_befehl(), "ollama serve")
        self.assertIn("ollama.com", eve_einrichten.download_seite())

    def test_installations_text(self):
        text = "\n".join(eve_einrichten.installations_text())
        self.assertIn(eve_einrichten.INSTALL_BEFEHL, text)
        self.assertIn("kein Konto", text)

    def test_pull_befehl(self):
        self.assertEqual(eve_einrichten.pull_befehl("llama3.1:8b"),
                         ["ollama", "pull", "llama3.1:8b"])
        self.assertEqual(eve_einrichten.pull_befehl(""), ["ollama", "pull", "llama3.1:8b"])

    def test_bereit_text(self):
        text = eve_einrichten.bereit_text(eve.Konfiguration())
        self.assertEqual(text[0], "EVE ist bereit.")
        self.assertIn("llama3.1:8b", text[1])
        self.assertIn("Zum Ausprobieren", text[3])


class PullTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bin = Path(self.tmp.name) / "bin"
        self.bin.mkdir()

    def skript(self, name: str, inhalt: str) -> Path:
        pfad = self.bin / name
        pfad.write_text("#!/bin/bash\n" + inhalt, encoding="utf-8")
        pfad.chmod(0o755)
        return pfad

    def test_pull_liest_fortschritt(self):
        self.skript("ollama", (
            "echo 'pulling manifest'\n"
            "for p in 10 40 100; do echo \"pulling abc $p%\"; sleep 0.02; done\n"
            "echo 'success'\n"
        ))
        umgebung = dict(os.environ, PATH=f"{self.bin}:{os.environ.get('PATH', '')}")
        with mock.patch.dict(os.environ, umgebung):
            lauf = eve_einrichten.PullLauf("llama3.1:8b").starten()
            zeilen = list(lauf.zeilen())
        self.assertTrue(lauf.fertig(), zeilen)
        werte = [eve_einrichten.prozent(z) for z in zeilen]
        self.assertEqual([w for w in werte if w is not None], [10, 40, 100])
        self.assertIn("success", zeilen)

    def test_abbruch(self):
        self.skript("ollama", "echo 'pulling 1%'\nsleep 30\necho fertig\n")
        umgebung = dict(os.environ, PATH=f"{self.bin}:{os.environ.get('PATH', '')}")
        with mock.patch.dict(os.environ, umgebung):
            lauf = eve_einrichten.PullLauf("llama3.1:8b").starten()
            self.assertIsNotNone(lauf.prozess)
            zeit = time.time()
            lauf.abbrechen()
            dauer = time.time() - zeit
        self.assertTrue(lauf.abgebrochen)
        self.assertFalse(lauf.fertig())
        self.assertIsNotNone(lauf.prozess.poll())
        self.assertLess(dauer, 10)
        self.assertNotEqual(lauf.prozess.returncode, 0)

    def test_abbrechen_ohne_start(self):
        lauf = eve_einrichten.PullLauf("x")
        lauf.abbrechen()
        self.assertTrue(lauf.abgebrochen)
        self.assertFalse(lauf.fertig())


class SchluesselTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ziel = Path(self.tmp.name) / "eve.conf"

    def test_key_geht_nicht_in_die_datei(self):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append((cmd, eingabe))
            return 0, ""

        cfg = eve.Konfiguration(endpoint="https://api.example.test/v1", modell="gpt-test")
        with mock.patch.dict(os.environ, {"HOME": self.tmp.name, "LUCAVIS_EVE_CONFIG": ""}):
            ok, datei_text, key_text = eve_einrichten.speichern(cfg, "geheim-123", run)
        self.assertTrue(ok)
        self.assertIn("Key im Schluesselbund", key_text)
        self.assertEqual(aufrufe[0][0][0], "secret-tool")
        self.assertEqual(aufrufe[0][1], "geheim-123")
        geschrieben = Path(self.tmp.name) / ".config/lucavis/eve.conf"
        self.assertTrue(geschrieben.is_file(), datei_text)
        self.assertNotIn("geheim-123", geschrieben.read_text(encoding="utf-8"))

    def test_key_speichern_scheitert(self):
        cfg = eve.Konfiguration()
        ok, _, key_text = eve_einrichten.speichern(cfg, "x", lambda *a, **k: (1, ""))
        self.assertFalse(ok)
        self.assertIn("Schluesselbund", key_text)

    def test_ohne_key(self):
        with mock.patch.dict(os.environ, {"HOME": self.tmp.name, "LUCAVIS_EVE_CONFIG": ""}):
            ok, _, key_text = eve_einrichten.speichern(eve.Konfiguration())
        self.assertTrue(ok)
        self.assertIn("Kein Key", key_text)

    def test_key_pruefen_echter_aufruf(self):
        with Server(antwort="EVE ist bereit.") as server:
            antwort = eve_einrichten.key_pruefen(
                eve.Konfiguration(endpoint=server.adresse))
        self.assertTrue(antwort.ok)
        self.assertEqual(antwort.text, "EVE ist bereit.")

    def test_key_pruefen_fehler_im_klartext(self):
        cfg = eve.Konfiguration(endpoint=f"http://127.0.0.1:{freier_port()}")
        antwort = eve_einrichten.key_pruefen(cfg)
        self.assertFalse(antwort.ok)
        self.assertIn("antwortet nicht", antwort.fehler)


class ProfilTest(unittest.TestCase):
    def test_arbeitsplatz_erlaubt(self):
        self.assertTrue(eve_einrichten.profil_ok("arbeit")[0])

    def test_feierabend_gesperrt(self):
        erlaubt, text = eve_einrichten.profil_ok("feierabend")
        self.assertFalse(erlaubt)
        self.assertIn("Feierabend", text)


if __name__ == "__main__":
    unittest.main()
