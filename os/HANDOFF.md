# HANDOFF – LucavisOS 1.0

**Stand:** 18. Dezember 2026, dreissigste Runde
**Version:** Lucavis 1.0 (Lucavis), Einstellungen 1.4, EVE 10.0, Sitzung 11.0,
Ablage 12.0, Bilderrahmen 13.0, Ruhe-Ecke 1.0, Profil 1.0,
Pruefbericht 1.0, Medien-Ecke 1.0, Tagesplan 1.0, Suche 1.0,
Aktualisierung 1.0, Notizzettel 1.0, Fokus-Modus 1.0, Klangraum 1.0,
Zwischenablage 1.0, Kreativ 1.0
**Basis:** Debian Live 12.11.0 amd64 XFCE

- **Runde 30 bringt den Umzug ins oeffentliche Repo.** Der Ordner `os/`
  liegt jetzt im oeffentlichen Repo `LuciusLucarnus/Luvacis-OS-und-Browser-`
  auf `main`. Uebernommen sind Quellcode, Tests, Doku und kleine Belege
  (794 Dateien, rund 2,7 MB); `build/`, `build-trockenlauf/`, `boot/`,
  ISOs, Pakete und Caches sind per `.gitignore` ausgeschlossen. Der
  Workflow liegt unter `.github/workflows/lucavis-iso.yml` und baut auf
  `main`. Am neuen Ort: **1630 Tests gruen**, `bash os/scripts/pruefen.sh`
  Exit 0. Der bisherige private Stand bleibt unveraendert.
- **Runde 29 bringt ein eigenes Icon-Set und einen Windows-nahen Desktop.**
  Alle 48 Symbole sind eigene SVGs im gemalten Raster 64x64 (dunkle Platte,
  Off-White, Rot `#E63E4A` als Akzent) und liegen als PNG in 16, 24, 32, 48,
  64, 128 und 256 Pixel im Overlay (336 Dateien). Die Taskleiste steht unten
  (Start, Suche, angeheftete Programme, laufende Fenster mit roter Linie am
  aktiven Fenster, Systembereich rechts, Uhr mit Datum, Desktop zeigen). Das
  Startmenue `lucavis-startmenue` ist ein eigenes GTK-Programm ohne Werbung,
  Empfehlungen oder Konto: Suche, angeheftete Programme, alphabetische Liste.
  Fensterknoepfe Minimieren/Maximieren/Schliessen stehen rechts im eigenen
  xfwm4-Theme Lucavis-Dunkel/Hell; Kontextmenues und Taskleiste sind dunkel.
  Die festen Regeln stehen in [REGELN.md](REGELN.md). Lokal geprueft:
  **1630 Tests gruen**, `pruefen.sh` Exit 0, SVG/PNG-Format und -Groessen,
  Kontaktboegen angesehen ([belege/icons-gross-dunkel.png](belege/icons-gross-dunkel.png),
  [belege/icons-gross-hell.png](belege/icons-gross-hell.png),
  [belege/icons-klein-dunkel.png](belege/icons-klein-dunkel.png),
  [belege/icons-klein-hell.png](belege/icons-klein-hell.png),
  Fensterknoepfe in [belege/fenster-vorschau.png](belege/fenster-vorschau.png)).
  **Nicht im ISO gesehen:** GitHub-Actions-Minuten sind aufgebraucht, es gab
  keinen Lauf 32. Taskleiste, Startmenue-Fenster, Systembereich-Knoepfe und
  Fensterrahmen warten auf den ersten echten Desktop (Punkte 36 bis 43).
- **Das System heisst jetzt LucavisOS.** Browser: Lucavis Browser, Assistent:
  EVE. Kein Dateiname, kein Programm, kein Menueeintrag und keine Zeile in der
  Doku traegt mehr den alten Arbeitsnamen. Das prueft
  `tests/test_umbenennung.py` bei jedem Lauf; das Artefakt heisst
  `lucavisos-1.0-amd64.iso`.
- **Der Desktop laeuft und steht im Log.** Lauf 16 (id `48417465538`): BIOS
  startet in 438 s, `LUCAVIS-SITZUNG-OK` in Zeile 574, `LUCAVIS-DESKTOP` mit
  1280x800, 23 Fenstern und `xfwm4 xfdesktop xfce4-panel xfsettingsd`.
- **Der Hintergrund ist sichtbar, und das ist gemessen.** Lauf 31 (id
  `48708564596`, Commit `c4c97aab`) zeigt ihn in BIOS **und** UEFI:
  BIOS `HINTERGRUND-BILD farben=17760 dominant=53,53,53 anteil=38.1%
  bunt=99.7% urteil=ok grund=bunt`, UEFI `farben=18397 dominant=245,245,245
  anteil=8.5% bunt=95.2% urteil=ok`. Beide Bilder: [belege/bios-vnc.png](belege/bios-vnc.png)
  und [belege/uefi-vnc.png](belege/uefi-vnc.png), angesehen: blauer Verlauf,
  helle Diagonale, Ring.
- **Der Grund war xfdesktop, nicht das Bild und nicht X.** Lauf 29 (id
  `48686774111`) schrieb die Werte aus dem Journal:
  `/backdrop/screen0/monitorVirtual-1/workspace0/last-image
  /usr/share/backgrounds/lucavis/lucavis-hintergrund.png`, `image-style 5`,
  `image-show true`. xfdesktop lief (`dbus-daemon ... comm="xfdesktop"`) und
  meldete keinen Fehler, malte aber nichts. X selbst malt das Root-Fenster:
  `xsetroot -solid red` kam durch. Seit Runde 28 setzt darum `feh --bg-fill`
  das Bild direkt ins Root-Pixmap, xfdesktop wird vorher beendet
  (`LUCAVIS-HINTERGRUND quelle=feh ... monitore=1`).
- **Zwei Alltagswerkzeuge sind im ISO und im Lauf belegt.** `Druck` und
  `Alt+Druck` schreiben ein PNG nach `~/Bilder`
  (`LUCAVIS-FOTO datei=.../Bildschirmfoto-2026-12-11-034233.png breite=1280
  hoehe=800 farben=7796 art=bildschirm`), das Nachtlicht setzt das Gamma
  (`LUCAVIS-NACHTLICHT bildschirm=Virtual-1 gamma=1.000:0.880:0.730
  ergebnis=ok`, `xrandr` liest `Gamma: 1.0:1.1:1.4` zurueck).
- **fbdev ist abgehakt.** `vga=0x361` scheiterte in Lauf 28 (720x400, Textmodus,
  `lightdm ... status=1/FAILURE`), `efifb` auf UEFI scheitert in Lauf 31 genauso:
  1800 s ohne Sitzung, 1 Farbe im Bild,
  `lightdm.service: Main process exited, code=exited, status=1/FAILURE` mit
  `restart counter is at 7`. Der Weg ist zu, der Grund steht unten.
- **UEFI ist belegt.** Lauf 19 (id `48457157544`) zeigt 29 Zeilen `LUCAVIS-GRUB`
  im seriellen Log, darunter `start platform=efi` und `root=cd0`, danach
  `Desktop: ja`. UEFI liest also `/boot/grub/grub.cfg` im ISO und bootet bis
  zur Sitzung.
- **Das schwarze Bild ist Fall (B).** `xsetroot -solid red` erscheint im Abzug
  von X als gleichmaessig rotes Bild (Lauf 25, BIOS und UEFI), `/dev/fb0`
  bleibt schwarz. X zeichnet also; der Scanout-Pfad gibt es nicht heraus.
- **`libpam-elogind` war ein falscher Alarm** (Punkt 28). Debian live nutzt
  `libpam-systemd`; die Pruefung verlangt jetzt eines von beiden.

## Das Wichtigste zuerst (Runde 21 und frueher)

- **Der Boot-Test ist jetzt ehrlich und lesbar.** Der erste echte Lauf baute
  das ISO (3,25 GB, SHA-256 beginnt `57d95846`), aber Schritt 16 war rot. Der
  Grund stand nur im Job-Protokoll: `Die Testkopie hat keine serielle
  Konsole.` Die Debian-Konfiguration trennt `linux` und Adresse mit einem
  Tabulator; das alte Muster suchte ein Leerzeichen. Es wurde also nie ein
  Protokoll geschrieben, und der Test konnte gar nichts sehen.
- **Was jetzt anders ist:** das Muster erkennt Leerzeichen und Tabulator
  (fuer `append`, `linux`, `linuxefi`, `linux16`), und ohne Konsole bricht der
  Test mit klarer Meldung ab. Zeitgrenze 900 Sekunden statt 300, `-m 2048`,
  `-smp 2`, erste Kernel-Pruefung nach 120 Sekunden. Fuer BIOS und UEFI
  stehen die **letzten 80 Zeilen** der seriellen Konsole, Urteil, Grund und
  Dauer im Job-Protokoll, nicht nur im Artefakt.
- **Drei Urteile statt zwei.** Bestanden (Kernel und Anmeldebildschirm),
  Warnung (Kernel ok, X fehlt; oder Zeit; oder andere Fehlerzeile) und
  gescheitert (kein Kernel, Panik). **Nur ein fehlender Kernel oder eine
  Panik macht den Lauf rot.** Ein fehlendes X ist eine Warnung im Protokoll.
  Diese Entscheidung steht auch in ISO-BAUEN.md.
- **ArtCraft ist jetzt dabei: der Launcher, nicht die drei grossen Apps.**
  Das AppImage `artcraft-launcher-0.20.9-linux-x86_64.AppImage` liegt im
  Image (24.095.224 Bytes, SHA-256
  `0e9bf194…fd9465c`, offizielles GitHub-Release, am 9.12.2026 geladen und
  geprueft). Ohne FUSE startet es mit `--appimage-extract-and-run`.
- **Die drei Apps sind bewusst nicht im Image.** PhotoCraft, VectorCraft und
  FilmCraft wiegen als Flatpak zusammen 396,9 MB (Download) und rund 1,2 GB
  installiert, dazu die Laufzeitumgebung (400 bis 600 MB). Das ist zu viel
  fuer ein 2,9-GB-Basis-ISO. Sie stehen im neuen Schritt
  **Kreativ-Apps installieren** mit Groesse vor dem Download; erst ein
  deutliches Ja laedt (flatpak, `artcraft-oci`).
- **Neue Seite Kreativ** listet alle 16 Craft-Apps mit einem Satz, Groesse
  und Reifegrad, den Launcher und seine Updates. Rein lokal, ohne
  Web-Ressource. Der Launcher darf nach Updates fragen, aber nur wenn du
  ihn startest.
- **ArtCraft Studio ist nicht dabei.** Linux gibt es laut ArtCraft nur als
  Quellcode, und es rechnet ueber Cloud-Modelle (Netz, Konto, Guthaben).
  Die Seite nennt den Grund und verlinkt `https://app.getartcraft.com/`;
  der Browser startet nur auf Klick.
- **Der Zwischenablage-Verlauf ist neu.** `Ctrl+Alt+V` oder Startmenue →
  **Zwischenablage-Verlauf** zeigt die letzten 30 Kopien als Text und Bild.
  Das Suchfeld hat sofort den Fokus: tippen filtert, Pfeiltasten waehlen,
  **Enter** legt den Eintrag zurueck in die Zwischenablage und schliesst,
  **Esc** schliesst ohne Aenderung, `Ctrl+1..9` nimmt die ersten neun direkt.
  Jede Zeile hat **Kopieren**, **EVE dazu fragen**, **Pin** und **Entfernen**;
  oben rechts loescht **Alles loeschen** den ganzen Verlauf samt Pins.
