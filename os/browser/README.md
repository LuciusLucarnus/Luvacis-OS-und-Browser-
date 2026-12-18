# browser/

Hier gehoert genau **eine** Datei hinein: das Paket des neuen Browsers.

    Lucavis-<version>-amd64.deb

Zum Beispiel, aus dem Browser-Chat:

    Lucavis-1.11.0-amd64.deb     101.372.028 Bytes

**Ohne diese Datei bricht das Skript ab.** Das ist Absicht: es gibt dann keinen
Ersatz, und Firefox bleibt der Platzhalter fuer `http`, `https` und `html`.
Das Skript aendert in diesem Fall nichts an den Einstellungen.

## Installieren

    sudo bash os/scripts/neutralen-browser-ersetzen.sh

Das Skript

1. sucht genau ein `Lucavis-*.deb` in diesem Ordner. Kein Paket: Fehlermeldung,
   Abbruch mit Code 1. Mehr als ein Paket: Fehlermeldung mit der Liste.
2. prueft die Groesse, wenn die Datei `Lucavis-1.11.0-amd64.deb` heisst.
   Weicht sie von 101.372.028 Bytes ab, kommt eine Warnung (kaputter Download).
3. installiert das Paket mit `dpkg -i` und braucht dafuer root.
4. liest den Namen der `.desktop`-Datei aus dem Paket,
5. setzt ihn als Standard fuer `x-scheme-handler/http`,
   `x-scheme-handler/https` und `text/html`,
6. zeigt die Kontrolle mit `xdg-mime query default`.

## Voraussetzungen an das Paket

- Dateiname beginnt mit `Lucavis-` und endet mit `.deb`.
- Das Paket enthaelt genau eine Datei `/usr/share/applications/*.desktop`.
- Das Programm im Paket heisst `lucavis-browser`, damit `lucavis-quest` ein
  eigenes App-Fenster oeffnen kann (`lucavis-browser --app=<url>`).
- Abhaengigkeiten sind im Paket oder im Image schon da.

Das Paket selbst wird hier **nicht** gebaut und nicht entpackt.
