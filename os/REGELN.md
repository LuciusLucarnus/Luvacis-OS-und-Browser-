# Regeln für LucavisOS – windows-nah, ohne die Nachteile von Windows

Diese Regeln gelten ab Runde 29 für die Gestaltung und für alle weiteren
Runden. Windows ist das Vorbild für das Bedienmuster: Taskleiste unten,
Startmenü, klare Symbole, Fensterknöpfe rechts. Die Nachteile von Windows
kommen nicht mit.

1. **Keine Werbung, keine Empfehlungen, keine Tipps.** Das Startmenü und die
   Suche zeigen nur Programme, die auf dem Rechner installiert sind. Keine
   Vorschläge von außen, keine „empfohlenen“ Apps, keine Werbekacheln.
2. **Kein Konto-Zwang, keine Anmeldung, keine Cloud-Bindung.** Das
   Startmenü hat keinen Konto-Bereich. Programme werden lokal gestartet.
3. **Kein Tracking, keine Telemetrie, keine Aufzeichnung im Hintergrund.**
   Keine Telemetrie-Schlüssel in `.desktop`-Dateien, kein Dienst, der
   Eingaben oder Bildschirminhalte mitschreibt (kein Recall).
4. **Keine Bloatware, keine vorinstallierten Werbe-Apps, keine Spiele.**
   Neue Einträge sind Lucavis-Programme oder klare Systemwerkzeuge.
5. **Keine erzwungenen Updates und keine Neustart-Hinweise.** Updates laufen
   nur, wenn du in „Aktualisieren“ nachsiehst. Im Autostart steht kein
   Update-Befehl.
6. **Keine Microsoft-Logos, Namen oder Dateien.** Übernommen wird nur das
   vertraute Bedienmuster. Die Symbole sind eigene SVGs im Lucavis-Design.
7. **Schnell, lokal, ruhig, kostenlos.** Keine neuen Laufzeit-Abhängigkeiten;
   alles nutzt, was im Debian/XFCE-ISO schon da ist.

## Wie die Regeln geprüft werden

- `overlay/usr/local/lib/lucavis/lucavis_core/desktop_regeln.py` hält die
  Regeln und die Verbotslisten als Code.
- `tests/test_runde29.py` prüft jede `.desktop`-Datei im Overlay und jede
  Autostart-Datei gegen die Listen: kein Telemetrie-/Werbeschlüssel, kein
  Netzbefehl in `Exec`, kein Spiel-Eintrag, kein automatischer Update-Start.
- Dieselben Tests prüfen, dass Startmenü und Systembereich nur lokale
  Programme und Befehle nutzen (kein `urllib`, `socket`, `webbrowser`).
