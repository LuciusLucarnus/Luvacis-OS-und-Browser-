#!/usr/bin/env bash
# Baut das Lucavis-ISO: Debian-Live-12.11.0-XFCE als Basis, das Overlay als Lucavis.
#
#   bash os/scripts/build.sh                # echtes ISO (laedt 2,9 GB)
#   bash os/scripts/build.sh --trockenlauf  # kleiner Testbaum, kein root
#
# Der Trockenlauf bildet das Debian-ISO mit Platzhaltern nach (live/, isolinux/,
# boot/grub/, EFI/boot/, casper/), kopiert das Overlay hinein, baut das
# Squashfs und beide ISOs (BIOS und UEFI). Er braucht xorriso und mksquashfs,
# aber kein Debian-ISO und kein root. Ergebnis: os/build-trockenlauf/.
#
# Ergebnis in os/build/:
#   lucavisos-1.0-bios.iso   (BIOS/CSM)
#   lucavisos-1.0-uefi.iso   (UEFI)
#   SHA256SUMS
#
# Platz: etwa 15 GB. Offene Dateien: mksquashfs und unsquashfs brauchen viele
# Dateien gleichzeitig. In Umgebungen mit kleinem Datei-Limit (ulimit -n)
# bricht der Bau ab. Dann auf einem Rechner mit normalem Limit bauen.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LUCAVIS_DIR="$(dirname -- "$SCRIPT_DIR")"
readonly SCRIPT_DIR LUCAVIS_DIR
readonly OVERLAY_DIR="$LUCAVIS_DIR/overlay"

log() { printf '==> %s\n' "$*"; }
die() { printf '\nFEHLER: %s\n' "$*" >&2; exit 1; }

LUCAVIS_TROCKENLAUF="${LUCAVIS_TROCKENLAUF:-0}"
while (($#)); do
    case "$1" in
        --trockenlauf)
            LUCAVIS_TROCKENLAUF=1
            ;;
        --hilfe|--help|-h)
            cat <<'HILFE'
Lucavis-ISO bauen.

  bash os/scripts/build.sh                echtes ISO (laedt 2,9 GB, braucht 15 GB Platz)
  bash os/scripts/build.sh --trockenlauf  kleiner Testbaum, kein root, kein Download

Der Trockenlauf braucht xorriso, mksquashfs und sha256sum, aber kein Debian-ISO.
Ergebnis: os/build-trockenlauf/ mit BIOS-ISO, UEFI-ISO und SHA256SUMS.

USB-faehig: das BIOS-ISO bekommt -isohybrid-mbr und -isohybrid-gpt-basdat.
Die MBR-Datei isohdpfx.bin steckt im Debian-Paket isolinux; build.sh laedt und
entpackt das Paket ohne root nach build/. Fehlt die Datei, baut das ISO ohne
Hybrid weiter und sagt das. Eigene Datei: LUCAVIS_ISOHDPFX=/pfad/isohdpfx.bin.
Anderer Spiegel: LUCAVIS_ISOLINUX_DEB_URL=... Anderer Ausgabeordner:
LUCAVIS_BUILD_DIR=/pfad.
HILFE
            exit 0
            ;;
        *)
            die "Unbekannte Option: $1. Erlaubt sind --trockenlauf und --hilfe."
            ;;
    esac
    shift
done
readonly LUCAVIS_TROCKENLAUF

if ((LUCAVIS_TROCKENLAUF)); then
    readonly BUILD_DIR="${LUCAVIS_BUILD_DIR:-$LUCAVIS_DIR/build-trockenlauf}"
else
    readonly BUILD_DIR="${LUCAVIS_BUILD_DIR:-$LUCAVIS_DIR/build}"
fi

readonly ISO_FILE="debian-live-12.11.0-amd64-xfce.iso"
# 12.11.0 ist nicht mehr "current" (dort liegt inzwischen Debian 13).
# Das ISO liegt im Debian-Archiv. Die Pruefsumme stammt aus der dortigen
# SHA256SUMS-Datei.
readonly ISO_URL="https://cdimage.debian.org/cdimage/archive/12.11.0-live/amd64/iso-hybrid/$ISO_FILE"
readonly ISO_SHA256="ed3644332d10d8804d58f64e9fd9471bdfa71f60f2c2704f5c9d70531b070f69"
readonly ISO_PATH="$BUILD_DIR/$ISO_FILE"

readonly ISO_ROOT="$BUILD_DIR/iso"
readonly ROOTFS="$BUILD_DIR/rootfs"
readonly OUT_BIOS="$BUILD_DIR/lucavisos-1.0-bios.iso"
readonly OUT_UEFI="$BUILD_DIR/lucavisos-1.0-uefi.iso"
readonly SUMS="$BUILD_DIR/SHA256SUMS"

# Quest: offizielles Linux-Paket (amd64). Quelle: https://quest.app/de/download/
readonly QUEST_BUILD_DIR="$BUILD_DIR/quest"
readonly QUEST_PAYLOAD_REL="/usr/local/share/lucavis/pakete"
readonly QUEST_DEB_URL="https://quest.app/api/download?platform=linux&format=deb&lang=de"
readonly QUEST_ARCHIVE_URL="https://packages.quest.app/linux/"
readonly QUEST_APT_SOURCES_URL="https://packages.quest.app/linux/install/quest.sources"
readonly QUEST_REPO_KEY_URL="https://packages.quest.app/linux/keys/quest.asc"
readonly QUEST_KEY_FINGERPRINT="608169BD011970FB902E2DEC0593D4AF3D1AC96E"

# ArtCraft Launcher 0.20.9 (offizielles GitHub-Release, am 9.12.2026 geladen).
# AppImage x86_64, 24.095.224 Bytes, SHA-256 geprueft. Das AppImage braucht
# kein FUSE, wenn es mit --appimage-extract-and-run startet (macht der Befehl).
readonly ARTCRAFT_VERSION="0.20.9"
readonly ARTCRAFT_BYTES=24095224
readonly ARTCRAFT_SHA256="0e9bf194af1dc111e50720d25cabcb6a9b303cfb4160e1e26aa1e3262fd9465c"
readonly ARTCRAFT_URL="https://github.com/storytold/craft-launcher/releases/download/v$ARTCRAFT_VERSION/artcraft-launcher-$ARTCRAFT_VERSION-linux-x86_64.AppImage"
readonly ARTCRAFT_ZIEL_REL="/usr/local/lib/lucavis/artcraft/artcraft-launcher.AppImage"

# isohdpfx.bin macht das BIOS-ISO vom USB-Stick startbar. Die Datei steckt im
# Debian-Paket "isolinux" (nicht in syslinux-common, am 9.12.2026 geprueft).
# Groesse 432 Bytes, SHA-256 7b43a4dd2061e95da55af51d57a2385c257d64444ee2a62264bcf634a1d0945b.
readonly ISOHDPFX_NAME="isohdpfx.bin"
readonly ISOHDPFX_PATH="$BUILD_DIR/$ISOHDPFX_NAME"
readonly ISOLINUX_DEB_URL="${LUCAVIS_ISOLINUX_DEB_URL:-https://deb.debian.org/debian/pool/main/s/syslinux/isolinux_6.04~git20190206.bf6db5b4+dfsg1-3_all.deb}"
readonly ISOHDPFX_REL="usr/lib/ISOLINUX/isohdpfx.bin"
readonly ISOHDPFX_MIN_BYTES=400

trap 'printf "\nFEHLER: Bau abgebrochen (Zeile %s).\n" "$LINENO" >&2' ERR