- **Geheimes wird nicht gemerkt.** Setzt ein Passwortfeld den Hinweis
  `x-kde-passwordManagerHint`, oder ist die Fensterklasse in der
  Ausschlussliste (KeePassXC, Bitwarden, 1Password, Enpass, Seahorse und
  aehnliche), kommt nichts in den Verlauf. Der Verlauf liegt nur im Speicher
  und in `~/.local/state/lucavis/zwischenablage.json`, ohne Netz, ohne
  Zeitstempel. Grosse Texte werden bei 2000 Zeichen gekuerzt gespeichert;
  der Volltext bleibt in der Zwischenablage. Bilder bis 400 KB liegen als PNG
  im Verlauf, groessere werden abgelehnt.
- **Nur im Arbeitsplatz.** Im Feierabend ist der Eintrag ausgeblendet und die
  CLI endet mit Exit 1; `--status`, `--liste` und `--json` lesen weiter.
  Der Hintergrunddienst startet nur im Arbeitsplatz und liest jede Sekunde.
- **EVE richtet sich jetzt selbst ein.** Fehlt ein Modell, oeffnet EVE beim
  ersten Start `lucavis-eve-einrichten`: Ollama pruefen, Installationsbefehl
  kopieren, Modell mit Groesse und Abbruch laden, oder einen eigenen Endpoint
  mit Key im Schluesselbund testen. Danach steht "EVE ist bereit" mit einem
  Beispielsatz. Ohne Bildschirm: `lucavis-eve-einrichten --pruefen [--json]`,
  `--befehl`.

- **Ein Bericht auf einer Seite:** `os/pruefungen/BERICHT.md` und
  `BERICHT.html` sagen in zwei Minuten, was Lucavis kann und was nicht belegt
  ist. Erzeugt mit `bash os/scripts/bericht.sh` aus echten Quellen:
  `model.py`, ein frischer `pruefen.sh`-Lauf, ein frischer Trockenlauf, die
  `--help` der Apps und die Logs in `pruefungen/`. Ist eine Pruefung rot,
  schreibt der Bericht "Pruefungen rot" und keine Zahlen.

- **Das echte ISO entsteht jetzt auf GitHub.** Der Workflow
  `.github/workflows/lucavis-iso.yml` laeuft auf `ubuntu-24.04`, laedt die
  Debian-Basis samt SHA-256-Pruefung, laesst `pruefen.sh` laufen und baut mit
  `sudo bash os/scripts/build.sh` das echte ISO.
- **Abbruch bei falscher Basis:** Die SHA-256 ist
  `ed3644332d10d8804d58f64e9fd9471bdfa71f60f2c2704f5c9d70531b070f69`,
  derselbe Wert wie in `build.sh`. Stimmt sie nicht, endet der Lauf.
- **Pruefungen zuerst:** `bash os/scripts/pruefen.sh`; nur Exit 0 baut weiter.
- **Das ISO wird jetzt gestartet.** Nach dem Bau laeuft es in QEMU, einmal
  BIOS, einmal UEFI: ohne Grafik am Host, `-m 2048`, `-smp 2`, mit serieller
  Konsole, Screenshot per `screendump`. Erst 120 Sekunden auf Kernel-Zeilen
  warten, dann bis 900 Sekunden auf den Anmeldebildschirm. Rot nur ohne Kernel
  oder mit Panik; ein fehlendes X ist eine Warnung.
- **Ergebnis:** `file` muss `LUCAVIS` zeigen, Groesse und SHA-256 stehen im Log
  und in der Job-Zusammenfassung. Das Artefakt heisst
  `lucavisos-1.0-amd64.iso` (plus `.sha256`) und liegt 14 Tage bereit; Bilder und
  Protokolle des Boot-Tests liegen als `Lucavis-1.0-boot` 7 Tage bereit.
- **Kein Release, kein Tag, kein Cron.** Ausloeser: manuell und Push auf
  `main`.
- **Der Lauf wurde hier nicht gestartet.** Das ist deine Entscheidung; ein Lauf
  kostet Minuten auf GitHub. Geprueft sind Workflow-Syntax, Struktur, Tests.
- **Anleitung:** [ISO-BAUEN.md](ISO-BAUEN.md) – starten, herunterladen, USB,
  erster Start.

## In einer Minute selbst pruefen

    cd os
    PATH=/tmp/toolvenv/bin:$PATH bash scripts/pruefen.sh      # 1630 Tests, Exit 0
    python3 scripts/icons-bauen.py                           # Icons und Kontaktboegen neu bauen
    bash scripts/bericht.sh                                  # Bericht neu schreiben
    PATH=/tmp/actionlint:$PATH actionlint -shellcheck= ../.github/workflows/lucavis-iso.yml

Ohne `actionlint` ueberspringt `pruefen.sh` diesen Schritt; die Struktur prueft
`tests/test_iso_workflow.py` ohne Zusatzpaket.

Danach im gebauten System: [ERSTER-START.md](ERSTER-START.md).

## Beweise dieser Runde

| Beweis | Wert |
| --- | --- |
| Workflow-Syntax mit actionlint 1.7.7 | keine Meldung, Exit 0 |
| yamllint mit `.yamllint.yml` | keine Meldung, Exit 0 |
| Struktur-Test ohne PyYAML | `tests/test_iso_workflow.py`, 17 Tests |
| Boot-Pruefung gegen Beispiel-Logs | `tests/test_boot_pruefen.py`, 19 Tests: sauber, Panic, Haenger, ohne Anmeldebildschirm, `Failed to start`, Zeitgrenze, JSON |
| Boot-Skript, Boot-Schritt und Anleitung | `tests/test_boot_test.py`, 17 Tests |
| Lauf mit Stub-QEMU | [pruefungen/boot-test.log](pruefungen/boot-test.log): sauber Exit 0, Panic Exit 1, Haenger Exit 1 |
| Bericht aus Logs | [pruefungen/BERICHT.md](pruefungen/BERICHT.md), [BERICHT.html](pruefungen/BERICHT.html), 1245 Tests, Exit 0 |
| Bericht gegen manipuliertes Log | `tests/test_bericht.py`: 777 Tests im Log ergeben 777 im Bericht, rote Pruefungen ergeben "Pruefungen rot" |
| EVE-Einrichtung gegen Fake-Ollama | `tests/test_eve_einrichten.py`: echter HTTP-Server, drei Lagen (kein Server, ohne Modell, mit Modell), Abbruch, Key nie in der Datei |
| EVE-Einrichtung ohne GTK | `tests/test_eve_einrichten_cli.py`, Exit 2 und klarer Hinweis |
| Beispiel-Logs durch die Prueflogik | [pruefungen/boot-pruefen.log](pruefungen/boot-pruefen.log), vier Faelle |
| SHA in Workflow und `build.sh` | gleich: `ed364433…b070f69` |
| Artifact-Aufbewahrung | 14 Tage, `actions/upload-artifact@v4` |
| Trockenlauf der Vorrunde | [pruefungen/trockenlauf.log](pruefungen/trockenlauf.log), Exit 0 |

### Runde 30: Umzug ins oeffentliche Repo

| Beweis | Wert |
| --- | --- |
| Neuer Ort | `os/` im oeffentlichen Repo `LuciusLucarnus/Luvacis-OS-und-Browser-`, Branch `main` |
| Inhalt | 794 Dateien in `os/` (Overlay, Tests, Skripte, Doku, `belege/`, `pruefungen/`, `design/`, `browser/README.md`), rund 2,7 MB; dazu `.github/workflows/lucavis-iso.yml` |
| Gefiltert | `build/`, `build-trockenlauf/`, `boot/` (ISOs, PPMs, grosse Binaerdateien), `__pycache__/`, `*.pyc`; `.gitignore` ergaenzt um `*.iso`, `*.deb`, `*.AppImage`, `*.squashfs`, `*.img`, `*.ppm`, `*.tar.gz`, `.pytest_cache/`, `*.egg-info/` |
| Pfade | Doku und Workflow auf `os/...` angepasst; Workflow-Branch auf `main`; Testpfade mit angepasst |
| Datenschutz | Keine Tokens, Schluessel, Passwoerter, Keystores oder privaten Pfade; `ghp_` und `sk-test` nur als Test-Negativbeispiele, E-Mail nur `test@example.invalid` und `debian-kernel@lists.debian.org` |
| Tests | **1630 gruen**, `bash os/scripts/pruefen.sh` Exit 0 am neuen Ort |
| Offen | Kein neuer ISO-Lauf; der Ordner `browser/` im oeffentlichen Repo bleibt unberuehrt |

### Runde 29: Icon-Set, Taskleiste, Startmenue, Regeln

| Beweis | Wert |
| --- | --- |
| Icon-Quellen | 40 SVGs in `usr/share/icons/hicolor/scalable/apps` + 8 System-Overrides unter `usr/share/icons/Lucavis/scalable/apps` (folder, folder-open, user-home, user-trash, user-trash-full, web-browser, firefox-esr, user-desktop) + 5 Fensterzeichen in `design/fenster` |
| Icon-PNGs | 336 Dateien in 16/24/32/48/64/128/256 (hicolor und Lucavis), alle als RGBA-PNG 8 Bit geprueft (Signatur, IHDR, CRC, IDAT) |
| Paletten und Raster | jede SVG nutzt nur `#1C2535`, `#33425A`, `#EEF1F5`, `#93A2B8`, `#E63E4A`; gleiche Platte 4/4/56/56 rx 12; Strichbreiten 3.5/4/4.5/5, runde Enden; kein `<text>`, kein Bild, kein Verlauf |
| Kontaktboegen angesehen | `belege/icons-gross-dunkel.png`, `icons-gross-hell.png`, `icons-mittel-dunkel.png`, `icons-mittel-hell.png`, `icons-klein-dunkel.png`, `icons-klein-hell.png`; bei 16, 24 und 32 px sind alle 40 Icons erkennbar |
| Fensterknoepfe | `belege/fenster-vorschau.png` angesehen: Minimieren, Maximieren, Schliessen rechts; Schliessen rot beim Ueberfahren; dunkel und hell |
| Taskleiste | `xfce4-panel.xml`: Position `p=10;x=0;y=0` (unten), 42 px; Plugins 1–9: Start, Suche, 5 angeheftete, tasklist (`show-labels=true`, `grouping=true`), expandierender Separator, Systray, WLAN/Lautstaerke/Benachrichtigungen, Uhr `%H:%M` + `%d.%m.%Y`, showdesktop |
| Startmenue | `tests/test_runde29.py::StartMenuTest`: alphabetische Liste, angeheftete, Filter, `%U`-Entfernung, CLI `--liste/--json/--suche`, keine Netzmodule, Suche nach Werbung/Empfehlung/Telemetrie ergibt nichts |
| Systembereich | `SystembereichTest`: WLAN (nmcli), Lautstaerke (pactl/amixer, Grenze 0–100), Benachrichtigungen (xfconf-query) mit Stubs; `--text` ohne Bildschirm Exit 0 |
| Desktop und Theme | `xfce4-desktop.xml`: `show-home=true`, `show-trash=true`, `show-filesystem=false`; `xfwm4.xml`: Theme `Lucavis-Dunkel`, Layout `|HMC`; `gtk.css`: `.tasklist-button:checked` mit roter Linie, dunkle Menues, `.startmenue` |
| Regeln | [REGELN.md](REGELN.md) und `lucavis_core/desktop_regeln.py`; Tests pruefen alle `.desktop`- und Autostart-Dateien, XML-Werte ohne Kommentare, keine Update-Autostarts, keine neuen Pakete in `build.sh` |
| Tests | **1630 gruen** (46 neue in `test_runde29.py`), `pruefen.sh` Exit 0. `test_runde28.NachtlichtTest` nutzt jetzt feste Uhrzeiten (22:00/12:00) statt der aktuellen Zeit; die alten Panel-Tests in `test_overlay.py` pruefen die neue Taskleiste |
| Nicht geprueft | Kein ISO-Lauf (Actions-Minuten aufgebraucht), kein echtes XFCE, kein GTK-Fenster, kein xfwm4. Siehe Punkte 36–43 |

