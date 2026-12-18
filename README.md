# Luvacis-OS-und-Browser-
A fast, private desktop OS built on Debian. Quiet like a workstation, easy like Windows: clear icons, a familiar taskbar and start menu, and none of the ads, accounts, tracking or forced updates. Free and local.

## LucavisOS (`os/`)

`os/` enthält LucavisOS: Overlay, Tests, Skripte, Doku und kleine Belege.
Build-Ausgaben, ISOs, Pakete und Caches sind per `.gitignore` ausgeschlossen.

Prüfen:

    bash os/scripts/pruefen.sh

Mehr: [os/README.md](os/README.md) und [os/HANDOFF.md](os/HANDOFF.md).

## What is in this repository

- `browser/` – **Lucavis Browser**: a quiet, local-first browser on Chromium/Electron (tabs, groups,
  reader, sidebar, tracker protection, panic button, adult-site lock). Version 1.15.0.
- `os/` – **LucavisOS**: the desktop OS (Overlay, tests, build scripts, documentation).

This repository is public. Secrets, tokens, private keys, personal data and build artifacts belong
nowhere in Git. `node_modules/`, `release/` packages (the portable Windows exe is about 110 MB) and
logs are ignored by `.gitignore`.

## Build and test the browser

Requirements: Node.js 20 or newer (Windows, macOS or Linux).

```bash
cd browser
npm ci
npm test            # 206 tests
npm run check       # syntax, IDs, icons, imports
npm run demo        # look at the UI without Electron: http://localhost:3003/?demo=1
npm start           # real Electron app
npm run build       # portable Windows exe -> release/Lucavis-Browser-1.15.0-portable.exe
```

More details, controls, local data paths and known limits are in [`browser/README.md`](browser/README.md).
The design pass (before/after screenshots, decisions, checks) is documented in
[`browser/docs/design/README.md`](browser/docs/design/README.md); current test, check and package
evidence is in [`browser/docs/beweis-1.15.0-lucavis/`](browser/docs/beweis-1.15.0-lucavis/).
Windows was not available in the build environment, so the five manual steps are in
[`browser/docs/WINDOWS-TEST.md`](browser/docs/WINDOWS-TEST.md).

## License and notes

- License: MIT, see [`browser/LICENSE`](browser/LICENSE).
- Visible product name: **Lucavis Browser**. Internal identifiers such as `nova-browser`,
  `nova.json`, `--nova-app` and `appId de.nova.browser` stay unchanged for compatibility.
- The browser stores everything locally; there are no accounts, telemetry or cloud sync.
