# Das echte LucavisOS-ISO bauen

Hier steht, wie das ISO wirklich entsteht: auf einem GitHub-Runner, nicht in
der Cloud-Umgebung. Dort ist das Datei-Limit zu klein fuer `unsquashfs`.

## Was der Lauf tut

1. Holt `debian-live-12.11.0-amd64-xfce.iso` aus dem Debian-Archiv.
2. Prueft die SHA-256:
   `ed3644332d10d8804d58f64e9fd9471bdfa71f60f2c2704f5c9d70531b070f69`.
   Stimmt sie nicht, bricht der Lauf ab.
3. Laesst `bash os/scripts/pruefen.sh` laufen. Nur bei Exit 0 geht es weiter.
4. Baut mit `sudo bash os/scripts/build.sh`: Overlay einbauen, Squashfs,
   BIOS-ISO mit Hybrid-MBR, UEFI-ISO, Pruefsummen.
5. Prueft die ISOs mit `file` (Kennstring `LUCAVIS`), zeigt Groesse und
   SHA-256 und schreibt eine Zusammenfassung in die Job-Zusammenfassung.
6. **Startet das fertige ISO in QEMU**, einmal als BIOS, einmal als UEFI:
   ohne Grafik am Host, mit serieller Konsole in einer Datei und einem
   Screenshot ueber den QEMU-Monitor. Regeln weiter unten.
7. Legt `lucavisos-1.0-amd64.iso` und die Pruefsumme als Artefakt ab,
   14 Tage lang, dazu Bilder und Protokolle des Boot-Tests, 7 Tage.
   Kein Release, kein Tag-Push.

Die Datei heisst `lucavisos-<version>-amd64.iso`; `<version>` kommt aus
`LUCAVIS_VERSION` in `model.py` und ist `1.0`. Die Rundennummer (22) ist keine
LucavisOS-Version.

## Wie du den Lauf startest

1. Das Projekt muss auf GitHub liegen (Repository `LuciusLucarnus/Luvacis-OS-und-Browser-`).
2. Im Browser: **Actions** → **Lucavis ISO bauen** → **Run workflow**.
3. Branch waehlen, **Run workflow** druecken. Dauer: etwa 50 bis 80 Minuten
   (davon bis zu 35 Minuten Boot-Test, ohne KVM).
4. Der Lauf startet auch bei einem Push auf den Branch
   `main`. Kein Cron.

## Was er herunterlaedt

Am Ende des Laufs, unten auf der Laufseite, unter **Artifacts**:

| Datei | Zweck |
| --- | --- |
| `lucavisos-1.0-amd64.iso` | das fertige ISO, BIOS und UEFI, USB-faehig |
| `lucavisos-1.0-amd64.iso.sha256` | die Pruefsumme dazu |
| `lucavisos-1.0-boot` | `bios.png`, `uefi.png`, `bios.log`, `uefi.log` vom Boot-Test |

Die Pruefsumme nach dem Download vergleichen:

    sha256sum lucavisos-1.0-amd64.iso

Der Wert muss in der `.sha256`-Datei stehen.

## Der Boot-Test in QEMU

Der Lauf baut das ISO und startet es danach selbst, zweimal: als **BIOS** und
als **UEFI**. So zeigt sich zum ersten Mal, ob Lucavis wirklich hochkommt.

### Was der Test prueft

- **Kernel zuerst:** kommt innerhalb von 300 Sekunden keine Zeile mit
  Kernel-Beweis, bricht der Test ab. Dann wartet er nicht stumpf die ganze
  Zeit ab. Als Beweis zaehlen `Linux version`, `Booting Linux`,
  `Run /sbin/init`, `systemd[1]`, `Reached target`, `login:` und
  `Welcome to Debian`: Debian bootet mit `quiet splash`, dann fehlt die
  Kernel-Zeile selbst.
