#!/usr/bin/env bash
# Installiert den neuen Lucavis-Browser aus os/browser/ und macht ihn zum
# Standard fuer http, https und html.
#
#   sudo bash os/scripts/neutralen-browser-ersetzen.sh
#   bash os/scripts/neutralen-browser-ersetzen.sh --root /tmp/wurzel --paket /tmp/Lucavis-test.deb
#
# --root schreibt in ein Ersatz-Wurzelverzeichnis. Das braucht kein root und
# laesst das echte System in Ruhe. Statt "dpkg -i" entpackt dann "dpkg-deb -x",
# und statt "xdg-mime" wird dessen Datei mimeapps.list direkt geschrieben
# (wenn xdg-mime fehlt).
#
# Fehlt das Paket Lucavis-*.deb oder hat es die falsche Groesse, sagt das Skript
# das deutlich und aendert nichts. Firefox bleibt dann der Platzhalter. Diese
# Luecke steht auch in os/HANDOFF.md.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LUCAVIS_DIR="$(dirname -- "$SCRIPT_DIR")"
readonly SCRIPT_DIR LUCAVIS_DIR
readonly BROWSER_DIR="${LUCAVIS_BROWSER_DIR:-$LUCAVIS_DIR/browser}"
readonly FALLBACK_DESKTOP="lucavis-browser.desktop"
readonly MIME_TYPEN=("x-scheme-handler/http" "x-scheme-handler/https" "text/html")
# Bekannte Datei aus dem Browser-Chat. Nur zur Pruefung der Groesse.
readonly KNOWN_DEB="Lucavis-1.11.0-amd64.deb"
readonly KNOWN_BYTES=101372028

ROOT=""
PAKET=""

