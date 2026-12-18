# Pruefungen

Die echte ISO baut der GitHub-Workflow, nicht diese Umgebung. Das Ergebnis
liegt dort als Artefakt; die Anleitung steht in [../ISO-BAUEN.md](../ISO-BAUEN.md).
Hier liegen die Beweise der Trockenlaeufe und der App-Laeufe.: echte Laeufe

Hier liegen die Ausgaben der Pruefungen, die ohne root und ohne das
3-GB-Debian-ISO laufen.

## `trockenlauf.log`

    bash os/scripts/build.sh --trockenlauf

Der Trockenlauf baut einen kleinen Baum, der das Debian-ISO nachbildet
(`live/`, `isolinux/`, `boot/grub/`, `EFI/boot/`, `casper/` mit
Platzhaltern), kopiert das Overlay hinein, baut das Squashfs und beide ISOs.
Er braucht `xorriso` und `mksquashfs`, aber kein root.

Im Log vom 9. Dezember 2026 (Pakete aus Ubuntu noble in `/tmp` entpackt, weil
hier kein `sudo` erlaubt ist; `isohdpfx.bin` ueber `LUCAVIS_ISOHDPFX`):

- Squashfs: 102.400 Bytes
- Overlay im Squashfs: 57 Dateien unter `/usr/local/lib/lucavis`
- BIOS-ISO: 3.145.728 Bytes, SHA-256
  `b50e5261e666529c7e3e7f698b02a45d0b7a38c0da423850c701c3e547d2c004`
- UEFI-ISO: 2.617.344 Bytes, SHA-256
  `cbd90bceaeae26731f6af4fd39980c2b282ca821bc1753085e5d68045475b7bb`
- `xorriso` meldet `Writing ... completed successfully.` fuer BIOS und UEFI
- beide Volumes: `LUCAVIS10` und `LUCAVISUEFI`
- Hybrid: `Copying to System Area: 432 bytes from file .../isohdpfx.bin`,
  `System area summary: MBR cyl-align-on GPT`, `GPT partname local: ISOHybrid`,
  und `file` sagt `ISO 9660 CD-ROM filesystem data (DOS/MBR boot sector)`

Die Platzhalter sind **keine** Boot-Dateien. Das entstandene ISO bootet nicht.
Geprueft ist der Ablauf: XORRISO-Aufrufe, Dateilayout, Overlay, Hybrid-MBR,
Pruefsummen.

## `BERICHT.md` und `BERICHT.html`

    bash os/scripts/bericht.sh

Der Bericht auf einer Seite. Er liest `model.py` (Version, Runde), startet
`pruefen.sh` und den Trockenlauf frisch, fragt jede App nach ihrer `--help` und
liest die Logs in diesem Ordner. Er schreibt keine Zahl, die nicht in einer
dieser Quellen steht. Die zwei Dateien `pruefen-bericht.log` und
`bericht-trockenlauf.log` sind die Belege des letzten Laufs.

`BERICHT.md` ist fuer GitHub, `BERICHT.html` eine dunkle Seite ohne Skripte,
ohne Web-Schriften und ohne fremde Quellen, mit Inhaltsverzeichnis und fuer
schmale Bildschirme gebaut. Ist `pruefen.sh` rot, schreibt der Bericht
"Pruefungen rot", nennt keine Testzahl und endet mit Exit 1.

## `boot-pruefen.log`

    bash os/scripts/boot-pruefen.sh --log <beispiel.log> --dauer 140

Vier Beispiel-Logs durch die Prueflogik, am 9. Dezember 2026: sauberer Start
(Exit 0), Kernel-Panic (Exit 1, Zeile 3), haengender Start ohne
Anmeldebildschirm (Exit 1), `Failed to start` (Exit 1). Dazu die JSON-Ausgabe.
Die Logs selbst liegen nicht im Projekt, der Test baut sie in
`tests/test_boot_pruefen.py` neu.

## `boot-test.log`

    STUB_MODUS=gut bash os/scripts/boot-test.sh --variante bios \
        --iso os/build-trockenlauf/lucavisos-1.0-bios.iso --ordner /tmp/bootout

Laeufe mit **Stub-QEMU**: `qemu-system-x86_64` war ein Skript, das ein
Protokoll schreibt und wartet. Alles andere ist echt: das Umbauen der
testkopie mit `xorriso` (inklusive `console=ttyS0,115200`), die Warteschleife,
der Screenshot-Aufruf, die Bewertung, die Ergebniszeile.

Drei Faelle: sauber (Exit 0), Kernel-Panic (Exit 1), Haenger mit 12-Sekunden-
Grenze (Exit 1, `Zeitgrenze: ueberschritten`). Die Testkopie traegt danach
`console=ttyS0,115200`. **Ein echter QEMU-Boot lief hier nicht** – QEMU fehlt in
dieser Umgebung. Den gibt es erst im GitHub-Lauf.