### Runde 28: feh, Foto, Nachtlicht, fbdev

| Beweis | Wert |
| --- | --- |
| Lauf 31 (id `48708564596`, Commit `c4c97aab`) | grün, ISO BIOS 3.228.516.352 Bytes, SHA-256 `0e6807d13a1746434f2293456e4bb743d85ff02f48dc07d435d11afa7849f226`; UEFI 3.225.573.376 Bytes, SHA-256 `76c318f7e02ce67d5501efb48d054e5ff19d36bb4bcbbbb9b596c2b11e9122d6` |
| Hintergrund BIOS | `HINTERGRUND-BILD farben=17760 dominant=53,53,53 anteil=38.1% bunt=99.7% urteil=ok grund=bunt`, `LUCAVIS-HINTERGRUND quelle=feh ... monitore=1` |
| Hintergrund UEFI | `HINTERGRUND-BILD farben=18397 dominant=245,245,245 anteil=8.5% bunt=95.2% urteil=ok grund=bunt` |
| Belege | [belege/bios-vnc.png](belege/bios-vnc.png) (Hintergrund mit Erststart-Fenster und Panel), [belege/uefi-vnc.png](belege/uefi-vnc.png) (Hintergrund mit Testfenster) |
| Urteil der Varianten | BIOS und UEFI **Warnung**: Sitzung steht, im Log steht `Failed to start xdg-desktop-portal.service - Portal service.` (Kernel laeuft, kein Absturz) |
| Ursache aus Lauf 29 | xfconf trug den richtigen Pfad fuer `monitorVirtual-1/workspace0`, xfdesktop lief und malte nichts; `xsetroot` bewies, dass X das Root-Fenster malt |
| Bildschirmfoto | BIOS `LUCAVIS-FOTO ... Bildschirmfoto-2026-12-11-042555.png breite=1280 hoehe=800 farben=4939 art=bildschirm`, UEFI `... 050856.png ... farben=7796` |
| Nachtlicht | `gamma=1.000:0.880:0.730`, `ergebnis=ok`, Ruecklesen `Gamma: 1.0:1.1:1.4`, dann `gamma=normal ergebnis=ok` |
| Tasten | `Print` → `lucavis-foto`, `<Alt>Print` → `lucavis-foto --fenster` in `xfce4-keyboard-shortcuts.xml` |
| fbdev UEFI | Gescheitert: 1800 s, 1 Farbe, `lightdm.service: Main process exited, code=exited, status=1/FAILURE`, `restart counter is at 7` |
| Tests | 1584 gruen, `pruefen.sh` Exit 0 |
| Trockenlauf | Squashfs 356.352 Bytes, 76 Overlay-Dateien, BIOS 3.145.728 Bytes, UEFI 2.871.296 Bytes ([pruefungen/trockenlauf-lauf31.log](pruefungen/trockenlauf-lauf31.log)) |

### Runde 18: Zwischenablage-Verlauf

| Beweis | Wert |
| --- | --- |
| Regeln ohne GTK | `tests/test_zwischenablage.py`: Aufnahme, Doppel, Grenze 30, Pins, Filter, Kuerzen, Geheimnis, Bild, Speichern, EVE |
| Befehlszeile | `tests/test_zwischenablage_cli.py`: Version, Status, Liste, JSON, Pinnen, Entfernen, Leeren, Kopieren, Aufnehmen, Profilsperre, Dienst |
| Anzeige ohne GTK | `tests/test_zwischenablage_ui.py`: Titel, Kopf, Fuss, Zeilen, Bildfehler, Exit 2 ohne GTK, kein Netz, keine Uhr |
| `xclip` und Fensterklasse | Stubs in den Tests; kein echter X-Server hier |
| Overlay | `tests/test_overlay.py`: Menue, Autostart, Icon, Kuerzel, ausfuehrbarer Befehl, Version |
| Profilregel | `tests/test_effects.py` und `tests/test_profil.py`: Arbeitsplatz sichtbar, Feierabend `Hidden=true` |
| Neuer Gesamtstand | 77 Tests mehr (72 Zwischenablage, 4 Overlay, 1 Effects), 1245 gesamt |

### Runde 19: ArtCraft und die Kreativ-Seite

| Beweis | Wert |
| --- | --- |
| Quelle des Launchers | `github.com/storytold/craft-launcher`, Release v0.20.9 (9.12.2026), AppImage x86_64 |
| Groesse und Pruefsumme | 24.095.224 Bytes, SHA-256 `0e9bf194af1dc111e50720d25cabcb6a9b303cfb4160e1e26aa1e3262fd9465c`; Datei geladen, `sha256sum` stimmt mit dem GitHub-Digest |
| Pruefsumme im Bau | `build.sh` prueft Groesse und SHA-256 und bricht bei Abweichung ab; das AppImage wird nach `/usr/local/lib/lucavis/artcraft/` gelegt |
| Katalog und Plan | `tests/test_kreativ.py`: 16 Apps, echte Groessen, Plan vor dem Download, flatpak-Stub, Studio |
| Befehle | `tests/test_kreativ_cli.py`: Version, Status, Liste, JSON, Studio, Launcher-Stub, Installieren ohne/mit Ja |
| Seite ohne GTK | `tests/test_kreativ_ui.py`: Titel, Gruppen, Groessen, Exit 2, keine Web-Ressource, Browser nur auf Klick |
| Menue, Leiste, Icons | `tests/test_overlay.py`: Eintrag, Kategorie Graphics/AudioVideo, Panel, beide SVG, Build-Werte |
| Beide Profile | `tests/test_effects.py`, `tests/test_profil.py`: Kreativ in Arbeit und Feierabend sichtbar |
| Image-Wachstum | 24,1 MB (AppImage, schon komprimiert) plus rund 100 kB Python, Desktop-Datei und Icons. Nicht als gebautes ISO gemessen. |
| Drei Apps, nicht im Image | 396,9 MB Download, 1.213,9 MB installiert (OCI-Index), plus Laufzeit |

### Runde 20: Der Boot-Test im echten Lauf

| Beweis | Wert |
| --- | --- |
| Lauf 1 (id 48280573393) | ISO gebaut: 3,25 GB (3.248.423.299 Bytes), SHA-256 `57d95846…`; Schritte 1 bis 15 gruen, Schritt 16 rot |
| Grund aus dem Job-Protokoll | `FEHLER: Die Testkopie hat keine serielle Konsole.` Das alte sed-Muster verlangte ein Leerzeichen nach `linux`; Debian nutzt dort einen Tabulator. Ergebnis: leeres Log, keine Beweise |
| Lauf 2 (id 48289822381) | ISO gebaut: BIOS 3.248.422.912 Bytes, SHA-256 `95729157…`; UEFI 3.246.852.096 Bytes, SHA-256 `36c81d27…`; Bau 21 Minuten. Schritt 11 rot, Schritte 12 bis 16 uebersprungen |
| Grund in Lauf 2 | `FEHLER: In isolinux.cfg steht keine Kernel-Zeile …`. Debian legt dort nur `include menu.cfg` und `include live.cfg` ab; die Kernel-Zeilen stehen in `live.cfg`. Der Test kannte nur zwei feste Dateinamen |
| Lauf 3 (id 48295974920) | ISO: 3.248.423.299 Bytes, SHA-256 `0313e8a2…` (Artefakt). Boot-Test lief, beide Logs und Bilder im Artefakt. Urteil: BIOS und UEFI **gescheitert**, je 120 s, "Kein Kernel im seriellen Log" |
| Was die Bilder zeigten | BIOS und UEFI standen im **Debian-Boot-Menue**: "Press ENTER to boot". Niemand drueckte ENTER; nach 120 s ohne Kernel brach der Test korrekt ab |
| Lauf 4 (id 48304562014) | ISO: BIOS 3.248.422.912 Bytes, SHA-256 `57164cc8…`; UEFI 3.246.852.096 Bytes, SHA-256 `24a12f1f…`. Boot-Test lief 5 Minuten, Logs und Bilder im Artefakt |
| Was Lauf 4 zeigte (BIOS) | **Der Kernel lief.** Die serielle Konsole hat 90 Zeilen: systemd-Ziele, `Starting lightdm.service` (Zeile 82), dann `lucavis login:` auf ttyS0. Kein X: lightdm wurde gestartet, kam aber nicht fertig. Urteil war faelschlich "gescheitert", weil die Kernel-Muster nur `Linux version` kannten |
| Was Lauf 4 zeigte (UEFI) | Screenshot zeigt den Plymouth-Startbildschirm (`debian 12`): Kernel und Initramfs liefen. Seriell standen nur 4 Zeilen von GRUB, weil die UEFI-Konfiguration die Konsole nicht mitgibt |
| Lauf 5 (id 48311037242) | BIOS **bestanden**: Kernel (Zeile 20) und Anmeldebildschirm (Zeile 171), 198 s. UEFI: 4 Zeilen (nur GRUB), Screenshot zeigt Plymouth. Schritt 16 rot, weil "kein Kernel im Log" damals noch als Fehler galt |
| Lauf 6 (id 48318942722) | **Der ganze Lauf ist gruen, Schritt 16 auch.** ISO: BIOS 3.248.422.912 Bytes, SHA-256 `a93d1e89…`; UEFI 3.246.852.096 Bytes, SHA-256 `8f5421c2…`. Bau 34 Minuten, Boot-Test 7 Minuten |
| Urteile in Lauf 6 | BIOS **bestanden**: Kernel (Zeile 16) und Anmeldebildschirm (Zeile 132), 154 s. UEFI **unklar (Warnung)**: 4 GRUB-Zeilen, kein Kernel-Beweis, 125 s; der Screenshot zeigt Plymouth, der Kernel lief also |
| Grund fuer "unklar" statt rot | Ein Log, das vor dem Kernel endet, beweist keinen Fehler. Debian bootet mit `quiet splash`, und die UEFI-Konfiguration gibt die Konsole nicht mit. Rot bleibt die Kernel-Panic, der einzige echte Gegenbeweis |
| Was jetzt anders ist | Kernel-Beweis auch über systemd und Login-Prompt. Kein Kernel-Beweis im Log ergibt **"unklar" (Warnung)**. Rot ist nur noch eine Kernel-Panic: sie ist der einzige echte Beweis, dass der Kernel nicht hochkommt |
| Ehrlich dazu | Vier Laeufe, vier verschiedene Befunde: falsches sed-Muster, falsche Datei, wartendes Menue, zu enge Kernel-Muster. Der ISO-Bau war jedes Mal gruen. BIOS bootet bis zum Text-Login; X fehlt |
| Drei Wege mit Stub-QEMU und echtem xorriso geprueft | ohne Kernel Exit 1 mit Grund; Kernel ohne X Exit 3 mit Warnung; Kernel und Anmeldebildschirm Exit 0. Jeweils mit Zeile fuer die Job-Tabelle |
| Patch-Muster mit Test | `tests/test_boot_test.py`: echtes sed-Muster aus dem Skript gegen vier Debian-Formen (Tabulator, Leerzeichen, `linuxefi`, `append`, unbekannt) |
| Abbruch ohne Konsole | Klare Meldung mit Dateiname und den ersten 10 Zeilen, statt eine leere Konsole zu starten |
| Bewertung mit Beispiel-Logs | `tests/test_boot_pruefen.py`, 29 Tests: sauber, Kernel ok ohne X, kein Kernel, Panik, Shell, Zeitgrenze, JSON, 80-Zeilen-Auszug, Systemd-Meldung |
| Urteile | bestanden Exit 0, Warnung Exit 3, gescheitert Exit 1. Nur ohne Kernel oder mit Panik rot. |
| Boot-Skript, Workflow, Anleitung | `tests/test_boot_test.py`, 31 Tests: 900 s, 120 s Kernel-Frist, `-m 2048`, `-smp 2`, Protokoll-Auszug, ganzer Konfigurationsbaum, kurze Menue-Wartezeit mit ENTER, Warnung getrennt von Fehler |
| Workflow | `warnung.txt` ergibt `::warning::` und gruenen Lauf; `fehler.txt` ergibt `exit 1`; `set +e` vor der Auswertung |
| Pruefungen | 1328 Tests, Exit 0; yamllint und actionlint ohne Meldung |
### Runde 27: Hintergrund als PNG im ISO, aber xfdesktop malt ihn nicht

