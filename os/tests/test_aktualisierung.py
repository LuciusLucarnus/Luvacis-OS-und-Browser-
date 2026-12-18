"""Tests fuer die Aktualisierung: apt lesen, pruefen, installieren, Stand, Bau."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_cli import aktualisierung as cli
from lucavis_core import aktualisierung as aktual, model

JETZT = 1_767_000_000.0  # 09.12.2026, 08:40 UTC

APT_TEXT = """\
Hinweis: Dies ist nur eine Simulation!
Die folgenden Pakete werden aktualisiert:
  libssl3 libc6
Die folgenden NEUEN Pakete werden installiert:
0 aktualisiert, 0 neu installiert, 0 zu entfernen und 0 nicht aktualisiert.
Inst libssl3 [3.0.11-1~deb12u2] (3.0.11-1~deb12u2+deb12u1 Debian-Security:12/stable [amd64])
Inst libc6 [2.36-9+deb12u4] (2.36-9+deb12u7 Debian:12.11/stable [amd64])
Inst quest [0.8.11-89] (0.8.12-1 packages.quest.app:stable [amd64])
Conf libssl3 (3.0.11-1~deb12u2+deb12u1 Debian-Security:12/stable [amd64])
"""


def runner(code=0, ausgabe=APT_TEXT, aufrufe=None):
    def lauf(cmd):
        if aufrufe is not None:
            aufrufe.append(list(cmd))
        return code, ausgabe

    return lauf


class LesenTest(unittest.TestCase):
    def test_drei_pakete_mit_quelle(self):
        pakete = aktual.parse_apt_ausgabe(APT_TEXT)
        self.assertEqual([p.name for p in pakete], ["libssl3", "libc6", "quest"])
        self.assertEqual(pakete[0].alt, "3.0.11-1~deb12u2")
        self.assertEqual(pakete[0].neu, "3.0.11-1~deb12u2+deb12u1")
        self.assertEqual([p.quelle for p in pakete], ["Debian", "Debian", "Quest"])

    def test_unsinn_wird_uebersprungen(self):
        self.assertEqual(aktual.parse_apt_ausgabe(""), [])
        self.assertEqual(aktual.parse_apt_ausgabe("Inst kaputt"), [])
        self.assertEqual(aktual.parse_apt_ausgabe(None), [])

    def test_fehler_text(self):
        self.assertEqual(aktual.fehler_text("E: Listen fehlen"), "Listen fehlen")
        self.assertEqual(aktual.fehler_text("irgendwas\nE: kaputt\n"), "kaputt")
        self.assertEqual(aktual.fehler_text(""), "keine Ausgabe")

    def test_quellen_mit_und_ohne_quest(self):
        with tempfile.TemporaryDirectory() as tmp:
            datei = Path(tmp) / "quest.sources"
            self.assertEqual(aktual.quellen(datei), ("Debian",))
            datei.write_text("Types: deb\n", encoding="utf-8")
            self.assertEqual(aktual.quellen(datei), ("Debian", "Quest"))


class PruefenTest(unittest.TestCase):
    def test_simulation_ohne_root(self):
        aufrufe = []
        ergebnis = aktual.pruefen(run=runner(aufrufe=aufrufe), zeit=JETZT, quest_pfad="/nix")
        self.assertEqual(aufrufe, [["apt-get", "-s", "upgrade"]])
        self.assertTrue(ergebnis.ok)
        self.assertEqual(ergebnis.anzahl, 3)
        self.assertEqual(ergebnis.hinweis, "3 Aktualisierungen verfuegbar.")
        self.assertEqual(ergebnis.zeit, JETZT)
        self.assertEqual(ergebnis.quellen, ("Debian",))
        self.assertFalse(ergebnis.aktuell)

    def test_aktuell(self):
        ergebnis = aktual.pruefen(
            run=runner(ausgabe="0 aktualisiert, 0 neu installiert.\n0 upgraded, 0 newly installed."),
            zeit=JETZT,
            quest_pfad="/nix",
        )
        self.assertTrue(ergebnis.ok)
        self.assertEqual(ergebnis.anzahl, 0)
        self.assertTrue(ergebnis.aktuell)
        self.assertEqual(ergebnis.hinweis, "System ist aktuell.")

    def test_fehler_von_apt(self):
        ergebnis = aktual.pruefen(
            run=runner(code=100, ausgabe="E: Sperre konnte nicht geholt werden"),
            zeit=JETZT,
            quest_pfad="/nix",
        )
        self.assertFalse(ergebnis.ok)
        self.assertIn("Code 100", ergebnis.hinweis)
        self.assertIn("Sperre", ergebnis.hinweis)

    def test_runner_wirft(self):
        def kaputt(_cmd):
            raise OSError("apt-get fehlt")

        ergebnis = aktual.pruefen(run=kaputt, zeit=JETZT, quest_pfad="/nix")
        self.assertFalse(ergebnis.ok)
        self.assertIn("nicht moeglich", ergebnis.hinweis)

    def test_json_der_pruefung(self):
        ergebnis = aktual.pruefen(run=runner(), zeit=JETZT, quest_pfad="/nix")
        daten = ergebnis.to_dict()
        self.assertEqual(daten["art"], "pruefen")
        self.assertEqual(daten["anzahl"], 3)
        self.assertEqual(daten["pakete"][2]["quelle"], "Quest")
        self.assertIn("zeit_text", daten)
        json.dumps(daten)


class InstallierenTest(unittest.TestCase):
    def test_ohne_bestaetigung_passiert_nichts(self):
        aufrufe = []
        lauf = aktual.installieren(
            aktual.pruefen(run=runner(), zeit=JETZT, quest_pfad="/nix"),
            run=runner(aufrufe=aufrufe),
            zeit=JETZT,
            bestaetigt=False,
        )
        self.assertEqual(aufrufe, [])
        self.assertFalse(lauf.ok)
        self.assertEqual(lauf.code, 2)
        self.assertIn("Bestaetigung", lauf.hinweis)

    def test_befehl_als_root(self):
        befehl, weg = aktual.install_befehl(euid=0)
        self.assertEqual(befehl, ["apt-get", "-y", "upgrade"])
        self.assertEqual(weg, "als root")

    def test_befehl_mit_pkexec_dann_sudo(self):
        befehl, weg = aktual.install_befehl(euid=1000, which=lambda name: "/usr/bin/" + name if name == "pkexec" else None)
        self.assertEqual(befehl[0], "pkexec")
        self.assertEqual(weg, "mit pkexec")
        befehl, weg = aktual.install_befehl(euid=1000, which=lambda name: "/usr/bin/sudo" if name == "sudo" else None)
        self.assertEqual(befehl[0], "sudo")
        self.assertEqual(weg, "mit sudo")
        befehl, weg = aktual.install_befehl(euid=1000, which=lambda _name: None)
        self.assertEqual(befehl, [])
        self.assertEqual(weg, "")

    def test_kein_root_klare_meldung(self):
        lauf = aktual.installieren(
            run=runner(), zeit=JETZT, bestaetigt=True, euid=1000, which=lambda _n: None
        )
        self.assertFalse(lauf.ok)
        self.assertEqual(lauf.code, 1)
        self.assertIn("Kein root", lauf.hinweis)
        self.assertIn("sudo apt-get upgrade", lauf.hinweis)

    def test_installation_laeuft(self):
        aufrufe = []
        pruefung = aktual.pruefen(run=runner(), zeit=JETZT, quest_pfad="/nix")
        lauf = aktual.installieren(
            pruefung,
            run=runner(aufrufe=aufrufe),
            zeit=JETZT,
            bestaetigt=True,
            euid=0,
        )
        self.assertEqual(aufrufe, [["apt-get", "-y", "upgrade"]])
        self.assertTrue(lauf.ok)
        self.assertEqual(lauf.art, "installieren")
        self.assertEqual(lauf.anzahl, 3)
        self.assertEqual(lauf.pakete, ("libssl3", "libc6", "quest"))
        self.assertIn("Neustart", lauf.hinweis)

    def test_installation_fehler(self):
        lauf = aktual.installieren(
            run=runner(code=100, ausgabe="E: Kein Platz"),
            zeit=JETZT,
            bestaetigt=True,
            euid=0,
        )
        self.assertFalse(lauf.ok)
        self.assertEqual(lauf.code, 100)
        self.assertIn("Kein Platz", lauf.hinweis)


class StandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)
        self.datei = self.heim / "aktualisierung.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_leerer_stand(self):
        stand = aktual.load(self.datei)
        self.assertEqual(stand.laeufe, ())
        self.assertIsNone(stand.letzter)
        self.assertEqual(aktual.stand_text(stand), ["Noch nicht geprueft."])
        self.assertIn("Noch nicht geprueft", aktual.kurz_stand(stand))

    def test_roundtrip(self):
        ergebnis = aktual.pruefen(run=runner(), zeit=JETZT, quest_pfad="/nix")
        install = aktual.installieren(
            ergebnis, run=runner(), zeit=JETZT + 60, bestaetigt=True, euid=0
        )
        pruef_lauf = aktual.Lauf(
            art="pruefen", zeit=JETZT, ok=True, anzahl=3, hinweis=ergebnis.hinweis
        )
        stand = aktual.anhaengen(aktual.anhaengen(aktual.Stand(), pruef_lauf), install)
        aktual.save(stand, self.datei)
        gelesen = aktual.load(self.datei)
        self.assertEqual(len(gelesen.laeufe), 2)
        self.assertEqual(gelesen.letzter.art, "installieren")
        self.assertEqual(gelesen.laeufe[0].zeit, JETZT)
        self.assertEqual(gelesen.laeufe[0].hinweis, "3 Aktualisierungen verfuegbar.")

    def test_nur_fuenf_laeufe(self):
        for nummer in range(7):
            aktual.lauf_speichern(
                aktual.Lauf(art="pruefen", zeit=JETZT + nummer, ok=True, anzahl=nummer),
                self.datei,
            )
        stand = aktual.load(self.datei)
        self.assertEqual(len(stand.laeufe), aktual.MAX_LAEUFE)
        self.assertEqual([lauf.anzahl for lauf in stand.laeufe], [2, 3, 4, 5, 6])

    def test_kaputte_datei(self):
        for inhalt in ("{kaputt", "", "null", '{"laeufe": 5}', '{"laeufe": [1, {"art": "zauber"}]}'):
            self.datei.write_text(inhalt, encoding="utf-8")
            self.assertEqual(aktual.load(self.datei), aktual.Stand(), inhalt)

    def test_kurz_stand_nach_pruefung(self):
        stand = aktual.anhaengen(
            aktual.Stand(),
            aktual.Lauf(art="pruefen", zeit=JETZT, ok=True, anzahl=12,
                        hinweis="12 Aktualisierungen verfuegbar."),
        )
        text = aktual.kurz_stand(stand)
        self.assertIn("Zuletzt geprueft am", text)
        self.assertIn("12 Aktualisierungen verfuegbar.", text)
        self.assertEqual(len(aktual.stand_text(stand)), 1)

    def test_kurz_stand_aktuell(self):
        stand = aktual.anhaengen(
            aktual.Stand(), aktual.Lauf(art="pruefen", zeit=JETZT, ok=True, anzahl=0)
        )
        self.assertIn("System ist aktuell.", aktual.kurz_stand(stand))

    def test_kurz_stand_fehler(self):
        stand = aktual.anhaengen(
            aktual.Stand(),
            aktual.Lauf(art="pruefen", zeit=JETZT, ok=False, hinweis="apt-get fehlt"),
        )
        self.assertIn("apt-get fehlt", aktual.kurz_stand(stand))

    def test_env_pfad(self):
        eigen = self.heim / "eigen.json"
        self.assertEqual(aktual.state_path(env={"LUCAVIS_AKTUALISIERUNG": str(eigen)}), eigen)
        self.assertEqual(
            aktual.state_path(env={"HOME": str(self.heim)}),
            self.heim / ".local/state/lucavis/aktualisierung.json",
        )

    def test_schreiben_laesst_alte_datei_heil(self):
        aktual.save(aktual.Stand(), self.datei)
        with mock.patch("lucavis_core.aktualisierung.os.replace", side_effect=OSError("voll")):
            with self.assertRaises(OSError):
                aktual.save(aktual.anhaengen(aktual.Stand(), aktual.Lauf("pruefen", JETZT, True)), self.datei)
        self.assertEqual(aktual.load(self.datei).laeufe, ())
        self.assertEqual(list(self.datei.parent.glob(".aktualisierung-*")), [])


class SystemTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.heim = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _bausatz(self, mit_lucavis=True):
        ordner = self.heim / "bausatz"
        ziel = ordner / ("lucavis" if mit_lucavis else "") / "scripts"
        ziel.mkdir(parents=True)
        (ziel / "build.sh").write_text("#!/bin/bash\n", encoding="utf-8")
        return ordner

    def test_version_lesen(self):
        datei = self.heim / "version"
        datei.write_text(
            "Lucavis 1.0 (Lucavis)\nEinstellungen 1.4\nBuild 2026-12-09\n", encoding="utf-8"
        )
        version, build = aktual.version_lesen(datei)
        self.assertEqual(version, "Lucavis 1.0 (Lucavis)")
        self.assertEqual(build, "2026-12-09")
        self.assertEqual(aktual.version_lesen(self.heim / "fehlt"), ("", ""))

    def test_system_info_ohne_bausatz(self):
        info = aktual.system_info(version_pfad=self.heim / "fehlt", bausatz="", env={})
        self.assertIn("Lucavis 1.0", info.version)
        self.assertEqual(info.build, model.BUILD_ID)
        self.assertEqual(info.bausatz, "")
        self.assertIn("Kein Bau-Set", info.hinweis)

    def test_bausatz_finden(self):
        ordner = self._bausatz()
        gefunden, skript = aktual.bausatz_finden([str(ordner)], env={})
        self.assertEqual(gefunden, str(ordner))
        self.assertTrue(skript.endswith("lucavis/scripts/build.sh"))

    def test_bausatz_direkt_mit_scripts(self):
        ordner = self._bausatz(mit_lucavis=False)
        gefunden, skript = aktual.bausatz_finden([str(ordner)], env={})
        self.assertEqual(gefunden, str(ordner))
        self.assertTrue(skript.endswith("scripts/build.sh"))

    def test_bausatz_aus_der_umgebung(self):
        ordner = self._bausatz()
        gefunden, _ = aktual.bausatz_finden([], env={"LUCAVIS_BAUSATZ": str(ordner)})
        self.assertEqual(gefunden, str(ordner))

    def test_kein_bausatz(self):
        self.assertEqual(aktual.bausatz_finden([str(self.heim / "nix")], env={}), ("", ""))
        self.assertEqual(aktual.bau_befehl(""), [])

    def test_bau_starten(self):
        ordner = self._bausatz()
        aufrufe = []
        ok, meldung = aktual.bau_starten(ordner, run=aufrufe.append)
        self.assertTrue(ok)
        befehl = aufrufe[0]
        self.assertEqual(befehl[0], "xfce4-terminal")
        self.assertIn("--command", befehl)
        self.assertIn("bash ", befehl[-1])
        self.assertIn("build.sh", befehl[-1])
        self.assertIn("Bau gestartet", meldung)

    def test_bau_starten_ohne_pfad(self):
        ok, meldung = aktual.bau_starten(None, run=lambda _b: None)
        self.assertFalse(ok)
        self.assertIn("Kein Bau-Set", meldung)

    def test_bau_starten_ohne_skript(self):
        ok, meldung = aktual.bau_starten(self.heim / "leer", run=lambda _b: None)
        self.assertFalse(ok)
        self.assertIn("fehlt", meldung)

    def test_bau_starten_ohne_terminal(self):
        ordner = self._bausatz()

        def kaputt(_befehl):
            raise OSError("kein Terminal")

        ok, meldung = aktual.bau_starten(ordner, run=kaputt)
        self.assertFalse(ok)
        self.assertIn("Terminal startet nicht", meldung)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.paket = aktual.Paket("libssl3", "1.0", "1.1", "Debian")
        self.pruefung = aktual.Pruefung(
            zeit=JETZT,
            ok=True,
            anzahl=1,
            pakete=(self.paket,),
            hinweis="1 Aktualisierungen verfuegbar.",
            quellen=("Debian",),
        )
        self.stand = aktual.Stand()

    def _lauf(self, *args):
        puffer = io.StringIO()
        fehler = io.StringIO()
        with redirect_stdout(puffer), mock.patch("sys.stderr", fehler):
            code = cli.main(list(args))
        return code, puffer.getvalue(), fehler.getvalue()

    def test_version(self):
        code, ausgabe, _ = self._lauf("--version")
        self.assertEqual(code, 0)
        self.assertIn("Aktualisierung: 1.0", ausgabe)

    def test_pruefen_text(self):
        with mock.patch.object(aktual, "pruefen", return_value=self.pruefung), mock.patch.object(
            aktual, "lauf_speichern", return_value=self.stand
        ):
            code, ausgabe, _ = self._lauf("--pruefen")
        self.assertEqual(code, 0)
        self.assertIn("1 Aktualisierungen verfuegbar.", ausgabe)
        self.assertIn("libssl3", ausgabe)
        self.assertIn("Quellen: Debian", ausgabe)

    def test_pruefen_json(self):
        with mock.patch.object(aktual, "pruefen", return_value=self.pruefung), mock.patch.object(
            aktual, "lauf_speichern", return_value=self.stand
        ):
            code, ausgabe, _ = self._lauf("--pruefen", "--json")
        self.assertEqual(code, 0)
        daten = json.loads(ausgabe)
        self.assertEqual(daten["pruefung"]["anzahl"], 1)
        self.assertEqual(daten["pruefung"]["pakete"][0]["name"], "libssl3")

    def test_installieren_ohne_bestaetigung(self):
        with mock.patch.object(aktual, "pruefen", return_value=self.pruefung), mock.patch.object(
            aktual, "installieren"
        ) as install:
            code, ausgabe, _ = self._lauf("--installieren")
        self.assertEqual(code, 2)
        install.assert_not_called()
        self.assertIn("--bestaetigen", ausgabe)

    def test_installieren_mit_bestaetigung(self):
        lauf = aktual.Lauf("installieren", JETZT, True, anzahl=1, hinweis="Fertig.")
        with mock.patch.object(aktual, "pruefen", return_value=self.pruefung), mock.patch.object(
            aktual, "installieren", return_value=lauf
        ) as install, mock.patch.object(aktual, "lauf_speichern", return_value=self.stand):
            code, ausgabe, _ = self._lauf("--installieren", "--bestaetigen")
        self.assertEqual(code, 0)
        self.assertIn("Fertig.", ausgabe)
        install.assert_called_once()
        self.assertTrue(install.call_args.kwargs["bestaetigt"])

    def test_installieren_bei_fehler(self):
        kaputt = aktual.Pruefung(zeit=JETZT, ok=False, hinweis="apt-get fehlt")
        with mock.patch.object(aktual, "pruefen", return_value=kaputt):
            code, _ausgabe, fehler = self._lauf("--installieren", "--bestaetigen")
        self.assertEqual(code, 1)
        self.assertIn("apt-get fehlt", fehler)

    def test_bau(self):
        info = aktual.Systeminfo(version="Lucavis 1.0", build="2026-12-09", bausatz="/opt/lucavis")
        with mock.patch.object(aktual, "system_info", return_value=info), mock.patch.object(
            aktual, "bau_starten", return_value=(True, "Bau gestartet: bash x")
        ):
            code, ausgabe, _ = self._lauf("--bau")
        self.assertEqual(code, 0)
        self.assertIn("Bau gestartet", ausgabe)

    def test_bau_ohne_bausatz(self):
        info = aktual.Systeminfo(version="Lucavis 1.0", build="x", bausatz="")
        with mock.patch.object(aktual, "system_info", return_value=info), mock.patch.object(
            aktual, "bau_starten", return_value=(False, "Kein Bau-Set gefunden.")
        ):
            code, ausgabe, _ = self._lauf("--bau")
        self.assertEqual(code, 1)
        self.assertIn("Kein Bau-Set", ausgabe)


if __name__ == "__main__":
    unittest.main()