## `trockenlauf-ohne-mbr.log`

Derselbe Lauf mit einem Download, der scheitert
(`LUCAVIS_ISOLINUX_DEB_URL=http://127.0.0.1:9/kein.deb`,
`LUCAVIS_BUILD_DIR=/tmp/lucavis-ohne-mbr`). Zeigt den Weg ohne
`isohdpfx.bin`: zwei `WARNUNG`-Zeilen, dann baut das ISO normal weiter, `file`
findet keinen MBR (`ISO 9660 CD-ROM filesystem data 'LUCAVIS10' (bootable)`),
Exit 0.

## `aktualisierung.log`

    lucavis-aktualisieren --pruefen
    lucavis-aktualisieren --installieren
    lucavis-aktualisieren --installieren --bestaetigen

`apt-get` war dabei ein Stub in `/tmp/fakeapt` (die Ausgabe von
`apt-get -s upgrade` nachgebildet); der Code, der sie liest, ist der echte.
Ohne `--bestaetigen` passiert nichts (Exit 2). Mit `--bestaetigen` endet der
Versuch in dieser Umgebung bei `sudo: The "no new privileges" flag is set`
(Exit 1). Der Stand hat danach zwei Laeufe (pruefen, installieren).

Ein Lauf ohne Stub, mit echtem `apt-get -s upgrade`, ergab `System ist
aktuell.` (Exit 0, 0 Pakete).

## `zettel.log`

    lucavis-zettel --neu      (drei Mal)
    lucavis-zettel --text     (nach dem Neuladen aus der Datei)

Zeigt drei Zettel, den Text `Einkauf: Milch, Brot / Rueckruf Meier`, Position
`640,90`, Groesse `300x260`, Farbe `rosa`, angeheftet. Dazu das Tastenkuerzel
`/commands/custom/<Primary><Alt>1` → `lucavis-zettel --zeigen z1` und den
Autostart-Eintrag mit `Exec=lucavis-zettel --autostart`.

## `fokus.log`

    lucavis-fokus --kurz          (Profil Arbeitsplatz)
    lucavis-fokus --status
    lucavis-fokus --aus
    lucavis-fokus --statistik

`xfconf-query` und `pactl` waren Stubs in `/tmp/fokusbin`; sie merken sich die
Werte in `/tmp/fokusstate`. Der Code, der sie aufruft, ist der echte.

Der Lauf zeigt: Start setzt `do-not-disturb=true`, `saver/enabled=false`,
`lock/enabled=false`, `autohide-behavior=2`, Ton stumm. `--aus` setzt genau die
alten Werte zurueck (`false`, `true`, `true`, `0`, Ton frei) und schreibt eine
Minute in die Statistik. Der Ablauf einer 25-Minuten-Sitzung ist mit
vorgestellter Uhr gerechnet (25 Minuten, Grund `ablauf`); gewartet wurde nicht.
Ein zweiter Lauf zeigt die Frage nach dem Wiederherstellen nach einem Abbruch
und den gesperrten Schalter im Feierabend (Exit 1). Ohne GTK endet das Fenster
mit Exit 2 und einem Hinweis.

## `klangraum.log`

    lucavis-klangraum --preset regen-stadt
    lucavis-klangraum --pegel kamin=40 --pegel nacht=20 --mix-speichern
    lucavis-klangraum --timer 15
    lucavis-klangraum --status --json

Zeigt die Presets, den eigenen Mix, den Timer und den Stand als JSON. Dazu ein
geschriebenes WAV: 3 Sekunden Regen und Zug, 132.344 Bytes, erzeugt in 65 ms,
`file` sagt `RIFF ... WAVE audio, Microsoft PCM, 16 bit, mono 22050 Hz`.
Das Ausblenden ist gerechnet: bei 20 s Rest Faktor 1.0, bei 10 s 0.5, bei 0 s
0.0. `paplay` und `aplay` fehlen hier; gehoert wurde nichts.

## `eve.log`

    lucavis-eve --version
    lucavis-eve --status
    lucavis-eve --endpoint http://127.0.0.1:11999 --modell llama3.1:8b
    lucavis-eve --key-setzen
    lucavis-eve --kurzbefehl-setzen
    lucavis-suche --text "Was ist Fokus?"

Der Endpoint war ein echter HTTP-Server als Fake (`/tmp/evestub/fake-eve`,
Ollama-Form, Port 11999); `xfconf-query` und `secret-tool` waren Stubs. Der
Code, der sie aufruft, ist der echte.

Der Lauf zeigt: ohne Modell klare Meldung und `ollama serve`-Hinweis; am Fake
`ist bereit`; Frage und Fluss liefern `EVE ist da. Frage: …`; der Key landet im
Schluesselbund und 0-mal in `eve.conf`; das Kuerzel steht als
`lucavis-eve --toggle`; die Suche zeigt `[EVE] EVE fragen` als ersten Treffer;
Feierabend gibt Exit 1, ohne GTK Exit 2.