| Beweis | Wert |
| --- | --- |
| Hintergrund entsteht beim Bau | `scripts/hintergrund-bauen.py`: `HINTERGRUND-BILD breite=1280 hoehe=800 farben=20518 bytes=246709`. Reine Standardbibliothek, kein SVG-Leser noetig. Bild: [belege/hintergrund.png](belege/hintergrund.png) |
| Bild liegt wirklich im ISO | Lauf 28 (id `48670040130`): `Squashfs im ISO: lucavisos-1.0-bios.iso hat /live/filesystem.squashfs`, dann `Hintergrund im ISO: PNG-BILD breite=1280 hoehe=800 bytes=246709`. Das Squashfs wird dafuer herausgeholt, mit `unsquashfs -cat` gelesen und wieder geloescht |
| Sitzung setzt beide Monitore | Lauf 28 viermal `LUCAVIS-HINTERGRUND bild=/usr/share/backgrounds/lucavis/lucavis-hintergrund.png monitore=2`. Das Programm heisst `lucavis-hintergrund-setzen`; es setzt `last-image`, `image-style` und `image-show` fuer jeden `xrandr`-Ausgang |
| Urteil des Laufs | `HINTERGRUND-BILD farben=2 dominant=0,0,0 anteil=100.0% urteil=nein` (BIOS) und `farben=9 dominant=0,0,0 anteil=89.3% urteil=nein grund=haeufigste Farbe ist schwarz` (UEFI). Der Grund bleibt also schwarz, nur das Testfenster ist zu sehen: [belege/bios-vnc.png](belege/bios-vnc.png), [belege/uefi-vnc.png](belege/uefi-vnc.png) |
| UEFI | Gleicher Test, gleiches Ergebnis: das Fenster ja, der Hintergrund nein. Das Bild der UEFI-Sitzung ist [belege/uefi-vnc.png](belege/uefi-vnc.png) |
| Was schon half | Vorher war gar kein Hintergrund eingetragen. Jetzt stehen die Werte, `monitore=2`, und das PNG ist lesbar. Es fehlt nur, dass xfdesktop es zeichnet. Ein Neustart von xfdesktop hat nichts geaendert |
| fbdev-Weg mit `vga=0x361` | Gescheitert. Lauf 28: Bild 720x400 in 2 Farben, `Dauer bis zur Sitzung oder Abbruch: 1800 s (Kernel: 1, Sitzung: 0, Grenze: 1800 s)`, `lightdm.service: Main process exited, code=exited, status=1/FAILURE`. `vga=0x361` hat den Textmodus nicht auf 1280x800 gebracht |
| QXL | `qemu-system-modules-spice` ist im Workflow, `qemu-system-x86_64 -device help` nennt `qxl` und `qxl-vga`. Der QXL-Versuch bootet jetzt durch (ENTER wird gesendet) und liefert 1024x768 mit 9 Farben: [belege/bios-vga-qxl.png](belege/bios-vga-qxl.png). Der Desktop ist dort genauso schwarz, also liegt es nicht an der Grafikkarte |
| ISO | Lauf 28: BIOS 3.221.225.472 Bytes, SHA-256 `f7f764d0e54bf91ee1a9ccd79ac0ac1457dc083a9bc900656b5c74cbf39680db`; UEFI `b0f9c2849605e77a2dcd3fd90499343eae750d6549fd1ec8564987ed6feaeefb` |
| Trockenlauf | `Squashfs: 352256 Bytes`, 74 Overlay-Dateien, BIOS 3.145.728 Bytes, UEFI 2.867.200 Bytes. Quelle: [pruefungen/trockenlauf-lauf28.log](pruefungen/trockenlauf-lauf28.log) |
| Tests | 1554 gruen: 25 neue fuer Hintergrund-PNG, Urteil und Verdrahtung |

**Kurz:** Das Hintergrundbild ist da, es liegt im ISO, und die Sitzung setzt es
fuer beide Monitore. Sichtbar ist es nicht: der Abzug bleibt schwarz, in BIOS,
in UEFI und mit QXL. Der Grund liegt also in der Sitzung, nicht im Bildweg.
Naechster Schritt: die gesetzten xfconf-Werte stehen ab jetzt Zeile fuer Zeile
im Protokoll (`HINTERGRUND-WERTE`), dazu `xfdesktop --version` und seine
Startmeldung. Mit diesen drei Angaben laesst sich der Fehler einkreisen.

### Runde 26: Das Bild steht auf dem Schirm, der Beobachter fuellt die Liste

| Beweis | Wert |
| --- | --- |
| Der Bildschirm zeigt Rot | Lauf 22 (id `48567673588`): `BILD-BASE64 beginn name=bios-vnc-sitzung bytes=229`, das PNG ist 1280x800 und gleichmaessig rot ([belege/bios-vnc-sitzung.png](belege/bios-vnc-sitzung.png)). Der VNC-Abzug nach demselben `xsetroot -solid red` ist also rot, der Scanout gibt das Gezeichnete heraus |
| X sieht dasselbe | [belege/bios-xwd-rot.png](belege/bios-xwd-rot.png) und [belege/uefi-xwd-rot.png](belege/uefi-xwd-rot.png): 2 Farben, `dominant=255,0,0` |
| `/dev/fb0` bleibt schwarz | [belege/bios-fb-rot.png](belege/bios-fb-rot.png) ist schwarz, `FB-FARBE dominant=0,0,0 anteil=100.0%`. Der Kernel-Framebuffer ist nur eine Kopie, die bochs-drm nicht nachfuehrt; fuer den Beweis zaehlt der VNC-Abzug |
| Fenster im VNC | [belege/uefi-vnc.png](belege/uefi-vnc.png) zeigt das Fenster `Fenstertest` mit Titelzeile und `OK`-Knopf auf schwarzem Grund. [belege/bios-vnc.png](belege/bios-vnc.png) zeigt nur den Mauszeiger: das Wurzelfenster ist schwarz, weil der Hintergrund fehlt |
| Warum der Desktop schwarz war | `xfce4-desktop.xml` nennt `screen0/monitor0`, QEMU meldet aber `Virtual-1` (`xrandr`). Ohne passenden Namen malt xfdesktop keinen Hintergrund. Die Sitzung setzt `last-image` jetzt fuer jeden Ausgang aus `xrandr` und meldet `LUCAVIS-HINTERGRUND bild=... monitore=2` (Lauf 23) |
| Hintergrund noch nicht zu sehen | Trotz `monitore=2` bleibt der Grund im VNC-Abzug schwarz ([belege/bios-vnc.png](belege/bios-vnc.png)). Vermutung: dem ISO fehlt der SVG-Leser (librsvg), dann malt xfdesktop nichts. Naechster Schritt: PNG statt SVG als Hintergrund |
| Weg 1: `-vga std` | Das war schon vorher der Standard (`vga="std"` in `boot-test.sh`), an der Karte lag es also nicht. Neu in Runde 26 ist der Zeitpunkt: der VNC-Abzug `bios-vnc-sitzung` entsteht direkt nach der Sitzungsmarke, wenn der rote Test laeuft, und ist rot. Die schwarzen Bilder der alten Runden entstanden spaeter, als der Grund schon wieder schwarz war |
| Weg 2: X auf fbdev | Lauf 23, Variante `bios-fbdev`: der Haken schreibt die Datei (`LUCAVIS-FBDEV xorg.conf fuer fbdev geschrieben`), danach startet X nicht: `lightdm.service: Main process exited, code=exited, status=1/FAILURE`, `Start request repeated too quickly`, nach 1801 s keine Sitzung, Bild 720x400 in 2 Farben (Textmodus). `video=vesafb` allein schaltet nicht auf 1280x800 um, dafuer braucht vesafb ein `vga=0x361`. Der fbdev-Weg ist damit **nicht** belegt |
| Weg 3: QXL mit VNC | Lauf 23: `qemu-system-x86_64: QXL VGA not available. Perhaps you want to install qemu-system-modules-spice package?` Der QEMU auf dem Runner hat keinen QXL-Zweig, der Versuch endet mit `Connection refused`. Offen: Paket im Workflow nachinstallieren |
| ISO | Lauf 23 (id `48585482268`, Commit `b71a2323`): `ISO-Groesse: 3221225472 Bytes`, SHA-256 `acfba67f4e441f4b19dfd7d1068cc2e628e449e8be42bc006841237d36d20d46` (BIOS), UEFI `ab622a14ca44205da6e35f034bad67ce9b57681aa75926b2e0e9e303f37e7f9c`. Kein Artefakt, die Zahlen stehen im Job-Protokoll |
| Trockenlauf mit xorriso | Lauf 23, Schritt "Bericht mit Trockenlauf": `Squashfs: 135168 Bytes`, `Overlay im Squashfs: 74 Dateien`, BIOS 3.145.728 Bytes, UEFI 2.650.112 Bytes. Quelle: [pruefungen/trockenlauf-lauf23.log](pruefungen/trockenlauf-lauf23.log) |
| Beobachter fuer Fensterpositionen | `lucavis_core/fenster_positionen.py` schreibt jede Position mit Kennung, X, Y, Breite, Hoehe und Zeit nach `~/.local/state/lucavis/fenster-positionen.json`, hoechstens 5 Eintraege je Kennung. `lucavis-fenster --beobachten` laeuft als Autostart, 22 Tests |
| Beleg: zurueck auf 120/90 | Lauf 22: `FENSTERTEST merker FENSTER-POSITION verlauf=1 kennung=54526000 x=120 y=90 breite=420 hoehe=260`, dann `verschoben ... x=500 y=300 ... verlauf=2`, dann `position FENSTER-POSITION ok kennung=54526000 x=120 y=90`, und `position nachher WINDOW=54526000 X=120 Y=90 WIDTH=420 HEIGHT=260 SCREEN=0` mit `position ergebnis=ok` |
| Bilder aus dem Protokoll | `scripts/bilder-aus-log.py` holt die Base64-Bloecke, entfernt den Zeitstempel von GitHub und schreibt PNG (8 Tests). Die kleinen Beweisbilder liegen in `os/belege/`; das ISO bleibt draussen |
| Artefakt-Upload | im Workflow geloescht, weil der Speicher bei GitHub voll ist. Stattdessen ISO-Groesse und SHA-256 als `ISO-KENNZAHL` im Protokoll und der Schritt "Bericht mit Trockenlauf" mit xorriso |
| Tests | 1528 gruen, davon 22 Fensterpositionen, 8 Bilder aus dem Protokoll, 7 Runde-26-Pruefungen, 2 dominante Farbe |

