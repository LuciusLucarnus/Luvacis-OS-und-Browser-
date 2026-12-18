"""Tests fuer den ArtCraft-Katalog und den Launcher. Ohne Netz, ohne GTK."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _bootstrap  # noqa: F401
from lucavis_core import kreativ


class KatalogTest(unittest.TestCase):
    def test_sechzehn_apps(self):
        self.assertEqual(len(kreativ.katalog()), 16)

    def test_die_drei_grossen_sind_dabei(self):
        for name in ("PhotoCraft", "VectorCraft", "FilmCraft"):
            self.assertIn(name, [app.name for app in kreativ.katalog()])

    def test_jede_app_hat_einen_satz_und_eine_gruppe(self):
        for app in kreativ.katalog():
            self.assertGreater(len(app.macht), 15, app.name)
            self.assertTrue(app.gruppe, app.name)
            self.assertTrue(app.seite.startswith("https://getartcraft.com/apps/"), app.name)

    def test_gruppen_decken_alle_apps(self):
        alle = [app for apps in kreativ.gruppen().values() for app in apps]
        self.assertEqual(len(alle), 16)

    def test_flatpak_namen_folgen_dem_muster(self):
        for app in kreativ.katalog():
            self.assertEqual(app.flatpak, f"ai.storyteller.{app.slug}")

    def test_groessen_der_drei_sind_gemessen(self):
        self.assertEqual(kreativ.NACH_SLUG["photocraft"].download, 140_220_216)
        self.assertEqual(kreativ.NACH_SLUG["vectorcraft"].download, 168_357_024)
        self.assertEqual(kreativ.NACH_SLUG["filmcraft"].download, 88_343_880)

    def test_nur_drei_apps_gelten_als_mitgeliefert(self):
        self.assertEqual([app.name for app in kreativ.empfohlene()],
                         ["PhotoCraft", "VectorCraft", "FilmCraft"])
        self.assertEqual([app.slug for app in kreativ.katalog() if app.mitgeliefert],
                         ["photocraft", "vectorcraft", "filmcraft"])

    def test_groesse_text(self):
        self.assertEqual(kreativ.mb(140_220_216), "140 MB")
        self.assertEqual(kreativ.mb(24_095_224), "24,1 MB")
        self.assertEqual(kreativ.mb(1_213_851_136), "1,2 GB")
        self.assertEqual(kreativ.mb(999), "1 kB")
        self.assertEqual(kreativ.mb(140_000_000), "140 MB")

    def test_app_ohne_groesse_sagt_es(self):
        app = kreativ.NACH_SLUG["lightcraft"]
        self.assertIn("Launcher", app.groesse_text())
        self.assertFalse(app.mitgeliefert)


class LauncherTest(unittest.TestCase):
    def test_offizielle_quelle_und_werte(self):
        self.assertTrue(kreativ.LAUNCHER_URL.startswith(
            "https://github.com/storytold/craft-launcher/releases/download/"))
        self.assertEqual(kreativ.LAUNCHER_VERSION, "0.20.9")
        self.assertEqual(kreativ.LAUNCHER_BYTES, 24_095_224)
        self.assertEqual(len(kreativ.LAUNCHER_SHA256), 64)

    def test_fehlender_launcher_wird_klar_gemeldet(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok, text = kreativ.launcher_geprueft({"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertFalse(ok)
        self.assertIn("nicht im Image", text)
        self.assertNotIn("gestartet", text)

    def test_richtige_pruefsumme(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"artcraft")
            wert = hashlib.sha256(b"artcraft").hexdigest()
            with mock.patch.object(kreativ, "LAUNCHER_SHA256", wert):
                ok, text = kreativ.launcher_geprueft({"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertTrue(ok, text)
        self.assertIn("Pruefsumme stimmt", text)

    def test_falsche_pruefsumme_stoppt(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"manipuliert")
            ok, text = kreativ.launcher_geprueft({"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertFalse(ok)
        self.assertIn("Nicht starten", text)

    def test_start_mit_stub(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"artcraft")
            wert = hashlib.sha256(b"artcraft").hexdigest()
            aufrufe = []

            def run(cmd, eingabe=None):
                aufrufe.append(cmd)
                return 0, ""

            with mock.patch.object(kreativ, "LAUNCHER_SHA256", wert):
                ok, text = kreativ.launcher_starten(run, {"LUCAVIS_ARTCRAFT_DIR": tmp,
                                                        "LUCAVIS_ARTCRAFT_EXTRACT": "1"})
        self.assertTrue(ok, text)
        self.assertIn("gestartet", text)
        self.assertEqual(aufrufe[0][0], str(pfad))
        self.assertIn("--appimage-extract-and-run", aufrufe[0])

    def test_start_ohne_datei_ruft_nichts(self):
        aufrufe = []
        with tempfile.TemporaryDirectory() as tmp:
            ok, _ = kreativ.launcher_starten(lambda cmd, eingabe=None: aufrufe.append(cmd),
                                             {"LUCAVIS_ARTCRAFT_DIR": tmp})
        self.assertFalse(ok)
        self.assertEqual(aufrufe, [])

    def test_startfehler_wird_gemeldet(self):
        with tempfile.TemporaryDirectory() as tmp:
            pfad = Path(tmp) / Path(kreativ.LAUNCHER_PFAD).name
            pfad.write_bytes(b"x")
            wert = hashlib.sha256(b"x").hexdigest()
            with mock.patch.object(kreativ, "LAUNCHER_SHA256", wert):
                ok, text = kreativ.launcher_starten(
                    lambda cmd, eingabe=None: (1, ""),
                    {"LUCAVIS_ARTCRAFT_DIR": tmp, "LUCAVIS_ARTCRAFT_EXTRACT": "1"})
        self.assertFalse(ok)
        self.assertIn("Code 1", text)

    def test_befehl_ohne_fuse_entpackt(self):
        befehl = kreativ.launcher_befehl((), {"LUCAVIS_ARTCRAFT_EXTRACT": "1"})
        self.assertIn("--appimage-extract-and-run", befehl)
        with mock.patch.object(kreativ, "FUSE_PFAD", "/gibt/es/nicht"):
            befehl = kreativ.launcher_befehl((), {})
        self.assertIn("--appimage-extract-and-run", befehl)


class InstallierenTest(unittest.TestCase):
    def test_plan_nennt_groesse_vor_dem_download(self):
        plan = kreativ.installationsplan()
        self.assertEqual(plan["download"], 396_921_120)
        self.assertEqual(plan["download_text"], "397 MB")
        self.assertIn("1,2 GB", str(plan["installiert_text"]))
        self.assertIn("Netz", str(plan["hinweis"]))
        self.assertEqual(plan["apps"], ["photocraft", "vectorcraft", "filmcraft"])

    def test_plan_zeigt_jede_app_mit_groesse(self):
        zeilen = kreativ.plan_text()
        for name in ("PhotoCraft", "VectorCraft", "FilmCraft"):
            self.assertIn(name, zeilen)
        self.assertIn("140 MB", zeilen)
        self.assertIn("Nichts wird ohne dein Ja geladen", zeilen)

    def test_ohne_ja_wird_nichts_geladen(self):
        aufrufe = []
        ok, text = kreativ.installieren(run=lambda cmd, eingabe=None: aufrufe.append(cmd) or (0, ""))
        self.assertFalse(ok)
        self.assertIn("397 MB", text)
        self.assertEqual(aufrufe, [])

    def test_ohne_flatpak_kommt_der_hinweis(self):
        ok, text = kreativ.installieren(ja=True, run=lambda cmd, eingabe=None: (127, ""))
        self.assertFalse(ok)
        self.assertIn("apt-get install -y flatpak", text)

    def test_mit_ja_und_stub(self):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append(cmd)
            return 0, ""

        ok, text = kreativ.installieren(ja=True, run=run)
        self.assertTrue(ok, text)
        self.assertIn("Startmenue", text)
        self.assertEqual(aufrufe[0], ["flatpak", "--version"])
        self.assertIn("remote-add", aufrufe[1])
        self.assertEqual(len(aufrufe), 5)  # flatpak --version, remote, drei Apps
        self.assertIn("ai.storyteller.photocraft", aufrufe[2])

    def test_fehlende_quelle_bricht_ab(self):
        aufrufe = []

        def run(cmd, eingabe=None):
            aufrufe.append(cmd)
            return (0, "") if cmd[:2] == ["flatpak", "--version"] else (1, "")

        ok, text = kreativ.installieren(ja=True, run=run)
        self.assertFalse(ok)
        self.assertIn("remote-add", text)
        self.assertEqual(len(aufrufe), 2)

    def test_einzelne_app(self):
        plan = kreativ.installationsplan([kreativ.NACH_SLUG["filmcraft"]])
        self.assertEqual(plan["download"], 88_343_880)

    def test_leere_auswahl(self):
        ok, text = kreativ.installieren([], ja=True)
        self.assertFalse(ok)
        self.assertIn("Keine App", text)


class StudioTest(unittest.TestCase):
    def test_studio_ist_nicht_dabei(self):
        eintrag = kreativ.studio_eintrag()
        self.assertEqual(eintrag["dabei"], "nein")
        self.assertTrue(eintrag["url"].startswith("https://app.getartcraft.com/"))

    def test_grund_nennt_cloud_und_quelle(self):
        grund = kreativ.STUDIO_GRUND
        self.assertIn("Cloud", grund)
        self.assertIn("Quellcode", grund)
        self.assertIn("Konto", grund)

    def test_studio_text_hat_den_link(self):
        self.assertIn(kreativ.STUDIO_URL, kreativ.STUDIO_TEXT)


class ProfilTest(unittest.TestCase):
    def test_beide_profile(self):
        for profil in ("arbeit", "feierabend"):
            ok, _ = kreativ.profil_erlaubt(profil)
            self.assertTrue(ok, profil)

    def test_json_ist_vollstaendig(self):
        daten = kreativ.als_dict()
        self.assertEqual(len(daten["apps"]), 16)
        self.assertEqual(daten["launcher"]["version"], "0.20.9")
        self.assertEqual(daten["mitgeliefert"], ["photocraft", "vectorcraft", "filmcraft"])


if __name__ == "__main__":
    unittest.main()
