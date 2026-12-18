# Lucavis 1.0 – der erste Start

Diese Anleitung gehst du von oben nach unten durch. Jeder Punkt hat ein
Kaestchen, eine Beschreibung dessen, was du sehen musst, und eine Antwort auf
die Frage: was bedeutet ein Fehler?

Die Anleitung ist fuer das gebaute ISO geschrieben. In dieser Umgebung lief
**kein** Boot. Was hier steht, ist der Plan; was du danach siehst, ist die
erste echte Pruefung.

## Vorher: das ISO bauen

**Der einfache Weg:** das ISO auf GitHub bauen lassen. Der Runner hat kein
kleines Datei-Limit, und das Ergebnis liegt als Download bereit. Anleitung:
[ISO-BAUEN.md](ISO-BAUEN.md).

**Der Weg auf dem eigenen Rechner** (Debian oder Ubuntu, etwa 15 GB frei):

    sudo apt-get update
    sudo apt-get install -y xorriso squashfs-tools curl isolinux syslinux-common
    bash os/scripts/build.sh --trockenlauf   # Ablauf ueben, 1 Minute, kein Download

**Befehl 1 – das ISO bauen:**

    sudo bash os/scripts/build.sh

Ohne `sudo` baut derselbe Befehl ein ISO ohne Quest-Paket im System und ohne
neue Initramfs. Das ist erlaubt, aber dann fehlt der Splash und Quest liegt nur
als Installer im ISO.

**Befehl 2 – den Pruefbericht als JSON holen** (im gebooteten Lucavis, nicht auf
dem Baurechner):

    lucavis-pruefbericht --json

Das schreibt `~/.local/state/lucavis/pruefbericht.json` und gibt denselben
Inhalt auf der Konsole aus. Mit `--text` kommt dieselbe Liste als Text.

---

## 1. Anmelden

- [ ] Rechner vom ISO starten (USB-Stick oder VM). BIOS und UEFI sind zwei
      getrennte Dateien: `lucavisos-1.0-bios.iso` und `lucavisos-1.0-uefi.iso`.

**Was du sehen musst:** der Lucavis-Splash, danach der XFCE-Schreibtisch mit
dem Hintergrund, der Leiste unten und drei Symbolen (Quest, Einstellungen,
Ruhe-Ecke). Angemeldet bist du automatisch als `lucavis`.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Debian-Splash statt Lucavis | Die Initramfs wurde nicht neu gebaut (Bau ohne `sudo`). |
| Anmeldefenster statt Schreibtisch | Autologin greift nicht: `/etc/lightdm/lightdm.conf.d/50-lucavis.conf` pruefen. Der Pruefbericht zeigt das als gelb. |
| Schwarzer Bildschirm, kein Menue | Falsches ISO fuer den Rechner (BIOS/UEFI vertauscht). |

## 2. Pruefbericht oeffnen und lesen

- [ ] Startmenue → **Pruefbericht**. Es oeffnet sich ein Fenster mit elf
      Zeilen, jede mit Punkt, Titel und einem Satz.

**Was du sehen musst:** fast alles gruen.

| Zeile | Gruen heisst |
| --- | --- |
| Benutzer | du bist als `lucavis` angemeldet |
| Autologin | `autologin-user=lucavis` steht in der LightDM-Konfiguration |
| Theme | `Lucavis-Dunkel` oder `Lucavis-Hell` ist in der GTK-Datei gesetzt |
| Plymouth-Theme | `Theme=lucavis` und die Theme-Datei sind da |
| Ruhe-Ecke | Befehl und `ruhe.py` sind da |
| Einstellungen | Befehl und `einstellungen.py` sind da |
| Profil-Datei | gueltiges JSON mit `arbeit` oder `feierabend` |
| Quest | Paket installiert (gruen) oder Web-App (gelb) |
| Standardbrowser | alle drei Link-Typen zeigen auf denselben Browser |
| Lucavis-Version | `Lucavis 1.0` steht in `/usr/share/lucavis/version` |
| Freier Speicher | mindestens 5 GiB frei |

- [ ] Knopf **Bericht speichern** druecken. Danach steht der Bericht als Text
      und JSON in `~/.local/state/lucavis/pruefbericht.json`.
- [ ] Mit `--text` auf der Konsole gegenpruefen:
      `lucavis-pruefbericht --text`

**Fehler bedeutet:** eine gelbe oder rote Zeile nennt in einem Satz, was fehlt.
Rot heisst: das Stueck ist nicht da, das Programm kann nicht starten oder eine
Datei ist kaputt. Gelb heisst: es geht, aber nicht wie gedacht (z. B. Quest
nur als Web-App). Jede Zeile ist einzeln pruefbar; die Pfade stehen in
`HANDOFF.md`.

## 3. Aktualisierung pruefen

- [ ] Startmenue → **Lucavis-Aktualisierung**. Der Reiter **Aktualisierungen**
      ist offen.
- [ ] **Pruefen** druecken.
- [ ] **System** anklicken und die Zeilen Version, Build und Bau-Set lesen.
- [ ] **Installieren** druecken und im Fenster **Abbrechen** waehlen.