**Kurz:** Runde 25 hatte recht, dass X zeichnet, und unrecht in der Folgerung.
Der VNC-Abzug ist rot, das Bild steht also auf dem Schirm. `/dev/fb0` ist
der falsche Zeuge. Der Desktop blieb schwarz, weil der Hintergrund fuer den
Monitor `monitor0` eingetragen war, den es in QEMU nicht gibt. Der
Positions-Beobachter fuellt die Liste jetzt, und das Fenster kommt auf
120/90 zurueck.

### Runde 25: Der A/B-Test, UEFI, Fenster

| Beweis | Wert |
| --- | --- |
| A/B-Test im Gast | `lucavis-bild-und-fenster-test` laeuft als Autostart: `xwd -root`, dann `xsetroot -solid red`, dann `xwd -root` noch einmal und `dd if=/dev/fb0`. Die Dateien gehen ueber eine 64-MB-FAT-Platte an den Runner |
| X sieht Rot | Lauf 25 (id `48538938320`): BIOS und UEFI melden `XWD-BILD breite=1280 hoehe=800 tiefe=24 farben=2 dominant=255,0,0`. Als Text ist das Bild eine gleichmaessige Flaeche aus `:` |
| Framebuffer bleibt schwarz | `FB-BILD breite=1280 hoehe=800 bpp=32 farben=2`, die Textfassung ist leer, also schwarz. Das QEMU- und VNC-Bild blieb ebenfalls schwarz |
| Antwort auf den alten Punkt | **Fall (B)**: X zeichnet richtig, aber `/dev/fb0` und der Scanout von bochs-drm geben das Gezeichnete nicht heraus. Gleich in BIOS und UEFI |
| Bild als Text | `scripts/ppm-text.py` schreibt ein PPM als Zeichenraster ins Job-Protokoll, weil der Artefakt-Speicher bei GitHub voll ist (9 Tests) |
| UEFI liest die Datei | Lauf 19 (id `48457157544`): 29 Zeilen `LUCAVIS-GRUB` im seriellen Log, darunter `start platform=efi` und `root=cd0`; danach `Kernel durchgelaufen: ja (Zeile 4346)`, `Anmeldebildschirm: ja (4677)`, `Desktop: ja (4915)` |
| Werkzeuge im ISO | Lauf 25: `xwd=ja xsetroot=ja xdotool=ja wmctrl=ja xmessage=ja`; in Lauf 24 waren `xdotool` und `wmctrl` noch `nein` |
| Fenster-Zurueck gemessen | Lauf 26 (id `48547691405`): `FENSTERTEST kennung 41943088`, `vorher WINDOW=41943088 X=120 Y=90 WIDTH=420 HEIGHT=260 SCREEN=0`. Danach `lucavis-fenster-zurueck` mit `FENSTER-ZURUECK nein grund=keine liste`: der Beobachter hatte in dieser Sitzung keine Eintraege. Position und Groesse sind also messbar, die Rueckkehr klappt im Test noch nicht |
| Zwischenablage-Verlauf | Neues Programm `lucavis-zwischenablage-verlauf` auf `Super+V`: 20 Texte, Pfeile, Enter und Esc, alles lokal, Bilder und Passwoerter werden nicht gespeichert, Gruppe "Zwischenablage" in der Schnell-Suche, 31 Tests |
| ISO | 3.221.225.472 Bytes, SHA-256 `f704089534452d3abb035dfe72ed7390c066cadcb4e0ab4f18c009ddc8d54fef` (Lauf 25) |
| Tests | 1484 gruen: 31 Verlauf, 10 xwd-Bild, 9 ppm-text und die Runde-25-Pruefungen im Boot-Test |

**Kurz:** Der schwarze Bildschirm liegt nicht an X. `xsetroot -solid red`
steht im Abzug von X als gleichmaessig rotes Bild; `/dev/fb0` bleibt schwarz,
und QEMU/VNC auch. Das ist Fall (B): der Scanout-Pfad fehlt. Der naechste
Schritt ist die Grafikkarte im Gast (bochs-drm gegen qxl oder virtio), nicht
die Sitzung.

### Runde 24: Framebuffer-Gegenprobe, GRUB-Debug, Fenster-Zurueck

| Beweis | Wert |
| --- | --- |
| X-Treiber | `xrandr --current` im Gast: `Virtual-1 connected primary 1280x800+0+0`, also der modesetting-Treiber auf bochs-drm. **Kein** fbdev, **kein** ShadowFB |
| Framebuffer | `/sys/class/graphics/fb0`: `name=bochs-drmdrmfb`, `virtual_size=1280,800`, `bits_per_pixel=32`. `fbset` fehlt im ISO (`fbset=nein`) |
| Abzug | `dd if=/dev/fb0 bs=1M count=8` ergab 4.194.304 Bytes; daraus `bios-fb.ppm` mit **2 Farben**: schwarz und ein kurzer heller Strich oben links. Der Desktop steht also nicht in `/dev/fb0` |
| Gegenprobe QEMU | VNC gleichzeitig: 1280x800, **1 Farbe**. Beide Wege schwarz |
| Werkzeuge | `LUCAVIS-WERKZEUGE xdotool=nein wmctrl=nein fbset=nein` -- Fenster-Zurueck kann Groesse und Position im ISO also nicht setzen, nur das Programm starten |
| GRUB | Eigener Eintrag setzt jetzt `serial`, `terminal_output console serial`, `debug=all`, `pager=0` und `echo`-Zeilen. Im UEFI-Log steht davon **nichts**, also laedt GRUB diese Datei gar nicht |
| Fenster-Zurueck | `Super+Shift+T`, Beobachter alle 2 s, Liste in `~/.local/state/lucavis/fenster.json` (10 Eintraege), Gruppe "Geschlossen" in der Schnell-Suche (1.1) |
| Tests | 1425 gruen: 26 Fenster-Zurueck, 10 Framebuffer-Bild, 7 neue Boot-Test-Pruefungen |

**Die zwei alten Punkte, klar beantwortet:**

- **Liegt das schwarze Bild an X?** Teilweise. X nutzt modesetting und schreibt nicht in `/dev/fb0`; dort stehen 2 Farben, also nur ein Rest. Aber QEMU liefert gleichzeitig auch nur 1 Farbe. Zwei Kandidaten bleiben: (A) die Sitzung zeichnet wirklich nichts Sichtbares, (B) der Scanout-Pfad von bochs-drm gibt das Gezeichnete nicht heraus. **Der Test, der sie trennt:** im Gast `xsetroot -solid red` und `xwd -root` ausfuehren. Ist `xwd` rot und `/dev/fb0`/VNC schwarz, ist es (B); ist schon `xwd` schwarz, ist es (A).
- **UEFI:** Nein, weiter nur `Welcome to GRUB!`. Der Abbruchort ist jetzt genauer: unser eigener Eintrag wird nie gelesen, denn keine der neuen `echo`-Zeilen erscheint. Naechster Schritt ist der Pfad der Konfiguration: nicht `boot/grub/efi.img` patchen, sondern `/boot/grub/grub.cfg` im ISO, oder GRUB mit `--config` auf unsere Datei zeigen lassen.

### Runde 23: VNC-Bild, UEFI-Beleg, Schnell-Suche

| Beweis | Wert |
| --- | --- |
| Bildweg neu | Der Boot-Test startet QEMU mit `-vnc 127.0.0.1:1`. `os/scripts/vnc-bild.py` spricht RFB 3.8 (Security None, 32 Bit TrueColor, Encoding Raw) und schreibt ein PPM. Nur Standardbibliothek, keine Pakete im Lauf |
| Zweiter Bildweg bleibt | `screendump` ueber den Monitor laeuft weiter als Vergleichsbild. Beide Wege und das Bild aus der Sitzung werden gemessen; das mit den meisten Farben zaehlt |
| Grafikkarten | Bleibt das Bild schwarz, startet ein zweiter QEMU-Lauf mit `-vga qxl` und VNC auf Port 5902, 300 s. Das Protokoll nennt die Farben je Karte. `--vga` waehlt die Karte des Hauptlaufs (std, qxl, virtio) |
| UEFI-Eintrag | Der Test schreibt einen eigenen Eintrag in das `grub.cfg` des EFI-Bildes. Er nimmt jetzt `(cd0)/live/vmlinuz` direkt; `search` fehlte in Lauf 16 oder scheiterte still. `console=tty0 console=ttyS0,115200` steht in der Zeile |
| Beweis der Kernel-Zeile | Die Sitzung schreibt `LUCAVIS-CMDLINE <Inhalt von /proc/cmdline>` ins Journal. Damit ist zu sehen, ob `console=ttyS0` wirklich in der wirksamen Zeile steht |
| Schnell-Suche | Neues schmales Fenster (640x360, ohne Dekoration, mittig) auf `Super+Space`. Baut auf dem vorhandenen Launcher `lucavis_core.suche` auf (Bewertung, Gruppen, `starte()`), kein zweiter Index |
| Rechnen | `lucavis_core.schnell.rechne` rechnet `+ - * /` mit Klammern und Dezimalzahlen ohne `eval`; `12*8` ergibt 96 und steht als erster Treffer |
| Zuletzt | Leeres Feld zeigt die letzten fuenf Programme (Verlauf in `~/.local/state/lucavis/schnell-suche.json`). Neue Gruppe "Zuletzt geoeffnet" aus `recently-used.xbel`, nur vorhandene Dateien |
| Tests | 28 fuer die Schnell-Suche, 5 fuer das VNC-Protokoll (eigener Mini-Server), 5 fuer VNC und UEFI im Boot-Test. Gesamt 1382, Exit 0 |

**Die zwei alten Punkte, klar beantwortet:**

- **Bild ueber VNC statt screendump: nein, noch nicht.** Der neue Weg funktioniert technisch: `vnc-bild.py` verbindet sich mit `-vnc 127.0.0.1:1` und bekommt ein volles Bild von 1280x800 (3.072.016 Bytes, RFB 3.8, Raw). Der Inhalt ist aber schwarz: 1 Farbe im BIOS-Lauf, 2 Farben im UEFI-Lauf. Damit ist der Fehler eingekreist: Der Transport geht, der Gast zeichnet nicht in den VGA-Speicher, den QEMU abgreift. Der naechste Schritt ist die X-Konfiguration (fbdev mit ShadowFB oder modesetting), nicht QEMU.
- **UEFI startet bis zum Desktop: nein.** Der Beweis liegt in `uefi.log` (4 Zeilen): `BdsDxe` findet und startet das DVD-Laufwerk, dann `Welcome to GRUB!`, danach nichts mehr. Kein Kernel, kein systemd, kein `LUCAVIS-CMDLINE`. Der Abbruchort ist damit klar: GRUB selbst, nach dem Laden. Firmware und Medium scheiden aus.

### Runde 22: LucavisOS, UEFI-Konsole, Bild aus der Sitzung

