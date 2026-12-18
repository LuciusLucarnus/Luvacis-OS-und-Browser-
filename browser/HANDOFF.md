# Lucavis Browser – Übergabe

Stand: 18. Dezember 2026, Version **1.15.0**. Öffentliches Repo:
`LuciusLucarnus/Luvacis-OS-und-Browser-`, Ordner `browser/` (Branch `main`).

## Was in dieser Runde passiert ist

- **Umzug ins öffentliche Repo:** Der Browser liegt jetzt als `browser/` im öffentlichen Repo.
  Der alte Stand im privaten Repo `Claude-Projects` unter `nova-browser/` bleibt unangetastet;
  `novaos/` wurde nicht angefasst.
- **Nur Öffentliches im Git:** Quellcode, Tests, Skripte ohne interne Beleg-Skripte, kleine Doku,
  `docs/design/` (26 kleine PNGs, ca. 2 MB) und Textbelege unter `docs/beweis-1.15.0-lucavis/`.
  Nicht im Git: `node_modules/`, `release/` (portable Exe ~110 MB), alte große Beweis-Ordner
  (`docs/beweis-*` mit großen Screenshots/PPM) und `scripts/proof/` (enthielt einen Namen).
- **Datenschutz-Aufräumen vor dem Push:** `package.json` Autor/Recht/Copyright ohne Klarnamen und
  ohne E-Mail (nur `LuciusLucarnus`), Demo-Begrüßung „Guten Tag“ statt Vorname, Testpfade
  `/home/demo` und `C:\Users\demo`, keine Tokens/Schlüssel/Keystores/`.env` im Baum.
- **Design-Pass** nach `unslop`, `impeccable` und `apple-design`: ruhigere Startseite, klarere
  Hierarchie, einheitliches Raster (4/8/12/16/24/32) und Radien, Textstufen mit besserem Kontrast,
  größere Klickflächen, klare Fokus-/Hover-/Aktivzustände, SVG-Icons (neues Panik- und
  Kopier-Icon, SVG-Chevrons), Dialoge in Inhaltshöhe mit Backdrop-Blur (das Einstellungs-Panel
  nutzt die verfügbare Höhe bis 760 px), ruhigere Sperr-, Fehler- und Pausenseite,
  `prefers-reduced-motion` und `prefers-reduced-transparency`.
  Details, Vorher/Nachher-Tabelle und Grenzen: [`docs/design/README.md`](docs/design/README.md).
- **Sichtbarer Name:** überall **Lucavis Browser** (Fenster-/Seitentitel, Startseite, Einstellungen
  inkl. „Über Lucavis“, Hilfe, Schutz, Sperr-/Fehlerseite, Demo-Daten, Screenshot-/Download-Namen,
  Startmenüordner „Lucavis Apps“). Interne Bezeichner bleiben absichtlich `nova`: Paketname
  `nova-browser`, `nova.json`, `window.novaPage`, `--nova-app`, `X-Nova-App`, `appId de.nova.browser`,
  CSS-Klasse `.nova-mark`. Keine neuen Funktionen in dieser Runde; alle bisherigen bleiben erreichbar
  (Tabs, Gruppen inkl. Ziehen auf den Chip, Panik, Erwachsenensperre, Ruhige Seite, Web-Panel,
  Verlauf, Downloads, Einstellungen).

## Geprüft

- `npm test`: **206/206 grün**, 0 Fehler, 33 Testdateien (`TEST_EXIT=0`). Beleg:
  [`docs/beweis-1.15.0-lucavis/tests.txt`](docs/beweis-1.15.0-lucavis/tests.txt).
- `npm run check`: **Keine Probleme gefunden** – 45 CommonJS- und 25 ES-Module, 63 HTML-Kennungen,
  49 Icons definiert (`CHECK_EXIT=0`). Beleg:
  [`docs/beweis-1.15.0-lucavis/check.txt`](docs/beweis-1.15.0-lucavis/check.txt).
- **Oberfläche im Demo-Modus** (`?demo=1`) in Chromium/Preview geprüft: alle 12 Einstellungs-
  sektionen und alle 9 Seitenleisten-Ansichten (inkl. EVE), Startseite, Downloads, Verlauf, Palette, Schutz,
  Sperr-, Fehler- und Pausenseite; Viewports 1440×900, 1280×720, 1024×700, 860×640 ohne
  horizontales Überlaufen oder Abschneiden; Startseite bei 1440×900 ohne Scrollbalken; keine
  JS-Fehler der App. Kontraste Dark 16,7/9,2/5,6 : 1, AMOLED 19,2/9,5/6,1 : 1, Light nach Anhebung
  von `--text-3` mindestens 4,6 : 1. Keine sichtbare „Nova“-Zeile mehr. Beleg:
  [`docs/beweis-1.15.0-lucavis/ui-checks.txt`](docs/beweis-1.15.0-lucavis/ui-checks.txt).