**Was du sehen musst:** eine Zeile wie „Zuletzt geprueft am …, 12
Aktualisierungen verfuegbar“ oder „System ist aktuell“. Darunter die Pakete mit
alter und neuer Version und der Quelle (Debian oder Quest). Im Reiter System
stehen Version, Build-Datum, der Pfad des Bau-Sets und der Knopf **Neues ISO
bauen**. Nach **Abbrechen** steht „Abgebrochen. Nichts installiert.“

- [ ] Auf der Konsole: `lucavis-aktualisieren --pruefen`
      und `lucavis-aktualisieren --installieren` (ohne Bestaetigung passiert nichts).

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Kein root: pkexec und sudo fehlen“ | Beides fehlt im Image. Im Terminal: `sudo apt-get upgrade`. |
| „apt-get -s upgrade endet mit Code 100“ | Paketlisten fehlen oder sind gesperrt. `sudo apt-get update` versuchen. |
| „Quellen: Debian“ ohne Quest | `/etc/apt/sources.list.d/quest.sources` fehlt. Quest-Updates kommen dann nicht. |
| „Kein Bau-Set gefunden“ | Das ISO enthaelt kein Bau-Set. `LUCAVIS_BAUSATZ=/pfad` setzen oder im Rechner-Bau-Set starten. |
| Keine Liste, nur ein Hinweis | Es gibt nichts zu aktualisieren. Das ist der Normalfall direkt nach dem Bau. |

## 4. Notizzettel

- [ ] Startmenue → **Notizzettel**. Es oeffnet sich ein kleiner Zettel.
- [ ] Etwas tippen, Fenster mit der Maus verschieben, an einer Ecke groesser
      ziehen, **Farbe** waehlen, **Anheften** druecken.
- [ ] **+** fuer einen zweiten Zettel, dann das Kreuz beim ersten Zettel und
      **OK** zum Loeschen.
- [ ] Alle Zettel schliessen und das Programm neu starten.

**Was du sehen musst:** der Text bleibt, der Zettel steht wieder an derselben
Stelle und in derselben Groesse, in derselben Farbe. Ein angehefteter Zettel
bleibt vor anderen Fenstern. Nach dem Neustart sind alle Zettel wieder da.

- [ ] In den Einstellungen den Schalter **Notizzettel beim Anmelden** auf an
      stellen, abmelden und wieder anmelden.

**Was du sehen musst:** nach der Anmeldung stehen die Zettel wieder auf dem
Bildschirm.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Notizzettel laufen schon“ | Das Programm laeuft bereits. `lucavis-zettel --zeigen z1` holt einen Zettel nach vorn. |
| Text ist nach dem Neustart weg | `~/.local/state/lucavis/zettel.json` ist nicht schreibbar. |
| Zettel starten nicht beim Anmelden | `~/.config/autostart/lucavis-zettel.desktop` fehlt oder hat `Hidden=true`. |
| Kein Tastenkuerzel | `xfconf-query` fehlt, oder es gibt mehr als neun Zettel. |

## 5. Fokus-Modus

- [ ] Startmenue → **Fokus-Modus**. Reiter **Fokus** ist offen.
- [ ] **Tief, 50 Min.** waehlen und **Fokus starten** druecken.
- [ ] Eine Benachrichtigung ausloesen, zum Beispiel in einem Terminal:
      `notify-send "Test" "Kommt das an?"`
- [ ] Das Panel beobachten und den Mauszeiger in die naechste Ecke ziehen.
- [ ] **Fokus beenden** druecken.
- [ ] In den Reiter **Statistik** wechseln.

**Was du sehen muss:** die Zeile „Fokus: Tief, 50 Minuten, noch 50 Minuten.“
Die Test-Benachrichtigung bleibt aus. Das Panel blendet sich aus. Nach dem
Beenden kommt die Meldung „Alte Werte zurueck“ mit fuenf Zeilen `ok`, und die
Benachrichtigung kommt wieder an. In der Statistik steht der heutige Tag mit
mindestens einer Minute und einer Sitzung.

- [ ] Auf der Konsole: `lucavis-fokus --kurz`, dann `lucavis-fokus --status`,
      dann `lucavis-fokus --aus`.

**Absturz ueben:**

- [ ] `lucavis-fokus --tief` starten, dann das Terminalfenster mit **x**
      schliessen (das Programm laeuft weiter) und abmelden.
- [ ] Wieder anmelden und **Fokus-Modus** oeffnen.

**Was du sehen musst:** die Frage „Eine Fokus-Sitzung ist noch gespeichert …
Jetzt wiederherstellen?“ Nach **Ja** stehen alle alten Werte wieder.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „xfce4-notifyd/do-not-disturb ist nicht lesbar“ | Der Benachrichtigungsdienst laeuft nicht. `xfce4-notifyd` starten. |
| „Ton: kein alter Wert, unberuehrt“ | `pactl` fehlt oder findet keinen Tonausgang. |
| „Dock: kein alter Wert“ | Das Panel hat kein Feld `autohide-behavior`. Das Dock bleibt wie es ist. |
| Im Feierabend gesperrt | Profil auf **Arbeitsplatz** wechseln; das ist so gewollt. |
| Kein Ton am Ende | `paplay` fehlt. Der Hinweis auf dem Bildschirm kommt trotzdem. |

## 6. Klangraum