log() { printf '==> %s\n' "$*"; }
die() { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

hilfe() {
    cat <<'HILFE'
Lucavis-Browser installieren und als Standard setzen.

  sudo bash os/scripts/neutralen-browser-ersetzen.sh
  bash os/scripts/neutralen-browser-ersetzen.sh --root DIR --paket DATEI

  --root DIR     in ein Ersatz-Wurzelverzeichnis schreiben (kein root noetig)
  --paket DATEI  dieses .deb nehmen statt Lucavis-*.deb in os/browser/
  --hilfe        diese Hilfe

Ohne --root wird das Paket mit dpkg installiert. Das braucht root.
HILFE
}

while (($#)); do
    case "$1" in
        --root)
            [[ $# -ge 2 ]] || die "--root braucht ein Verzeichnis."
            ROOT="$2"
            shift 2
            ;;
        --paket)
            [[ $# -ge 2 ]] || die "--paket braucht eine Datei."
            PAKET="$2"
            shift 2
            ;;
        --hilfe|--help|-h)
            hilfe
            exit 0
            ;;
        *)
            die "Unbekannte Option: $1. Erlaubt sind --root, --paket und --hilfe."
            ;;
    esac
done
readonly ROOT PAKET

als_nutzer() {
    if ((EUID == 0)) && [[ -n "${SUDO_USER:-}" ]] && [[ "${SUDO_USER}" != "root" ]]; then
        sudo -u "$SUDO_USER" -- "$@"
    else
        "$@"
    fi
}

find_deb() {
    local -a debs=()
    if [[ -n "$PAKET" ]]; then
        [[ -f "$PAKET" ]] || die "Das Paket fehlt: $PAKET"
        case "$PAKET" in
            *.deb) ;;
            *) die "Das ist kein .deb: $PAKET" ;;
        esac
        printf '%s\n' "$PAKET"
        return 0
    fi
    shopt -s nullglob
    debs=("$BROWSER_DIR"/Lucavis-*.deb)
    shopt -u nullglob
    if ((${#debs[@]} == 0)); then
        cat >&2 <<EOF
FEHLER: Kein Paket Lucavis-*.deb in $BROWSER_DIR gefunden.

Damit fehlt der neue Browser. Firefox bleibt der Platzhalter fuer http, https
und html. Nichts wurde geaendert.

So geht es weiter:
  1. Das Paket Lucavis-*.deb nach os/browser/ legen.
  2. Dieses Skript erneut starten.
Die Luecke ist in os/HANDOFF.md eingetragen.
EOF
        exit 1
    fi
    if ((${#debs[@]} > 1)); then
        printf 'FEHLER: Mehrere Pakete gefunden:\n' >&2
        printf '  %s\n' "${debs[@]}" >&2
        die "Waehle eines mit LUCAVIS_BROWSER_DIR oder lege nur ein Paket ab."
    fi
    printf '%s\n' "${debs[0]}"
}

pruefe_groesse() {
    local deb="$1" bytes
    [[ "$(basename -- "$deb")" == "$KNOWN_DEB" ]] || return 0
    bytes="$(stat -c %s -- "$deb")"
    if [[ "$bytes" != "$KNOWN_BYTES" ]]; then
        cat >&2 <<EOF
FEHLER: $KNOWN_DEB hat $bytes Bytes, erwartet sind $KNOWN_BYTES.

Das Paket ist unvollstaendig oder eine andere Version. Nichts wurde geaendert.
Lade $KNOWN_DEB neu herunter und lege es wieder in $BROWSER_DIR ab.
EOF
        exit 1
    fi
    log "Groesse passt: $bytes Bytes."
}

detect_desktop_id() {
    local deb="$1" name=""
    if command -v dpkg-deb >/dev/null 2>&1; then
        name="$(dpkg-deb -c -- "$deb" \
            | awk '{print $6}' \
            | sed -n 's#^\./usr/share/applications/##p' \
            | grep -m1 '\.desktop$' || true)"
    fi
    if [[ -z "$name" ]]; then
        printf '%s\n' "$FALLBACK_DESKTOP"
        return 0
    fi
    printf '%s\n' "$name"
}

# ---- Ersatz-Wurzelverzeichnis ----------------------------------------

setze_mimeapps() {
    local datei="$1" mime="$2" desktop="$3"
    mkdir -p -- "$(dirname -- "$datei")"
    touch -- "$datei"
    if grep -q "^${mime}=" "$datei"; then
        sed -i "s|^${mime}=.*|${mime}=${desktop}|" -- "$datei"
        return 0
    fi
    if ! grep -q '^\[Default Applications\]$' "$datei"; then
        printf '\n[Default Applications]\n' >>"$datei"
    fi
    sed -i "/^\[Default Applications\]$/a ${mime}=${desktop}" -- "$datei"
}

gelesen_mime() {
    local datei="$1" mime="$2"
    [[ -f "$datei" ]] || return 0
    # | als Trenner: der MIME-Typ enthaelt einen Schraegstrich.
    sed -n "s|^${mime}=||p" -- "$datei" | head -n1 || true
}

fake_root() {
    local deb="$1" desktop mime datei mime_datei
    [[ -d "$ROOT" ]] || die "Das Ersatz-Wurzelverzeichnis fehlt: $ROOT"
    command -v dpkg-deb >/dev/null 2>&1 \
        || die "dpkg-deb fehlt. Ein .deb entpacken braucht dpkg-deb (Paket dpkg)."

    mkdir -p -- "$ROOT/usr/share/applications" "$ROOT/usr/bin" "$ROOT/home/.config"
    # Eine alte Datei wird ersetzt, nicht daneben gelegt.
    for datei in "$ROOT/usr/share/applications/lucavis-browser.desktop" \
        "$ROOT/usr/bin/lucavis-browser" "$ROOT/usr/local/bin/lucavis-browser"; do
        if [[ -e "$datei" ]]; then
            log "Alte Datei entfernt: ${datei#"$ROOT"}"
            rm -f -- "$datei"
        fi
    done

    log "Entpacke das Paket nach $ROOT (dpkg-deb -x, kein root) ..."
    dpkg-deb -x -- "$deb" "$ROOT" || die "dpkg-deb -x ist gescheitert."

    desktop="$(detect_desktop_id "$deb")"
    [[ -f "$ROOT/usr/share/applications/$desktop" ]] \
        || die "Im Paket fehlt /usr/share/applications/$desktop."
    log "Menueeintrag: /usr/share/applications/$desktop"

    mime_datei="$ROOT/home/.config/mimeapps.list"
    for mime in "${MIME_TYPEN[@]}"; do
        if command -v xdg-mime >/dev/null 2>&1; then
            HOME="$ROOT/home" XDG_CONFIG_HOME="$ROOT/home/.config" \
                xdg-mime default "$desktop" "$mime" \
                || die "xdg-mime konnte $mime nicht auf $desktop setzen."
            log "Standard fuer $mime gesetzt (xdg-mime)."
        else
            setze_mimeapps "$mime_datei" "$mime" "$desktop"
            log "Standard fuer $mime gesetzt (mimeapps.list, xdg-mime fehlt)."
        fi
    done

    printf '\nKontrolle im Ersatz-Wurzelverzeichnis:\n'
    printf '  Datei %s: %s\n' "$desktop" \
        "$([[ -f "$ROOT/usr/share/applications/$desktop" ]] && echo da || echo fehlt)"
    printf '  Programm %s: %s\n' "/usr/bin/lucavis-browser" \
        "$([[ -x "$ROOT/usr/bin/lucavis-browser" ]] && echo ausfuehrbar || echo fehlt)"
    for mime in "${MIME_TYPEN[@]}"; do
        printf '  %-24s %s\n' "$mime" "$(gelesen_mime "$mime_datei" "$mime")"
    done
    printf '\nFertig (Trockenlauf). Das echte System wurde nicht geaendert.\n'
}

# ---- Echte Installation ----------------------------------------------

echte_installation() {
    local deb="$1" desktop mime aktuell
    ((EUID == 0)) \
        || die "Das Paket muss als root installiert werden. Starte: sudo bash ${BASH_SOURCE[0]}"

    log "Installiere das Paket ..."
    dpkg -i -- "$deb" || die "dpkg -i ist gescheitert. Fehlende Abhaengigkeiten: apt-get -f install"

    desktop="$(detect_desktop_id "$deb")"
    log "Desktop-Datei: $desktop"
    [[ -f "/usr/share/applications/$desktop" ]] \
        || log "Hinweis: /usr/share/applications/$desktop fehlt. Erwartet wird der Name aus dem Paket."

    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database -q /usr/share/applications || true
    fi

    for mime in "${MIME_TYPEN[@]}"; do
        als_nutzer xdg-mime default "$desktop" "$mime" \
            || die "xdg-mime konnte $mime nicht auf $desktop setzen."
        log "Standard fuer $mime gesetzt."
    done

    printf '\nKontrolle:\n'
    for mime in "${MIME_TYPEN[@]}"; do
        aktuell="$(als_nutzer xdg-mime query default "$mime" || true)"
        printf '  %-24s %s\n' "$mime" "${aktuell:-<leer>}"
    done
    printf '\nFertig. Quest nutzt den neuen Browser, wenn er als lucavis-browser im PATH liegt.\n'
}

main() {
    local deb
    deb="$(find_deb)"
    log "Paket: $deb"
    pruefe_groesse "$deb"
    if [[ -n "$ROOT" ]]; then
        fake_root "$deb"
        return 0
    fi
    echte_installation "$deb"
}

main "$@"
