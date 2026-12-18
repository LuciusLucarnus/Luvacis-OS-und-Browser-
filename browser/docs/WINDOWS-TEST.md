# Windows-Prüfliste für Lucavis Browser 1.15.0

**Das ist eine Anleitung, kein Beleg.** Die Schritte wurden in der Build-Umgebung unter Linux
nicht ausgeführt. Wer sie ausführt, trägt das Ergebnis selbst ein (Datum, Windows-Version,
Beobachtung, Screenshot).

Geprüft wird `release\Lucavis-Browser-1.15.0-portable.exe`
(110.356.711 Bytes, SHA-256 `c4e0c7b689a1e6204c8c93c82547ca01b017ef5784b7c37540f0be26bbef7641`).

Vorher: ein frisches Windows-Konto oder `%APPDATA%\Lucavis Browser` umbenennen, damit kein
vorbereitetes Profil den Test verfälscht. Für Schritt 5 vorher eine Seite als App anlegen
(Strg+Alt+A).

---

## 1. Start

**Aktion:** Die portable Exe doppelklicken. Nicht als Administrator starten.

**Was zu sehen sein soll:** Nach wenigen Sekunden ein Fenster mit dem Titel „Lucavis Browser“, ein
neuer Tab, Adresszeile und Seitenleiste. `https://example.com` eintippen, Enter: Die Seite wird
geladen.

**Was als Fehler gilt:** Kein Fenster nach 30 Sekunden, eine Fehlermeldung, eine leere Oberfläche,
oder Windows verlangt Administratorrechte. Ein einmaliger SmartScreen-Dialog ist kein Fehler, siehe
Schritt 2.

**Ergebnis:** ☐ bestanden ☐ Fehler: ______________________

---

## 2. SmartScreen-Warnung

**Aktion:** Denselben Start wiederholen, nachdem Windows die Datei als „unbekannt“ eingestuft hat
(z. B. Download aus dem Internet oder Kopie auf einen anderen Rechner).

**Was zu sehen sein soll:** „Windows hat den Start dieser App verhindert“ bzw. „Unbekannter
Herausgeber“. Nach **Weitere Informationen → Trotzdem ausführen** startet Lucavis Browser normal.
Die Warnung verschwindet danach für diese Datei.

**Was als Fehler gilt:** Es gibt keinen Weg, die App zu starten (kein „Trotzdem ausführen“), die
Warnung erscheint bei jedem Start erneut, oder Windows blockiert die Datei dauerhaft. Wenn gar keine
Warnung erscheint, ist das kein Fehler – dann notieren: „keine SmartScreen-Warnung“.

**Ergebnis:** ☐ Warnung wie erwartet ☐ keine Warnung ☐ Fehler: ______________________

---

## 3. Standardbrowser-Registrierung

**Aktion:** In Lucavis Browser `Strg + ,` öffnen (Einstellungen). Den angezeigten
Standardbrowser-Status notieren. Dann „Als Standard festlegen“ klicken. Danach in Windows:
**Einstellungen → Apps → Standard-Apps** (Windows 11) bzw. **Standard-Apps → Standard-Apps nach
Protokoll** (Windows 10) nachsehen, ob Lucavis Browser bei HTTP und HTTPS steht.

**Was zu sehen sein soll:** Lucavis Browser erscheint in der Windows-Auswahl für HTTP und HTTPS.
Der Status in den Einstellungen wechselt auf „Standard“ oder erklärt ehrlich, dass Windows noch
einen anderen Browser führt. Ein Klick auf einen Link öffnet danach Lucavis Browser.

**Was als Fehler gilt:** Lucavis Browser fehlt in der Windows-Auswahl, „Als Standard festlegen“
tut sichtbar nichts, oder die App behauptet „Standard“, während Windows weiterhin Edge öffnet.
(Die letzte Prüfung ist der Link-Test in Schritt 4.)

**Ergebnis:** ☐ bestanden ☐ Fehler: ______________________

---

## 4. Link-Übergabe aus einem anderen Programm

**Aktion:** Lucavis Browser schließen. In einem anderen Programm einen echten Link öffnen, zum
Beispiel in Discord, Outlook, Word (Strg+Klick) oder in der Eingabeaufforderung:

```bat
start https://example.com
```

Den Test einmal bei geschlossenem und einmal bei laufendem Lucavis Browser wiederholen.

**Was zu sehen sein soll:** Bei geschlossenem Browser startet ein normales Fenster mit dem Link
als Tab. Bei laufendem Browser kommt das vorhandene normale Fenster nach vorn und bekommt einen
neuen Tab. Kein privates Fenster und kein Seiten-App-Fenster.

**Was als Fehler gilt:** Der Link öffnet Edge oder ein anderes Programm, die App startet ohne den
Link, der Link landet in einem privaten oder App-Fenster, oder es entsteht ein Fenster ohne
Tab-Streifen.

**Ergebnis:** ☐ bestanden ☐ Fehler: ______________________

---

## 5. Sprungliste

**Aktion:** Eine Seite als App anlegen (Strg+Alt+A, Name und Speichern bestätigen). Dann mit
Rechtsklick auf das Lucavis-Symbol in der Taskleiste die Sprungliste öffnen. Danach die Seiten-App
entfernen und die Sprungliste erneut öffnen.

**Was zu sehen sein soll:** Der Abschnitt „Lucavis Apps“ enthält die angelegte Seiten-App und den
Eintrag „Neues Fenster“. Ein Klick auf die Seiten-App öffnet ein eigenes Fenster ohne Adresszeile
und ohne Tab-Streifen; „Neues Fenster“ öffnet ein normales Browserfenster. Nach dem Entfernen ist
der App-Eintrag aus der Sprungliste verschwunden.

**Was als Fehler gilt:** Keine Sprungliste, ein veralteter Eintrag bleibt nach dem Entfernen stehen,
ein Klick tut nichts, oder die Seiten-App öffnet ein normales Browserfenster statt ihres eigenen.
Windows zeigt Sprunglisten je nach Einstellung erst nach einigen Starts – dann den Test wiederholen
und das notieren.

**Ergebnis:** ☐ bestanden ☐ Fehler: ______________________

---

## Gesamtergebnis

☐ Alle fünf Schritte bestanden → Windows-Abnahme für 1.15.0 erledigt.

☐ Fehler in Schritt ____. Beobachtung und Screenshot an den Maintainer schicken. Die Datei und die
SHA-256 aus dem Kopf dieser Seite mitschicken, damit klar ist, welcher Build geprüft wurde.
