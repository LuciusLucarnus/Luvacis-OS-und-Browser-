# Design-Pass Lucavis Browser 1.15.0

Ruhiger, aufgeräumter, klarer – ohne neues Farbschema, ohne Umbau der Struktur und ohne
verlorene Funktion. Alle Funktionen (Tabs, Gruppen, Panik, Adult-Sperre, Ruhige Seite, Web-Panel,
Verlauf, Downloads, Einstellungen) bleiben erreichbar. Der sichtbare Produktname heißt jetzt
**Lucavis Browser**; interne Bezeichner (`nova.json`, `window.novaPage`, `--nova-app`, `appId`
`de.nova.browser`, Paketname `nova-browser`) bleiben unverändert.

Die Bilder stehen als kleine PNGs (1200×750, 256-Farben-Palette, zusammen ca. 2 MB) im Ordner.
Aufgenommen wurde im Demo-Modus (`?demo=1`) mit geleertem `sessionStorage`, damit die Demo-Daten
frisch und ohne alte Bezeichner geladen werden. Die Vorher-Bilder stammen aus demselben Zustand
vor dem Design-Pass.

## Vorher / Nachher

| Ansicht | Vorher | Nachher | Was auffiel und was geändert wurde |
| --- | --- | --- | --- |
| Startseite / Neuer Tab | `before-start.png` | `after-start.png` | Raster im Hintergrund, doppelter Glow und „Vorschau“-Kicker raus; Suchmaschinen sind ruhige Textknöpfe statt Pillen-Leiste; Uhr und Marke klar getrennt; „Häufig besucht“ als 4-spaltiges Raster, „Zuletzt besucht“ als textliche Liste; die Startseite passt bei 1440×900 ohne Scrollbalken. |
| Tabs, Gruppen, Seitenleiste | `before-tabs-sidebar.png` | `after-tabs-sidebar.png` | Einheitliche Höhen und Abstände im Tab-Streifen, sichtbare aktive Kante; Gruppen-Chip mit SVG-Chevron statt Sonderzeichen; Seitenleiste mit klarer Abschnitts-Hierarchie, ruhigeren Zählern und größeren Klickflächen. |
| Einstellungen – Allgemein | `before-settings-general.png` | `after-settings-general.png` | Panel mit klarer, begrenzter Höhe (bis 760 px, damit alle 12 Navigationspunkte Platz haben) und Backdrop-Blur; Sektionstitel nicht mehr in Großbuchstaben; Zeilen mit fester Beschriftungs-/Schalter-Ausrichtung, Schalter größer. |
| Einstellungen – Erweitert / Schutz | `before-settings-advanced.png` | `after-settings-advanced.png` | Schutz-Hinweis als ruhige Karte, Erklärungstexte mit besserem Kontrast, „Erwachsenenseiten sperren“ und „PIN setzen“ klar getrennt; Hinweiszeile zum Ausschalten bleibt ganz unten sichtbar. |
| Einstellungen – Darstellung | `before-settings-appearance.png` | `after-settings-appearance.png` | Themenschalter als klare Segmente; „System“ mit geteiltem Dunkel/Hell-Feld und lesbarem Label; Reader-Auswahl als drei gleich breite Felder; Hinweiskarte statt loser Zeile. |
| Einstellungen – Suche | `before-settings-search.png` | `after-settings-search.png` | Suchmaschinen-Auswahl und eigenes Template auf einer Linie; Eingabefelder groß genug für den vollständigen Platzhalter; Fokusringe deutlich sichtbar. |
| Downloads | `before-downloads.png` | `after-downloads.png` | Modal in Inhaltshöhe, klare Dateikarten, Fortschritt als ruhige Linie; Pfad-Kopie mit Kopier-Icon statt Stift; Aktionen rechts gruppiert. |
| Verlauf | `before-history.png` | `after-history.png` | Suchfeld und Lösch-Aktionen in einer Zeile, Tagesgruppen als Karten mit gleichmäßigem Raster, kleinere, aber lesbare Sekundärzeilen. |
| Befehlspalette | `before-palette.png` | `after-palette.png` | Eine ruhige Liste mit Icon, Titel, Erklärung und Kürzel rechts; aktiver Treffer mit Flächenhintergrund und Akzentkante; Scrollbereich ohne Überlauf. |
| Seitenleiste – Schutz | `before-shield-panel.png` | `after-shield-panel.png` | Zähler als eigene Karte, Schalter und Listen-Bereiche mit mehr Luft; Icon-Knöpfe für Datei und Aktualisieren gleich hoch wie das Eingabefeld. |
| Sperrseite | `before-blocked.png` | `after-blocked.png` | Ruhige Karte statt loser Elemente: Marke, Schild-Icon, Titel „Gesperrt“, ein Satz, ein klarer Zurück-Knopf mit Fokusring. |
| Fehlerseite | `before-error.png` | `after-error.png` | Marke oben, Titel und Erklärung mit besserer Lesbarkeit, Adresse als Feld, ein primärer Knopf „Erneut versuchen“, Fehlercode leise darunter. |
| Ruhige Seite (Panik) | `before-panic-calm.png` | `after-panic-calm.png` | Luftig zentriert: kleiner Auftakt, ein Satz, ein Knopf; keine Ablenkung, kein Kasten. |