- [ ] Profil **Feierabend** waehlen, dann Startmenue → **Klangraum**.
- [ ] **Regen ueber der Stadt** druecken.
- [ ] **Klang starten** druecken und den Regen hoeren.
- [ ] Den Regler **Regen** auf 20 ziehen, **Kamin** auf 40.
- [ ] **Eigenen Mix speichern**, dann **Cafe am Morgen** und wieder
      **Eigenen Mix laden**.
- [ ] **5 Min.** beim Einschlaf-Timer druecken und warten (oder den Regler
      **Klang stoppen** benutzen).

**Was du sehen musst:** nach dem Preset stehen Regen auf 60 und Zug auf 25.
Der Klang ist ruhig und ohne Knacken. Nach dem Timer wird der Klang in den
letzten 20 Sekunden leiser und hoert dann auf; die Zeile sagt „Einschlaf-Timer:
abgelaufen“.

- [ ] Auf der Konsole: `lucavis-klangraum --preset kamin-buch`,
      `lucavis-klangraum --status`, `lucavis-klangraum --timer 15`.
- [ ] Profil **Arbeitsplatz** waehlen und ins Startmenue sehen.

**Was du sehen musst:** der Eintrag **Klangraum** ist im Arbeitsplatz weg.
Auf der Konsole endet `lucavis-klangraum --preset kamin-buch` mit Exit 1 und
dem Hinweis auf den Feierabend.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Kein Abspieler gefunden“ | `paplay` und `aplay` fehlen. `pulseaudio-utils` oder `alsa-utils` nachinstallieren. |
| „Erst eine Spur lauter stellen“ | Alle Regler stehen auf 0. |
| Kein Klang, aber „Wiedergabe: an“ | Der Tonausgang ist stumm oder auf einem anderen Geraet. `pavucontrol` pruefen. |
| Sprache klingt wie Rauschen | So sind die Spuren gebaut. Kein Fehler. |

## 7. EVE fragen

- [ ] Profil **Arbeitsplatz** waehlen.
- [ ] Startmenue → **EVE**.

**Beim ersten Start ohne Modell** oeffnet sich von selbst **EVE einrichten**.
Drei Schritte, einer nach dem anderen:

1. **Ollama fehlt:** das Fenster sagt, was Ollama ist, und zeigt den Befehl
   `curl -fsSL ollama.com/install.sh | sh`. **Befehl kopieren** legt ihn in die
   Zwischenablage. Danach im Terminal einsetzen, ausfuehren, mit
   `ollama serve` starten und **Erneut pruefen** druecken.
2. **Modell fehlt:** das Fenster listet die vorhandenen Modelle, hebt
   `llama3.1:8b` hervor und nennt vorher die Groesse (etwa 4,9 GB).
   **Weiter** laedt nur nach dem Klick; **Abbrechen** stoppt jederzeit.
3. **Fertig:** „EVE ist bereit“ mit Modellname und einem Beispielsatz.

- [ ] Ohne Modell: **EVE einrichten** im Startmenue oeffnen (oder
      `lucavis-eve-einrichten`).
- [ ] Statt Ollama einen eigenen Endpoint: **Ich habe einen eigenen
      Schluessel** druecken, Endpoint, Modell und Key eintragen,
      **Speichern und testen**. Der Key liegt im Schluesselbund, nie in
      `eve.conf`. Die Antwort des Testaufrufs steht im Klartext da.
- [ ] Danach **EVE** oeffnen und **Was ist Lucavis?** tippen und **Senden**
      druecken.
- [ ] **Zwischenablage einfuegen** druecken, eine Datei ins Fenster ziehen,
      dann noch einmal fragen.
- [ ] Strg+Alt+A druecken, das Fenster schliessen, Strg+Alt+A noch einmal.

**Was du sehen musst:** EVE sagt, ob das Modell da ist. Mit Modell kommt die
Antwort im Fluss, und der Verlauf bleibt stehen. Wer die Einrichtung
abgebrochen hat, sieht im Streifen weiter „Kein Modell erreichbar“, den
Endpoint und den Hinweis auf `ollama serve` und `ollama pull`.

**Ohne Bildschirm pruefen:** `lucavis-eve-einrichten --pruefen` sagt in drei
Zeilen, welcher Schritt fehlt. `--json` gibt dasselbe fuer Skripte.
`lucavis-eve-einrichten --befehl` zeigt den Installationsbefehl. Strg+Alt+A holt EVE nach vorn. Die Zwischenablage
landet nur nach dem Knopfdruck im Kontext; die Datei steht als `Datei: …`
unter dem Verlauf.

- [ ] In der Suche (Strg+Leertaste) **Was ist Fokus?** tippen und Enter.

**Was du sehen musst:** der erste Treffer heisst **EVE fragen**; Enter oeffnet
EVE mit der Frage im Feld.

- [ ] Profil **Feierabend** waehlen und EVE im Startmenue suchen.