- **Journal auf der Konsole:** die Testkopie haengt `systemd.journald.forward_to_console=1`
  an die Kernel-Zeile. Damit stehen die Meldungen von `lightdm`, `Xorg` und der
  Sitzung auf `ttyS0`. Ohne das sieht man nur, dass lightdm startet, aber nicht
  warum X haengt.
- **Sitzung, nicht nur der Start von lightdm:** `Starting lightdm.service` ist
  kein Anmeldebildschirm. Der Test wartet auf die Marke `LUCAVIS-SITZUNG-OK`,
  die `/usr/local/bin/lucavis-sitzung-marke` aus dem XFCE-Autostart schreibt,
  sobald die Sitzung laeuft. Sie geht per `logger` in das Journal und von dort
  auf die serielle Konsole: `/dev/ttyS0` gehoert `root:tty` mit Modus 0620,
  der Live-Nutzer kann dort nicht schreiben.
- **Desktop-Beweis aus X selbst:** das Sitzungsskript fragt `xdpyinfo`,
  `xwininfo` und `xprop`. Es schreibt `LUCAVIS-DESKTOP aufloesung=... wm=...
  fenster=...` in das Journal. Diese Zeile zeigt, dass X antwortet, ein
  Fenstermanager laeuft und Fenster offen sind.
- **Bild:** drei Bilder werden gemessen (Farben und Anteil heller Pixel):
  `<variante>-gast.png` (die Sitzung selbst), `<variante>.png` (QEMU am Ende)
  und `<variante>-sitzung.png` (QEMU kurz nach der Marke). Das Bild mit den
  meisten Farben zaehlt. Weniger als 16 Farben oder fast alles schwarz heisst:
  auf dem Bild ist kein Desktop zu sehen. In den Laeufen 10 bis 12 blieb der
  QEMU-Screenshot schwarz, obwohl die Sitzung lief: die Aufnahme von QEMU ohne
  Bildschirm zeigt die Flaeche nicht. Darum schreibt die Sitzung jetzt ihr
  eigenes Bild (siehe unten). Bleiben alle drei schwarz, steht das als Warnung
  im Bericht, und der Desktop ist nur durch die Log-Zeile belegt.
- **Bild aus der Sitzung:** `lucavis-sitzung-marke` liest das Wurzelfenster mit
  Gdk und schreibt `~/lucavis-desktop.png`. Der Test haengt eine 16-MB-FAT-Platte
  als `/dev/vda` an; die Sitzung haengt sie mit `sudo -n` ein und kopiert das
  Bild als `desktop.png` hinueber. Der Runner holt es mit `mcopy` ab. Scheitert
  ein Schritt, steht der Grund als `LUCAVIS-BILD ...` im Journal.
- **Panik:** im Log steht `Kernel panic` oder `attempted to kill init`.
- **Zeit:** 1800 Sekunden bis zur Sitzung, danach bis zu 600 Sekunden fuer
  die Panel-Zeile. QEMU laeuft ohne KVM, also langsam: in Lauf 8 brauchte
  `xfce4-panel` 627 Sekunden nach dem Sitzungsstart. 900 Sekunden waren zu
  knapp, darum 1800. QEMU laeuft mit `thread=multi` und 4 Kernen, damit die
  Sitzung schneller fertig wird.

Es gibt drei Urteile, und jedes nennt einen Grund:

| Urteil | Bedingung | Exit | Lauf |
| --- | --- | --- | --- |
| bestanden | Kernel, Anmeldebildschirm und Sitzung da, Bild zeigt Desktop, kein Fehler | 0 | gruen |
| Warnung | Sitzung fehlt oder Bild ohne Desktop; oder Zeitgrenze erreicht; oder Fehlerzeile | 3 | gruen, mit Warnung |
| unklar | kein Kernel-Beweis im Log (leer oder nur Firmware/GRUB) | 3 | gruen, mit Warnung |
| gescheitert | Kernel-Panic im Log | 1 | rot |

