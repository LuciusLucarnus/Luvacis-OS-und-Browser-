#!/usr/bin/env bash
# Installiert das mitgelieferte Quest-Paket und richtet das Quest-Repo ein.
#
#   bash /usr/local/share/lucavis/pakete/quest-installieren.sh
#
# Ohne root fragt das Skript nach dem Passwort (sudo) und startet sich selbst neu.
set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}")"
PAKET_DIR="$(dirname -- "$SCRIPT_PATH")"

log() { printf '==> %s\n' "$*"; }
die() { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

if ((EUID != 0)); then
    printf 'Das Quest-Paket braucht root. Frage nach dem Passwort ...\n'
    if ! command -v sudo >/dev/null 2>&1; then
        die "sudo fehlt. Starte das Skript als root: su -c 'bash $SCRIPT_PATH'"
    fi
    exec sudo -k bash "$SCRIPT_PATH" "$@"
fi

shopt -s nullglob
debs=("$PAKET_DIR"/Quest-*.deb)
shopt -u nullglob
if ((${#debs[@]} == 0)); then
    die "Kein Quest-*.deb in $PAKET_DIR. Das ISO enthaelt kein Quest-Paket."
fi
if ((${#debs[@]} > 1)); then
    printf 'Hinweis: mehrere Pakete gefunden. Nehme das erste: %s\n' "${debs[0]}"
fi
deb="${debs[0]}"

log "Installiere $(basename -- "$deb") ..."
if ! dpkg -i -- "$deb"; then
    log "dpkg meldet ein Problem. Hole fehlende Abhaengigkeiten ..."
    apt-get update || log "apt-get update ist gescheitert."
    apt-get -f install -y || die "Abhaengigkeiten liessen sich nicht installieren."
fi

if [[ -x /opt/Quest/quest ]]; then
    log "Quest ist installiert: /opt/Quest/quest"
else
    die "Nach der Installation fehlt /opt/Quest/quest. Das Paket ist nicht in Ordnung."
fi

if [[ -f /etc/apt/sources.list.d/quest.sources && -f /etc/apt/keyrings/quest.asc ]]; then
    log "Quest-Repo ist eingerichtet. Hole Paketlisten ..."
    apt-get update || log "apt-get update ist gescheitert. Spaeter erneut versuchen."
else
    log "Hinweis: Quest-Repo ist nicht eingerichtet (Dateien fehlen). Updates dann nur per Download."
fi

# Der Eintrag des Pakets wird ausgeblendet: Lucavis hat einen eigenen "Quest"-Eintrag.
if [[ -n "${SUDO_USER:-}" ]] && [[ -d "/home/$SUDO_USER" ]]; then
    ziel="/home/$SUDO_USER/.local/share/applications"
    mkdir -p -- "$ziel"
    cat >"$ziel/me.steenfatt.quest.desktop" <<'ENDE'
[Desktop Entry]
Type=Application
Name=Quest
Hidden=true
NoDisplay=true
X-Lucavis-Hinweis=Der Eintrag "Quest" von Lucavis startet das Paket oder die Web-App.
ENDE
    chown -R -- "$SUDO_USER":"$SUDO_USER" "$ziel" 2>/dev/null || true
    log "Doppelter Menueeintrag ausgeblendet fuer $SUDO_USER."
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi

log "Fertig. Quest startet jetzt ueber den Lucavis-Eintrag im Startmenue."
