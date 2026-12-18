# Kleine Belege – Lucavis Browser 1.15.0

Stand: 18. Dezember 2026. Diese Textbelege gehören zum Build nach dem Design-Pass
(`Lucavis-Browser-1.15.0-portable.exe`). Die Exe selbst, `node_modules/` und `release/` sind
nicht im Git; sie werden mit `npm run build` erzeugt.

- [`tests.txt`](tests.txt) – `npm test`: **206/206** grün, 0 Fehler, `TEST_EXIT=0`.
- [`check.txt`](check.txt) – `npm run check`: **Keine Probleme gefunden** (45 CommonJS-,
  25 ES-Module, 63 HTML-Kennungen, 49 Icons), `CHECK_EXIT=0`.
- [`paket.txt`](paket.txt) – Exe-Größe, SHA-256, asar-Größe/Hash, `diff -r src` = 0 Zeilen,
  Gegenprobe des in der Exe eingebetteten `app.asar`.
- [`ui-checks.txt`](ui-checks.txt) – Umfang der Oberflächenprüfung im Demo-Modus.
- [`../design/`](../design/README.md) – 13 Vorher-/Nachher-Bildpaare und Design-Notizen.
- [`../WINDOWS-TEST.md`](../WINDOWS-TEST.md) – Prüfliste für echten Windows-Start (Anleitung,
  kein Beleg; Windows konnte in der Build-Umgebung nicht ausgeführt werden).