## Störfaktoren vor dem Pass

- Zu viele gleichwertige Knöpfe und Pillen gleichzeitig, besonders auf der Startseite und in der
  Seitenleiste; Suchmaschinen, Metazeilen und Statusangaben konkurrierten mit der eigentlichen Suche.
- Inkonsistente Abstände und Radien zwischen Rahmen, Panels, Karten und Dialogen; Overlays nahmen
  immer die volle Höhe, auch wenn wenig Inhalt darin stand.
- Schwache Kontraste bei Sekundär- und Tertiärtext (v. a. Light-Theme), kleine Schalter und
  Eingabefelder, teils abgeschnittene Platzhalter.
- Gemischte Symbolik: Text-Chevrons (`▾`) neben SVG-Icons, Stift-Symbol für „Pfad kopieren“,
  uneinheitliche Icon-Größen.
- Harte oder fehlende Zustände: aktive Tabs, Gruppenziele und Fokus waren zu leise; Bewegung und
  Transparenz ignorierten Systemvorgaben.

## Was jetzt gilt

- **Raster:** 4 / 8 / 12 / 16 / 24 / 32 px; Radien 6 / 8 / 12 / 16 px.
- **Schrift:** 11 / 12 / 13 / 15 px für UI, feste Zeilenhöhen; Überschriften in Einstellungen und
  Inhaltssektionen in normaler Schreibweise; nur die kleinen Sidebar-Titel bleiben als
  Versalien-Marken.
- **Farben:** unverändert dunkel-ruhig mit Violett/Türkis-Akzent, weiterhin Dunkel, Hell,
  AMOLED-Schwarz und Systemvorgabe sowie fünf Akzentfarben. Nur die Textstufen wurden angehoben:
  Dark `--text-2 #a7b2c7`, `--text-3 #7f8aa1`; AMOLED `#a3afc6` / `#808ba2`; Light `#4a566f` /
  `#5d6880`.
- **Zustände:** sichtbarer Fokusring, klare Hover- und Aktivflächen, Gruppen-Chip leuchtet beim
  Ziehen eines Tabs als Ziel. Die wichtigsten Bedienelemente sind 30–40 px hoch (Toolbar-Knöpfe
  32–34 px, Schalter 32 px, Chips 32 px, Zeilen-Aktionen 30 px); nur das Tab-Schließen und die
  Einträge der 30 px hohen Lesezeichenleiste bleiben bei 24 px.
- **Bewegung:** kurze Übergänge (140–220 ms), `prefers-reduced-motion: reduce` schaltet sie ab,
  `prefers-reduced-transparency: reduce` ersetzt Backdrop-Blur durch feste Flächen.
- **Icons:** einheitliche SVG-Strichstärke; neues Panik-Icon (Achteck mit X), neues Kopier-Icon,
  SVG-Chevrons in Gruppen.

## Prüfung

- `npm test`: **206/206** grün, 0 Fehler.
- `npm run check`: **Keine Probleme gefunden** (45 CommonJS- und 25 ES-Module, 63 HTML-Kennungen,
  49 Icons definiert).
- Oberfläche im Demo-Modus in Chromium (Preview) geprüft: alle 12 Einstellungssektionen, alle
  9 Seitenleisten-Ansichten (inkl. EVE), Startseite, Downloads, Verlauf, Palette, Schutz, Sperr-,
  Fehler- und Pausenseite; Viewports 1440×900, 1280×720, 1024×700 und 860×640 ohne horizontales
  Überlaufen oder abgeschnittene Bedienelemente; keine JS-Fehler der App.
- Kontraste der Textstufen: Dark 16,7 / 9,2 / 5,6 : 1, AMOLED 19,2 / 9,5 / 6,1 : 1,
  Light nach Anhebung von `--text-3` mindestens 4,6 : 1.
- Keine sichtbare Zeile mit „Nova“ mehr in der Oberfläche; Fenstertitel, Startseite, Einstellungen,
  Hilfe, Sperr- und Fehlerseite, Demo-Daten und Download-/Screenshot-Namen tragen „Lucavis“.
- Die portable Exe wurde neu gebaut und ihr asar gegen `src/` geprüft; SHA-256 und Größe stehen in
  `../beweis-1.15.0-lucavis/` (kleine Textbelege, die Exe selbst bleibt aus dem Repo).

## Grenzen

- Hier lief nur die Chromium-Vorschau mit Demo-Daten, keine echte Electron-Instanz: In dieser
  Umgebung fehlen die Systembibliotheken (GTK/NSS/X11) und ein Display. Der Electron-Start, die
  echten Web-Ansichten und alles unter Windows (SmartScreen, Standardbrowser, Sprungliste) sind
  deswegen offen und stehen in `../WINDOWS-TEST.md`.
- Die Screenshots zeigen Demo-Daten (`?demo=1`), nicht das Plattform-Fenster mit echtem
  Betriebssystem-Rahmen.
- Die Vorher-Bilder zeigen den Stand 1.15.0 vor dem Design-Pass mit den damaligen Demo-Texten
  („Nova Notizen“ in der Vorschau); die App-Dateien selbst wurden nicht umbenannt.