**Was du sehen musst:** der Eintrag ist weg. `lucavis-eve --frage "Hallo"`
endet mit Exit 1 und einem Hinweis. `lucavis-eve --status` geht weiterhin.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Kein Modell erreichbar“ | Ollama laeuft nicht. `ollama serve` starten. |
| „Modell fehlt: llama3.1:8b“ | Ollama laeuft, das Modell ist nicht geladen. `ollama pull llama3.1:8b`. |
| „HTTP 401“ | Der Key fehlt oder ist falsch. Einstellungen → Key; er landet nur im Schluesselbund. |
| „secret-tool ist nicht da“ | Kein Schluesselbund. Key nicht im Klartext speichern, sondern `gnome-keyring` nachinstallieren. |
| Strg+Alt+A tut nichts | In XFCE unter Einstellungen → Tastatur pruefen oder `lucavis-eve --kurzbefehl-setzen` erneut ausfuehren. |
| Fenster sagt „gesperrt“ | Profil ist Feierabend. Auf Arbeitsplatz wechseln. |

## 8. Sitzung wiederherstellen

- [ ] Profil **Arbeitsplatz** waehlen.
- [ ] Drei Programme oeffnen: **Dateien**, **Terminal** und **EVE**.
- [ ] Im Terminal `lucavis-sitzung --merken --profil arbeit` eingeben.
- [ ] Abmelden und wieder anmelden.

**Was du sehen musst:** nach der Anmeldung oeffnen sich Dateien, Terminal und
EVE in dieser Reihenfolge, und ein kurzer Hinweis sagt „3 Fenster
wiederhergestellt“. In der Liste steht danach `0 Programm(e)`, weil die
Sitzung verbraucht ist.

- [ ] Auf der Konsole: `lucavis-sitzung --liste`, dann `--json`, dann
      `--vergessen`.

**Absturz ueben:**

- [ ] Etwas oeffnen, `lucavis-sitzung --merken` nicht ausfuehren, den Rechner
      hart ausschalten (oder die Sitzung mit `pkill -9 Xorg` beenden).
- [ ] Wieder anmelden und `lucavis-sitzung --liste` ansehen.

**Was du sehen musst:** EVE oeffnet **nichts** von selbst. In der Liste steht
„Letzte Sitzung wiederherstellen (nach einem Absturz)“. Erst ein Klick auf
**Letzte Sitzung wiederherstellen** oeffnet die Fenster.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „0 Programm(e) gemerkt“ | `wmctrl` fehlt oder findet keine Fenster. `sudo apt-get install -y wmctrl`. |
| Fenster kommen in falscher Zahl | Unbekannte Programme wurden uebersprungen. `lucavis-sitzung --liste` zeigt, was gemerkt wurde. |
| Nichts kommt nach dem Anmelden | Kein sauberes Merken. `lucavis-sitzung --merken` von Hand ausfuehren. |
| Ein Arbeitsprogramm fehlt im Feierabend | So gewollt; die Profilregel steht in `effects`. |
| „nicht im Profil“ in der Liste | Das Programm gehoert nicht zu diesem Profil. |

## 9. Ablage mit Datei und Text

- [ ] Profil **Arbeitsplatz** waehlen.
- [ ] **Ablage** im Menue oder im Panel oeffnen, oder `Strg+Alt+D` druecken.
- [ ] Eine Textdatei aus **Dateien** in das schmale Fenster ziehen.
- [ ] Ein paar Woerter markieren, in das Fenster ziehen und wieder loslassen.

**Was du sehen musst:** zwei Eintraege mit Name, Groesse und Art. Ein Klick
auf einen Eintrag zeigt unten die Vorschau. Der Hinweis im Fenster sagt, dass
die Ablage nach dem Abmelden leer ist.

- [ ] Einen Eintrag markieren, **Kopieren**, dann in ein Textfeld einfuegen.
- [ ] **Zeigen** druecken: der Dateimanager oeffnet den Ordner.
- [ ] Eine Datei loeschen, die in der Ablage liegt, dann die Liste ansehen.

**Was du sehen musst:** bei der geloeschten Datei steht **Quelle fehlt**. Die
Ablage stuerzt nicht ab. **Entfernen** raeumt den Eintrag weg, die Datei
bleibt, wo sie ist.

- [ ] Zwei Eintraege markieren, **EVE zu diesen Dateien fragen** druecken.

**Was du sehen musst:** EVE kommt nach vorn und bekommt die Frage mit dem
Inhalt der Dateien.

- [ ] Eine Datei ueber 100 MB ablegen.

**Was du sehen musst:** in der Spalte **Marke** steht **nur Verweis**. Die
Datei wird nicht kopiert.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Nichts passiert beim Ziehen | Das Fenster nimmt nur `text/uri-list` und Text. Aus **Dateien** ziehen, nicht aus einem Browser. |
| „Ablage voll“ | 20 Eintraege sind die Grenze. Erst leeren. |
| EVE fragt ohne Dateiinhalt | Die Datei ist gross, fehlt oder binaer. Der Pfad steht in der Frage. |
| EVE einrichten zeigt „Befehl kopiert“, aber nichts passiert | Der Befehl muss im Terminal ausgefuehrt werden. Danach `ollama serve` starten und **Erneut pruefen** druecken. |
| Download bricht ab | **Abbrechen** war gedrueckt oder das Netz war weg. Noch einmal **Weiter**. Ein halbes Modell bleibt liegen; `ollama pull` macht weiter. |
| Ablage fehlt im Feierabend | So gewollt; die Profilregel steht in `effects`. |
| Ablage nach dem Anmelden leer | So gewollt: sie wird nicht gespeichert. |

## 10. Bilderrahmen mit eigenen Fotos