check_tools() {
    local fehlend=() werkzeug
    for werkzeug in curl xorriso mksquashfs unsquashfs sha256sum find du sed awk; do
        command -v -- "$werkzeug" >/dev/null 2>&1 || fehlend+=("$werkzeug")
    done
    if ((${#fehlend[@]} > 0)); then
        printf 'FEHLER: Diese Werkzeuge fehlen: %s\n\n' "${fehlend[*]}" >&2
        cat >&2 <<'HINWEIS'
So installieren (Debian und Ubuntu):
  sudo apt-get update
  sudo apt-get install -y xorriso squashfs-tools curl isolinux syslinux-common

Abgebrochen. Das ISO wurde nicht gebaut.
HINWEIS
        exit 1
    fi
}

check_tools_trockenlauf() {
    local fehlend=() werkzeug
    for werkzeug in xorriso mksquashfs sha256sum md5sum find du sed awk dd stat; do
        command -v -- "$werkzeug" >/dev/null 2>&1 || fehlend+=("$werkzeug")
    done
    if ((${#fehlend[@]} > 0)); then
        printf 'FEHLER: Diese Werkzeuge fehlen: %s\n\n' "${fehlend[*]}" >&2
        cat >&2 <<'HINWEIS'
So installieren (Debian und Ubuntu):
  sudo apt-get update
  sudo apt-get install -y xorriso squashfs-tools isolinux

Der Trockenlauf bricht hier ab. Das echte ISO braucht zusaetzlich curl
und unsquashfs (auch in squashfs-tools).
HINWEIS
        exit 1
    fi
    if ! command -v unsquashfs >/dev/null 2>&1; then
        log "Hinweis: unsquashfs fehlt. Der Trockenlauf prueft den Squashfs-Inhalt dann nicht."
    fi
}

check_space() {
    local frei_kb frei_gb
    frei_kb="$(df -Pk -- "$BUILD_DIR" | awk 'NR==2 {print $4}')"
    frei_gb=$((frei_kb / 1024 / 1024))
    ((frei_kb >= 14 * 1024 * 1024)) || die "Zu wenig Platz in $BUILD_DIR: ${frei_gb} GB frei, 14 GB noetig."
    log "Platz in $BUILD_DIR: ${frei_gb} GB frei."
}

raise_fd_limit() {
    local jetzt
    jetzt="$(ulimit -n)"
    if [[ "$jetzt" != "unlimited" ]] && ((jetzt < 65536)); then
        ulimit -n 65536 2>/dev/null || ulimit -n "$(ulimit -Hn)" 2>/dev/null || true
    fi
    log "Erlaubte offene Dateien: $(ulimit -n)"
}

download_iso() {
    if [[ -f "$ISO_PATH" ]] && printf '%s  %s\n' "$ISO_SHA256" "$ISO_PATH" | sha256sum -c --status -; then
        log "ISO liegt schon richtig vor: $ISO_PATH"
        return 0
    fi
    log "Lade $ISO_FILE (etwa 2,9 GB) ..."
    curl -fL --retry 3 --retry-delay 5 -o "$ISO_PATH.part" "$ISO_URL" \
        || die "Download gescheitert: $ISO_URL"
    mv -- "$ISO_PATH.part" "$ISO_PATH"
    log "Pruefe SHA-256 ..."
    printf '%s  %s\n' "$ISO_SHA256" "$ISO_PATH" | sha256sum -c --status - \
        || die "SHA-256 passt nicht. Datei loeschen und neu laden: $ISO_PATH"
    log "SHA-256 passt."
}

extract_iso() {
    log "Entpacke das ISO nach $ISO_ROOT ..."
    rm -rf -- "$ISO_ROOT"
    mkdir -p -- "$ISO_ROOT"
    xorriso -osirrox on -indev "$ISO_PATH" -extract / "$ISO_ROOT" >/dev/null 2>&1 \
        || die "xorriso konnte $ISO_PATH nicht entpacken."
    chmod -R u+w -- "$ISO_ROOT"
}

unpack_rootfs() {
    local squash="$ISO_ROOT/live/filesystem.squashfs"
    [[ -f "$squash" ]] || die "Im ISO fehlt live/filesystem.squashfs. Ist $ISO_FILE die richtige Datei?"
    log "Entpacke das Squashfs nach $ROOTFS (viele offene Dateien) ..."
    rm -rf -- "$ROOTFS"
    unsquashfs -q -d "$ROOTFS" "$squash" \
        || die "unsquashfs ist gescheitert. Meist ist das Datei-Limit zu klein (ulimit -n)."
}

check_rootfs() {
    local fehlt=()
    [[ -e "$ROOTFS/usr/bin/python3" ]] || fehlt+=("python3")
    [[ -d "$ROOTFS/usr/lib/python3/dist-packages/gi" ]] || fehlt+=("python3-gi")
    [[ -e "$ROOTFS/usr/lib/x86_64-linux-gnu/girepository-1.0/Gtk-3.0.typelib" ]] \
        || fehlt+=("gir1.2-gtk-3.0")
    [[ -e "$ROOTFS/usr/sbin/lightdm-gtk-greeter" ]] \
        || [[ -e "$ROOTFS/usr/bin/lightdm-gtk-greeter" ]] \
        || fehlt+=("lightdm-gtk-greeter")
    [[ -e "$ROOTFS/usr/bin/xfce4-panel" ]] || fehlt+=("xfce4-panel")
    if ((${#fehlt[@]} > 0)); then
        log "WARNUNG: im Basis-Image fehlt: ${fehlt[*]}"
        log "Die Lucavis-Apps brauchen python3-gi und gir1.2-gtk-3.0."
        log "Ohne sie zeigen sie nur eine Meldung und der Erststart laeuft nur ohne Bildschirm."
    else
        log "Basis-Image hat Python, python3-gi, GTK-3-Typelib, Anmeldebildschirm und Panel."
    fi
}

# Prueft den X-Start im Wurzelbaum mit echten Dateien und echten Paketen.
# Jede Zeile nennt den Befund; am Ende steht die Zahl der Befunde im Job-Log.
# Kein Abbruch: ein Befund ist eine Diagnose, kein Baufehler.
check_x_start() {
    local befund=0 pfad paket version module datei xsitzungen pam
    log "Pruefe den X-Start im Wurzelbaum (Dateien, Pakete, Rechte) ..."

    # 1. X-Server selbst.
    pfad=""
    for kandidat in usr/lib/xorg/Xorg usr/libexec/Xorg usr/bin/Xorg; do
        if [[ -x "$ROOTFS/$kandidat" ]]; then
            pfad="$kandidat"
            break
        fi
    done
    if [[ -n "$pfad" ]]; then
        log "X-Server da: /$pfad"
    else
        log "BEFUND: kein X-Server (/usr/lib/xorg/Xorg, /usr/libexec/Xorg, /usr/bin/Xorg)"
        befund=$((befund + 1))
    fi

    # 2. Treiber-Module fuer die QEMU-Grafik (qxl) und den Standard (modesetting).
    module="$(find "$ROOTFS/usr/lib/xorg/modules/drivers" -name '*_drv.so' -printf '%f\n' 2>/dev/null | sort | tr '\n' ' ' || true)"
    if [[ -n "$module" ]]; then
        log "X-Treiber: ${module% }"
    else
        log "BEFUND: keine X-Treiber-Module unter /usr/lib/xorg/modules/drivers"
        befund=$((befund + 1))
    fi
    for name in qxl_drv.so modesetting_drv.so; do
        if [[ -e "$ROOTFS/usr/lib/xorg/modules/drivers/$name" ]]; then
            log "Treiber fuer QEMU: $name da"
        else
            log "Hinweis: $name fehlt (QEMU nutzt dann einen anderen Treiber)"
        fi
    done

    # 3. Pakete in der Paketdatenbank des Wurzelbaums.
    if [[ -f "$ROOTFS/var/lib/dpkg/status" ]]; then
        for paket in xserver-xorg-core lightdm lightdm-gtk-greeter xfce4-session \
            xfce4-panel xfwm4 dbus-x11; do
            version="$(awk -v p="$paket" '$1=="Package:" && $2==p {gefunden=1} gefunden && $1=="Version:" {print $2; exit}' \
                "$ROOTFS/var/lib/dpkg/status" 2>/dev/null || true)"
            if [[ -z "$version" ]]; then
                log "BEFUND: Paket fehlt in der Paketdatenbank: $paket"
                befund=$((befund + 1))
            fi
        done
        # PAM fuer die Anmeldung: Debian live nutzt systemd-logind, andere
        # Systeme elogind. Eins von beiden muss da sein, nicht beide.
        pam=""
        for paket in libpam-systemd libpam-elogind; do
            version="$(awk -v p="$paket" '$1=="Package:" && $2==p {gefunden=1} gefunden && $1=="Version:" {print $2; exit}' \
                "$ROOTFS/var/lib/dpkg/status" 2>/dev/null || true)"
            if [[ -n "$version" ]]; then
                pam="$paket $version"
                break
            fi
        done
        if [[ -n "$pam" ]]; then
            log "PAM-Anmeldung da: $pam"
        else
            log "BEFUND: weder libpam-systemd noch libpam-elogind in der Paketdatenbank"
            befund=$((befund + 1))
        fi
    else
        log "BEFUND: /var/lib/dpkg/status fehlt, Pakete nicht pruefbar"
        befund=$((befund + 1))
    fi

    # 4. XFCE-Sitzungsdatei und Sitzungsprogramm.
    xsitzungen="$(ls -m "$ROOTFS/usr/share/xsessions" 2>/dev/null || true)"
    log "Sitzungen in /usr/share/xsessions: ${xsitzungen:-keine}"
    if [[ -e "$ROOTFS/usr/share/xsessions/xfce.desktop" ]] || [[ -e "$ROOTFS/usr/share/xsessions/xfce4.desktop" ]]; then
        log "XFCE-Sitzungsdatei da"
    else
        log "BEFUND: keine xfce.desktop/xfce4.desktop in /usr/share/xsessions (autologin-session=xfce findet dann nichts)"
        befund=$((befund + 1))
    fi
    if [[ -x "$ROOTFS/usr/bin/xfce4-session" ]]; then
        log "xfce4-session da"
    else
        log "BEFUND: /usr/bin/xfce4-session fehlt"
        befund=$((befund + 1))
    fi
    # Der Fenstermanager gehoert zum Desktop. Ohne xfwm4 gibt es keine
    # Fensterrahmen und kein _NET_SUPPORTING_WM_CHECK fuer X-Programme.
    if [[ -x "$ROOTFS/usr/bin/xfwm4" ]]; then
        log "Fenstermanager xfwm4 da"
    else
        log "BEFUND: /usr/bin/xfwm4 fehlt (Fenstermanager)"
        befund=$((befund + 1))
    fi
    if [[ -x "$ROOTFS/usr/sbin/lightdm-gtk-greeter" ]] || [[ -x "$ROOTFS/usr/bin/lightdm-gtk-greeter" ]]; then
        log "Anmeldebildschirm lightdm-gtk-greeter da"
    else
        log "BEFUND: lightdm-gtk-greeter fehlt"
        befund=$((befund + 1))
    fi

    # 5. Autologin-Nutzer und Live-Nutzer muessen gleich heissen.
    local autologin live_user
    autologin="$(sed -n 's/^autologin-user=//p' \
        "$ROOTFS/etc/lightdm/lightdm.conf.d/50-lucavis.conf" 2>/dev/null | head -n1 || true)"
    live_user="$(sed -n 's/^LIVE_USERNAME="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' \
        "$ROOTFS/etc/live/config.conf.d/50-lucavis.conf" 2>/dev/null | head -n1 || true)"
    if [[ -n "$autologin" && "$autologin" == "$live_user" ]]; then
        log "Autologin-Nutzer passt zum Live-Nutzer: $autologin"
    else
        log "BEFUND: autologin-user=${autologin:-leer}, LIVE_USERNAME=${live_user:-leer}"
        befund=$((befund + 1))
    fi

    # 6. Rechte: Sitzungsdatei und Autostart muessen lesbar sein.
    for datei in /etc/skel/.config /etc/xdg/autostart /usr/share/xsessions; do
        if [[ -e "$ROOTFS$datei" ]]; then
            log "Rechte: $(stat -c '%A %U:%G %n' -- "$ROOTFS$datei" 2>/dev/null | sed "s@$ROOTFS@@")"
        fi
    done

    if ((befund == 0)); then
        log "X-Start-Pruefung: 0 Befunde."
    else
        log "X-Start-Pruefung: $befund Befund(e). Siehe BEFUND-Zeilen oben."
    fi
}

apply_overlay() {
    local datei
    log "Kopiere das Overlay nach $ROOTFS ..."
    [[ -d "$OVERLAY_DIR" ]] || die "Overlay fehlt: $OVERLAY_DIR"
    cp -a -- "$OVERLAY_DIR/." "$ROOTFS/" || die "Overlay kopieren ist gescheitert."
    # Python-Zwischendateien von Tests und Pruefungen gehoeren nicht ins ISO.
    find "$ROOTFS/usr/local/lib/lucavis" -type d -name __pycache__ -prune -exec rm -rf {} +
    chmod 0755 "$ROOTFS/usr/local/bin/lucavis-erststart" \
        "$ROOTFS/usr/local/bin/lucavis-sitzung-marke" \
        "$ROOTFS/usr/local/bin/lucavis-hintergrund-setzen" \
        "$ROOTFS/usr/local/bin/lucavis-foto" \
        "$ROOTFS/usr/local/bin/lucavis-nachtlicht" \
        "$ROOTFS/usr/local/bin/lucavis-desktop-bild" \
        "$ROOTFS/usr/local/bin/lucavis-schnell-suche" \
        "$ROOTFS/usr/local/bin/lucavis-fenster-zurueck" \
        "$ROOTFS/usr/local/bin/lucavis-framebuffer-marke" \
        "$ROOTFS/usr/local/bin/lucavis-bild-und-fenster-test" \
        "$ROOTFS/usr/local/bin/lucavis-zwischenablage-verlauf" \
        "$ROOTFS/usr/local/bin/lucavis-startmenue" \
        "$ROOTFS/usr/local/bin/lucavis-systembereich" \
        "$ROOTFS/usr/lib/live/config/9000-lucavis-fbdev" \
        "$ROOTFS/usr/local/bin/lucavis-einstellungen" \
        "$ROOTFS/usr/local/bin/lucavis-quest" \
        "$ROOTFS/usr/local/bin/lucavis-ruhe-ecke"
    chmod 0644 "$ROOTFS/etc/os-release" "$ROOTFS/etc/hostname" "$ROOTFS/etc/hosts"
    # Verknuepfungen auf dem Schreibtisch muessen ausfuehrbar sein, sonst zeigt XFCE sie als Textdatei.
    for datei in "$ROOTFS"/etc/skel/Desktop/*.desktop; do
        [[ -f "$datei" ]] && chmod 0755 "$datei"
    done
    # Als root gebaut: alles dem root geben, nicht dem Bau-Nutzer.
    if ((EUID == 0)); then
        chown -R 0:0 "$ROOTFS/etc/skel" "$ROOTFS/etc/xdg/autostart" \
            "$ROOTFS/etc/lightdm" "$ROOTFS/etc/plymouth" "$ROOTFS/etc/live" \
            "$ROOTFS/usr/local" "$ROOTFS/usr/share/applications" \
            "$ROOTFS/usr/share/icons" "$ROOTFS/usr/share/themes" \
            "$ROOTFS/usr/share/backgrounds" "$ROOTFS/usr/share/plymouth" \
            "$ROOTFS/usr/share/lucavis" "$ROOTFS/etc/os-release" \
            "$ROOTFS/etc/hostname" "$ROOTFS/etc/hosts"
    fi
    log "Overlay ist drin."
}

# Runde 27: Das Hintergrundbild entsteht beim Bau als PNG. So braucht das ISO
# keinen SVG-Leser, und die Groesse passt zum Bildschirm des Boot-Tests.
hintergrund_anlegen() {
    local werk="$BUILD_DIR/lucavis-hintergrund.png"
    local ordner="$ROOTFS/usr/share/backgrounds/lucavis"
    local ziel="$ordner/lucavis-hintergrund.png"
    log "Baue das Hintergrundbild als PNG ..."
    mkdir -p -- "$ordner" || die "Ordner fuer den Hintergrund fehlt: $ordner"
    python3 "$SCRIPT_DIR/hintergrund-bauen.py" --ausgabe "$werk" \
        || die "Hintergrund bauen ist gescheitert."
    cp -- "$werk" "$ziel" || die "Hintergrund ins Rootfs kopieren ist gescheitert."
    chmod 0644 -- "$ziel"
    log "Hintergrund im Rootfs: $(python3 "$SCRIPT_DIR/bild-pruefen.py" --png "$ziel" 2>&1 || true)"
}

# Runde 27: Der Beweis, dass das Bild wirklich im ISO liegt. Die Dateien
# stecken im Squashfs, nicht im ISO-Baum. Darum: erst pruefen, dass beide
# ISOs ein Squashfs haben, dann das BIOS-Squashfs herausholen und das PNG
# mit unsquashfs daraus lesen. Das kostet einmal Platz und wird danach
# geloescht.
pruefe_hintergrund_im_iso() {
    local iso squash ziel pfad
    pfad="usr/share/backgrounds/lucavis/lucavis-hintergrund.png"
    for iso in "$OUT_BIOS" "$OUT_UEFI"; do
        [[ -f "$iso" ]] || continue
        if xorriso -indev "$iso" -find /live -name 'filesystem.squashfs' 2>/dev/null \
            | grep -q 'filesystem.squashfs'; then
            log "Squashfs im ISO: $(basename -- "$iso") hat /live/filesystem.squashfs."
        else
            die "Kein Squashfs im ISO: $(basename -- "$iso")."
        fi
    done
    squash="$BUILD_DIR/iso-filesystem.squashfs"
    ziel="$BUILD_DIR/iso-hintergrund.png"
    rm -f -- "$squash" "$ziel"
    log "Hole das Squashfs aus dem BIOS-ISO und pruefe das PNG darin ..."
    if ! xorriso -osirrox on -indev "$OUT_BIOS" \
        -extract /live/filesystem.squashfs "$squash" >/dev/null 2>&1; then
        die "Squashfs aus dem BIOS-ISO holen ist gescheitert."
    fi
    if unsquashfs -cat "$squash" "$pfad" >"$ziel" 2>/dev/null && [[ -s "$ziel" ]]; then
        log "Hintergrund im ISO: $(python3 "$SCRIPT_DIR/bild-pruefen.py" --png "$ziel" 2>&1 || true)"
    else
        die "Hintergrund fehlt im Squashfs des BIOS-ISO: $pfad"
    fi
    rm -f -- "$squash" "$ziel"
    log "Hintergrund-Pruefung fertig, das herausgeholte Squashfs ist wieder geloescht."
}

install_artcraft_launcher() {
    local ziel="$ROOTFS$ARTCRAFT_ZIEL_REL"
    local datei="$BUILD_DIR/artcraft-launcher.AppImage"
    if ((LUCAVIS_TROCKENLAUF)); then
        log "Trockenlauf: ArtCraft Launcher wird nicht geladen ($((ARTCRAFT_BYTES / 1000000)) MB)."
        log "Im echten Bau kommt er aus $ARTCRAFT_URL"
        return 0
    fi
    mkdir -p -- "$(dirname -- "$ziel")" "$BUILD_DIR"
    if [[ -f "$datei" ]] && [[ "$(sha256sum -- "$datei" | cut -d' ' -f1)" == "$ARTCRAFT_SHA256" ]]; then
        log "ArtCraft Launcher liegt schon da und stimmt."
    else
        log "Lade den ArtCraft Launcher $ARTCRAFT_VERSION ..."
        if ! curl -fL --retry 3 --retry-delay 5 --max-time 600 -o "$datei.part" "$ARTCRAFT_URL"; then
            rm -f -- "$datei.part"
            die "Der ArtCraft Launcher liess sich nicht laden. Ohne Netz bricht der Bau ab."
        fi
        if [[ "$(stat -c %s -- "$datei.part")" -ne "$ARTCRAFT_BYTES" ]]; then
            rm -f -- "$datei.part"
            die "Der ArtCraft Launcher hat die falsche Groesse. Erwartet: $ARTCRAFT_BYTES Bytes."
        fi
        if [[ "$(sha256sum -- "$datei.part" | cut -d' ' -f1)" != "$ARTCRAFT_SHA256" ]]; then
            rm -f -- "$datei.part"
            die "Die SHA-256 des ArtCraft Launchers stimmt nicht. Abbruch."
        fi
        mv -- "$datei.part" "$datei"
        log "ArtCraft Launcher geprueft: $ARTCRAFT_BYTES Bytes, SHA-256 $ARTCRAFT_SHA256"
    fi
    install -D -m 0755 -- "$datei" "$ziel"
    log "ArtCraft Launcher liegt im ISO: $ARTCRAFT_ZIEL_REL"
}

setup_plymouth() {
    local thema="$ROOTFS/usr/share/plymouth/themes/lucavis/lucavis.plymouth"
    [[ -f "$thema" ]] || die "Plymouth-Theme fehlt im Overlay: $thema"
    log "Setze das Plymouth-Theme im Baum als Standard ..."
    mkdir -p -- "$ROOTFS/etc/alternatives" "$ROOTFS/usr/share/plymouth/themes" "$ROOTFS/etc/plymouth"
    # Was update-alternatives sonst macht: der Verweis default.plymouth zeigt auf Lucavis.
    ln -sfn /usr/share/plymouth/themes/lucavis/lucavis.plymouth \
        "$ROOTFS/etc/alternatives/default.plymouth"
    ln -sfn /etc/alternatives/default.plymouth \
        "$ROOTFS/usr/share/plymouth/themes/default.plymouth"
    if [[ ! -e "$ROOTFS/usr/share/initramfs-tools/hooks/plymouth" ]]; then
        log "WARNUNG: der plymouth-Hook fuer initramfs-tools fehlt im Baum."
        log "Ohne Hook kommt das Theme nicht in die Initramfs."
    fi
    log "Theme steht in /etc/plymouth/plymouthd.conf und als default.plymouth."
    update_initramfs_in_chroot
}

chroot_run() {
    # Fuehrt ein Kommando im entpackten System aus. Braucht root.
    # Rueckgabe: 0 = ok, 1 = gescheitert, 3 = kein root.
    ((EUID == 0)) || return 3
    local verzeichnis i erfolg=0
    local -a einghaengt=()
    for verzeichnis in proc sys dev; do
        if mount --bind "/$verzeichnis" "$ROOTFS/$verzeichnis" 2>/dev/null; then
            einghaengt+=("$verzeichnis")
        else
            log "Hinweis: /$verzeichnis liess sich nicht einhaengen."
        fi
    done
    chroot "$ROOTFS" "$@" && erfolg=1
    for ((i = ${#einghaengt[@]} - 1; i >= 0; i--)); do
        umount "$ROOTFS/${einghaengt[i]}" || log "Hinweis: $ROOTFS/${einghaengt[i]} ist noch einghaengt."
    done
    ((erfolg))
}

quest_deb() {
    find "$QUEST_BUILD_DIR" -maxdepth 1 -name 'Quest-*.deb' -print -quit 2>/dev/null || true
}

download_quest() {
    local ziel="$QUEST_BUILD_DIR" url name datei vorhanden
    mkdir -p -- "$ziel"
    vorhanden="$(quest_deb)"
    if [[ -n "$vorhanden" ]]; then
        log "Quest-Paket liegt schon vor: $(basename -- "$vorhanden")"
        return 0
    fi
    log "Lade das Quest-Paket (rund 110 MB) ..."
    url="$(curl -sIL --max-time 60 -o /dev/null -w '%{url_effective}' "$QUEST_DEB_URL" || true)"
    if [[ -z "$url" ]]; then
        log "WARNUNG: Quest-Adresse nicht erreichbar. Das ISO baut ohne Quest-Paket."
        log "Dann laeuft Quest nur als Web-App: https://web.quest.app/?lang=de"
        return 0
    fi
    name="$(basename -- "$url")"
    case "$name" in
        Quest-*.deb) ;;
        *)
            log "WARNUNG: Unerwarteter Dateiname '$name'. Das ISO baut ohne Quest-Paket."
            return 0
            ;;
    esac
    datei="$ziel/$name"
    if ! curl -fL --retry 3 --retry-delay 5 --max-time 600 -o "$datei.part" "$QUEST_DEB_URL"; then
        rm -f -- "$datei.part"
        log "WARNUNG: Quest-Paket nicht geladen. Das ISO baut ohne Quest-Paket."
        return 0
    fi
    mv -- "$datei.part" "$datei"
    log "Pruefe SHA-256 gegen $QUEST_ARCHIVE_URL ..."
    if ! verify_quest_checksum "$datei"; then
        rm -f -- "$datei"
        die "Quest-Paket nicht geprueft. Ohne Pruefsumme wird es nicht eingebaut."
    fi
    log "Quest-Paket geprueft: $name"
}

verify_quest_checksum() {
    local deb="$1" name seite erwartet ist
    name="$(basename -- "$deb")"
    seite="$(curl -sfL --max-time 60 "$QUEST_ARCHIVE_URL" || true)"
    if [[ -z "$seite" ]]; then
        log "WARNUNG: Pruefsummen-Seite nicht erreichbar."
        return 1
    fi
    erwartet="$(printf '%s' "$seite" \
        | grep -oE ">${name//./\\.}</a>[^<]*SHA256 [0-9a-f]{64}" \
        | grep -oE '[0-9a-f]{64}' | head -n1 || true)"
    if [[ -z "$erwartet" ]]; then
        log "WARNUNG: Keine SHA-256 fuer $name auf der Pruefsummen-Seite."
        return 1
    fi
    ist="$(sha256sum -- "$deb" | cut -d' ' -f1)"
    if [[ "$ist" != "$erwartet" ]]; then
        log "FEHLER: SHA-256 passt nicht. Erwartet $erwartet, bekommen $ist."
        return 1
    fi
    return 0
}

stage_quest_payload() {
    local deb
    deb="$(quest_deb)"
    mkdir -p -- "$ROOTFS$QUEST_PAYLOAD_REL"
    if [[ -z "$deb" ]]; then
        log "Ohne Quest-Paket: im Startmenue steht die Web-App."
    else
        cp -a -- "$deb" "$ROOTFS$QUEST_PAYLOAD_REL/$(basename -- "$deb")"
        log "Quest-Paket liegt im ISO: $QUEST_PAYLOAD_REL/$(basename -- "$deb")"
    fi
    chmod 0755 "$ROOTFS$QUEST_PAYLOAD_REL/quest-installieren.sh"
}

prepare_quest_repo() {
    local schluessel="$ROOTFS/etc/apt/keyrings/quest.asc"
    local quelle="$ROOTFS/etc/apt/sources.list.d/quest.sources"
    local fp
    mkdir -p -- "$ROOTFS/etc/apt/keyrings" "$ROOTFS/etc/apt/sources.list.d"
    if ! curl -fsSL --max-time 60 -o "$schluessel.part" "$QUEST_REPO_KEY_URL"; then
        rm -f -- "$schluessel.part"
        log "WARNUNG: Quest-Repo-Schluessel nicht geladen. Kein Update-Repo."
        return 0
    fi
    if command -v gpg >/dev/null 2>&1; then
        fp="$(gpg --show-keys --with-fingerprint "$schluessel.part" 2>/dev/null \
            | tr -d ' ' | grep -oE '^[0-9A-F]{40}$' | head -n1 || true)"
        if [[ "$fp" != "$QUEST_KEY_FINGERPRINT" ]]; then
            rm -f -- "$schluessel.part"
            log "WARNUNG: Quest-Schluessel hat einen anderen Fingerprint: ${fp:-unbekannt}."
            log "Kein Quest-Repo eingerichtet. Erwartet: $QUEST_KEY_FINGERPRINT"
            return 0
        fi
        log "Quest-Repo-Schluessel geprueft: $fp"
    else
        log "Hinweis: gpg fehlt, Fingerprint des Quest-Schluessels nicht geprueft."
    fi
    mv -- "$schluessel.part" "$schluessel"
    if curl -fsSL --max-time 60 -o "$quelle.part" "$QUEST_APT_SOURCES_URL"; then
        mv -- "$quelle.part" "$quelle"
        log "Quest-Repo eingetragen: /etc/apt/sources.list.d/quest.sources"
    else
        rm -f -- "$quelle.part"
        log "WARNUNG: Quest-Repo-Quelle nicht geladen."
    fi
}

installiere_testwerkzeuge() {
    # xdotool und wmctrl braucht Fenster-Zurueck, damit es Position und Groesse
    # wirklich setzen kann. xsetroot und xwd braucht der Bild-Test (Runde 25).
    # Ohne root oder ohne Netz bleibt das ISO nutzbar; der Boot-Test meldet dann
    # LUCAVIS-TEST werkzeug ...=nein.
    # x11-utils bringt xwininfo; der Fenstertest braucht es, weil xdotool
    # search in Lauf 25 kein Fenster fand.
    # xserver-xorg-video-fbdev: Runde 26 stellt X im Bildtest auf fbdev, damit
    # der Scanout das Gezeichnete zeigt (nomodeset + vesafb in der Kernel-Zeile).
    # feh: Runde 28 setzt den Hintergrund direkt ins Root-Pixmap, weil
    # xfdesktop das PNG nicht gemalt hat. Ohne feh bleibt der alte Weg.
    local pakete=(xdotool wmctrl x11-utils x11-xserver-utils x11-apps
        xserver-xorg-video-fbdev feh)
    if ((EUID != 0)); then
        log "Ohne root: ${pakete[*]} werden nicht ins ISO installiert."
        return 0
    fi
    if [[ ! -d "$ROOTFS/usr" ]]; then
        log "WARNUNG: kein Wurzelbaum, Testwerkzeuge werden nicht installiert."
        return 0
    fi
    log "Installiere Testwerkzeuge im chroot: ${pakete[*]} ..."
    # Im chroot fehlt der Namensdienst aus dem Wirt. Ohne resolv.conf fand
    # apt-get in Lauf 19 deb.debian.org nicht (Temporary failure resolving).
    resolv_sicherung=""
    if [[ -f "$ROOTFS/etc/resolv.conf" ]]; then
        resolv_sicherung="$(mktemp -t lucavis-resolv.XXXXXX 2>/dev/null || true)"
        if [[ -n "$resolv_sicherung" ]]; then
            cp -a -- "$ROOTFS/etc/resolv.conf" "$resolv_sicherung" 2>/dev/null || true
        fi
    fi
    # Auf dem Runner zeigt /etc/resolv.conf meist auf 127.0.0.53
    # (systemd-resolved). Im chroot laeuft der Dienst nicht, also wird der
    # echte Namensdienst des Wirts gesucht und sonst ein oeffentlicher genommen.
    fremd=""
    while read -r _ ns _; do
        [[ -n "$ns" ]] || continue
        case "$ns" in
            127.*|::1|localhost) continue ;;
        esac
        fremd="$ns"
        break
    done < <(awk '/^nameserver/ {print "nameserver", $2}' /etc/resolv.conf 2>/dev/null)
    if [[ -n "$fremd" ]]; then
        printf 'nameserver %s\nnameserver 1.1.1.1\n' "$fremd" >"$ROOTFS/etc/resolv.conf" \
            || log "Hinweis: resolv.conf liess sich nicht ins chroot schreiben."
        log "Namensdienst im chroot: $fremd"
    else
        printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n' >"$ROOTFS/etc/resolv.conf" \
            || log "Hinweis: resolv.conf liess sich nicht ins chroot schreiben."
        log "Namensdienst im chroot: oeffentlich (1.1.1.1), der Wirt hat keinen"
    fi
    chroot_run /usr/bin/apt-get -o Acquire::Retries=3 update \
        || log "WARNUNG: apt-get update im chroot gescheitert."
    if ! chroot_run /usr/bin/env DEBIAN_FRONTEND=noninteractive \
            /usr/bin/apt-get -o Acquire::Retries=3 install -y --no-install-recommends "${pakete[@]}"; then
        if [[ -n "$resolv_sicherung" && -f "$resolv_sicherung" ]]; then
            cp -a -- "$resolv_sicherung" "$ROOTFS/etc/resolv.conf" 2>/dev/null || true
        fi
        log "WARNUNG: Testwerkzeuge liessen sich nicht installieren. Fenster-Zurueck setzt dann keine Position."
        return 0
    fi
    for werkzeug in xdotool wmctrl xsetroot xwd feh; do
        if [[ -x "$ROOTFS/usr/bin/$werkzeug" ]]; then
            log "Im ISO: $werkzeug"
        else
            log "WARNUNG: $werkzeug fehlt im ISO."
        fi
    done
    if [[ -n "$resolv_sicherung" && -f "$resolv_sicherung" ]]; then
        cp -a -- "$resolv_sicherung" "$ROOTFS/etc/resolv.conf" 2>/dev/null || true
    fi
    rm -rf -- "$ROOTFS/var/lib/apt/lists"/* 2>/dev/null || true
}

install_quest_in_chroot() {
    local deb name
    deb="$(quest_deb)"
    if [[ -z "$deb" ]]; then
        log "Kein Quest-Paket vorhanden. Quest laeuft als Web-App."
        return 0
    fi
    name="$(basename -- "$deb")"
    if ((EUID != 0)); then
        log "Ohne root: Quest wird nicht ins System installiert."
        log "Das Paket liegt im ISO unter $QUEST_PAYLOAD_REL/$name."
        log "Im gebauten System: sudo bash $QUEST_PAYLOAD_REL/quest-installieren.sh"
        return 0
    fi
    log "Installiere Quest im chroot ($name) ..."
    if ! chroot_run /usr/bin/dpkg -i "$QUEST_PAYLOAD_REL/$name"; then
        log "dpkg -i ist gescheitert. Hole fehlende Abhaengigkeiten im chroot ..."
        chroot_run /usr/bin/apt-get update || log "apt-get update im chroot gescheitert."
        chroot_run /usr/bin/apt-get -f install -y || log "apt-get -f install im chroot gescheitert."
    fi
    if [[ -x "$ROOTFS/opt/Quest/quest" ]]; then
        log "Quest ist im System installiert: /opt/Quest/quest"
        rm -f -- "$ROOTFS$QUEST_PAYLOAD_REL/$name"
        log "Paketdatei entfernt (spart Platz). Die Web-App bleibt als Rueckfall."
        if [[ -f "$ROOTFS/etc/apt/sources.list.d/quest.sources" ]]; then
            chroot_run /usr/bin/apt-get update || log "apt-get update im chroot gescheitert."
        fi
    else
        log "WARNUNG: Quest steckt nicht im System. Das Paket bleibt im ISO."
    fi
}

update_initramfs_in_chroot() {
    # Der Hook /usr/share/initramfs-tools/hooks/plymouth kopiert das Theme aus
    # /etc/plymouth/plymouthd.conf in die Initramfs. Das geht nur mit root und
    # nur im chroot. Ohne root bleibt die Initramfs von Debian.
    if ((EUID != 0)); then
        log "Ohne root: Initramfs wird nicht neu gebaut. Das Theme greift erst nach einem Neubau."
        log "Spaeter im gebauten System einmal: sudo plymouth-set-default-theme -R lucavis"
        return 0
    fi
    if [[ ! -x "$ROOTFS/usr/sbin/update-initramfs" ]]; then
        log "update-initramfs fehlt im Baum. Initramfs bleibt unveraendert."
        return 0
    fi
    log "Baue die Initramfs im chroot neu (root ist vorhanden) ..."
    if ! chroot_run /usr/sbin/update-initramfs -u -k all; then
        log "WARNUNG: update-initramfs im chroot ist gescheitert. Initramfs bleibt Debian."
        log "Spaeter im gebauten System: sudo plymouth-set-default-theme -R lucavis"
        return 0
    fi
    local neueste="" kandidat
    for kandidat in "$ROOTFS"/boot/initrd.img-*; do
        [[ -f "$kandidat" ]] || continue
        if [[ -z "$neueste" || "$kandidat" -nt "$neueste" ]]; then
            neueste="$kandidat"
        fi
    done
    if [[ -z "$neueste" ]]; then
        log "WARNUNG: keine neue Initramfs in $ROOTFS/boot gefunden."
        return 0
    fi
    cp -a -- "$neueste" "$ISO_ROOT/live/initrd.img"
    cp -a -- "$neueste" "$ISO_ROOT/live/$(basename -- "$neueste")"
    log "Initramfs neu gebaut und ins ISO uebernommen: $(basename -- "$neueste")"
}

brand_boot_menu() {
    local datei
    for datei in "$ISO_ROOT"/isolinux/isolinux.cfg "$ISO_ROOT"/isolinux/*/isolinux.cfg \
        "$ISO_ROOT"/boot/grub/grub.cfg "$ISO_ROOT"/boot/grub/*/grub.cfg; do
        [[ -f "$datei" ]] || continue
        sed -i -e 's/Debian GNU\/Linux/Lucavis/g' -e 's/^menu title .*/menu title Lucavis 1.0/' -- "$datei"
    done
    log "Boot-Menue heisst Lucavis."
}

build_squashfs() {
    local squash="$ISO_ROOT/live/filesystem.squashfs"
    log "Baue das neue Squashfs (xz) ..."
    rm -f -- "$squash"
    mksquashfs "$ROOTFS" "$squash" -noappend -comp xz -b 1M -quiet \
        || die "mksquashfs ist gescheitert (Datei-Limit, Speicher oder Platz)."
    du -sb --apparent-size -- "$ROOTFS" | cut -f1 >"$ISO_ROOT/live/filesystem.size"
    local sums_tmp="$BUILD_DIR/md5sum.txt.tmp"
    if (
        cd -- "$ISO_ROOT" || exit 1
        find . -type f ! -name md5sum.txt -printf '%P\0' | sort -z | xargs -0 md5sum
    ) >"$sums_tmp"; then
        mv -- "$sums_tmp" "$ISO_ROOT/md5sum.txt"
    else
        rm -f -- "$sums_tmp"
        die "md5sum.txt konnte nicht neu geschrieben werden."
    fi
    if [[ "${LUCAVIS_KEEP_ROOTFS:-0}" != "1" ]]; then
        rm -rf -- "$ROOTFS"
        log "Rohdaten geloescht (LUCAVIS_KEEP_ROOTFS=1 behaelt sie)."
    fi
    log "Squashfs fertig."
}

setup_isohdpfx() {
    # Holt isohdpfx.bin aus dem Debian-Paket isolinux. Braucht kein root.
    # Fehlt die Datei und der Download geht nicht, baut das ISO ohne Hybrid.
    local ziel="$ISOHDPFX_PATH" tmp datei
    if [[ -f "$ziel" ]]; then
        log "isohdpfx.bin liegt vor: $ziel ($(stat -c %s -- "$ziel") Bytes)"
        return 0
    fi
    if [[ -n "${LUCAVIS_ISOHDPFX:-}" ]]; then
        if [[ -f "$LUCAVIS_ISOHDPFX" ]]; then
            cp -- "$LUCAVIS_ISOHDPFX" "$ziel"
            log "isohdpfx.bin aus LUCAVIS_ISOHDPFX uebernommen."
            return 0
        fi
        log "WARNUNG: LUCAVIS_ISOHDPFX zeigt auf keine Datei: $LUCAVIS_ISOHDPFX"
    fi
    if ! command -v dpkg-deb >/dev/null 2>&1; then
        log "WARNUNG: dpkg-deb fehlt, isohdpfx.bin kann nicht entpackt werden."
        log "Das BIOS-ISO baut ohne Hybrid (CD/DVD statt USB)."
        return 0
    fi
    log "Lade das Debian-Paket isolinux fuer isohdpfx.bin ..."
    tmp="$(mktemp -d)"
    if ! curl -fsSL --max-time 300 -o "$tmp/isolinux.deb" "$ISOLINUX_DEB_URL"; then
        rm -rf -- "$tmp"
        log "WARNUNG: Download von isolinux ist gescheitert: $ISOLINUX_DEB_URL"
        log "Das BIOS-ISO baut ohne Hybrid (CD/DVD statt USB)."
        return 0
    fi
    if ! dpkg-deb -x "$tmp/isolinux.deb" "$tmp/baum" 2>/dev/null; then
        rm -rf -- "$tmp"
        log "WARNUNG: Das isolinux-Paket liess sich nicht entpacken."
        return 0
    fi
    datei="$tmp/baum/$ISOHDPFX_REL"
    if [[ ! -f "$datei" ]]; then
        rm -rf -- "$tmp"
        log "WARNUNG: $ISOHDPFX_REL fehlt im isolinux-Paket."
        return 0
    fi
    if (($(stat -c %s -- "$datei") < ISOHDPFX_MIN_BYTES)); then
        rm -rf -- "$tmp"
        log "WARNUNG: isohdpfx.bin ist zu klein. Kein Hybrid."
        return 0
    fi
    cp -- "$datei" "$ziel"
    rm -rf -- "$tmp"
    log "isohdpfx.bin bereit: $ziel ($(stat -c %s -- "$ziel") Bytes, SHA-256 $(sha256sum -- "$ziel" | cut -c1-16)…)"
}

find_mbr() {
    # Reihenfolge: ausdruecklicher Pfad, gebaute Datei, Systempakete.
    local kandidat
    for kandidat in "${LUCAVIS_ISOHDPFX:-}" "$ISOHDPFX_PATH" \
        /usr/lib/ISOLINUX/isohdpfx.bin /usr/lib/syslinux/mbr/isohdpfx.bin; do
        if [[ -n "$kandidat" && -f "$kandidat" ]]; then
            printf '%s\n' "$kandidat"
            return 0
        fi
    done
    return 1
}

build_bios_iso() {
    local mbr logdatei="$BUILD_DIR/xorriso-bios.log"
    local -a args
    [[ -f "$ISO_ROOT/isolinux/isolinux.bin" ]] \
        || die "isolinux/isolinux.bin fehlt im ISO. Das BIOS-ISO ist so nicht moeglich."
    args=(-as mkisofs -o "$OUT_BIOS" -iso-level 3 -full-iso9660-filenames
        -joliet -joliet-long -volid LUCAVIS10
        -c isolinux/boot.cat -b isolinux/isolinux.bin
        -no-emul-boot -boot-load-size 4 -boot-info-table)
    if mbr="$(find_mbr)"; then
        args+=(-isohybrid-mbr "$mbr" -isohybrid-gpt-basdat)
        log "BIOS-ISO mit Hybrid-MBR: $mbr"
    else
        log "WARNUNG: isohdpfx.bin fehlt (Debian-Paket isolinux)."
        log "Das BIOS-ISO bootet von CD/DVD, nicht per USB-Stick. Weiter ohne Hybrid."
    fi
    args+=("$ISO_ROOT")
    log "Baue das BIOS-ISO ..."
    if ! xorriso "${args[@]}" >"$logdatei" 2>&1; then
        tail -20 -- "$logdatei" >&2 || true
        die "xorriso konnte das BIOS-ISO nicht bauen."
    fi
    if ((LUCAVIS_TROCKENLAUF)); then
        printf 'xorriso (BIOS-ISO):\n'
        sed 's/^/  /' "$logdatei"
    fi
}

build_uefi_iso() {
    local logdatei="$BUILD_DIR/xorriso-uefi.log"
    [[ -f "$ISO_ROOT/boot/grub/efi.img" ]] \
        || die "boot/grub/efi.img fehlt im ISO. Das UEFI-ISO ist so nicht moeglich."
    log "Baue das UEFI-ISO ..."
    if ! xorriso -as mkisofs -o "$OUT_UEFI" -iso-level 3 -full-iso9660-filenames \
        -joliet -joliet-long -volid LUCAVISUEFI \
        -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot \
        -isohybrid-gpt-basdat "$ISO_ROOT" >"$logdatei" 2>&1; then
        tail -20 -- "$logdatei" >&2 || true
        die "xorriso konnte das UEFI-ISO nicht bauen."
    fi
    if ((LUCAVIS_TROCKENLAUF)); then
        printf 'xorriso (UEFI-ISO):\n'
        sed 's/^/  /' "$logdatei"
    fi
}

report() {
    local iso summe groesse
    : >"$SUMS"
    printf '\nLucavis-ISO 1.0 ist fertig.\n'
    for iso in "$OUT_BIOS" "$OUT_UEFI"; do
        [[ -f "$iso" ]] || die "Erwartetes ISO fehlt: $iso"
        summe="$(sha256sum -- "$iso" | cut -d' ' -f1)"
        groesse="$(du -h -- "$iso" | cut -f1)"
        printf '%s  %s\n' "$summe" "$iso" >>"$SUMS"
        printf '\n%s\n  Groesse: %s\n  SHA-256: %s\n' "$iso" "$groesse" "$summe"
    done
    printf '\nPruefsummen: %s\n' "$SUMS"
    printf 'Rohbau (Boot-Menue, initrd): %s\n' "$ISO_ROOT"
}

trockenlauf_baum() {
    log "Baue den kleinen Testbaum in $ISO_ROOT und $ROOTFS ..."
    rm -rf -- "$ISO_ROOT" "$ROOTFS"
    mkdir -p -- "$ISO_ROOT/live" "$ISO_ROOT/isolinux" "$ISO_ROOT/boot/grub" \
        "$ISO_ROOT/EFI/boot" "$ISO_ROOT/casper"
    # Platzhalter an den Stellen, an denen ein echtes Debian-ISO Dateien hat.
    printf 'Platzhalter: Kernel des Trockenlaufs\n' >"$ISO_ROOT/live/vmlinuz"
    printf 'Platzhalter: Initramfs des Trockenlaufs\n' >"$ISO_ROOT/live/initrd.img"
    dd if=/dev/zero of="$ISO_ROOT/isolinux/isolinux.bin" bs=2048 count=2 status=none
    dd if=/dev/zero of="$ISO_ROOT/boot/grub/efi.img" bs=1048576 count=2 status=none
    printf 'Platzhalter: EFI-Startdatei\n' >"$ISO_ROOT/EFI/boot/bootx64.efi"
    printf 'Platzhalter: casper-Verzeichnis\n' >"$ISO_ROOT/casper/README.txt"
    cat >"$ISO_ROOT/isolinux/isolinux.cfg" <<'CFG'
default vesamenu.c32
menu title Debian GNU/Linux Live (Trockenlauf)
label live
  kernel /live/vmlinuz
  append initrd=/live/initrd.img boot=live
CFG
    cat >"$ISO_ROOT/boot/grub/grub.cfg" <<'CFG'
menuentry "Debian GNU/Linux Live (Trockenlauf)" {
  linux /live/vmlinuz boot=live
  initrd /live/initrd.img
}
CFG
    printf 'Trockenlauf: keine echten Boot-Dateien.\n' >"$ISO_ROOT/README-TROCKENLAUF.txt"
    # Kleiner Wurzelbaum: genau die Pfade, die check_rootfs und setup_plymouth fragen.
    mkdir -p -- "$ROOTFS/usr/bin" "$ROOTFS/usr/sbin" \
        "$ROOTFS/usr/lib/python3/dist-packages/gi" \
        "$ROOTFS/usr/lib/x86_64-linux-gnu/girepository-1.0" \
        "$ROOTFS/usr/share/applications" \
        "$ROOTFS/usr/share/initramfs-tools/hooks" \
        "$ROOTFS/usr/share/plymouth/themes" \
        "$ROOTFS/etc/skel" "$ROOTFS/etc/lightdm" "$ROOTFS/etc/plymouth" \
        "$ROOTFS/etc/live" "$ROOTFS/etc/apt/keyrings" "$ROOTFS/boot" "$ROOTFS/opt"
    printf 'Platzhalter: python3\n' >"$ROOTFS/usr/bin/python3"
    printf 'Platzhalter: gi\n' >"$ROOTFS/usr/lib/python3/dist-packages/gi/__init__.py"
    printf 'Platzhalter: Gtk-3.0.typelib\n' \
        >"$ROOTFS/usr/lib/x86_64-linux-gnu/girepository-1.0/Gtk-3.0.typelib"
    printf 'Platzhalter: Anmeldebildschirm\n' >"$ROOTFS/usr/sbin/lightdm-gtk-greeter"
    printf 'Platzhalter: Panel\n' >"$ROOTFS/usr/bin/xfce4-panel"
    printf 'Platzhalter: plymouth-Hook\n' >"$ROOTFS/usr/share/initramfs-tools/hooks/plymouth"
    chmod 0755 "$ROOTFS/usr/bin/python3" "$ROOTFS/usr/sbin/lightdm-gtk-greeter" \
        "$ROOTFS/usr/bin/xfce4-panel" "$ROOTFS/usr/share/initramfs-tools/hooks/plymouth"
    log "Testbaum steht: $(find "$ISO_ROOT" -type f | wc -l) Platzhalter im ISO-Baum."
}

trockenlauf_bericht() {
    local squash="$ISO_ROOT/live/filesystem.squashfs" iso anzahl
    log "Ergebnis des Trockenlaufs"
    printf '  Squashfs: %s Bytes (%s)\n' "$(stat -c %s -- "$squash")" "$squash"
    if command -v unsquashfs >/dev/null 2>&1; then
        # unsquashfs kennt kein "--". Ohne: sonst kommt nur die Syntax-Hilfe.
        # -ll zeigt die Rechte: Ordner beginnen mit d, nur Dateien zaehlen.
        anzahl="$(unsquashfs -ll "$squash" 2>/dev/null \
            | grep 'usr/local/lib/lucavis' | grep -vc '^d' || true)"
        printf '  Overlay im Squashfs: %s Dateien unter usr/local/lib/lucavis\n' "$anzahl"
        unsquashfs -l "$squash" 2>/dev/null \
            | grep -E 'lucavis-(pruefbericht|medien-ecke|profil)$' | sed 's/^/    /' || true
    fi
    if grep -q 'Lucavis' "$ISO_ROOT/isolinux/isolinux.cfg" \
        && grep -q 'Lucavis' "$ISO_ROOT/boot/grub/grub.cfg"; then
        printf '  Boot-Menue: Lucavis steht in isolinux.cfg und grub.cfg\n'
    else
        die "Das Boot-Menue nennt nicht Lucavis."
    fi
    for iso in "$OUT_BIOS" "$OUT_UEFI"; do
        printf '  %s: %s Bytes\n' "$(basename -- "$iso")" "$(stat -c %s -- "$iso")"
        xorriso -indev "$iso" -pvd_info 2>/dev/null \
            | sed -n 's/^Volume id *: */    Volume id: /p' || true
    done
    # Hybrid-Nachweis: El-Torito-Eintraege und was file(1) im ersten Sektor sieht.
    printf '  El-Torito (BIOS-ISO):\n'
    xorriso -indev "$OUT_BIOS" -report_el_torito plain 2>/dev/null \
        | sed -n '/El Torito/p;/Boot record/p;/boot img/p' | sed 's/^/    /' || true
    printf '  System area (BIOS-ISO):\n'
    xorriso -indev "$OUT_BIOS" -report_system_area plain 2>/dev/null \
        | sed -n '/MBR/p;/GPT/p;/protective/p' | sed 's/^/    /' || true
    if command -v file >/dev/null 2>&1; then
        printf '  file sagt (BIOS-ISO): %s\n' "$(file -b -- "$OUT_BIOS" | cut -c1-120)"
        printf '  file sagt (UEFI-ISO): %s\n' "$(file -b -- "$OUT_UEFI" | cut -c1-120)"
    fi
}

trockenlauf() {
    log "TROCKENLAUF: kleiner Testbaum statt Debian-ISO. Kein Download, kein root."
    log "Arbeitsordner: $BUILD_DIR"
    mkdir -p -- "$BUILD_DIR"
    check_tools_trockenlauf
    raise_fd_limit
    setup_isohdpfx
    trockenlauf_baum
    check_rootfs
    apply_overlay
    hintergrund_anlegen
    install_artcraft_launcher
    stage_quest_payload
    install_quest_in_chroot
    installiere_testwerkzeuge
    setup_plymouth
    brand_boot_menu
    build_squashfs
    build_bios_iso
    build_uefi_iso
    pruefe_hintergrund_im_iso
    report
    trockenlauf_bericht
    log "Trockenlauf ist durch."
}

main() {
    umask 022
    if ((LUCAVIS_TROCKENLAUF)); then
        trockenlauf
        return 0
    fi
    log "Lucavis-ISO bauen. Basis: $ISO_FILE"
    log "Arbeitsordner: $BUILD_DIR"
    mkdir -p -- "$BUILD_DIR"
    check_tools
    check_space
    raise_fd_limit
    setup_isohdpfx
    download_iso
    download_quest
    extract_iso
    unpack_rootfs
    check_rootfs
    apply_overlay
    hintergrund_anlegen
    check_x_start
    install_artcraft_launcher
    stage_quest_payload
    prepare_quest_repo
    install_quest_in_chroot
    installiere_testwerkzeuge
    setup_plymouth
    brand_boot_menu
    build_squashfs
    build_bios_iso
    build_uefi_iso
    pruefe_hintergrund_im_iso
    report
}

main "$@"
