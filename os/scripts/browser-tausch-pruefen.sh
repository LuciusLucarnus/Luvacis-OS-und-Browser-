#!/usr/bin/env bash
# Prueft den Browser-Tausch mit einem Testpaket, ohne das echte System anzufassen.
#
#   bash os/scripts/browser-tausch-pruefen.sh
#
# 1. Baut ein Testpaket Lucavis-0.0.1-test-amd64.deb (dpkg-deb; ohne dpkg-deb mit
#    ar und tar von Hand).
# 2. Laesst neutralen-browser-ersetzen.sh mit --root gegen ein
#    Ersatz-Wurzelverzeichnis laufen.
# 3. Kontrolliert Menueeintrag, Programm, die drei Link-Typen und die alte Datei.
# 4. Kontrolliert die Abbruche: fehlendes Paket und falsche Groesse.
#
# Ausgabe ist das Protokoll. Fehler: Ausgabe nennt sie, Rueckgabewert ist 1.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LUCAVIS_DIR="$(dirname -- "$SCRIPT_DIR")"
readonly SCRIPT_DIR LUCAVIS_DIR
readonly WECHSEL="$SCRIPT_DIR/neutralen-browser-ersetzen.sh"
readonly ARBEIT="${LUCAVIS_TEST_DIR:-$LUCAVIS_DIR/build-trockenlauf/browser-test}"
readonly QUELLE="$ARBEIT/paket"
readonly PAKET="$ARBEIT/deb/Lucavis-0.0.1-test-amd64.deb"
readonly ROOT="$ARBEIT/root"
readonly MIME_LISTE="$ROOT/home/.config/mimeapps.list"
readonly MIME_TYPEN=("x-scheme-handler/http" "x-scheme-handler/https" "text/html")

fehler=0
log() { printf '==> %s\n' "$*"; }
ok() { printf '  [ok] %s\n' "$*"; }
nicht_ok() { printf '  [FEHLER] %s\n' "$*"; fehler=$((fehler + 1)); }

baue_paket_ar() {
    local quelle="$1" ziel="$2" tmp
    tmp="$(mktemp -d)"
    printf '2.0\n' >"$tmp/debian-binary"
    ( cd -- "$quelle/DEBIAN" && tar --owner=0 --group=0 --numeric-owner -czf "$tmp/control.tar.gz" . )
    ( cd -- "$quelle" && tar --owner=0 --group=0 --numeric-owner -czf "$tmp/data.tar.gz" ./usr )
    ( cd -- "$tmp" && ar rc "$ziel" debian-binary control.tar.gz data.tar.gz )
    rm -rf -- "$tmp"
}

baue_paket() {
    rm -rf -- "$QUELLE"
    mkdir -p -- "$QUELLE/DEBIAN" "$QUELLE/usr/bin" "$QUELLE/usr/share/applications"
    cat >"$QUELLE/DEBIAN/control" <<'CONTROL'
Package: lucavis-browser
Version: 0.0.1
Section: web
Priority: optional
Architecture: amd64
Maintainer: Lucavis Test <test@example.invalid>
Description: Testpaket fuer den Browser-Tausch
 Platzhalter. Kein echter Browser, nur fuer die Pruefung des Austauschs.
CONTROL
    cat >"$QUELLE/usr/bin/lucavis-browser" <<'START'
#!/bin/sh
# Testpaket: gibt die Adresse aus, statt einen Browser zu starten.
printf 'Lucavis-Browser (Testpaket): %s\n' "${1:-<keine Adresse>}"
START
    chmod 0755 "$QUELLE/usr/bin/lucavis-browser"
    cat >"$QUELLE/usr/share/applications/lucavis-browser.desktop" <<'EINTRAG'
[Desktop Entry]
Type=Application
Name=Lucavis Browser (Testpaket)
Comment=Testpaket fuer den Browser-Tausch
Exec=lucavis-browser %U
Icon=web-browser
Terminal=false
Categories=Network;WebBrowser;
MimeType=x-scheme-handler/http;x-scheme-handler/https;text/html;
EINTRAG
    mkdir -p -- "$(dirname -- "$PAKET")"
    if [[ "${LUCAVIS_ERZWINGE_AR:-0}" == 1 ]] || ! command -v dpkg-deb >/dev/null 2>&1; then
        baue_paket_ar "$QUELLE" "$PAKET"
        log "Testpaket mit ar und tar gebaut (ohne dpkg-deb)."
    else
        dpkg-deb --build --root-owner-group "$QUELLE" "$PAKET" >/dev/null
        log "Testpaket mit dpkg-deb gebaut."
    fi
    [[ -f "$PAKET" ]] || { nicht_ok "Testpaket fehlt: $PAKET"; return 1; }
    ok "Testpaket: $(basename -- "$PAKET"), $(stat -c %s -- "$PAKET") Bytes, SHA-256 $(sha256sum -- "$PAKET" | cut -c1-16)…"
    if command -v dpkg-deb >/dev/null 2>&1; then
        dpkg-deb -I -- "$PAKET" 2>/dev/null | sed -n 's/^ Package: /     Paket: /p'
        dpkg-deb -c -- "$PAKET" 2>/dev/null | awk '{print "     " $6}' || true
    fi
}