- [ ] Profil **Feierabend** waehlen.
- [ ] Einen Ordner mit ein paar Fotos vorbereiten (jpg, png oder webp).
- [ ] Im Terminal: `lucavis-bilderrahmen --ordner ~/Bilder --ruhe 1 --status`.
- [ ] Eine Minute nichts anfassen.

**Was du sehen musst:** nach etwa einer Minute wird der Bildschirm schwarz,
dann kommt ein Foto, weich eingeblendet. Oben rechts steht die Uhrzeit. Das
Bild bleibt mindestens 8 Sekunden. Dann kommt ein anderes, nie dasselbe direkt
noch einmal.

- [ ] Die **Maus bewegen**.

**Was du sehen musst:** der Rahmen ist sofort weg, und der gewohnte
Bildschirm ist wieder da.

- [ ] `lucavis-bilderrahmen --start` im Terminal, dann eine Taste druecken.
- [ ] `lucavis-bilderrahmen --uhr aus` und wieder starten.

**Was du sehen musst:** ohne Uhr keine Uhrzeit in der Ecke. Mit einer Taste
ist der Rahmen weg.

- [ ] Einen Ordner ohne Fotos einstellen und `--start` ausfuehren.

**Was du sehen musst:** ein ruhiger Hinweis statt eines schwarzen Bildschirms.
Ein Klick oder eine Taste beendet auch diesen Hinweis.

**Nicht am Bildschirm pruefbar:** der Fokus-Modus laeuft nur im Arbeitsplatz,
der Rahmen nur im Feierabend. Der Schutz gegen den Fokus-Modus ist deshalb im
Code und in den Tests belegt, nicht in dieser Pruefung. Ein Film im Vollbild
sperrt den Rahmen dagegen auch im Feierabend; das laesst sich mit einem Video
im Vollbild testen.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Nichts passiert nach der Ruhezeit | `xprintidle` fehlt. `sudo apt-get install -y xprintidle`. |
| Rahmen startet nie | Arbeitsplatz aktiv, Fokus laeuft oder ein Film im Vollbild. `--status` zeigt den Ordner. |
| „Keine Bilder“ | Nur jpg, jpeg, png, webp. Kaputte Dateien werden uebersprungen. |
| Bilder stehen still | Ein Bild in Folge wird nie doppelt gezeigt; bei einem einzigen Bild bleibt es stehen. |
| Uhr fehlt | `--uhr an` setzen. |

## 11. Suche mit Strg+Leertaste

- [ ] Irgendwo auf dem Schreibtisch **Strg+Leertaste** druecken.
- [ ] `ruhe` tippen, dann **Pfeil runter** und **Pfeil hoch**.
- [ ] **Escape** druecken. Das Fenster schliesst sich.
- [ ] Nochmal Strg+Leertaste, `tagesplna` tippen (ein Dreher).
- [ ] Enter druecken, um den markierten Treffer zu starten.

**Was du sehen musst:** ein Fenster mit einem Eingabefeld. Darunter stehen die
Treffer in Gruppen: Programme, Einstellungen, Aufgaben, Dateien, Aktionen.
Der erste Treffer ist markiert. Bei `ruhe` steht die Ruhe-Ecke oben, mit dem
Satz „'ruh' beginnt 'ruhe' (Titel)“ neben dem Treffer. Bei `tagesplna` steht
Tagesplan oben mit „ein Dreher neben 'tagesplan'“. Enter startet das Programm.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Strg+Leertaste tut nichts | Die Tastenbelegung fehlt. `xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/custom/<Primary>space'` pruefen; sonst Einstellungen → Tastatur → Tastenkuerzel anlegen. |
| „GTK 3 ist nicht verfuegbar“ | `python3-gi` oder `gir1.2-gtk-3.0` fehlt. Ohne Bildschirm: `lucavis-suche --text "ruhe"`. |
| Keine Treffer | Die Eingabe passt zu keinem Eintrag. `lucavis-suche --json "..."` zeigt Frage und Bewertung. |
| Nur 50 Treffer | Die Grenze. Mehr Zeichen tippen; die Zeile darunter nennt die Gesamtzahl. |
| Aufgaben fehlen | Der Tagesplan ist fuer heute leer oder alle Aufgaben sind abgehakt. |

## 12. Ruhe-Ecke starten

- [ ] Startmenue → **Ruhe-Ecke**, dann 5 Minuten waehlen und **Start**.

**Was du sehen musst:** eine grosse Uhr, die herunterzaehlt; eine Meldung
„Nicht stoeren ist an“; nach Ablauf blendet das Fenster weich aus, der
Bildschirm wird dunkler und kommt bei Klick oder Tastendruck zurueck.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Fenster zeigt nur Text „GTK 3 ist nicht verfuegbar“ | `python3-gi` oder `gir1.2-gtk-3.0` fehlt im Image. |
| Kein Ton bei „Klang an“ | `paplay` oder `aplay` fehlt, oder die Lautstaerke steht auf 0. |
| Uhr bleibt stehen | Der Timer wurde gestoppt oder das Fenster war zu. `lucavis-ruhe-ecke --status` zeigt den Zustand. |
| Bildschirm bleibt dunkel | Klick oder Taste druecken; das Fenster setzt die Helligkeit zurueck. |

## 13. Medien-Ecke mit einer Datei testen