**Nur eine Kernel-Panic macht den Lauf rot.** Fehlt die Sitzung, nennt der
Grund die erste X-Fehlerzeile (`(EE)`) und die letzte lightdm-Zeile. Ein
fehlendes X heisst dann: der Kernel ist sauber hochgekommen, aber `lightdm`
oder die XFCE-Sitzung kommt nicht durch.
Ein Log ohne Kernel-Beweis heisst: das Protokoll endet vor dem Kernel, zum
Beispiel im Boot-Menue oder bei der Firmware. Das beweist keinen Fehler und
ist darum "unklar" (Warnung). Debian bootet mit `quiet splash`, und die
UEFI-Konfiguration gibt die serielle Konsole oft nicht mit; dann bleibt das
Log stumm, obwohl der Kernel laeuft. Der Screenshot zeigt in diesem Fall den
Plymouth-Startbildschirm. Du siehst das Ergebnis und entscheidest selbst.

Geprueft wird mit Argumenten: `-m 2048`, `-smp 2`, `-accel tcg`, ohne Grafik
am Host. Der Screenshot kommt ueber `screendump` am QEMU-Monitor: er zeigt, wo
der Start stehen blieb.

**Alle Beweise stehen im Job-Protokoll.** Fuer BIOS und UEFI gibt das Skript
die **letzten 80 Zeilen** der seriellen Konsole aus, dazu Urteil, Grund und die
Dauer. Das ZIP-Artefakt ist nicht noetig, um zu sehen, was passiert ist. Ist
die Konsole leer, steht auch das im Protokoll.

Damit die serielle Konsole ueberhaupt etwas schreibt, baut das Skript eine
**Testkopie** des ISO und haengt dort `console=ttyS0,115200` an die
Kernel-Zeile. Debian trennt Schluesselwort und Adresse mal mit Leerzeichen,
mal mit Tabulator; das Skript erkennt beides. Debian legt die Kernel-Zeilen
ausserdem nicht in `isolinux.cfg` ab: die Datei enthaelt nur `include`-Zeilen,
die Eintraege stehen in `live.cfg`. Darum packt der Test den ganzen Baum
`isolinux/` und `boot/grub/` aus und patcht jede `*.cfg`. Findet er nirgends
eine Kernel-Zeile, bricht er mit klarer Meldung ab, statt eine leere Konsole zu
starten. Das ausgelieferte `lucavisos-1.0-amd64.iso` bleibt unveraendert.

**UEFI hat sein eigenes GRUB.** Die UEFI-Firmware startet aus dem El-Torito-Bild
`boot/grub/efi.img`: eine kleine FAT-Partition mit eigenem `grub.cfg`. Der
Test patcht sie mit `mtools` (`mcopy`), schreibt sie per `xorriso -map`
zurueck und prueft danach in der fertigen Testkopie, ob `console=ttyS0` im
EFI-Bild steht. Fehlt `mtools` oder steht keine Kernel-Zeile im Bild, sagt der
Test das und UEFI bleibt ohne Log (Urteil dann "unklar").

    bash os/scripts/boot-test.sh --variante bios \
        --iso os/build/lucavisos-1.0-bios.iso --ordner os/boot

Die Bewertung allein, ohne QEMU, geht auch von Hand:

    bash os/scripts/boot-pruefen.sh --log os/boot/bios.log --dauer 142

### Was der Test nicht prueft

- **Keine echte Hardware.** QEMU ohne KVM ist langsam und ahmt einen Rechner
  nach. Treiber fuer echte Chips, USB-Sticks und Laptops bleiben ungeprueft.
- **Keine GPU.** Es gibt keinen Grafikbeschleuniger; ob Nouveau oder i915 auf
  echter Hardware laufen, sagt der Test nicht.
