# Lucavis 1.0 – das Bau-Set

Dieser Ordner baut **Lucavis 1.0 (Lucavis)**: ein Debian-Live 12.11.0 mit XFCE,
eigenem Namen, eigenem Anmeldebildschirm, eigenem Theme, Live-Nutzer `lucavis`,
Lucavis-Programmen, einem Pruefbericht fuer das laufende System, einer
Medien-Ecke fuer lokale Musik und Videos, einem Tagesplan fuer den
Arbeitsplatz, einer Suche fuer die Tastatur (Strg+Leertaste), einer bedienbaren
Aktualisierung, Notizzetteln und Quest – als installiertes Paket oder als
Web-App.

Das ISO selbst entsteht **nicht** in dieser Cloud-Umgebung: `unsquashfs`
braucht mehr offene Dateien, als hier erlaubt sind (rund 1000). Darum ist hier
alles vorbereitet, was den Bau auf einem Rechner oder in GitHub Actions zu
**einem** Befehl macht. Der Ablauf selbst ist hier mit einem kleinen Testbaum
angelaufen: siehe [Der Trockenlauf](#der-trockenlauf) und
[pruefungen/](pruefungen/README.md).

Die Anleitung fuer den ersten Start nach dem Booten steht in
[ERSTER-START.md](ERSTER-START.md).

## Wo steht Lucavis gerade?

Der Bericht sagt es auf einer Seite: Version, Testzahlen aus einem frischen
Lauf, Trockenlauf mit Groessen und Pruefsummen, jede App mit einem Befehl zum
Selbstpruefen und eine Liste, was noch nie auf echter Hardware lief.

- [pruefungen/BERICHT.md](pruefungen/BERICHT.md) – fuer GitHub
- [pruefungen/BERICHT.html](pruefungen/BERICHT.html) – eine dunkle Seite mit
  Inhaltsverzeichnis, auch auf dem Handy lesbar

Neu erzeugen: `bash os/scripts/bericht.sh`. Ist eine Pruefung rot, sagt der
Bericht das klar und nennt keine Zahlen.

## Der eine Befehl

Auf einem Debian- oder Ubuntu-Rechner mit etwa 15 GB freiem Platz:

    bash os/scripts/build.sh

Fehlende Werkzeuge meldet das Skript mit dem passenden `apt-get install`.
Optional vorher einmal:

    sudo apt-get update
    sudo apt-get install -y xorriso squashfs-tools curl isolinux syslinux-common

Mit `sudo` baut das Skript zusaetzlich die Initramfs neu **und** installiert
Quest als natives Paket im entpackten System. Ohne `sudo` laeuft der Bau
trotzdem durch: das Quest-Paket landet dann im ISO, und ein Skript installiert
es spaeter. Jeder ausgelassene Schritt wird gemeldet.

In GitHub Actions laeuft derselbe Bau ohne Rechner:
`.github/workflows/lucavis-iso.yml` (Reiter *Actions*, Workflow *Lucavis ISO*,
Knopf *Run workflow*). Das ISO liegt danach als Artefakt `lucavisos-1.0-amd64.iso` bereit.
Auch dort gibt es kein chroot, also bleibt der Initramfs-Schritt aus.
Der Workflow startet das fertige ISO anschliessend in QEMU (BIOS und UEFI),
macht je einen Screenshot und prueft das serielle Log: Kernel, Anmeldebildschirm,
keine Panik, hoechstens 5 Minuten. Einzelheiten: [ISO-BAUEN.md](ISO-BAUEN.md).

Das Debian-ISO 12.11.0 kommt aus dem Debian-Archiv
(`cdimage.debian.org/cdimage/archive/12.11.0-live/...`). Unter `current-live`
liegt inzwischen Debian 13. Die Pruefsumme stammt aus der `SHA256SUMS` des
Archivordners und wurde gegengeprueft.

## Der Trockenlauf

    bash os/scripts/build.sh --trockenlauf

Der Trockenlauf baut **kein** Debian-ISO. Er baut einen kleinen Baum, der das
ISO nachbildet — `live/`, `isolinux/`, `boot/grub/`, `EFI/boot/`, `casper/` mit
Platzhaltern — und laesst dann dieselben Schritte laufen wie der echte Bau:

1. Testbaum anlegen (9 Platzhalter) und `check_rootfs` pruefen,
2. Overlay hineinkopieren,
3. Quest-Paket-Stage und der chroot-Schritt (ohne root: nur Meldungen),
4. Plymouth-Theme setzen, Boot-Menue umbenennen,
5. `mksquashfs` (xz),
6. `xorriso` fuer BIOS und UEFI, beide mit Ausgabe im Protokoll,
7. Groesse und SHA-256 beider ISOs ausgeben,
8. den Squashfs-Inhalt pruefen (Overlay-Dateien zaehlen).

Ergebnis in `os/build-trockenlauf/`. Der Lauf braucht `xorriso` und
`mksquashfs`, aber kein Netz, kein root und kein Debian-ISO. Das Log des
letzten Laufs liegt in [pruefungen/trockenlauf.log](pruefungen/trockenlauf.log).

**Grenze:** Die Platzhalter sind keine Boot-Dateien. Das ISO aus dem
Trockenlauf bootet nicht. Geprueft ist der Ablauf, nicht das Booten.

## Das Ergebnis

In `os/build/`:

| Datei | Inhalt |
| --- | --- |
| `lucavisos-1.0-bios.iso` | bootet als BIOS/CSM, auch per `dd` auf USB |
| `lucavisos-1.0-uefi.iso` | bootet per UEFI |
| `SHA256SUMS` | Pruefsummen beider ISOs |
| `quest/Quest-*.deb` | das geladene Quest-Paket (nur auf dem Baurechner) |
| `isohdpfx.bin` | 432 Bytes, macht das BIOS-ISO USB-faehig |

Das Skript gibt am Ende Pfad, Groesse und SHA-256 jedes ISO aus.

## USB-Stick: das BIOS-ISO als Hybrid

`lucavisos-1.0-bios.iso` bekommt beim Bau einen MBR und eine GPT:

    xorriso -as mkisofs ... -isohybrid-mbr build/isohdpfx.bin \
        -isohybrid-gpt-basdat ...

Damit startet dieselbe Datei von CD/DVD **und** per `dd` von einem USB-Stick
(BIOS/CSM). `isohybrid-gpt-basdat` legt zusaetzlich eine GPT an, damit auch
Rechner mit reinem UEFI den Stick als Datentraeger sehen.

`isohdpfx.bin` steckt **nicht** in `syslinux-common`, sondern im Debian-Paket
`isolinux` unter `usr/lib/ISOLINUX/isohdpfx.bin` (432 Bytes, SHA-256
`7b43a4dd2061e95da55af51d57a2385c257d64444ee2a62264bcf634a1d0945b`). Fehlt die
Datei, holt `build.sh` das Paket selbst aus dem Debian-Archiv und entpackt es
mit `dpkg-deb -x` nach `build/` — ohne root:

    https://deb.debian.org/debian/pool/main/s/syslinux/isolinux_6.04~git20190206.bf6db5b4+dfsg1-3_all.deb

Eigene Datei statt Download: `LUCAVIS_ISOHDPFX=/pfad/isohdpfx.bin`. Anderer
Spiegel: `LUCAVIS_ISOLINUX_DEB_URL=...`. Geht beides nicht (kein Netz, kein
`dpkg-deb`), sagt das Skript es klar und baut das ISO **ohne** Hybrid weiter —
dan startet es nur von CD/DVD, nicht vom Stick.

Der Trockenlauf zeigt beides: den Hybrid (`xorriso -report_el_torito`,
`-report_system_area`, `file`) und den Weg ohne Datei
([pruefungen/trockenlauf-ohne-mbr.log](pruefungen/trockenlauf-ohne-mbr.log)).

Arbeitsdateien: `build/iso/` (entpacktes ISO), `build/rootfs/` (wird nach dem
Squashfs geloescht, `LUCAVIS_KEEP_ROOTFS=1` behaelt es), `build/quest/`
(Paket-Cache). Anderer Ausgabeordner:
`LUCAVIS_BUILD_DIR=/pfad bash os/scripts/build.sh`.

## Quest: was wann passiert

Quelle: `https://quest.app/de/download/`, Stand 9. Dezember 2026.

1. **Laden.** `build.sh` fragt die offizielle Api-Adresse
   `https://quest.app/api/download?platform=linux&format=deb&lang=de` und folgt
   der Weiterleitung. Ergebnis hier geprueft:
   `Quest-0.8.11-linux-amd64.deb`, 110.212.528 Bytes.
2. **Pruefen.** Die SHA-256 wird gegen die Liste auf
   `https://packages.quest.app/linux/` gehalten. Geprueft:
   `a604835708f532cdb0c5df6c473afcd2ab3fba25fcedc9c7c915a62744f7ffad`.
   Keine Pruefsumme oder eine andere Summe: das Paket wird **nicht** eingebaut,
   der Bau bricht bei einer falschen Summe ab.
3. **Mit root:** `dpkg -i` im chroot, danach ist Quest ein natives Paket
   (`/opt/Quest/quest`, Aufruf `/usr/bin/quest`). Fehlende Abhaengigkeiten
   holt `apt-get -f install` im chroot. Die Paketdatei wird danach aus dem ISO
   entfernt, um Platz zu sparen.
4. **Ohne root:** das Paket liegt im ISO unter
   `/usr/local/share/lucavis/pakete/`. Im Startmenue steht der Eintrag
   „Quest installieren“; er startet
   `sudo bash /usr/local/share/lucavis/pakete/quest-installieren.sh` in einem
   Terminal und fragt dort nach dem Passwort.
5. **Repo fuer Updates:** `build.sh` legt `/etc/apt/sources.list.d/quest.sources`
   und den Schluessel `/etc/apt/keyrings/quest.asc` ins System, wenn der
   Fingerprint `608169BD011970FB902E2DEC0593D4AF3D1AC96E` stimmt. Das geht
   ohne root, weil nur Dateien geschrieben werden. `apt-get update` braucht
   root und passiert im chroot oder im Installations-Skript.
6. **Start-Eintrag:** `lucavis-quest` startet das installierte Paket, wenn es da
   ist. Sonst oeffnet es die Web-App `https://web.quest.app/?lang=de` im
   eigenen Browserfenster. Der Eintrag des Pakets
   (`me.steenfatt.quest.desktop`) wird ausgeblendet, damit Quest nur einmal im
   Menue steht.

## Das Profil: Arbeitsplatz / Feierabend

Ein Klick im Panel (`Profil wechseln`) oder in den Lucavis-Einstellungen:

| Profil | Was passiert |
| --- | --- |
| Arbeitsplatz | Benachrichtigungen stumm (`xfce4-notifyd`, Nicht stoeren an), Quest und Ruhe-Ecke aus dem Menue, Licht 100 %, Tagesplan sichtbar |
| Feierabend | Benachrichtigungen frei, Quest und Ruhe-Ecke wieder da, Licht 80 %, Ruhe-Ecke startet, Tagesplan ausgeblendet |

Das Profil steht in `~/.config/lucavis/profil.json` und wird nach jeder
Anmeldung angewendet (`lucavis-profil --anwenden`). Auf der Konsole:
`lucavis-profil --toggle`, `lucavis-profil --set arbeit`, `lucavis-profil --status`.

## Der Pruefbericht

`lucavis-pruefbericht` prueft das **laufende** System und zeigt je Punkt gruen,
gelb oder rot mit einem Satz Erklaerung:

| Punkt | Gruen, wenn | Gelb, wenn | Rot, wenn |
| --- | --- | --- | --- |
| Benutzer | `lucavis` oder ein anderer normaler Nutzer | root | kein Nutzer erkennbar |
| Autologin | `autologin-user=lucavis` | anderer Nutzer, oder Datei ohne Autologin | keine Anmelde-Konfiguration |
| Theme | `Lucavis-Dunkel`/`-Hell` in der GTK-Datei | anderes Theme | GTK-Datei fehlt |
| Plymouth | `Theme=lucavis` und die Theme-Datei | anderes oder kein Theme | `plymouthd.conf` fehlt |
| Ruhe-Ecke | Befehl und `ruhe.py` da | nur eins von beiden | beides fehlt |
| Einstellungen | Befehl und `einstellungen.py` da | nur eins von beiden | beides fehlt |
| Profil-Datei | gueltiges JSON mit `arbeit` oder `feierabend` | Datei fehlt | Datei kaputt oder Profil unbekannt |
| Quest | Paket installiert | Web-App, Paket fehlt | Quest aus oder Adresse ungueltig |
| Standardbrowser | alle drei Link-Typen zeigen auf den Browser | einige oder ein anderer | keiner gesetzt |
| Lucavis-Version | `Lucavis 1.0` steht in der Versionsdatei | andere Version | Datei fehlt |
| Freier Speicher | ab 5 GiB | 1 bis 5 GiB | unter 1 GiB oder nicht messbar |

Mit `--text`, `--json` oder dem Knopf „Bericht speichern“ steht der Bericht als
Text und als JSON in `~/.local/state/lucavis/pruefbericht.json`. Im Fenster gibt es „Neu pruefen“ und
„Bericht speichern“. Der Schalter „Beim Anmelden pruefen“ schaltet den
Autostart-Eintrag; der schreibt den Bericht **einmal** beim ersten Anmelden.
Ohne Bildschirm: `lucavis-pruefbericht --text`, `--json` oder `--speichern`.

## Die Lucavis-Suche

**Strg+Leertaste** oeffnet die Suche ueber allem. Sie steht auch im Startmenue
und in der Leiste. Ein Feld, darunter die Treffer in Gruppen: Programme,
Einstellungen, Aufgaben aus dem Tagesplan, Dateien im Benutzerordner,
Aktionen.

| Taste | Wirkung |
| --- | --- |
| tippen | filtert sofort, der erste Treffer ist vorausgewaehlt |
| Pfeil runter / hoch | naechster / voriger Treffer (mit Umlauf) |
| Enter | startet den markierten Treffer |
| Esc | schliesst das Fenster |

Die Bewertung ist nachvollziehbar und steht bei jedem Treffer als Satz und im
JSON (`lucavis-suche --json "ruhe"` unter `begruendung`):

| Stufe | Punkte | Wann | Beispiel |
| --- | --- | --- | --- |
| exakt | 1000 | die ganze Eingabe ist ein Feld | `Tagesplan` |
| wortanfang | 700 | jedes Wort beginnt ein Wort | `tages` → Tagesplan |
| teilwort | 400 | jedes Wort steht irgendwo drin | `plan` → Tagesplan |
| tippfehler | 150 | ein Zeichen daneben: Auslassung, Zusatz, Dreher | `tagesplna` |

Dazu kleine Zuschlaege: Treffer im Titel vor Untertitel, kurzer Titel vor
langem. Die Reihenfolge ist stabil: erst die Gruppe (damit die Anzeige
gruppiert bleibt), dann Punkte, dann Titel. Gross- und Kleinschreibung ist
egal, Wortstellung auch, Umlaute sind tolerant (`ae` = `ä`, `oe` = `ö`,
`ue` = `ü`, `ss` = `ß`, Akzente fallen weg). Tippfehler gelten ab drei
Zeichen, damit kurze Eingaben nicht alles treffen.

Grenzen: hoechstens **50** Treffer, dann sagt die Zeile darunter
„50 von 63 Treffern. Tippe mehr Zeichen“. Leere Eingabe sucht nichts und
liest auch keine Dateien. Die Dateisuche geht hoechstens drei Ordner tief,
ueberspringt versteckte Ordner und nimmt hoechstens 300 Dateien.

Alles liegt in `lucavis_core/suche.py`: Bewertung, Quellen, Auswahl, Start.
Die Quellen sind austauschbare Funktionen; Tests setzen feste Listen ein.
Ohne Bildschirm: `lucavis-suche --text "angebot"`, `--json`, `--version`.

## Die Aktualisierung

`lucavis-aktualisieren` zeigt, was aus den eingetragenen Quellen (Debian und
das Quest-Repo) neu ist, und installiert es nach einer Bestaetigung.

| Schritt | Befehl | root |
| --- | --- | --- |
| pruefen | `apt-get -s upgrade` (Simulation) | nein |
| installieren | `apt-get -y upgrade` ueber `pkexec` oder `sudo` | ja |

Auf der Konsole: `lucavis-aktualisieren --pruefen`, `--installieren` und
`--json`. Ohne `--bestaetigen` installiert die CLI **nichts** (Exit 2). Fehlt
root und fehlen `pkexec` wie `sudo`, kommt eine klare Meldung statt eines
Abbruchs. Das Fenster hat zwei Reiter: **Aktualisierungen** (Liste mit alter
und neuer Version je Paket, Knopf Pruefen, Knopf Installieren mit Rueckfrage)
und **System** (Version, Build, Pfad des Bau-Sets, Knopf „Neues ISO bauen“).

Der Knopf startet `bash <pfad>/os/scripts/build.sh` in einem Terminal.
Den Pfad findet das Programm ueber `LUCAVIS_BAUSATZ` oder die ueblichen Orte
(`/opt/lucavis`, `~/lucavis`, …). Ohne Pfad sagt es das und startet nichts.

Jeder Lauf steht in `~/.local/state/lucavis/aktualisierung.json`; die letzten
fuenf bleiben. Beim Oeffnen zeigt das Fenster den letzten Stand:
„Zuletzt geprueft am 09.12.2026 14:05: 12 Aktualisierungen verfuegbar.“ oder
„System ist aktuell.“

## Notizzettel

`lucavis-zettel` oeffnet kleine Zettel, die auf dem Bildschirm bleiben. Jeder
Zettel ist ein eigenes Fenster: verschieben und Groesse aendern mit dem
Fenstermanager, dazu im Kopf **Anheften** (immer im Vordergrund), **Farbe**
(Gelb, Blau, Gruen, Rosa, Weiss), **Tastenkuerzel** und **+** fuer einen neuen
Zettel. Das Kreuz fragt vor dem Loeschen.

| Teil | Wo |
| --- | --- |
| Text, Position, Groesse, Farbe, angeheftet | `~/.local/state/lucavis/zettel.json` |
| Grenzen | 40 Zettel, 4000 Zeichen je Zettel, kleinste Groesse 180 x 120 |
| Autostart | Schalter in den Einstellungen (oder `lucavis-einstellungen --zettel-autostart an`) |
| Tastenkuerzel | Strg+Alt+1 bis Strg+Alt+9 holen den Zettel nach vorn |

Das Tastenkuerzel schreibt `lucavis-zettel --zeigen <id>` in die
XFCE-Tastenbelegung. Laeuft das Programm schon, legt ein zweiter Aufruf nur
einen Wunsch in `~/.local/state/lucavis/zettel-anzeigen`; der laufende Prozess
liest ihn alle zwei Sekunden und holt den Zettel nach vorn oder legt einen
neuen an. Nur ein Prozess zeigt die Zettel (Sperrdatei).

Auf der Konsole: `lucavis-zettel --text`, `--json`, `--neu`, `--zeigen z1`.

## Der Fokus-Modus

`lucavis-fokus` schaltet Stoerungen fuer eine feste Zeit ab. Vorher sichert es,
wie alles stand. Danach setzt es genau diese Werte zurueck.

| Laenge | Dauer |
| --- | --- |
| Kurz | 25 Minuten |
| Tief | 50 Minuten |
| Frei | ohne Ende, bis zum Beenden |

Abgeschaltet werden vier Dinge: Benachrichtigungen (`xfce4-notifyd`,
`/do-not-disturb`), Ton (`pactl`, Tonausgang stumm), Bildschirmschoner und
Sperre (`xfce4-screensaver`) und das automatische Ausblenden des Docks
(`xfce4-panel`). Der alte Stand liegt in `~/.local/state/lucavis/fokus.json`.

Bleibt eine Sitzung haengen — Absturz, Stromausfall, abgemeldeter Rechner —
bietet das Fenster beim naechsten Start an, die alten Werte zurueckzuholen. Das
geht auch auf der Konsole: `lucavis-fokus --wiederherstellen`.

Nach Ablauf gibt es einen kurzen Ton, einen Hinweis auf dem Bildschirm
(`notify-send`) und einen Eintrag in der Tagesstatistik: Minuten, Sitzungen und
laengste Sitzung, je Tag getrennt, die letzten 14 Tage.

    lucavis-fokus --kurz | --tief | --frei
    lucavis-fokus --status | --aus | --wiederherstellen
    lucavis-fokus --statistik [TAGE] [--json]

Im **Feierabend** ist der Schalter gesperrt: das Fenster zeigt einen Hinweis,
die CLI endet mit Exit 1. Die Statistik bleibt lesbar. Im **Arbeitsplatz** ist
er erlaubt.

## Der Klangraum

`lucavis-klangraum` spielt sechs ruhige Klaenge: Regen, Cafe, Kamin, Nacht, Zug
und weisses Rauschen. Alle entstehen im Programm aus Rauschen, tiefen Toenen
und kleinen Ereignissen. Keine Datei, kein Netz, keine Aufnahme. Jede Spur hat
einen eigenen Pegel von 0 bis 100; mehrere laufen gleichzeitig.

| Preset | Spuren |
| --- | --- |
| Regen ueber der Stadt | Regen 60, Zug 25 |
| Cafe am Morgen | Cafe 55, Rauschen 15 |
| Kamin und Buch | Kamin 55, Nacht 25 |

Dazu ein eigener Mix, der gespeichert wird. Der Einschlaf-Timer laeuft ueber
5, 15, 30 oder 60 Minuten und blendet die letzten 20 Sekunden sanft aus.

    lucavis-klangraum --preset regen-stadt
    lucavis-klangraum --pegel kamin=40 --pegel nacht=20 --mix-speichern
    lucavis-klangraum --timer 15 | --timer aus
    lucavis-klangraum --status [--json]

Gespeichert wird in `~/.local/state/lucavis/klangraum.json`. Im **Feierabend**
ist der Klangraum im Startmenue sichtbar, im **Arbeitsplatz** ausgeblendet
(`Hidden=true`); die CLI endet dort mit Exit 1 und einem Hinweis.

## EVE

`lucavis-eve` ist der Assistent von Lucavis. Er laeuft auf dem Rechner des
Benutzers: Standard ist **Ollama** unter `http://localhost:11434` mit dem
Modell `llama3.1:8b`. Wer will, traegt einen OpenAI-kompatiblen Endpoint ein.
Kein Konto, keine Telemetrie, kein Server dazwischen.

| Teil | Wert |
| --- | --- |
| Fenster | Chat mit Fragefeld, Verlauf und Antworten im Fluss |
| Tastenkuerzel | `Ctrl+Alt+A` oeffnet und holt EVE nach vorn |
| Kontext | Zwischenablage auf Knopfdruck, abgelegte Dateien, getippter Text |
| Konfiguration | `~/.config/lucavis/eve.conf` (Endpoint, Modell, Art) |
| Key | nur im Schluesselbund (`secret-tool`), nie in der Datei |

Auf der Konsole:

    lucavis-eve --frage "Was steht im Handoff?"
    lucavis-eve --status [--json]
    lucavis-eve --endpoint http://localhost:11434 --modell llama3.1:8b
    lucavis-eve --key-setzen        (liest den Key verdeckt)
    lucavis-eve --kurzbefehl-setzen (traegt Ctrl+Alt+A in XFCE ein)

Ist kein Modell erreichbar, sagt EVE klar, was fehlt: Endpoint, HTTP-Code
oder fehlendes Modell, dazu den kurzen Hinweis `ollama serve` und
`ollama pull llama3.1:8b`. Das Fenster bleibt bedienbar.

In der **Lucavis-Suche** ist „EVE fragen“ der erste Treffer: Enter oeffnet EVE
mit der getippten Frage, ohne sie neu zu tippen.

Im **Arbeitsplatz** ist EVE da. Im **Feierabend** ist EVE gesperrt: der
Eintrag ist ausgeblendet, die CLI endet mit Exit 1, das Fenster zeigt einen
Hinweis. `--status` bleibt erlaubt.

## Das echte ISO bauen

Das echte ISO entsteht auf einem GitHub-Runner, nicht in dieser Umgebung:
Hier ist das Datei-Limit fuer `unsquashfs` zu klein.

`.github/workflows/lucavis-iso.yml` laeuft auf `ubuntu-24.04`, laedt
`debian-live-12.11.0-amd64-xfce.iso`, prueft die SHA-256
(`ed3644332d10d8804d58f64e9fd9471bdfa71f60f2c2704f5c9d70531b070f69`),
laesst `bash os/scripts/pruefen.sh` laufen und baut dann mit
`sudo bash os/scripts/build.sh`. Ergebnis: `lucavisos-1.0-amd64.iso` und
`.sha256` als Artefakt, 14 Tage.

Ausloeser: manuell (`workflow_dispatch`) und Push auf den Arbeitsbranch. Kein
Cron, kein Release, kein Tag. Anleitung: [ISO-BAUEN.md](ISO-BAUEN.md).

## Der Bilderrahmen

`lucavis-bilderrahmen` ist der ruhige Bildschirmschoner: nach einer Ruhezeit
ohne Eingabe zeigt er eigene Fotos, bildschirmfuellend und mit langsamem
Ueberblenden. Jede Eingabe beendet ihn.

| Teil | Wert |
| --- | --- |
| Ruhezeit | Standard 5 Minuten, einstellbar 1 bis 120 |
| Bilder | jpg, jpeg, png, webp; kaputte Dateien still uebersprungen |
| Wechsel | mindestens 8 Sekunden je Bild, 2 Sekunden Ueberblenden |
| Reihenfolge | zufaellig, nie zweimal dasselbe Bild in Folge |
| Uhr | dezent in der Ecke, abschaltbar |
| Nur lesen | kein Netz, keine Cloud, keine Aenderung an den Fotos |
| Sperren | kein Start bei Fokus-Modus oder Vollbild; Klangraum stoert nicht |
| Profil | nur Feierabend; im Arbeitsplatz `Hidden=true`, CLI Exit 1 |

    lucavis-bilderrahmen                     # jetzt zeigen
    lucavis-bilderrahmen --ordner /pfad/zu/fotos
    lucavis-bilderrahmen --ruhe 10 --uhr aus
    lucavis-bilderrahmen --status | --json
    lucavis-bilderrahmen --warten            # Autostart: auf Ruhe warten

Der Autostart ruft `--warten`. Er prueft alle 5 Sekunden `xprintidle` und
startet erst, wenn keine Sperre dagegen spricht.

## Die Ablage

`lucavis-ablage` ist ein schmales Fenster am rechten Rand. Dateien und
markierter Text kommen per Ziehen hinein und bleiben fuer die Sitzung liegen.
Nach dem Abmelden ist die Ablage leer, mit Absicht.

| Teil | Wert |
| --- | --- |
| Aufnehmen | Datei oder Text, per Ziehen oder `lucavis-ablage DATEI` |
| Anzeige | Name, Groesse, Art, Vorschau bei Bild und Text |
| Aktionen | oeffnen, im Dateimanager zeigen, kopieren, entfernen, alles leeren |
| Grenze | hoechstens 20 Eintraege, Doppelte einmal |
| Grosse Dateien | ueber 100 MB nur als Verweis, nie kopiert |
| Fehlende Quelle | wird markiert („Quelle fehlt“), kein Absturz |
| EVE | „EVE zu diesen Dateien fragen“ nutzt die Anfrage-Datei von EVE |
| Profil | nur Arbeitsplatz; im Feierabend `Hidden=true`, CLI Exit 1 |

    lucavis-ablage                      # Fenster am rechten Rand
    lucavis-ablage DATEI...             # Datei gleich mitgeben
    lucavis-ablage --hinzufuegen PFAD   # an das offene Fenster
    lucavis-ablage --liste | --json
    lucavis-ablage --eve "Frage"        # markierte Eintraege an EVE
    lucavis-ablage --entfernen KENNUNG | --leeren
    lucavis-ablage --kurzbefehl-setzen  # Ctrl+Alt+D

Die Ablage speichert nichts. Der Stand liegt nur im Fenster; eine
Spiegel-Datei dient nur Abfragen von aussen, solange das Fenster laeuft.

## Die Sitzung

`lucavis-sitzung` merkt sich beim Abmelden die offenen Fenster und oeffnet sie
beim naechsten Anmelden wieder. Gespeichert wird je Profil getrennt in
`~/.local/state/lucavis/sitzung.json`.

| Teil | Wert |
| --- | --- |
| Merken | beim Abmelden und Herunterfahren ueber `systemd --user` (`ExecStop`), dazu `--merken` von Hand |
| Oeffnen | im Autostart `--wiederherstellen --automatisch`, in der gespeicherten Reihenfolge |
| Grenze | hoechstens 10 Programme, Doppelte zaehlen einmal |
| Unbekanntes | Fensterklassen ohne Eintrag und fehlende Programme werden still uebersprungen |
| Absturz | keine Automatik; das Menue bietet „Letzte Sitzung wiederherstellen“ an |
| Profil | Arbeitsprogramme nur im Arbeitsplatz, Freizeitprogramme nur im Feierabend |

    lucavis-sitzung --merken [--profil arbeit|feierabend]
    lucavis-sitzung --wiederherstellen [--automatisch] [--profil ...]
    lucavis-sitzung --liste | --json
    lucavis-sitzung --vergessen
    lucavis-sitzung --max 5

Die Profilregel steht in `lucavis_core.effects` (`PROGRAMM_PROFILE`,
`programm_erlaubt`), wie bei Fokus-Modus und Klangraum. Der Logout-Haken ist
eine Benutzer-Unit: `lucavis-sitzung-merken.service` mit
`PartOf=graphical-session.target`; `ExecStop` ruft `lucavis-sitzung --merken`.

## Der Tagesplan

`lucavis-tagesplan` ist die Arbeits-App: drei Prioritaeten und eine freie
Liste, je Tag getrennt. Alles liegt lokal in
`~/.local/state/lucavis/tagesplan.json`; das Programm oeffnet keine Adresse.

| Was | Wie |
| --- | --- |
| Anlegen | drei Felder fuer die Prioritaeten, ein Feld plus **Hinzufuegen** fuer die Liste |
| Abhaken | Kaestchen links, der Text wird durchgestrichen |
| Verschieben | **Morgen** schiebt die Aufgabe auf den naechsten Tag (dort in die Liste) |
| Loeschen | **Loeschen** (Liste) oder **Leeren** (Prioritaet) |
| Jetzt | startet die Ruhe-Ecke mit **25 Minuten** und dem Aufgabentitel als Beschriftung |
| Erster Start des Tages | eine Ansicht „Was sind deine drei fuer heute?“, danach nur noch die Liste |

Der Titel steht auch im Ruhe-Ecke-Fenster und in `lucavis-ruhe-ecke --text`.
Aufruf mit Titel von Hand:

    lucavis-ruhe-ecke --aufgabe "Angebot schreiben" --minuten 25

Auf der Konsole ohne Bildschirm: `lucavis-tagesplan --text`, `--json` und
`--datum JJJJ-MM-TT`. Grenzen: Text auf 200 Zeichen gekuerzt, Liste auf 50
Aufgaben je Tag, 3 Prioritaeten. Eine kaputte Datei wird wie ein leerer Tag
behandelt und beim naechsten Speichern neu geschrieben.

## Die Medien-Ecke

`lucavis-medien-ecke` spielt lokale Musik und Videos. Kein Netzwerk, kein Konto.
Ordner oder einzelne Dateien hinzufuegen, dann Titel waehlen. Dazu
Wiedergabeliste, naechster/vorheriger Titel, Zufall (kein Titel doppelt),
Wiederholen (Aus, Alle, Eins), Lautstaerke und die letzte Position.

Das Abspielen uebernimmt ein Programm, das im Debian-Live-Image schon liegt:
Parole. MPV und FFplay werden bevorzugt, wenn sie installiert sind. Ohne
Abspielprogramm bleibt die Liste bedienbar und sagt, was fehlt.

| Teil | Wo |
| --- | --- |
| Liste, Zufall, Wiederholen, Lautstaerke, Position | `lucavis_core/medien.py` |
| Laenge aus der Datei | WAV, FLAC und MP3 werden gelesen, andere Formate zeigen `--:--` |
| Zustand | `~/.local/state/lucavis/medien.json` |
| Start | Startmenue, Panel und Ruhe-Ecke („Musik zur Ruhe-Ecke“) |

Musik und Videos bleiben auf dem Rechner. Das Programm oeffnet keine Adresse.

## Was im ISO steckt

- **Basis:** Debian Live 12.11.0 amd64 XFCE, SHA-256 geprueft.
- **Branding:** Hostname `lucavis`, `/etc/os-release` mit `Lucavis 1.0 (Lucavis)`,
  Hintergrund, Theme `Lucavis-Dunkel`/`Lucavis-Hell`, Symbol-Theme `Lucavis`.
- **Live-Nutzer:** `lucavis` mit Autologin, gesetzt ueber
  `/etc/live/config.conf.d/50-lucavis.conf` und die lightdm-Konfiguration.
- **Anmeldebildschirm:** `lightdm-gtk-greeter` mit Lucavis-Theme und Hintergrund.
- **Boot-Splash:** Plymouth-Theme `lucavis` als Standard. Die Initramfs wird nur
  mit `sudo` neu gebaut; ohne root bleibt der Debian-Splash.
- **Favoritenleiste:** XFCE-Panel mit Suche, Profil-Wechsler, Tagesplan,
  Quest, Ruhe-Ecke, Medien-Ecke, Einstellungen, Notizzettel, EVE, Fokus-Modus,
  Klangraum, Aktualisierung, Sitzung, Ablage, Bilderrahmen, Dateien, Terminal,
  Browser.
- **Tastenbelegung:** Strg+Leertaste startet `lucavis-suche`, Ctrl+Alt+A holt
  EVE nach vorn (`xfce4-keyboard-shortcuts.xml` in `/etc/skel`, derselbe
  xfconf-Mechanismus).
- **Schreibtisch:** drei Symbole aus `/etc/skel/Desktop`.
- **Schrift:** Noto Sans.
- **Programme:** Erststart, Lucavis-Einstellungen 1.4, Ruhe-Ecke 1.0,
  Profil-Wechsler 1.0, Pruefbericht 1.0, Medien-Ecke 1.0, Tagesplan 1.0,
  Lucavis-Suche 1.0, Aktualisierung 1.0, Notizzettel 1.0, EVE 10.0,
  Fokus-Modus 1.0, Klangraum 1.0, Sitzung 11.0, Ablage 12.0,
  Bilderrahmen 13.0, Quest (Paket oder Web-App).
- **Autostart:** Erststart beim ersten Mal, Profil anwenden, Pruefbericht
  einmal schreiben, Sitzung wiederherstellen (nur nach sauberem Merken).
- **Abmelden:** `lucavis-sitzung-merken.service` (systemd --user) merkt die
  offenen Fenster, wenn die grafische Sitzung endet.

## Die Apps

| Programm | Aufruf | Was es tut |
| --- | --- | --- |
| Erststart | `lucavis-erststart` | Name, Sprache, Theme, Standardbrowser, Quest |
| Einstellungen 1.4 | `lucavis-einstellungen` | Theme, Browser, Quest und Adresse, Profil, Notizzettel-Autostart, Version |
| Quest | `lucavis-quest` | Quest als Paket oder Web-App |
| Ruhe-Ecke | `lucavis-ruhe-ecke` | Timer, Umgebungsklaenge, Nicht stoeren |
| Profil | `lucavis-profil` | Arbeitsplatz oder Feierabend, mit `--toggle` |
| Pruefbericht | `lucavis-pruefbericht` | elf Punkte, gruen/gelb/rot, Text und JSON |
| Medien-Ecke | `lucavis-medien-ecke` | lokale Musik und Videos, Liste, Zufall, Wiederholen |
| Tagesplan 1.0 | `lucavis-tagesplan` | drei Prioritaeten und eine freie Liste, je Tag; **Jetzt** startet die Ruhe-Ecke |
| Suche 1.0 | `lucavis-suche` | Programme, Einstellungen, Aufgaben, Dateien und Aktionen; Strg+Leertaste |
| Aktualisierung 1.0 | `lucavis-aktualisieren` | Quellen pruefen (ohne root), installieren nach Bestaetigung, ISO-Bau starten |
| Notizzettel 1.0 | `lucavis-zettel` | kleine Zettel, Farbe, anheften, Tastenkuerzel, Autostart |
| Fokus-Modus 1.0 | `lucavis-fokus` | Stoerungen aus, 25/50/frei, Countdown, Tagesstatistik, Wiederherstellen nach Absturz |
| Klangraum 1.0 | `lucavis-klangraum` | sechs erzeugte Klaenge, eigener Mix, Presets, Einschlaf-Timer |
| EVE 10.0 | `lucavis-eve` | Assistent mit Ollama oder eigenem Endpoint; Kontext, Key im Schluesselbund, Ctrl+Alt+A |
| Sitzung 11.0 | `lucavis-sitzung` | Fenster je Profil merken und wieder oeffnen; Grenze 10, Schutz vor Absturz |
| Ablage 12.0 | `lucavis-ablage` | Dateien und Text kurz ablegen, Vorschau, EVE-Uebergabe; nur fuer die Sitzung |
| Bilderrahmen 13.0 | `lucavis-bilderrahmen` | Ruhiger Bildschirmschoner mit eigenen Fotos; nur lesen, ohne Netz |
| Quest installieren | `quest-installieren.sh` | installiert das Paket aus dem ISO |

Die Programme liegen im Overlay an ihrem endgueltigen Pfad:
`os/overlay/usr/local/lib/lucavis/`. Die Entscheidungen stecken in
`lucavis_core` – ohne GTK und ohne Bildschirm getestet. Die Fenster liegen in
`lucavis_ui` und laden GTK erst beim Start.

## Pruefen

    bash os/scripts/pruefen.sh

Das macht `bash -n`, `shellcheck` (wenn vorhanden), Python-Syntaxpruefung,
die Unit-Tests und `yamllint` fuer den Workflow. Einzeln:

    cd lucavis && python3 -m unittest discover -s tests

Stand und offene Punkte: [HANDOFF.md](HANDOFF.md).

## Was noch fehlt

1. **`os/browser/Lucavis-*.deb`** fuer den neuen Browser. Ohne es bleibt
   Firefox der Platzhalter. Siehe [browser/README.md](browser/README.md).
   Der Tausch selbst ist mit einem Testpaket geprueft:
   `bash os/scripts/browser-tausch-pruefen.sh`, Log in
   [pruefungen/](pruefungen/README.md).
2. **Bestaetigung erst beim ersten Start:** Live-Nutzer `lucavis`, Autologin,
   `/etc/skel` mit den Schreibtisch-Symbolen, Plymouth-Splash.
3. **Die Quest-Installation im chroot wurde hier nie ausgefuehrt** (kein root).
   Das Paket selbst, seine Pruefsumme und sein Inhalt wurden geprueft.
4. **Kein Abspielprogramm wurde hier gestartet.** Die Medien-Ecke rechnet mit
   Parole aus dem Image; MPV und FFplay nimmt sie, wenn sie da sind. Ob Parole
   im gebauten System Ton und Bild zeigt, ist ungeprueft.
5. **Kein Ton wurde gehoert.** Die Umgebung hat keine Tonausgabe und weder
   `paplay` noch `aplay`. Erzeugung, Pegel, Presets und Ausblenden sind
   gerechnet und gemessen (3 Sekunden = 132.344 Bytes in 65 ms); wie der
   Klang klingt, ist ungeprueft.
6. **Der Fokus-Modus lief nie gegen echtes xfconf und pactl.** Beide waren
   Stubs, die Werte in Dateien merkten. Geprueft ist der Ablauf mit diesen
   Stubs; ob das echte XFCE-Panel die Werte so annimmt, zeigt erst das
   gebaute System. Der Ablauf nach 25 Minuten wurde nur mit vorgestellter Uhr
   geprueft, nicht durch Warten.
7. **Kein GTK-Fenster wurde angezeigt**, auch nicht die von EVE, Fokus-Modus,
   Klangraum, Tagesplan, Notizzettel oder Aktualisierung. Die Logik ist mit
   1168 Tests geprueft; die Fenster sind nur gelesen und syntaktisch geprueft.
8. **Das echte ISO wurde hier nicht gebaut und nicht gebootet.** Grund: das
   Datei-Limit dieser Umgebung, und QEMU fehlt. Der GitHub-Workflow ist fertig
   und geprueft, aber nie gestartet; er bootet das ISO jetzt selbst als BIOS
   und UEFI und legt Screenshot und Log ab. Der erste Lauf entscheidet. Der
   Hybrid ist im Trockenlauf belegt, ein Start vom USB-Stick nicht.
9. **Strg+Leertaste wurde in XFCE nicht gedrueckt.** Die Tastenbelegung ist
   als XML im Overlay geprueft, ein echter Tastendruck im laufenden System
   fehlt. Auch das Suchfenster selbst wurde hier nicht geoeffnet (kein GTK).
10. **`apt-get -y upgrade` lief hier nie mit root.** Ohne Bestaetigung wird
    nichts installiert (geprueft), mit Bestaetigung meldet die Umgebung
    „sudo: The no new privileges flag is set“. Ein echtes Upgrade steht aus.
11. **Kein Zettel-Fenster wurde gesehen** (kein GTK). Anlegen, Text, Position,
    Farbe, Anheften, Loeschen, Neustart und Autostart sind im Kern geprueft;
    das Fenster nur gelesen.
12. **EVE lief nie gegen ein echtes Modell.** Der Endpoint war ein Fake auf
    `127.0.0.1` (Ollama-Form), Ollama selbst ist hier nicht installiert. Ob
    `llama3.1:8b` auf deinem Rechner antwortet und wie die Antworten klingen,
    ist ungeprueft.
13. **Kein echter Schluesselbund.** `secret-tool` war ein Stub; ob GNOME
    Keyring oder KWallet den Key wirklich behaelt, zeigt erst das gebaute
    System.
14. **Ctrl+Alt+A wurde in XFCE nicht gedrueckt.** Die Belegung steht als XML
    im Overlay und wird per `xfconf-query` gesetzt; ein echter Tastendruck
    fehlt.
15. **Die Sitzung lief nie gegen echtes XFCE.** `wmctrl` und die Programme
    waren Stubs. Der Logout-Haken ist eine systemd-Unit, die hier nie lief;
    ob `ExecStop` beim Abmelden wirklich kommt, zeigt erst das gebaute
    System.
16. **Kein Sitzungsfenster gesehen** (kein GTK). Liste, Merken,
    Wiederherstellen, Grenze und Profiltrennung sind im Kern geprueft.
17. **Das Ablage-Fenster wurde nie gesehen.** Ziehen und Ablegen, Vorschau
    und Knoepfe sind hier nicht am Bildschirm getestet; `Ctrl+Alt+D` wurde
    nicht gedrueckt.
18. **Der Bilderrahmen wurde nie gesehen.** Ueberblenden, Uhr und Beenden bei
    Eingabe sind am Bildschirm ungetestet; `xprintidle` und `xprop` liefen nur
    als Stubs.