- [ ] Eine Musikdatei auf den Rechner legen (USB-Stick, `~/Musik`).
- [ ] Startmenue oder Leiste → **Medien-Ecke** → **Ordner hinzufuegen** →
      den Ordner waehlen.
- [ ] **Abspielen** druecken, dann **Weiter**, **Zufall** und **Wiederholen**
      durchschalten, Lautstaerke aendern, **Stopp** druecken und das Fenster
      schliessen. Danach wieder oeffnen und den Ordner erneut waehlen.

**Was du sehen musst:** die Datei steht mit Titel, Dauer und Art in der Liste.
Beim Abspielen oeffnet sich Parole (oder MPV/FFplay, wenn installiert) und
spielt die Datei. Nach dem erneuten Oeffnen steht „Weiterhoeren bei …“ auf dem
Abspielknopf, wenn die Datei schon einmal lief.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Kein Abspielprogramm gefunden“ | Im Image fehlt Parole. `sudo apt-get install parole` oder mpv. |
| Titel ohne Dauer (`--:--`) | Die Laenge ist nur bei WAV, FLAC und MP3 lesbar; andere Formate zeigen keine Dauer. |
| Datei fehlt in der Liste | Die Endung zaehlt nicht als Musik oder Video. |
| Ton fehlt, Bild laeuft | Lautstaerke im Mischpult oder im Player pruefen. |

## 14. Tagesplan

- [ ] Startmenue oder Leiste → **Tagesplan**. Beim ersten Start des Tages
      fragt das Fenster „Was sind deine drei fuer heute?“. Drei Zeilen
      ausfuellen, dann **Liste oeffnen**.
- [ ] Unten eine Aufgabe eintragen und **Hinzufuegen** druecken.
- [ ] Eine Prioritaet abhaken, eine Aufgabe mit **Morgen** verschieben, eine
      mit **Loeschen** entfernen.
- [ ] Bei einer Aufgabe **Jetzt** druecken.

**Was du sehen musst:** drei Prioritaeten mit Kaestchen, darunter die freie
Liste. Abgehakte Texte sind durchgestrichen. Nach **Morgen** ist die Aufgabe
aus dem heutigen Tag weg; morgen steht sie in der Liste. Nach **Jetzt**
oeffnet sich die Ruhe-Ecke mit `25:00` und der Zeile
`Aufgabe: <dein Text>`. Das Fenster schliessen und wieder oeffnen: die Liste
ist noch da, die Frage kommt heute nicht wieder.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „GTK 3 ist nicht verfuegbar“ | `python3-gi` oder `gir1.2-gtk-3.0` fehlt im Image. Ohne Bildschirm: `lucavis-tagesplan --text`. |
| Frage kommt bei jedem Start | `~/.local/state/lucavis/tagesplan.json` ist nicht schreibbar. |
| Aufgabe ist nach **Morgen** weg | Sie steht beim naechsten Tag in der Liste: `lucavis-tagesplan --text --datum <morgen>`. |
| Ruhe-Ecke ohne Titel | `lucavis-ruhe-ecke` ist nicht im `PATH`, oder der Text war leer. |

## 15. Profil umschalten

- [ ] In der Leiste auf **Profil wechseln** klicken, oder Einstellungen →
      **Profil** auf **Arbeitsplatz** stellen.
- [ ] Danach wieder auf **Feierabend** stellen.

**Was du sehen musst:**

| Profil | Wirkung |
| --- | --- |
| Arbeitsplatz | Benachrichtigungen stumm, Quest und Ruhe-Ecke aus dem Startmenue, Licht auf 100 Prozent, Tagesplan sichtbar |
| Feierabend | Benachrichtigungen frei, beide Eintraege wieder da, Licht auf 80 Prozent, Ruhe-Ecke startet, Tagesplan ausgeblendet |

Nach einem Neustart ist das zuletzt gewaehlte Profil wieder aktiv
(`~/.config/lucavis/profil.json`).

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Menueeintraege bleiben sichtbar | Die Dateien in `~/.local/share/applications/` wurden nicht geschrieben. `lucavis-profil --anwenden` von Hand starten. |
| Benachrichtigungen reagieren nicht | `xfce4-notifyd` laeuft nicht. |
| Licht aendert sich nicht | `xrandr` fehlt oder es ist kein Bildschirm angeschlossen. |
| Profil nach Neustart anders | `~/.config/lucavis/profil.json` fehlt oder ist kaputt. Der Pruefbericht zeigt das. |

## 16. Quest starten

- [ ] Startmenue → **Quest**.

**Was du sehen musst:** Quest oeffnet sich, entweder als eigenes Paket-Fenster
(gruen im Pruefbericht) oder als Web-App im Browserfenster (gelb). In beiden
Faellen kommt die Anmeldung von Quest.

- [ ] Wenn das Paket fehlt: Startmenue → **Quest installieren**. Es oeffnet
      ein Terminal, fragt nach deinem Passwort und installiert das Paket aus
      `/usr/local/share/lucavis/pakete/`.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Quest ist in den Lucavis-Einstellungen ausgeschaltet“ | Der Schalter in den Einstellungen steht auf aus. |