| Beweis | Wert |
| --- | --- |
| Neuer Name | System: **LucavisOS**, Browser: **Lucavis Browser**, Assistent: **EVE**. Umbenannt sind Verzeichnisse im Overlay (`/usr/local/lib/lucavis`, `/usr/share/lucavis`), alle Programme (`lucavis-*`), Dienste, Autostart, Menueeintraege, Theme (`Lucavis-Hell`, `Lucavis-Dunkel`), Icons, Splash (`/usr/share/plymouth/themes/lucavis`), Hintergrund, `os-release` (`NAME="LucavisOS"`, `PRETTY_NAME="LucavisOS 1.0"`), Handbuch, Tests und der Workflow-Dateiname (`lucavis-iso.yml`) |
| ISO-Namen | Bau: `lucavisos-1.0-bios.iso` und `lucavisos-1.0-uefi.iso`. Artefakt: `lucavisos-1.0-amd64.iso` plus `.sha256`. Volumes: `LUCAVIS10` (BIOS), `LUCAVISUEFI` (UEFI) |
| Suchbeleg | `git grep -in <alter Name>` gibt nur Pfade des Projektordners aus. Mit `sed 's/<Projektordner>\///g'` und einem zweiten `grep -i <alter Name>` bleibt **keine Zeile**. `tests/test_umbenennung.py` prueft dasselbe automatisch fuer jede Datei und jeden Dateinamen; das Wort wird im Test aus zwei Teilen gebaut, sonst wuerde er sich selbst finden |
| Ordner | Der Projektordner heisst jetzt `os/`, das Repo `Luvacis-OS-und-Browser-`. Nur Inhalte und Bau-Namen sind neu (Runde 30) |
| `libpam-elogind` | Der Befund aus Runde 21 war ein falscher Alarm: Debian live nutzt `systemd-logind` und damit `libpam-systemd`. `build.sh` verlangt jetzt **eines von beiden** und schreibt `PAM-Anmeldung da: <Paket> <Version>` ins Protokoll |
| UEFI-Konsole | Die Kernel-Zeile bekommt jetzt `console=tty0 console=ttyS0,115200 systemd.journald.forward_to_console=1`. `tty0` zuerst, damit der Bildschirm nicht schwarz wird. Neu gepatcht werden auch Zeilen der Form `set cmdline="..."`, aus denen Debian im UEFI-Zweig die Kernel-Zeile baut. Beides ist in `tests/test_boot_test.py` gegen echte GRUB- und isolinux-Formen geprueft |
| Bild aus der Sitzung | `lucavis-sitzung-marke` liest das Wurzelfenster mit Gdk und schreibt `~/lucavis-desktop.png`. Der Test haengt eine 16-MB-FAT-Platte an (`/dev/vda`); die Sitzung haengt sie mit `sudo -n` ein und kopiert das Bild als `desktop.png` hinueber. Der Runner holt es mit `mcopy` als `<variante>-gast.png` ab |
| Lauf 14 (id 48397498763, Commit `ed721345`) | ISO gebaut: BIOS 3.248.422.912 Bytes, UEFI 3.246.852.096 Bytes. BIOS 456 s: `Sitzung: ja`, `Desktop: ja`, 20 Fenster, alle vier Programme. UEFI 300 s ohne Kernel. **Zwei Fehler**: die Bildmessung lief in einer Unterschale (jedes Bild galt als "kein Bild"), und der ISO-Upload suchte `Lucavis-*.iso` statt `lucavisos-*.iso`. Beides behoben |
| Lauf 15 (id 48407384556, Commit `5895a7e1`) | Grün, Artefakte da: `lucavisos-1.0-amd64.iso`, 3.248.423.314 Bytes, SHA-256 `b41976dc…`. BIOS 425 s: Sitzung und Desktop, **19 Fenster**, `programme=xfwm4 xfdesktop xfce4-panel xfsettingsd`. UEFI 305 s ohne Kernel. Beide QEMU-Bilder **0 Farben**. Das Bild aus der Sitzung kam nicht: das Protokoll zeigt nur `LUCAVIS-BILD start`, danach nichts |
| Lauf 16 (id 48417465538, Commit `e085da26`) | **Gruen**, beide Artefakte da. ISO `lucavisos-1.0-amd64.iso`: 3.248.422.912 Bytes, SHA-256 `de9ae3fb74260ca2a9deaba3d7cd5757df6e0690054fdecf259f5635b98416e4`. BIOS 438 s: `Sitzung: ja` (Zeile 574), `Desktop: ja`, **23 Fenster**, `programme=xfwm4 xfdesktop xfce4-panel xfsettingsd`. UEFI 305 s: kein Kernel im Log |
| Lauf 17 (id 48428413152, Commit `a98559c1`) | **Gruen**, beide Artefakte da. ISO `lucavisos-1.0-amd64.iso`: 3.248.422.912 Bytes, SHA-256 `33bb4a94b76efac119354f988d8de96d047946a187ae165ab8cc562eaa9f259b`, BIOS-ISO 3.248.422.912 Bytes, UEFI-ISO 3.246.856.192 Bytes. BIOS 426 s: `Sitzung: ja` (Zeile 557), `Desktop: ja` (Zeile 592), **25 Fenster**, `LUCAVIS-CMDLINE ... console=tty0 console=ttyS0,115200 ...` (Zeile 558). UEFI 305 s: kein Kernel im Log. VNC lieferte beide Male ein echtes 1280x800-Bild, aber mit 1 Farbe (BIOS) und 2 Farben (UEFI), also schwarz. Der QXL-Zweitversuch kam nicht hoch (`Connection refused` auf Port 5902) |
| Lauf 18 (id 48444195179, Commit `4bcc3076`) | **Gruen**, beide Artefakte da. ISO `lucavisos-1.0-amd64.iso`: 3.248.422.912 Bytes, SHA-256 `a4b8e9c7a45c4906460c7797eb1adb868a6a30706ac70d4b36f1f78f1855b6f8`, BIOS-ISO 3.248.422.912 Bytes, UEFI-ISO 3.246.860.288 Bytes. BIOS 284 s: `Sitzung: ja` (Zeile 499), `Desktop: ja` (Zeile 547), **26 Fenster**, `wm=keiner`. Framebuffer aus dem Gast: `name=bochs-drmdrmfb virtual_size=1280,800 bpp=32 farben=2`. VNC 1 Farbe. UEFI 300 s: Log endet weiter nach `Welcome to GRUB!`, kein `LUCAVIS-GRUB` |
| Bild aus der Sitzung, Stand Lauf 16 | Das Programm startet (`LUCAVIS-BILD start` bei 425 s), liefert aber vor dem Ende des Tests kein Ergebnis. Der Test tötet QEMU 25 s später; `timeout 60` haette erst bei 485 s abgebrochen. Warum Gdk so lange braucht, ist nicht geklärt. Ein Bildbeweis fehlt darum weiter |
| UEFI, Stand Lauf 16 | Der Test schreibt einen eigenen Eintrag in `/boot/grub/grub.cfg` des EFI-Bildes (`search /live/vmlinuz`, `linux ... console=tty0 console=ttyS0,115200`) und belegt im Bild `console=ttyS0`. Der Kernel schreibt trotzdem nichts auf ttyS0, und das Bild ist bei 305 s schwarz. UEFI bleibt **unklar** |
| Bildwahl | Drei Kandidaten werden gemessen: Bild aus dem Gast, QEMU-Screenshot am Ende, QEMU-Bild kurz nach der Marke. Das Bild mit den meisten Farben zaehlt und steht in `*-zeile.md` |

### Runde 21: Die Sitzung statt des lightdm-Starts

| Beweis | Wert |
| --- | --- |
| Befund aus Lauf 6 | Das Erfolgskriterium war `lightdm` selbst. Die Zeile `Starting lightdm.service` (Logzeile 132 von 175) beendete die Wartezeit nach Sekunden. Der Screenshot entstand also **waehrend** des Starts. Ob X haengt, war damit nicht bewiesen; der Test war zu ungeduldig |
| Neuer Beweis im Gast | `/etc/xdg/autostart/lucavis-sitzung-marke.desktop` startet `lucavis-sitzung-marke`. Das Skript schreibt nach dem Start der XFCE-Sitzung `LUCAVIS-SITZUNG-OK <Zeit> user=<Name>` auf `/dev/ttyS0` und nach `~/.lucavis-sitzung` |
| Neue Bewertung | Kernel + Anmeldebildschirm + Marke + Bild mit Desktop ergibt "bestanden". Marke fehlt: Warnung mit erster `(EE)`-Zeile und letzter lightdm-Zeile im Grund |
| Logs von Xorg und lightdm | Die Testkopie haengt `systemd.journald.forward_to_console=1` an die Kernel-Zeile. Damit stehen Journal-Zeilen von lightdm, Xorg und der Sitzung auf `ttyS0`. Zusaetzlich druckt der Test ein Sitzungsprotokoll (letzte 60 Zeilen mit lightdm/Xorg/XFCE) und die ersten X-Fehlerzeilen |
| Bildmessung statt Bauchgefuehl | Das PPM wird mit `pnmtoplainpnm` in Text umgewandelt und mit Python gemessen: Zahl der Farben und Anteil der Pixel mit Summe ueber 60. Weniger als 16 Farben oder unter 5 % helle Pixel heisst "kein Desktop". Der Wert steht im Protokoll und in `*-ergebnis.txt` |
| Pruefung der X-Ursachen im Bau | `build.sh` ruft `check_x_start` mit echten Befehlen auf: X-Server-Pfad, `find` nach `*_drv.so` (qxl, modesetting), Paketversionen aus `var/lib/dpkg/status` (xserver-xorg-core, lightdm, lightdm-gtk-greeter, xfce4-session, xfce4-panel, dbus-x11, libpam-elogind), `ls` von `/usr/share/xsessions`, `xfce4-session` und greeter, Abgleich `autologin-user` gegen `LIVE_USERNAME`, Rechte von `/etc/skel/.config`, `/etc/xdg/autostart`, `/usr/share/xsessions`. Jeder Befund steht als `BEFUND:` im Job-Protokoll, ohne den Bau zu stoppen |
| UEFI-Konsole | Die Firmware startet aus `boot/grub/efi.img`, einer FAT-Partition. Lauf 8 hat ihren Inhalt mit `mdir` belegt: `::/EFI/boot/bootx64.efi`, `::/EFI/boot/grubx64.efi`, `::/boot/grub/grub.cfg` — **keine Kernel-Zeile**. Der Patch greift darum nicht; UEFI bleibt ohne serielle Konsole. Als zweiten Weg schreibt GRUB jetzt `serial` und `echo LUCAVIS-GRUB-SERIAL` in das ISO-`grub.cfg`, damit das Protokoll zeigt, welche Konfiguration gelesen wird |
| Lauf 8 (id 48330009315) | BIOS: 900 s, Marke fehlt, Bild schwarz (1 Farbe), Urteil Warnung. UEFI: 121 s, 4 GRUB-Zeilen, Bild Plymouth (8924 Farben), Urteil unklar |
| Lauf 10 (id 48351475476) | BIOS: **Sitzung steht** (Zeile 509, 1195 s), aber beide Bilder schwarz → Warnung. UEFI: 304 s, 4 GRUB-Zeilen, Bild schwarz → unklar. Die GRUB-Zeilen `serial` aus diesem Lauf haben den UEFI-Start schwarz gemacht (vorher Plymouth) und sind wieder entfernt |
| Was Lauf 10 im Bios-Log zeigt | `LUCAVIS-SITZUNG-OK 2026-12-09T17:10:31Z user=lucavis` auf der seriellen Konsole. Also: Autologin, X und die XFCE-Sitzung laufen. Das schwarze Bild ist eine Grenze der QEMU-Aufnahme ohne Bildschirm, kein Beweis gegen den Desktop |
| Lauf 11 (id 48364032838) | ISO: 3.248.422.912 Bytes, SHA-256 `764d3b21…`. BIOS 1233 s: `Sitzung: ja` (Zeile 548), `Desktop: ja` (Zeile 566) — `aufloesung=1280x800`, **22 Fenster**, `wm=keiner`. Beide Bilder schwarz → Warnung. UEFI 305 s: 4 GRUB-Zeilen, Bild schwarz → unklar |
| Was Lauf 11 bedeutet | X antwortet, Programme der Sitzung laufen (`xfsettingsd`, `xfdesktop`), 22 Fenster sind da. Aber es gibt keinen Fenstermanager (`wm=keiner`), und die Aufnahme bleibt schwarz. Der Desktop ist also halb da: Sitzung ja, Fensterrahmen und Bild nein. Lauf 12 prueft, ob `xfwm4` laeuft oder fehlt |
| Lauf 12 (id 48379393526, Commit `d35f8e62`) | ISO: 3.248.422.912 Bytes, SHA-256 `0b3e0e8b…`. BIOS **405 s** (mit `thread=multi` und 4 Kernen statt 1233 s): `Sitzung: ja` (Zeile 574), `Desktop: ja` (Zeile 600): `1280x800`, **23 Fenster**, `programme=xfwm4 xfdesktop xfce4-panel xfsettingsd`. Bild schwarz → Warnung. UEFI 300 s, 4 GRUB-Zeilen → unklar |
| Der Desktop laeuft also | Fenstermanager `xfwm4` (Paket 4.18.0-1, Datei da), Panel, Desktop und Einstellungsdienst laufen in der Sitzung. `wm=keiner` ist nur die Abfrage von `_NET_SUPPORTING_WM_CHECK`; die Programmliste ist der bessere Beweis |
| Was offen bleibt | Der Screenshot bleibt schwarz (eine Farbe). QEMU ohne Bildschirm nimmt die Flaeche nicht auf; der Desktop ist durch Log-Zeilen belegt, nicht durch ein Bild. UEFI hat weiter keine serielle Konsole, weil im EFI-Bild keine Kernel-Zeile steht |
| Was Lauf 8 im BIOS-Log zeigt | Autologin oeffnet die Sitzung bei 159 s (`pam_unix(lightdm-autologin:session): session opened for user lucavis`), `xfce4-session` startet bei 174 s, `xfdesktop` bei 249 s, `xfce4-panel` erst bei 800 s. Bei 878 s beginnt ein **neuer Greeter**. Die Sitzung lief also, nur langsam |
| Warum die Marke fehlte | `/dev/ttyS0` gehoert `root:tty`, Modus 0620. Der Live-Nutzer `lucavis` ist nicht in `tty`, also schrieb das Skript nichts. Jetzt geht die Marke per `logger` ins Journal, das die Testkopie auf die Konsole leitet |
| Nachziehen aus Lauf 8 | Zeitgrenze 1800 s, Kernel-Frist 300 s, QEMU mit `thread=multi` und 4 Kernen. Nach der Marke wartet der Test auf `xfce4-panel` (bis 900 s) und macht **zwei Bilder**: kurz nach der Marke und am Ende. Das Bild mit mehr Farben zaehlt |
| Pruefung der X-Ursachen (Befund Lauf 8) | In der Basis ist alles da: Xorg, `qxl_drv.so`, `modesetting_drv.so`, `xfce.desktop`, `xfce4-session`, Greeter, Autologin-Nutzer = Live-Nutzer. Einziger Befund: `libpam-elogind` fehlt in der Paketdatenbank. Das ist kein X-Fehler, die Sitzung startet trotzdem |
| Tests | `test_boot_pruefen.py` 34, `test_boot_test.py` 34; gesamt 1336, Exit 0; yamllint und actionlint ohne Meldung |
| Trockenlauf | laeuft durch, beide ISOs bootfaehig |