- **Kein Ton.** Es wird nichts gehoert und kein Audiogeraet geprueft.
- **Keine Netzverbindung** (`-net none`), kein WLAN, kein Drucksystem.
- **Kein echter Nutzer.** Der Test klickt nichts an. Er sieht, dass Autologin
  die Sitzung startet (Marke im Log) und dass das Bild einen Desktop zeigt.
  Ob Maus, Panel und Fenster bedienbar sind, sagt das nicht.

### Den Screenshot lesen

1. Artefakt `lucavisos-1.0-boot` herunterladen (7 Tage verfuegbar).
2. `bios-gast.png` bzw. `uefi-gast.png` oeffnen: das Bild kommt aus der
   Sitzung selbst. Danach `bios.png`/`uefi.png` (QEMU am Ende) und
   `bios-sitzung.png`/`uefi-sitzung.png` (kurz nach der Marke). Der Test nimmt
   das Bild mit mehr Farben fuer das Urteil.
3. **Anmeldebildschirm:** das Lucavis-Bild mit dem Namensfeld und dem Knopf
   zum Anmelden. Dann hat der Start geklappt.
4. **Schwarzer Bildschirm mit Text:** der Start blieb stehen. Die letzten
   Zeilen im passenden `.log` sagen, wo.
5. **Firmware-Menue (SeaBIOS oder UEFI-Shell):** das ISO wurde nicht als
   bootfaehig erkannt. Dann stimmt etwas mit dem Boot-Eintrag nicht.
6. Im Job oben steht die Tabelle: Variante, Ergebnis, Dauer, Grund,
   Screenshot-Name; darunter die letzten 80 Zeilen der seriellen Konsole.

## Auf einen USB-Stick schreiben

**Achtung: der Stick wird komplett geloescht.** Vorher pruefen, dass keine
wichtigen Dateien darauf sind, und den richtigen Geraetenamen nehmen.

    lsblk                      # Stick finden, z. B. /dev/sdb (nicht /dev/sda!)
    sudo dd if=lucavisos-1.0-amd64.iso of=/dev/sdX bs=4M status=progress conv=fsync

Danach den Rechner davon starten (Boot-Menue: F12, F11 oder Esc, je nach
Geraet). BIOS und UEFI gehen beide.

## Beim ersten Start pruefen

Die Anleitung im System: [ERSTER-START.md](ERSTER-START.md). Kurz:

- [ ] Der Anmeldebildschirm heisst Lucavis und zeigt das Lucavis-Hintergrundbild.
- [ ] Der Pruefbericht oeffnet sich und ist gruen (Punkt 2).
- [ ] Der Bilderrahmen zeigt Fotos aus `~/Bilder` (Punkt 10).
- [ ] Quest startet (Punkt 16).
- [ ] Das Profil wechselt (Punkt 15).

## Wenn der Lauf scheitert

| Bild | Bedeutung |
| --- | --- |
| „SHA-256 passt nicht“ | Die Basis-Datei ist alt oder kaputt. Lauf neu starten. |
| „Zu wenig Platz“ | Der Platzhalter-Schritt oben im Workflow hat nicht gereicht. |
| „unsquashfs ist gescheitert“ | Auf dem Runner sollte das Limit reichen. Sonst `ulimit -n` im Workflow erhoehen. |
| Pruefungen rot | Erst `bash os/scripts/pruefen.sh` lokal gruen machen. |
| Kein Artefakt | Der Lauf ist vor dem Upload gescheitert; Log des Schritts ansehen. |
| Boot-Test BIOS/UEFI rot | `os/boot/*.log` aus dem Artefakt ansehen. Steht dort `Kernel panic`, ist der Kernel oder das Squashfs das Problem. Fehlt der Anmeldebildschirm, startet `lightdm` nicht. |
| Screenshot schwarz, Log leer | Die serielle Konsole kam nicht durch. Pruefen, ob die Testkopie `console=ttyS0,115200` traegt. |

Der Workflow baut nicht bei jedem Push auf andere Branches und nie nach Zeitplan.