| „Kein Browser und kein Quest-Paket gefunden“ | Weder das Paket noch ein Browser ist da. Erst den Browser tauschen (Punkt 17). |
| Installation bricht ab | Kein Netz fuer Abhaengigkeiten, oder das Paket im ISO ist unvollstaendig. |
| Quest oeffnet als Tab statt als Fenster | Der Browser kann kein eigenes App-Fenster; Firefox ist zum Beispiel so ein Fall. |

## 17. Standardbrowser pruefen

- [ ] Einstellungen → **Standardbrowser**. Erwartet ist „Lucavis Browser“.
- [ ] Im Terminal: `xdg-mime query default x-scheme-handler/https`
      und `xdg-mime query default text/html`.
- [ ] Von Hand einen Link oeffnen: `xdg-open https://example.org`.

**Was du sehen musst:** beide Abfragen nennen denselben Eintrag, und der Link
oeffnet sich in genau diesem Browser.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Abfrage ist leer | Kein Standard gesetzt. Der Pruefbericht zeigt rot. |
| Zwei verschiedene Namen | Nur ein Teil der Link-Typen wurde gesetzt. |
| Firefox oeffnet sich | Das Lucavis-Paket fehlt noch; Firefox ist der Platzhalter. |
| „Lucavis-Browser startet nicht“ | Der Browser-Eintrag zeigt auf ein Programm, das nicht im PATH liegt. |

Den Tausch macht auf dem Baurechner oder im laufenden System:

    sudo bash os/scripts/neutralen-browser-ersetzen.sh

## 18. Einstellungen pruefen

- [ ] Startmenue → **Einstellungen**.
- [ ] Theme auf **Lucavis Hell** stellen, Fenster schliessen, wieder oeffnen.
- [ ] Die Zeile **Profil** und die Zeile **Quest-Adresse** ansehen.

**Was du sehen musst:** das Fenster wechselt sofort auf das helle Theme, das
Theme bleibt nach dem Schliessen, die Version zeigt `Lucavis 1.0 (Lucavis),
Einstellungen 1.4, Build …` und das aktuelle Profil.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Fenster oeffnet nicht | `python3-gi` fehlt; auf der Konsole zeigt `lucavis-einstellungen --status` die Werte. |
| Theme springt zurueck | `~/.config/gtk-3.0/settings.ini` ist nicht schreibbar. |
| Quest-Adresse leer | Der Standardwert `https://web.quest.app/?lang=de` wurde nie geschrieben. |

---

## 19. Zwischenablage-Verlauf

- [ ] Im **Arbeitsplatz** drei Dinge kopieren: einen Satz aus einem Text, eine
  Zahl aus einer Tabelle, ein Bild (Rechtsklick → **Bild kopieren**).
- [ ] Irgendwo **Strg+Alt+V** druecken. Alternativ Startmenue →
  **Zwischenablage-Verlauf**.
- [ ] `zahl` tippen. **Pfeil runter**, **Enter**.
- [ ] In ein Textfeld klicken und **Strg+V** druecken.
- [ ] Nochmal Strg+Alt+V, das Bild mit **Pfeil runter** waehlen, **Enter**.
- [ ] Einen Eintrag mit **Pin** anheften, einen mit **Entfernen** wegnehmen.
- [ ] **Alles loeschen** druecken und bestaetigen.
- [ ] Profil **Feierabend** waehlen und `lucavis-zwischenablage` im Terminal
  starten.

**Was du sehen musst:** das Fenster erscheint in der Mitte, das Suchfeld ist
sofort aktiv, der Cursor blinkt darin. Tippen filtert die Liste schon beim
ersten Buchstaben. Enter kopiert den gewaehlten Eintrag und schliesst das
Fenster; danach steht der Text in jedem Programm mit Strg+V. Esc schliesst
ohne Aenderung. `Ctrl+1` bis `Ctrl+9` nehmen die ersten neun Eintraege direkt.
Angepinnte Eintraege stehen oben und sind mit `*` markiert. Bilder zeigen eine
kleine Vorschau. **Alles loeschen** fragt nach und entfernt auch Pins.
Im Feierabend endet der Start mit Exit 1 und dem Hinweis auf den Arbeitsplatz.

**Datenschutz:** Passwortfelder und Passwortmanager landen nicht im Verlauf.
Der Verlauf liegt nur in `~/.local/state/lucavis/zwischenablage.json`, ohne
Netz und ohne Zeitstempel. Grosse Texte werden gekuerzt gespeichert; der
Volltext bleibt in der Zwischenablage.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| Strg+Alt+V tut nichts | Die Tastenbelegung fehlt. `xfconf-query -c xfce4-keyboard-shortcuts -p '/commands/custom/<Primary><Alt>v'` pruefen; sonst Einstellungen → Tastatur → Tastenkuerzel anlegen. |
| „xclip konnte den Text nicht setzen“ | `xclip` fehlt oder die Zwischenablage gehoert einem anderen Programm. `sudo apt-get install -y xclip`. |
| Nichts wird mitgeschrieben | Der Dienst laeuft nicht. `lucavis-zwischenablage --dienst` im Terminal starten; im Arbeitsplatz startet er beim Anmelden mit. |
| Passwort steht trotzdem im Verlauf | Das Feld setzt keinen Geheimnis-Hinweis. Eintrag mit **Entfernen** loeschen und die Fensterklasse in `AUSSCHLUSS_KLASSEN` ergaenzen. |
| „Bild ist zu gross“ | Bilder ueber 400 KB werden nicht gespeichert. Der Verlauf soll klein bleiben. |
| Bild laesst sich nicht zurueckkopieren | So gewollt: Enter setzt nur Text. Das Bild weiter im Originalprogramm kopieren. |
| Eintrag fehlt | Hoechstens 30 Eintraege; der aelteste ohne Pin faellt heraus. Oder der Dienst hat die Kopie nicht gesehen. |
| Fenster fehlt im Feierabend | So gewollt; die Profilregel steht in `effects`. |