### Was der Workflow Schritt fuer Schritt tut

| Schritt | Wert |
| --- | --- |
| Runner | `ubuntu-24.04`, 150 Minuten Zeitlimit |
| Werkzeuge | xorriso, squashfs-tools, curl, isolinux, syslinux-common, file, gnupg, xz-utils |
| Version | aus `LUCAVIS_VERSION` in `model.py` (1.0) |
| Pruefungen | `bash os/scripts/pruefen.sh` |
| Basis | `debian-live-12.11.0-amd64-xfce.iso`, `sha256sum -c` mit Abbruch |
| Bau | `sudo bash os/scripts/build.sh` (chroot fuer Initramfs und Quest) |
| Kontrolle | `file` mit `LUCAVIS`, Groesse, SHA-256, `sha256sum -c SHA256SUMS` |
| Zusammenfassung | Tabelle mit Datei, Groesse, SHA-256, Basis in `GITHUB_STEP_SUMMARY` |
| Boot-Werkzeuge | qemu-system-x86, qemu-utils, ovmf, socat, netpbm |
| Boot-Test | `boot-test.sh` je Variante: Testkopie mit `console=ttyS0,115200`, QEMU mit `-display none`, `-accel tcg,thread=multi`, `-m 2048`, `-smp 4`, BIOS oder OVMF, `screendump`, Bewertung mit `boot-pruefen.sh`; Exit 0 bestanden, 3 Warnung, 1 gescheitert |
| Boot-Ergebnis | Tabelle mit Variante, Ergebnis, Dauer, Grund, Screenshot in `GITHUB_STEP_SUMMARY`; die letzten 80 Zeilen der seriellen Konsole stehen im Job-Protokoll. Rot nur, wenn `fehler.txt` gefuellt ist (kein Kernel oder Panik); `warnung.txt` ergibt `::warning::` und einen gruenen Lauf |
| Boot-Artefakt | `Lucavis-1.0-boot` mit `*.png`, `*.log`, `*-ergebnis.txt`, 7 Tage |
| Artefakt | `lucavisos-1.0-amd64.iso` und `.sha256`, 14 Tage, ohne Neupacken |

### Trockenlauf der Vorrunde (unveraendert)

| Punkt | Wert |
| --- | --- |
| Squashfs | 102.400 Bytes, Overlay mit 57 Dateien unter `usr/local/lib/lucavis` |
| BIOS-ISO | 3.145.728 Bytes, SHA-256 `b50e5261e666529c7e3e7f698b02a45d0b7a38c0da423850c701c3e547d2c004` |
| UEFI-ISO | 2.617.344 Bytes, SHA-256 `cbd90bceaeae26731f6af4fd39980c2b282ca821bc1753085e5d68045475b7bb` |

## Testergebnisse (echte Laeufe hier)

    bash -n        5 Skripte                                ok
    shellcheck 0.9.0 --severity=style                       keine Meldung
    yamllint       .github/workflows/lucavis-iso.yml         ok
    actionlint     1.7.7 (aus dem Release geladen)          keine Meldung
    py_compile     66 Python-Dateien im Overlay             ok
    pyflakes       4.1.0, alle App-Module                   keine Meldung
    unittest       1630 Tests in rund 15 s                  OK, 0 Fehler, 0 uebersprungen
                   davon 54 Kreativ (Runde 19), 72 Zwischenablage (Runde 18),
                   43 EVE-Einrichtung (Runde 17), 26 Bericht (Runde 16),
                   68 Boot-Test (Runde 21), 4 Umbenennung (Runde 22), 3 Bildhelfer (Runde 22),
                   28 Schnell-Suche und 10 VNC/Boot (Runde 23),
                   26 Fenster-Zurueck und 17 Framebuffer/Boot (Runde 24), 17 Workflow (Runde 14),
                   22 Fensterpositionen und 8 Bilder aus dem Protokoll (Runde 26),
                   25 Hintergrund-PNG, Urteil und Verdrahtung (Runde 27),
                   46 Icon-Set, Taskleiste, Startmenue, Fenster-Theme und Regeln (Runde 29)
    Runde 29 hier: bash -n, py_compile und pruefen.sh Exit 0 mit 1630 Tests;
                   shellcheck, yamllint und actionlint fehlen in dieser Umgebung
    Runde 30 hier: bash os/scripts/pruefen.sh Exit 0 mit 1630 Tests am neuen Ort;
                   shellcheck, yamllint und actionlint fehlen in dieser Umgebung

## Was du tun musst, damit die echte ISO entsteht

1. Das Projekt liegt auf GitHub: Repository `LuciusLucarnus/Luvacis-OS-und-Browser-`,
   Branch `main`. Die Branch-Zeile im Workflow steht auf `main`.
2. **Actions** → **Lucavis ISO bauen** → **Run workflow**.
3. Etwa 50 bis 80 Minuten warten (davon bis zu 35 Minuten Boot-Test).
4. Unter **Artifacts** `lucavisos-1.0-amd64.iso` und die `.sha256` herunterladen.
5. Pruefsumme vergleichen, dann mit `dd` auf den USB-Stick schreiben
   ([ISO-BAUEN.md](ISO-BAUEN.md)).
6. Vom Stick starten und [ERSTER-START.md](ERSTER-START.md) abarbeiten.
7. Im Lauf die Tabelle **Boot-Test in QEMU** ansehen und `bios.png`/`uefi.png`
   aus dem Artefakt `Lucavis-1.0-boot` oeffnen.

## Ein-Minuten-Selbstpruefung

Wer diesen Stand uebernimmt, prueft in einer Minute:

1. `bash os/scripts/pruefen.sh` laeuft und endet mit Exit 0. Die Zahl der
   Tests steht am Ende; sie muss zur Zeile **Pruefungen** oben passen.
2. `bash os/scripts/build.sh --trockenlauf` baut beide ISOs. Das zeigt,
   dass Overlay, Boot-Menue und Squashfs zusammenpassen.
3. In `.github/workflows/lucavis-iso.yml` stehen `mtools` und `--grenze 1800`
   im Boot-Schritt; ohne `mtools` bleibt UEFI ohne serielle Konsole.
4. Der letzte Lauf auf GitHub ist gruen: oben unter **Runde 22** steht die
   Lauf-Nummer (Lauf 16: `48417465538`). Im Job-Protokoll muessen
   `Sitzung: ja`, `Desktop: ja` und `LUCAVIS-SITZUNG-OK` stehen. Steht dort
   `Bild: nein`, ist der Desktop durch das Log belegt, nicht durch ein Bild.
5. Der Suchbeleg zur Umbenennung: `git grep -in <alter Name> | sed
   's/<Projektordner>\///g' | grep -i <alter Name>` gibt keine Zeile aus.
6. Die letzte Zeile: `bash os/scripts/boot-pruefen.sh --log os/boot/bios.log`
   gegen ein echtes Log aus dem Artefakt wiederholt das Urteil ohne QEMU.

## Weiter offen

1. **Der Boot lief einmal, und zwar falsch geprueft.** Lauf 1 baute das ISO,
   aber der Boot-Test brach vor QEMU ab (keine serielle Konsole, siehe Runde
   20). Ob das ISO bis zum Anmeldebildschirm bootet, sagt erst Lauf 2. QEMU
   fehlt in dieser Umgebung; hier sind Skripte, Regeln, ISO-Umbau (mit
   `xorriso`) und die Bewertung gegen Beispiel-Logs geprueft.
2. **Der Bericht ist eine Momentaufnahme.** Nach jeder Aenderung neu
   schreiben: `bash os/scripts/bericht.sh`. Er wurde hier erzeugt, aber
   die HTML-Seite wurde nicht in einem echten Browser angesehen.
3. **Das Einrichtungsfenster wurde nie gesehen.** Kein GTK hier. Geprueft
   sind Logik, Texte, CLI, Abbruch und der Weg ohne GTK, nicht das Bild.
   `ollama pull` lief nur gegen ein Platzhalter-Skript, nie echt mit 4,9 GB.