- **Vorher/Nachher-Bilder:** 13 Paare unter [`docs/design/`](docs/design/README.md), jedes Bild
  angesehen; 1200×750, 256-Farben-PNG, zusammen ca. 2,0 MB.
- **Portable Exe neu gebaut** (`npm run build`, electron-builder `--win portable`, Linux x64, Exit 0):
  - `release/Lucavis-Browser-1.15.0-portable.exe` – **110.356.711 Bytes**,
    SHA-256 `c4e0c7b689a1e6204c8c93c82547ca01b017ef5784b7c37540f0be26bbef7641`
    (`release/Lucavis-Browser-1.15.0-portable.exe.sha256`; Exe bleibt aus dem Git).
  - `release/win-unpacked/resources/app.asar` – 887.080 Bytes, SHA-256
    `c8869fdcfde8d4fdcfb5ca921179e348292ff6c2e4545d28b4fd636968f05f64`;
    `diff -r src` gegen das entpackte asar = **0 Zeilen**; `asar/package.json` enthält
    `productName: Lucavis Browser`, `version: 1.15.0`, `author: LuciusLucarnus`, keine E-Mail,
    keinen Klarnamen.
  - Gegenprobe: Das in der portablen Exe eingebettete `app-64.7z` enthält `resources/app.asar` mit
    identischem SHA-256; die Exe trägt den Produktnamen „Lucavis Browser“. Beleg:
    [`docs/beweis-1.15.0-lucavis/paket.txt`](docs/beweis-1.15.0-lucavis/paket.txt).
- **Öffentlicher Baum:** `browser/` mit `README.md`, `HANDOFF.md`, `LICENSE` (MIT), `package.json`,
  `package-lock.json`, `src/`, `test/`, `scripts/{check,demo-server,make-icon}.js`, `build/`,
  `install.bat`, `start.bat`, `docs/design/`, `docs/WINDOWS-TEST.md`,
  `docs/beweis-1.15.0-lucavis/`; Root-`README.md` (Beschreibung oben erhalten, Browser/OS-Abschnitt
  ergänzt) und Root-`.gitignore`.

## Offen / nur auf echtem Windows oder mit Electron prüfbar

- **Electron-Start in dieser Umgebung nicht möglich:** GTK-/NSS-/X11-Bibliotheken und Display fehlen;
  die portable Windows-Exe wurde gebaut und ihr Inhalt (asar, Exe-Strings) geprüft, aber **nicht
  gestartet**. Ein Live-Lauf der echten Electron-App (Fenster, WebContentsView, Reader, Screenshot,
  Downloads, Panik in echtem Fenster) steht damit weiter aus.
- **Windows-Abnahme:** Start ohne Adminrechte, SmartScreen („Unbekannter Herausgeber“ →
  Weitere Informationen → Trotzdem ausführen), Standardbrowser-Registrierung, Linkübergabe aus
  anderem Programm und Sprungliste „Lucavis Apps“ sind offen. Die fünf Schritte stehen in
  [`docs/WINDOWS-TEST.md`](docs/WINDOWS-TEST.md) (Anleitung, kein Beleg). Datenpfad:
  `%APPDATA%\Lucavis Browser\nova.json`.
- **Linux-Pakete** (`.deb`, AppImage) wurden in dieser Runde nicht neu gebaut; `npm run dist:linux`
  erzeugt sie mit den neuen Lucavis-Namen.
- **Alte Live-Belege** (`docs/beweis-*` früherer Versionen) wurden wegen Größe/Personenbezug nicht
  ins öffentliche Repo übernommen; die historischen Feature-Belege bleiben im privaten Stand.
- Die Demo-Screenshots zeigen Demo-Daten, nicht das echte Electron-Fenster mit OS-Rahmen.

## Frühere Grenzen (weiter gültig)

- Kein Passwort-Tresor, kein DRM/Widevine, kein Chrome Web Store, kein Sync, kein Auto-Updater.
- Reader erkennt nur zusammenhängenden Text ab ca. 400 Zeichen; Tab-Vorschau ist ein JPEG-Snapshot
  (keine Live-Ansicht); Seiten-Apps teilen das Profil des Hauptfensters; Downloads pausieren nur,
  solange der Server mitspielt.
- Erwachsenensperre ist eine lokale Domain-Liste (22 Domains) mit optionaler PIN, kein
  Inhaltsfilter; der Schalter liegt bewusst unter Einstellungen → Erweitert → Schutz.