## `bilderrahmen.log`

    lucavis-bilderrahmen --version
    lucavis-bilderrahmen --status
    lucavis-bilderrahmen --ordner /tmp/rahmen-bilder
    lucavis-bilderrahmen --ruhe 10 --uhr aus
    lucavis-bilderrahmen --json
    lucavis-bilderrahmen --start

Die Bilder lagen in `/tmp/rahmen-bilder`: drei echte PNG, ein JPEG-Kopf, eine
kaputte Datei mit `.png` und eine Textdatei. `wmctrl` und `xprop` waren Stubs.

Der Lauf zeigt: ohne Ordner kommt ein ruhiger Hinweis, mit Ordner 4 Bilder und
„1 Datei … uebersprungen“. Die Auswahl wiederholt kein Bild direkt. Die
Ruhezeit kippt genau bei 300 Sekunden. Fokus und Vollbild sperren den Start,
Klangraum nicht. Der Warte-Lauf startet nur ohne Sperre. Arbeitsplatz und
Fokus geben Exit 1, ohne GTK Exit 2.

## `ablage.log`

    lucavis-ablage --version
    lucavis-ablage --liste
    lucavis-ablage --json
    lucavis-ablage --kurzbefehl-setzen
    lucavis-ablage --hinzufuegen PFAD
    lucavis-ablage --eve "Was ist das?"
    lucavis-ablage --leeren

Die Dateien lagen in `/tmp/ablage-dateien`, das Konto in `/tmp/ablage-home`,
das Profil in `LUCAVIS_PROFIL`. `xfconf-query`, `xdg-open` und `thunar` waren
Stubs; der Code, der sie aufruft, ist der echte.

Der Lauf zeigt: Text, Datei und Bild werden aufgenommen, das Doppel und die
fehlende Quelle klar gemeldet. Die Vorschau nennt Inhalt, Pfad oder
„Quelle fehlt“. Ein 21. Eintrag wird abgelehnt. Eine Datei mit 101 MB wird
`art=verweis` ohne Inhalt. Oeffnen und Zeigen rufen die Stubs mit den
richtigen Pfaden. `Ctrl+Alt+D` landet als `xfconf`-Eintrag. Mit gehaltener
Sperre zeigen `--liste` und `--json` den Stand; `--hinzufuegen`, `--eve` und
`--leeren` schreiben JSON-Auftraege. Nach dem Schliessen ist die Sperre frei
und `--liste` leer. Im Feierabend Exit 1, ohne GTK Exit 2.

## `sitzung.log`

    lucavis-sitzung --merken --profil arbeit
    lucavis-sitzung --liste
    lucavis-sitzung --wiederherstellen --automatisch
    lucavis-sitzung --json
    lucavis-sitzung --max 3
    lucavis-sitzung --vergessen

`wmctrl` und die Programme waren Stubs in `/tmp/sitzbin`; sie schreiben nach
`/tmp/sitzstate`. Der Code, der sie aufruft, ist der echte.

Der Lauf zeigt: drei Fenster gemerkt (ein Doppel, das Panel und eine unbekannte
Klasse fallen weg), Wiederherstellung in der Reihenfolge `firefox-esr`,
`thunar`, `lucavis-eve`, danach nichts mehr automatisch. Nach `offen: false`
(Absturz) bietet das JSON „nach einem Absturz“ an, und von Hand kommen die
drei Fenster. Im Feierabend fehlt EVE (`nicht im Profil`). Elf Fenster ergeben
zehn plus Grenzhinweis; `--max 3` kuertzt die Listen. Ohne GTK Exit 2.

## `browser-tausch.log` und `browser-tausch-ar.log`

    bash os/scripts/browser-tausch-pruefen.sh

Baut ein Testpaket `Lucavis-0.0.1-test-amd64.deb`, laesst
`neutralen-browser-ersetzen.sh --root` gegen ein Ersatz-Wurzelverzeichnis
laufen und prueft Menueeintrag, Programm, die drei Link-Typen und die
Abbruche. Das erste Log entsteht mit `dpkg-deb`, das zweite mit
`LUCAVIS_ERZWINGE_AR=1` (Paket aus `ar` und `tar` von Hand).

In beiden Laeufen: alle Kontrollen `[ok]`, das echte System bleibt unberuehrt.

## Nochmal laufen lassen

    bash os/scripts/build.sh --trockenlauf
    bash os/scripts/browser-tausch-pruefen.sh

Auf einem Debian- oder Ubuntu-Rechner fehlen nur die Werkzeuge:

    sudo apt-get install -y xorriso squashfs-tools isolinux

`isolinux` liefert `isohdpfx.bin`; `build.sh` holt es sonst selbst aus dem
Debian-Archiv und entpackt es nach `build/`.