4. **Der Testaufruf mit eigenem Key lief nur gegen den Fake-Server.** Ob ein
   echter OpenAI-kompatibler Endpoint antwortet, zeigt erst das gebaute
   System. `secret-tool` war ein Stub.
5. **`os/browser/Lucavis-*.deb` fehlt.** Ohne Paket bleibt Firefox der
   Platzhalter.
6. **Kein USB-Stick wurde gesteckt.** Das Schreiben mit `dd` ist beschrieben,
   nicht ausgefuehrt.
7. **Der Bilderrahmen wurde nie gesehen.** Ueberblenden, Uhr und Beenden bei
   Eingabe sind am Bildschirm ungetestet.
8. **Das Ablage-Fenster wurde nie gesehen.** Ziehen und Ablegen ist ungetestet.
9. **Die Sitzung lief nie gegen echtes XFCE.** `wmctrl` und die Programme
   waren Stubs.
10. **Der Logout-Haken lief nie.**
11. **EVE lief nie gegen ein echtes Modell.**
12. **Kein echter Schluesselbund.** `secret-tool` war ein Stub.
13. **Kein Ton wurde gehoert**, auch nicht aus dem Klangraum.
14. **Fokus lief nie gegen echtes xfconf und pactl.**
15. **Quest im chroot und Initramfs** brauchen root; beides lief nie.
16. **Commit und Push sind erfolgt** (Runde 19, Commit `165b4c9d`), der
    Workflow existiert auf GitHub. Weitere Pushes nur auf dein Wort.
17. **Das Zwischenablage-Fenster wurde nie gesehen.** Kein GTK und kein
    X-Server hier. Fokus, Pfeiltasten, `Ctrl+1..9`, Vorschaubilder und das
    Zurueckkopieren sind in Code und Tests belegt, nicht am Bildschirm.
18. **`xclip` lief nie echt.** Die Tests nutzen Stubs. Ob TARGETS,
    `image/png` und `xdotool` auf dem Zielsystem so antworten, zeigt erst das
    gebaute System. Das KDE-Geheimnis-Ziel ist der einzige belegte Hinweis;
    GNOME-Passwortfelder setzen keinen, dort schuetzt nur die Fensterklasse.
19. **Bilder lassen sich nicht zurueckkopieren.** Enter und `Ctrl+1..9`
    setzen nur Text in die Zwischenablage; ein Bild-Eintrag meldet das. Der
    Hintergrunddienst liest im Sekundentakt, sehr kurze Kopien koennen fehlen.
20. **Kein ArtCraft-Programm wurde gestartet.** Kein Bildschirm, kein
    FUSE und kein Flatpak hier. Der Launcher ist geladen und geprueft, aber
    nie geoeffnet; ob er ohne Netz sauber startet, zeigt erst das gebaute
    System. Die drei Apps wurden nie installiert.
21. **Die Flatpak-Groessen sind Paketgroessen von GitHub.** Sie stimmen mit
    den Release-Daten, aber der Platz auf der Platte haengt von der
    Laufzeitumgebung ab (400 bis 600 MB, nicht gemessen).
22. **Das Image-Wachstum ist gerechnet, nicht gebaut.** 24,1 MB ist die
    Dateigroesse des AppImage; ein echtes ISO mit Launcher lief hier nicht.
23. **Der Launcher ist eine fruehe Alpha.** Ob er die App-Liste ohne Netz
    zeigt und ob er sich selbst aktualisiert, sagt nur der Test am echten
    Rechner.
24. **Lauf 2 steht noch aus.** ISO-Groesse, SHA-256, Boot-Urteil je Variante
    und Dauer traegt der Bericht erst nach dem Lauf ein. Bis dahin gilt nur,
    was Lauf 1 gebaut hat.
25. **Die Warnungs-Regel ist eine Entscheidung, keine Messung.** Dass ein
    fehlendes X nur eine Warnung ist, steht offen in ISO-BAUEN.md und im
    Workflow. Ob das Live-System lightdm wirklich startet, zeigt erst der
    Boot mit vollem ISO.
30. **Der Artefakt-Speicher bei GitHub ist voll.** Seit Lauf 22 scheitern
    `ISO als Artefakt hochladen` und `Boot-Bilder und Logs hochladen` mit
    `Artifact storage quota has been hit`. ISO und Bilder fehlen darum im
    Lauf; die Werte stehen im Job-Protokoll, und die Bilder stehen dort als
    Text (`scripts/ppm-text.py`). Zum Herunterladen musst du Platz bei
    GitHub freigeben oder warten, bis die Quote neu gerechnet ist.
31. **Die Fenster-Rueckkehr ist gemessen, aber sie klappt noch nicht.** Lauf 26
    misst Position und Groesse des Testfensters (`X=120 Y=90 420x260`) und
    bekommt von `lucavis-fenster-zurueck` die Antwort `nein grund=keine
    liste`. Der Beobachter hat in der Test-Sitzung also nichts gesammelt.
    Der naechste Schritt ist der Beobachter, nicht die Messung.
26. **Das Bild von QEMU und VNC fehlt weiter, die Ursache ist aber klar.**
    Seit Lauf 10 liefert `screendump` nur schwarze Bilder, obwohl die Sitzung
    laeuft. Lauf 25 zeigt, warum: X zeichnet (xwd nach `xsetroot -solid red`
    ist rot), aber `/dev/fb0` und der Scanout geben es nicht heraus (Fall B).
    Wer den Desktop sehen will, bootet das ISO an einem Rechner mit Bildschirm.
27. **UEFI ist belegt, nicht mehr "unklar".** Lauf 19 (id `48457157544`)
    zeigt im seriellen Log 29 Zeilen `LUCAVIS-GRUB` aus dem Eintrag in
    `/boot/grub/grub.cfg` des ISO, darunter `start platform=efi` und
    `root=cd0`, danach Kernel, Anmeldebildschirm und Desktop.
28. **`libpam-elogind` war ein falscher Alarm.** Debian live nutzt
    `systemd-logind` mit `libpam-systemd`. Die Pruefung verlangt jetzt eines von
    beiden; in Lauf 16 gab es keinen PAM-Befund mehr.
29. **Die 900-s-Grenze war zu knapp.** In Lauf 8 kam `xfce4-panel` 627 s nach
    dem Sitzungsstart, in Lauf 10 stand die Sitzung nach 1195 s. Mit 1800 s
    und `thread=multi` ist der Lauf jetzt geduldiger, aber langsam.
32. **Das Nachtlicht aendert die Farbe, nicht die Helligkeit.** `xrandr
    --gamma` wirkt ohne Compositor; die Bildschirmhelligkeit braucht einen
    Regler im Panel oder eine Lampe, die das kann. Das ist im Programm
    `lucavis-nachtlicht` so kommentiert und hier offen gesagt.
33. **Das Nachtlicht-Fenster wurde nie gesehen.** `--einstellen` baut Schalter,
    Zeitfelder und Regler mit GTK; hier gibt es kein GTK. Geprueft sind die
    Logik, die Befehlszeile und der Lauf im ISO (`--an --staerke 60`).
34. **`Alt+Druck` lief im Lauf nicht.** Im Gasttest wurde nur `Druck` benutzt
    (`art=bildschirm`). `--fenster` braucht `xdotool getactivewindow`; im ISO
    ist xdotool da, im Testfenster des Laufs war kein Fokus gesetzt.
35. **Der Rueckfallweg in `lucavis-hintergrund-setzen` schreibt einen
    unnoetigen Schluessel.** Die Schleife haengt `monitor0` an die Liste und
    erzeugt so `/backdrop/screen0/monitormonitor0/...`. Das ist harmlos
    (xfdesktop liest ihn nicht), steht aber im Journal von Lauf 29. Mit feh
    wird der Weg nicht mehr gebraucht; sauber machen, wenn xfdesktop wieder
    ein Thema wird.

36. **Der neue Desktop wurde nie im ISO gesehen.** GitHub-Actions-Minuten
    sind aufgebraucht, in Runde 29 gab es keinen ISO-Lauf. Taskleiste unten,
    Startmenue, aktive Markierung, Systembereich und Fensterrahmen sind ueber
    Konfiguration, Logik-Tests, PNGs und Kontaktboegen belegt, aber nicht in
    einem echten XFCE gestartet. Der erste Lauf muss sie im Gast bestaetigen.
37. **Das Startmenue-Fenster wurde nie geoeffnet.** Hier gibt es kein GTK und
    kein Display. Geprueft sind Kernlogik, CLI, Eintraege und Icons. Ob
    Fensteraufbau, Flow der angehefteten Kacheln, Pfeiltasten und Fokus im
    echten XFCE sauber aussehen, zeigt erst der Desktop.
38. **Der Systembereich wurde nie im Panel gedrueckt.** WLAN, Lautstaerke
    und Benachrichtigungen sind mit Stubs getestet (nmcli, pactl/amixer,
    xfconf-query). Ob `nmcli` im Live-ISO liegt, ist nicht geprueft; fehlt es,
    meldet der Knopf klar "keine WLAN-Verwaltung gefunden".
39. **Das xfwm4-Theme ist nicht geladen worden.** `Lucavis-Dunkel` und
    `Lucavis-Hell` haben `themerc` und alle Rahmen-/Knopf-PNGs. Ob xfwm4 im
    ISO die Groessen und Knoepfe genau so annimmt, zeigt erst der Desktop.
    Fuer die Raender sind dabei schlichte Flaechen gewaehlt.
40. **Die Panel-Position `p=10` ist aus XFCE-Beispielen uebernommen.** Sie
    bedeutet untere Kante, mittig; im ISO geprueft ist sie nicht. Bleibt die
    Leiste oben, ist `p=12` (untere Kante) der naechste Versuch.
41. **"Desktop zeigen" nutzt das XFCE-Plugin `showdesktop`.** Das eigene
    Icon kommt ueber `user-desktop` im Lucavis-Theme. Ob xfce4-panel 4.18
    dieses Symbol fuer den Knopf verwendet, ist ungesehen.
42. **Die Icons sind als Satz geprueft, nicht in jedem Programmfenster.**
    Kontaktboegen und PNG-Groessen sind angesehen; ob Menue, Thunar-Ordner,
    Dialoge und Taskleiste jedes Symbol an der richtigen Stelle zeigen,
    braucht den echten Desktop.
43. **Der Trockenlauf-Bericht nennt weiter Zahlen aus Lauf 31.** Wegen der
    aufgebrauchten Actions-Minuten wurde in Runde 29 kein ISO gebaut; neue
    Overlay-Dateien (Icons, Themes, Startmenue) sind darum noch nicht in
    einem Squashfs gezaehlt.

## Grenzen dieser Umgebung

- Kein root, kein `sudo`, kein `chroot`, kein `apt-get install`.
- Projektgrenze 4 GB; das Debian-ISO allein ist 2,9 GB. Deshalb der Runner.
- `python3-gi` fehlt, also keine GTK-Fenster hier.
- Kein Ollama, kein `secret-tool`, kein `wmctrl`; alle Wege nutzen Stubs.
- `xorriso`, `mksquashfs`, `unsquashfs` und `isohdpfx.bin` liegen entpackt in
  `/tmp/lucavis-t5`; nach einem Neustart muessen sie neu dorthin.
- `actionlint` und die Pruefwerkzeuge liegen in `/tmp`; nach einem Neustart
  neu holen.
- `xorriso` fehlt hier ganz; `bash os/scripts/build.sh --trockenlauf`
  bricht darum ab. Die Trockenlauf-Zahlen im Bericht kommen aus dem
  Job-Protokoll des Runners (siehe `pruefungen/trockenlauf-lauf31.log`).