## 20. Kreativ mit ArtCraft

- [ ] **Arbeitsplatz** oder **Feierabend**, dann Startmenue → **Kreativ**.
- [ ] Im Fenster die Liste durchlesen: PhotoCraft, VectorCraft, FilmCraft und
  dreizehn weitere Apps, jede mit einem Satz und Groesse.
- [ ] Oben **ArtCraft Launcher oeffnen** druecken.
- [ ] Danach **Kreativ-Apps installieren ...** druecken, die Groessen lesen,
  **Abbrechen** waehlen.
- [ ] Netz ausziehen, das Kreativ-Fenster schliessen und wieder oeffnen.

**Was du sehen musst:** das Kreativ-Fenster zeigt 16 Apps in vier Gruppen,
darueber den Launcher mit Version 0.20.9 und 24,1 MB. Jede App nennt einen
Satz, ihre Groesse und ob sie mitgeliefert ist. Der Launcher oeffnet sich als
eigenes Fenster, auch ohne Netz. Der Installationsdialog nennt vor dem
Download zusammen 397 MB und 1,2 GB installiert, dazu den Hinweis auf die
Laufzeitumgebung. **Abbrechen** laedt nichts. Das Kreativ-Fenster selbst
funktioniert ohne Netz; es laedt keine Web-Seite.

**ArtCraft Studio** steht unten mit einem Satz, warum es nicht dabei ist:
Cloud-Modelle, Konto und Guthaben, fuer Linux nur Quellcode. Der Knopf
**Web-App im Browser oeffnen** startet nur auf deinen Klick den Browser.

**Fehler bedeutet:**

| Bild | Bedeutung |
| --- | --- |
| „Der ArtCraft Launcher liegt nicht im Image“ | Das ISO wurde ohne Launcher gebaut (Trockenlauf) oder der Download im Bau ist gescheitert. `lucavis-artcraft --pfad` zeigt den erwarteten Pfad. |
| „falsche Pruefsumme“ | Die Datei ist beschaedigt. Nicht starten; ISO neu bauen. |
| Launcher startet nicht | Ohne FUSE startet er ueber `--appimage-extract-and-run`. Im Terminal: `lucavis-artcraft --pruefen`. |
| „flatpak fehlt“ | `sudo apt-get install -y flatpak`, dann erneut installieren. |
| Download bricht ab | Netz weg oder wenig Platz. Erneut installieren; flatpak macht weiter. |
| App fehlt nach der Installation | Der Launcher zeigt sie erst nach einem Neustart. Startmenue → Kreativ, oder `lucavis-artcraft`. |
| Apps fehlen im Feierabend | Sie sind da; Kreativ ist in beiden Profilen sichtbar. |

## Wenn etwas klemmt: die drei Dateien

| Datei | Inhalt |
| --- | --- |
| `~/.local/state/lucavis/pruefbericht.json` | der letzte Pruefbericht, Text und JSON |
| `~/.config/lucavis/profil.json` | das Profil |
| `~/.local/state/lucavis/medien.json` | letzte Datei, Position, Lautstaerke |
| `~/.local/state/lucavis/tagesplan.json` | Tagesplan, je Tag getrennt (Prioritaeten und Liste) |
| `~/.local/state/lucavis/aktualisierung.json` | die letzten fuenf Laeufe der Aktualisierung |
| `~/.local/state/lucavis/zettel.json` | alle Notizzettel mit Text, Position, Farbe |
| `~/.local/state/lucavis/fokus.json` | laufende Fokus-Sitzung, alter Stand, Tagesstatistik |
| `~/.local/state/lucavis/klangraum.json` | Pegel, Preset, eigener Mix, Einschlaf-Timer |
| `~/.config/lucavis/eve.conf` | Endpoint, Modell und Art von EVE (kein Key) |
| `~/.local/state/lucavis/eve-anfrage` | kurze Anfrage von Suche oder zweitem Aufruf an das offene EVE-Fenster |
| `~/.local/state/lucavis/sitzung.json` | gemerkte Fenster je Profil, Grenze, Absturz-Marke |
| `~/.local/state/lucavis/ablage-spiegel.json` | Stand des offenen Ablage-Fensters, nur fuer Abfragen; nach dem Abmelden ist die Ablage leer |
| `~/.config/lucavis/bilderrahmen.json` | Bildordner, Ruhezeit und Uhr des Bilderrahmens |
| `~/.local/state/lucavis/zwischenablage.json` | die letzten 30 Kopien, Pins; mit **Alles loeschen** oder `lucavis-zwischenablage --leeren` weg |

Auf dem Baurechner liegen die Beweise der Trockenlaeufe in
[`pruefungen/`](pruefungen/README.md).
