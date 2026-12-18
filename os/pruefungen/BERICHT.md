# Lucavis 1.0 (Lucavis) – Pruefbericht

Stand: 11.12.2026, Runde 28, Build 2026-12-09. Eine Seite, erzeugt mit
`bash os/scripts/bericht.sh` aus echten Laeufen.

[Dieselbe Seite als HTML mit Inhaltsverzeichnis](BERICHT.html)

## In zwei Minuten

| Punkt | Wert |
| --- | --- |
| Lucavis | 1.0 (Lucavis), Bau-Set Runde 28 |
| Tests | 1584, alle gruen |
| Trockenlauf | Squashfs 356352 Bytes, 76 Overlay-Dateien |
| ISOs (Trockenlauf) | BIOS 3145728 Bytes, UEFI 2871296 Bytes |
| Echtes ISO gebootet | nur mit Stub-QEMU geprueft, nicht echt |

## Pruefungen

Ein Lauf von `os/scripts/pruefen.sh`:

| Punkt | Wert |
| --- | --- |
| Ergebnis | gruen |
| Tests | 1584 |
| Log | `pruefungen/pruefen-bericht.log` |
| Werkzeuge | bash -n, shellcheck, py_compile, unittest, yamllint, actionlint |

Die Werkzeuge sind optional. Fehlt eines, steht das im Log; der Bericht
erfindet dann keine Zahl dazu.

## Trockenlauf

`bash os/scripts/build.sh --trockenlauf` baut ein kleines ISO ohne
Debian-Basis. Es bootet nicht, es zeigt nur, dass der Bau durchlaeuft.

| Punkt | Wert |
| --- | --- |
| Squashfs | 356352 Bytes |
| Overlay im Squashfs | 76 Dateien |
| BIOS-ISO | 3145728 Bytes |
| UEFI-ISO | 2871296 Bytes |
| SHA-256 BIOS | `3eaccc3e5a179523f1e9ebe923a398d0d6a552d728d445ef1af44c46b4d3aec3` |
| SHA-256 UEFI | `8d8558c13b7bf7abc9e8d8eaa2d4967d45df29b8376c4b9046c8d23e2564771f` |
| Pruefsummen | geprueft, alle Dateien stimmen |
| Log | `pruefungen/trockenlauf-lauf31.log` |

## Die Apps

Jede App nennt ihre Version, was sie kann und einen Befehl zum
Selbstpruefen. Die Beschreibung stammt aus der `--help` der App selbst,
die Version aus `model.py`.

### Einstellungen

Version: 1.4 (model.py: APP_VERSION). Lucavis-Einstellungen: Theme, Browser, Quest, Version.

Selbst pruefen: `lucavis-einstellungen --status`

### EVE

Version: 10.0 (model.py: EVE_VERSION). EVE, der Assistent von Lucavis. Standard: Ollama auf diesem Rechner.

Selbst pruefen: `lucavis-eve --status`

### Suche

Version: 1.0 (model.py: SUCHE_VERSION). Lucavis-Suche: Programme, Einstellungen, Aufgaben, Dateien, Aktionen.

Selbst pruefen: `lucavis-suche --text Fokus`

### Sitzung

Version: 11.0 (model.py: SITZUNG_VERSION). Offene Fenster merken und beim naechsten Anmelden wieder oeffnen.

Selbst pruefen: `lucavis-sitzung --liste`

### Ablage

Version: 12.0 (model.py: ABLAGE_VERSION). Ablage: Dateien und Text kurz ablegen. Nur fuer die Sitzung.

Selbst pruefen: `lucavis-ablage --liste`

### Bilderrahmen

Version: 13.0 (model.py: BILDERRAHMEN_VERSION). Bilderrahmen: eigene Fotos nach einer Ruhezeit. Nur lesen, ohne Netz.

Selbst pruefen: `lucavis-bilderrahmen --status`

### Ruhe-Ecke

Version: 1.0 (model.py: RUHE_VERSION). Ruhe-Ecke: Timer, Umgebungsklaenge und Fokus. Ohne Netzwerk.

Selbst pruefen: `lucavis-ruhe-ecke --status`

### Profil

Version: Teil von Lucavis 1.0. Lucavis-Profil wechseln: Arbeitsplatz oder Feierabend.

Selbst pruefen: `lucavis-profil --status`

### Pruefbericht

Version: 1.0 (model.py: PRUEFBERICHT_VERSION). Prueft das laufende Lucavis und zeigt je Punkt gruen, gelb oder rot.

Selbst pruefen: `lucavis-pruefbericht --text`