alter_stand() {
    # Alte Dateien anlegen: der Wechsel muss sie ersetzen, nicht daneben legen.
    mkdir -p -- "$ROOT/usr/share/applications" "$ROOT/usr/bin"
    printf '[Desktop Entry]\nName=Alter Lucavis-Browser\nALTE-DATEI\n' \
        >"$ROOT/usr/share/applications/lucavis-browser.desktop"
    printf '#!/bin/sh\necho ALTE-DATEI\n' >"$ROOT/usr/bin/lucavis-browser"
    chmod 0755 "$ROOT/usr/bin/lucavis-browser"
    ok "Alter Stand angelegt (ALTE-DATEI in Menueeintrag und Programm)."
}

pruefe_ergebnis() {
    local mime wert anzahl
    if [[ -f "$ROOT/usr/share/applications/lucavis-browser.desktop" ]] \
        && grep -q 'Testpaket' "$ROOT/usr/share/applications/lucavis-browser.desktop"; then
        ok "Menueeintrag ist da und wurde ersetzt."
    else
        nicht_ok "Menueeintrag fehlt oder ist noch der alte."
    fi
    anzahl="$(find "$ROOT/usr/share/applications" -maxdepth 1 -name 'lucavis-browser.desktop' | wc -l)"
    if [[ "$anzahl" == 1 ]]; then
        ok "Genau eine Menue-Datei (keine Doppelung)."
    else
        nicht_ok "Menue-Datei kommt $anzahl mal vor."
    fi
    if [[ -x "$ROOT/usr/bin/lucavis-browser" ]] \
        && [[ "$("$ROOT/usr/bin/lucavis-browser" https://example.org 2>/dev/null)" == *"https://example.org"* ]]; then
        ok "Programm ist da, ausfuehrbar und nimmt eine Adresse."
    else
        nicht_ok "Programm fehlt, ist nicht ausfuehrbar oder nimmt keine Adresse."
    fi
    for mime in "${MIME_TYPEN[@]}"; do
        wert="$(sed -n "s|^${mime}=||p" "$MIME_LISTE" 2>/dev/null | head -n1 || true)"
        if [[ "$wert" == "lucavis-browser.desktop" ]]; then
            ok "Standard fuer $mime: $wert"
        else
            nicht_ok "Standard fuer $mime ist '${wert:-<leer>}'."
        fi
    done
}

pruefe_abbruch() {
    local ausgabe
    log "Abbruch bei fehlendem Paket (Vorgabeordner leer)"
    if ausgabe="$(LUCAVIS_BROWSER_DIR="$ARBEIT/leer" bash "$WECHSEL" --root "$ROOT" 2>&1)"; then
        nicht_ok "Der Wechsel lief ohne Paket durch."
    elif [[ "$ausgabe" == *"Kein Paket Lucavis-*.deb"* ]]; then
        ok "Klare Meldung: kein Paket im Ordner."
    else
        nicht_ok "Meldung ohne 'Kein Paket Lucavis-*.deb': $ausgabe"
    fi

    log "Abbruch bei fehlender Datei (--paket)"
    if ausgabe="$(bash "$WECHSEL" --root "$ROOT" --paket "$ARBEIT/fehlt.deb" 2>&1)"; then
        nicht_ok "Der Wechsel lief mit fehlender Datei durch."
    elif [[ "$ausgabe" == *"Das Paket fehlt"* ]]; then
        ok "Klare Meldung: Paket fehlt."
    else
        nicht_ok "Meldung ohne 'Das Paket fehlt': $ausgabe"
    fi

    log "Abbruch bei falscher Groesse"
    local falsch="$ARBEIT/deb/Lucavis-1.11.0-amd64.deb"
    mkdir -p -- "$(dirname -- "$falsch")"
    dd if=/dev/zero of="$falsch" bs=4096 count=1 status=none
    if ausgabe="$(bash "$WECHSEL" --root "$ROOT" --paket "$falsch" 2>&1)"; then
        nicht_ok "Der Wechsel lief mit falscher Groesse durch."
    elif [[ "$ausgabe" == *"erwartet sind 101372028"* ]]; then
        ok "Klare Meldung: falsche Groesse, Abbruch."
    else
        nicht_ok "Meldung ohne Groessenangabe: $ausgabe"
    fi
    if grep -q 'Testpaket' "$ROOT/usr/share/applications/lucavis-browser.desktop"; then
        ok "Nach den Abbruchen ist der gute Stand unveraendert."
    else
        nicht_ok "Ein Abbruch hat den Stand veraendert."
    fi
    rm -f -- "$falsch"
}

main() {
    umask 022
    printf 'Lucavis: Browser-Tausch mit Testpaket\n'
    printf 'Datum: %s\n' "$(date '+%d.%m.%Y %H:%M')"
    printf 'Arbeitsordner: %s\n\n' "$ARBEIT"
    mkdir -p -- "$ARBEIT"

    log "1) Testpaket bauen"
    baue_paket

    log "2) Alter Stand und Ersatz-Wurzelverzeichnis"
    rm -rf -- "$ROOT"
    mkdir -p -- "$ROOT"
    alter_stand

    log "3) Wechsel gegen das Ersatz-Wurzelverzeichnis"
    bash "$WECHSEL" --root "$ROOT" --paket "$PAKET"

    log "4) Kontrolle"
    pruefe_ergebnis

    log "5) Abbruche"
    pruefe_abbruch

    printf '\n'
    if ((fehler > 0)); then
        printf '%d Pruefung(en) sind fehlgeschlagen.\n' "$fehler" >&2
        exit 1
    fi
    printf 'Alle Pruefungen sind gruen. Das echte System wurde nicht geaendert.\n'
}

main "$@"
