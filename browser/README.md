# Lucavis Browser

Ein ruhiger, aufgeräumter Browser auf Chromium-Basis (Electron): Tabs, Gruppen, Reader,
Seitenleiste, Schutz und Panik-Knopf – ohne Konto, ohne Cloud, ohne Telemetrie. Alles läuft lokal
auf dem eigenen Rechner. Aktuelle Version: **1.15.0**.

Dieser Ordner ist `browser/` im öffentlichen Repo
[`LuciusLucarnus/Luvacis-OS-und-Browser-`](https://github.com/LuciusLucarnus/Luvacis-OS-und-Browser).
Das Betriebssystem folgt später unter `novaos/`; dieser Ordner ist der Browser.

Vorher-/Nachher-Bilder des Design-Passes und die Begründung stehen in
[`docs/design/`](docs/design/README.md):

| Startseite | Einstellungen | Downloads |
| --- | --- | --- |
| ![Neuer Tab](docs/design/after-start.png) | ![Einstellungen](docs/design/after-settings-general.png) | ![Downloads](docs/design/after-downloads.png) |

## Was drin ist

**Tabs & Gruppen**

- Tab-Streifen, Tab-Gruppen mit Name und Farbe, Gruppen-Chips, Zuklappen per Klick
- Tabs per Ziehen auf einen Gruppen-Chip legen; gruppierte Tabs über das Feld „Aus Gruppe lösen“
  wieder herausziehen; Aufklapp-Vorschau einer zugeklappten Gruppe
- Splitscreen, Schlafen legen, Anheften, Stummschalten, Tab-Vorschau, geschlossene Tabs zurückholen
- Arbeitsbereiche und Snapshots (Sitzung inklusive Gruppen, Reader und Scrollstand)
- Private Fenster, Seiten-Apps (eine Website als eigenes Fenster ohne Adresszeile)

**Suchen & Lesen**

- Adresszeile mit Vorschlägen, DuckDuckGo als Standard, weitere Suchmaschinen und eigene Vorlage
  wählbar; Tracking-Parameter lassen sich entfernen
- Reader-Modus (F9) mit Schriftgröße, Breite und Theme pro Website, Leseposition bleibt erhalten
- Seitenleiste mit Tabs, Lesezeichen, Verlauf, Downloads, Notizen, Kopierverlauf, EVE, Schutz und
  Web-Panel (z. B. Nachrichten- oder Musik-Web-App in eigener Ansicht); Seiten-Apps stehen als
  eigener Abschnitt unter den Tabs
- Befehlspalette (Strg+Umschalt+K) für Tabs, Verlauf, Lesezeichen, Arbeitsbereiche und Befehle
- Seite als Markdown/Text sichern (Quick Capture), Screenshots, Drucken, PDF-Anzeige

**Schutz & Privatsphäre**

- **Lucavis Schutz** (in der Oberfläche kurz „Schutz“): blockt Werbe-, Analyse- und
  Tracking-Dienste über eine mitgelieferte Basisliste (über 400 Regeln), pro Seite abschaltbar,
  mit Zählern; eigene Filterlisten per URL oder Datei
- **Erwachsenensperre** mit lokaler Liste, standardmäßig ab dem ersten Start aktiv, optional mit
  PIN; der Schalter liegt bewusst unter Einstellungen → Erweitert → Schutz
- **Panik-Knopf** (`Alt+Umschalt+X`): schließt alle Tabs und Fenster sofort ohne Rückfrage,
  zeigt einen neuen Tab; optional werden Verlauf und Downloads der letzten 15 Minuten gelöscht
- **Ruhige Seite** („Kurz durchgeatmet“): optionaler Pausenschirm für fünf Minuten mit einem Knopf
- Keine Telemetrie, keine Konten, keine Werbe-IDs, keine Cloud; Berechtigungen werden gefragt;
  Browserdaten lassen sich gezielt löschen

**Außerdem**

- Lesezeichen mit Ordnern, Leiste, Umbenennen, Import/Export (Netscape-Format)
- Downloads mit Fortschritt, Pause/Fortsetzen, Abbrechen, Erneut versuchen und Verlauf
- EVE-Assistent (eigener Endpoint und Schlüssel, Schlüssel nur im System-Schlüsselbund)
- Entpackte Chrome-Erweiterungen (Manifest V2/V3)
- Themes: Dunkel, Hell, AMOLED-Schwarz, Systemvorgabe; fünf Akzentfarben; Motion und Transparenz
  folgen den Systemeinstellungen

## Bauen, starten, prüfen

Voraussetzung: **Node.js 20 oder neuer** (Windows, macOS oder Linux).

```bash
npm ci              # Abhängigkeiten aus package-lock.json
npm start           # echter Browser (Electron)
npm run demo        # Oberfläche ohne Electron ansehen: http://localhost:3003/?demo=1
npm test            # 206 Tests (node --test)
npm run check       # Syntax, Kennungen, Icons, Importe
npm run build       # portable Windows-Exe nach release/
npm run build:setup # Windows-Installer (NSIS) nach release/
npm run dist:linux  # .deb und AppImage nach release/ (Linux)
```

Falls `npm ci` das Electron-Binary nicht mitlädt (je nach npm-Einstellung für Install-Skripte):
`node node_modules/electron/install.js` nachholen.

Unter Windows gibt es zusätzlich `install.bat` und `start.bat` für den Quellstart. Der Demo-Modus
(`?demo=1`) nutzt dieselbe Oberfläche mit Beispieldaten (`src/renderer/demo/mock.js`); Funktionen,
die zwingend Electron brauchen (Reader, Screenshot, Dateidialoge), sagen das dort ehrlich.

## Releases

`release/` und `node_modules/` sind nicht im Git (siehe `.gitignore`). Die portable Exe ist größer
als 100 MB und wird deshalb nicht eingecheckt; bauen mit `npm run build`. Erwartete Dateinamen:

- Windows portable: `release/Lucavis-Browser-1.15.0-portable.exe`
- Windows Setup: `release/Lucavis-Browser-1.15.0-Setup.exe`
- Linux: `release/Lucavis-Browser-1.15.0-amd64.deb`, `release/Lucavis-Browser-1.15.0-x86_64.AppImage`

Die App ist nicht codesigniert; Windows SmartScreen kann beim ersten Start „Unbekannter
Herausgeber“ anzeigen (Weitere Informationen → Trotzdem ausführen). Die fünf Windows-Prüfschritte
stehen in [`docs/WINDOWS-TEST.md`](docs/WINDOWS-TEST.md) – das ist eine Anleitung, kein Beleg.
SHA-256, Größe und die Prüfung des asar-Pakets des aktuellen Builds stehen in der
[`HANDOFF.md`](HANDOFF.md).

## Bedienung (Auswahl)

| Kürzel | Wirkung |
| --- | --- |
| `Strg + T` / `Strg + W` / `Strg + Umschalt + T` | Neuer Tab / Tab schließen / zurückholen |
| `Strg + Tab`, `Strg + 1 … 9` | Tab wechseln |
| `Strg + L` | Adresszeile |
| `Strg + Umschalt + K` | Befehlspalette |
| `Strg + Umschalt + S` | Splitscreen |
| `Strg + D`, `Strg + Umschalt + B` | Lesezeichen setzen, Leiste zeigen |
| `Strg + H`, `Strg + J`, `Strg + ,` | Verlauf, Downloads, Einstellungen |
| `F9` | Reader-Modus |
| `Strg + Umschalt + E` | Seitenleiste |
| `Strg + Umschalt + N` | Privates Fenster |
| `Strg + Alt + S` | Screenshot |
| `Strg + Alt + A` | Seite als App anlegen |
| `Alt + Umschalt + X` | Panik-Knopf |
| `Alt + ← / →` | Zurück / Vorwärts |

Rechtsklick auf einen Tab: Gruppe, anheften, schlafen, Split, duplizieren, Adresse kopieren.
Einen Tab auf den Chip einer Gruppe ziehen legt ihn in die Gruppe; der Chip leuchtet als Ziel auf.
Rechtsklick auf eine Seite: Link/Bild in neuem Tab, kopieren, suchen, Reader, Screenshot, untersuchen.

## Datenschutz und lokale Daten

Alles liegt lokal in einer Datei `nova.json` im Benutzerdaten-Ordner:

- Windows: `%APPDATA%\Lucavis Browser\nova.json`
- macOS: `~/Library/Application Support/Lucavis Browser/nova.json`
- Linux: `~/.config/Lucavis Browser/nova.json`

Es gibt keine Analyse, keine Crash-Berichte, keine Update-Abfragen und keine Konten. Der Schutz
lässt sich pro Seite über das Schild in der Adresszeile abschalten; die Zähler stehen in der
Seitenleiste unter „Schutz“.

## Aufbau

```
browser/
  src/main/            Hauptprozess: Fenster, Tabs, Schutz, Downloads, Menüs, IPC
    cli.js             Einstieg (--version antwortet vor Fenster und Einzelinstanz-Sperre)
    lib/               reine Logik ohne Electron (Adressen, Regeln, Speicher, Kürzel, …)
    assets/            Basis-Blockliste
  src/preload/         Brücken zur Oberfläche und zu Seiten
  src/renderer/        Oberfläche (HTML/CSS/JS) + Demo-Daten
    css/               app.css (Tokens, Rahmen, Panels), extra.css (Bausteine)
    js/                chrome, panels, overlays, palette, newtab, dragcontroller, …
  scripts/             check.js, demo-server.js, make-icon.js
  test/                Tests für Logik und Vorschau-Server
  docs/design/         Vorher/Nachher-Bilder + Design-Notizen
  docs/WINDOWS-TEST.md Windows-Prüfliste (Anleitung)
  build/               App-Icon für electron-builder
```

Die Webinhalte liegen als `WebContentsView` über der Oberfläche; die Oberfläche meldet freie
Flächen an den Hauptprozess, damit Seiten, Split, Seitenleiste und Web-Panel passgenau sitzen.
Solange ein Overlay offen ist, werden die Ansichten ausgeblendet.

## Namen: sichtbar Lucavis, intern nova

Sichtbar heißt der Browser überall **Lucavis Browser** (Fenstertitel, Startseite, Einstellungen,
Hilfe, Sperr- und Fehlerseite, Dateinamen für Screenshots und Downloads). Interne Bezeichner
bleiben aus Kompatibilität unverändert: Paketname `nova-browser`, Datei `nova.json`,
`window.novaPage`, `--nova-app`, `X-Nova-App`, `appId de.nova.browser`, CSS-Klasse `.nova-mark`.
Das private Repo und die Ordnernamen werden nicht umbenannt.

## Bekannte Grenzen

- **Kein Passwort-Tresor, kein DRM, kein Chrome Web Store, kein Sync** – bewusst weggelassen.
- **Plattformen:** entwickelt für Windows. Die portable Exe wird unter Linux oder Windows gebaut;
  unter Linux kann sie nur geprüft, nicht gestartet werden. Der Start unter echtem Windows,
  SmartScreen, Standardbrowser-Registrierung und Sprungliste sind offen (siehe
  [`docs/WINDOWS-TEST.md`](docs/WINDOWS-TEST.md)).
- **Design-Prüfung:** Die Oberfläche wurde im Demo-Modus in Chromium bei 1440×900 bis 860×640
  geprüft; eine echte Electron-Instanz lief in der Build-Umgebung mangels Systembibliotheken nicht.
  Details und Grenzen stehen in [`docs/design/README.md`](docs/design/README.md).

## Lizenz

MIT – mach damit, was du willst. Siehe [`LICENSE`](LICENSE).