### Medien-Ecke

Version: 1.0 (model.py: MEDIEN_VERSION). Medien-Ecke: lokale Musik und Videos. Ohne Netzwerk, ohne Konto.

Selbst pruefen: `lucavis-medien-ecke --text`

### Tagesplan

Version: 1.0 (model.py: TAGESPLAN_VERSION). Tagesplan: drei Prioritaeten und eine freie Liste. Nur lokal.

Selbst pruefen: `lucavis-tagesplan --text`

### Aktualisierung

Version: 1.0 (model.py: AKTUALISIERUNG_VERSION). Lucavis-Aktualisierung: Quellen pruefen (ohne root) und nach Bestaetigung installieren (mit pkexec oder sudo).

Selbst pruefen: `lucavis-aktualisieren --pruefen`

### Notizzettel

Version: 1.0 (model.py: ZETTEL_VERSION). Notizzettel: kleine Zettel auf dem Bildschirm. Nur lokal.

Selbst pruefen: `lucavis-zettel --text`

### Fokus-Modus

Version: 1.0 (model.py: FOKUS_VERSION). Fokus-Modus: Stoerungen aus, Timer, Tagesstatistik. Ohne Netzwerk.

Selbst pruefen: `lucavis-fokus --status`

### Klangraum

Version: 1.0 (model.py: KLANGRAUM_VERSION). Ruhige Klaenge, im Programm erzeugt. Ohne Netz, ohne Dateien.

Selbst pruefen: `lucavis-klangraum --status`

### Zwischenablage

Version: 1.0 (model.py: ZWISCHENABLAGE_VERSION). Zwischenablage-Verlauf: die letzten 30 Kopien. Nur im Arbeitsplatz.

Selbst pruefen: `lucavis-zwischenablage --status`

### Kreativ

Version: 1.0 (model.py: KREATIV_VERSION). Kreativ: ArtCraft Launcher, Katalog und Installation. Nur lokal.

Selbst pruefen: `lucavis-kreativ --status`

### Quest

Version: Teil von Lucavis 1.0. Oeffnet Quest als Web-App. Quest braucht eine Anmeldung.

Selbst pruefen: `lucavis-quest --print-command`

### Erststart

Version: Teil von Lucavis 1.0. Lucavis erststart: Name, Sprache, Theme, Standardbrowser und Quest.

Selbst pruefen: `lucavis-erststart --status`

### EVE einrichten

Version: 1.0 (model.py: EVE_EINRICHTEN_VERSION). EVE einrichten: Ollama pruefen, Modell holen, Key setzen.

Selbst pruefen: `lucavis-eve-einrichten --pruefen`

## Was noch nie auf echter Hardware lief

Diese Liste ist aus den Logs in `pruefungen/` abgeleitet. Jede Zeile
nennt ihre Quelle. Die Zeilen stehen woertlich im Log, deshalb enden
manche mitten im Satz. Steht dort nichts, heisst das nicht, dass etwas
geprueft wurde.

- Ablage: Laeufe am 9.12.2026 ohne GTK und ohne echtes XFCE. (Beleg: `ablage.log:1`)
- Lucavis: GTK 3 ist nicht verfuegbar (python3-gi, gir1.2-gtk-3.0). (Beleg: `ablage.log:123`)
- wmctrl und xprop waren Stubs; der Code, der sie aufruft, ist der echte. (Beleg: `bilderrahmen.log:3`)
- qemu-system-x86_64 war ein Stub in /tmp/bootstub: er schreibt ein Protokoll (Beleg: `boot-test.log:2`)
- Bewertung sind echt. Ein echter QEMU-Boot lief hier nicht. (Beleg: `boot-test.log:4`)
- xfconf-query und secret-tool waren Stubs in /tmp/evestub. (Beleg: `eve.log:3`)
- xfconf-query und pactl waren Stubs in /tmp/fokusbin; sie merken sich Werte in (Beleg: `fokus.log:2`)
- wmctrl und die Programme waren Stubs in /tmp/sitzbin; sie schreiben nach (Beleg: `sitzung.log:2`)

## So entsteht dieser Bericht

```
bash os/scripts/bericht.sh
```

Der Bericht liest nur: `model.py`, das Log des Pruefungslaufs, das Log
des Trockenlaufs, `SHA256SUMS`, die `--help` der Apps und die Logs in
`pruefungen/`. Er schreibt keine Zahl, die nicht in einer dieser Quellen
steht. Ist der Pruefungslauf rot, schreibt er "Pruefungen rot" und endet
mit Exit 1.
