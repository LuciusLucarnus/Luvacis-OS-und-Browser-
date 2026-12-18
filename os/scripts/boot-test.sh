#!/usr/bin/env bash
# Startet ein Lucavis-ISO in QEMU, macht einen Screenshot und prueft das Log.
#
#   bash os/scripts/boot-test.sh --variante bios \
#       --iso os/build/lucavisos-1.0-bios.iso --ordner os/boot
#
# Ablauf:
#   1. Testkopie des ISO bauen und in der Boot-Konfiguration
#      console=ttyS0,115200 ergaenzen (nur die Kopie, nie das Artefakt).
#   2. QEMU ohne Grafik am Host starten, serielle Konsole in eine Datei.
#   3. 120 s auf Kernel-Zeilen warten. Kommen sie nicht, klar abbrechen.
#   4. Danach bis zur Zeitgrenze (Standard 900 s) auf den Anmeldebildschirm
#      warten. QEMU laeuft ohne KVM, also langsam.
#   5. Screenshot ueber den QEMU-Monitor (screendump), als PNG ablegen.
#   6. Log mit boot-pruefen.sh bewerten, samt Urteil, Grund und den letzten
#      80 Zeilen der seriellen Konsole im Job-Protokoll.
#
# Exit: 0 bestanden, 3 Warnung (Kernel ok, X fehlt), 1 gescheitert, 2 Aufruffehler.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly PRUEF="$SCRIPT_DIR/boot-pruefen.sh"

iso=""
variante="bios"
vga="std"
ordner=""
grenze=1800
kernel_frist=300
auszug=80
readonly SPEICHER=2048
# 4 Kerne: QEMU ohne KVM rechnet auf einem Host-Kern, mit thread=multi
# verteilt es die Arbeit. Mehr Kerne machen die Gastsitzung deutlich schneller.
readonly SMP=4

hilfe() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
}

fehler_aufruf() {
    printf 'FEHLER: %s\n\n' "$1" >&2
    hilfe >&2
    exit 2
}

die() {
    printf 'FEHLER: %s\n' "$*" >&2
    exit 1
}

while (($#)); do
    case "$1" in
        --iso)
            [[ $# -ge 2 ]] || fehler_aufruf "--iso braucht eine Datei."
            iso="$2"
            shift 2
            ;;
        --variante)
                    [[ $# -ge 2 ]] || fehler_aufruf "--variante braucht bios, uefi oder uefi-fbdev."
            variante="$2"
            shift 2
            ;;
        --ordner)
            [[ $# -ge 2 ]] || fehler_aufruf "--ordner braucht einen Pfad."
            ordner="$2"
            shift 2
            ;;
        --grenze)
            [[ $# -ge 2 ]] || fehler_aufruf "--grenze braucht Sekunden."
            grenze="$2"
            shift 2
            ;;
        --kernel-frist)
            [[ $# -ge 2 ]] || fehler_aufruf "--kernel-frist braucht Sekunden."
            kernel_frist="$2"
            shift 2
            ;;
        --auszug)
            [[ $# -ge 2 ]] || fehler_aufruf "--auszug braucht eine Zeilenzahl."
            auszug="$2"
            shift 2
            ;;
        --vga)
            [[ $# -ge 2 ]] || fehler_aufruf "--vga braucht std, qxl oder virtio."
            vga="$2"
            shift 2
            ;;
        --hilfe|--help|-h)
            hilfe
            exit 0
            ;;
        *)
            fehler_aufruf "Unbekannte Option: $1"
            ;;
    esac
done

[[ -n "$iso" ]] || fehler_aufruf "--iso fehlt."
[[ -f "$iso" ]] || fehler_aufruf "ISO fehlt: $iso"
# Runde 28: "uefi-fbdev" ist UEFI mit anderer Kernel-Zeile. Der Kernel laedt
# dann keinen DRM-Treiber (nomodeset), efifb uebernimmt /dev/fb0, und X zeichnet
# mit dem fbdev-Treiber in denselben Speicher, den QEMU abgreift.
# BIOS-fbdev ist abgehakt: mit vga=0x361 blieb der Bildschirm im Textmodus
# (720x400), X startete nicht. Der Grund steht im Handoff.
basis="${variante%-fbdev}"
fbdev=0
if [[ "$variante" == *-fbdev ]]; then
    fbdev=1
fi
if [[ "$variante" == "bios-fbdev" ]]; then
    fehler_aufruf "bios-fbdev ist abgehakt (vga=0x361 scheiterte). Nimm uefi-fbdev."
fi
[[ "$basis" == "uefi" || "$basis" == "bios" ]] \
    || fehler_aufruf "Unbekannte Variante: $variante"
# Runde 28: der fbdev-Weg laeuft nur noch unter UEFI (efifb).
if ((fbdev)) && [[ "$basis" != "uefi" ]]; then
    fehler_aufruf "fbdev gibt es nur als uefi-fbdev, nicht als $variante."
fi
[[ "$grenze" =~ ^[0-9]+$ ]] || fehler_aufruf "Grenze ist keine Zahl: $grenze"
[[ "$kernel_frist" =~ ^[0-9]+$ ]] || fehler_aufruf "Kernel-Frist ist keine Zahl: $kernel_frist"
[[ "$auszug" =~ ^[0-9]+$ ]] || fehler_aufruf "Auszug ist keine Zahl: $auszug"
command -v qemu-system-x86_64 >/dev/null 2>&1 \
    || fehler_aufruf "qemu-system-x86_64 fehlt (Paket qemu-system-x86)."
command -v xorriso >/dev/null 2>&1 \
    || fehler_aufruf "xorriso fehlt (Paket xorriso)."

ordner="${ordner:-$SCRIPT_DIR/../boot}"
mkdir -p -- "$ordner"
ordner="$(cd -- "$ordner" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT

log="$ordner/$variante.log"
ppm="$ordner/$variante.ppm"
png="$ordner/$variante.png"
mon="$ordner/$variante-monitor.sock"
testiso="$ordner/$variante-test.iso"
rm -f -- "$log" "$ppm" "$png" "$mon" "$testiso" "$ordner/$variante-ergebnis.txt"

log_schritt() { printf '==> %s\n' "$*"; }

# Runde 26: GitHub nimmt keine Artefakte mehr an (Speichergrenze). Darum steht
# das Beweisbild als Base64 im Job-Protokoll. Verkleinert auf 480 Pixel, damit
# das Protokoll lesbar bleibt; von dort holt es der Bericht ins Repo.
bild_base64() {
    local ppm="$1" name="$2" klein
    [[ -s "$ppm" ]] || return 0
    if ! command -v pnmscale >/dev/null 2>&1 || ! command -v pnmtopng >/dev/null 2>&1; then
        log_schritt "Bild $name: netpbm fehlt, kein Base64"
        return 0
    fi
    klein="$work/$name-klein.png"
    if pnmscale -xysize 480 300 "$ppm" 2>/dev/null | pnmtopng >"$klein" 2>/dev/null \
        && [[ -s "$klein" ]]; then
        printf 'BILD-BASE64 beginn name=%s bytes=%s\n' "$name" "$(stat -c %s -- "$klein")"
        base64 -w0 -- "$klein"
        printf '\nBILD-BASE64 ende name=%s\n' "$name"
    else
        log_schritt "Bild $name: liess sich nicht verkleinern"
    fi
}

# Letzte Zeilen der seriellen Konsole ins Job-Protokoll. Auch wenn sie leer ist:
# dann steht dort wenigstens, dass QEMU nichts geschrieben hat.
zeige_auszug() {
    local grund="$1" anzahl
    anzahl="$(wc -l <"$log" 2>/dev/null | tr -d ' ' || true)"
    printf '\n--- Serielle Konsole (%s): letzte %s Zeilen, %s Zeilen gesamt (%s) ---\n' \
        "$variante" "$auszug" "${anzahl:-0}" "$grund"
    if [[ -s "$log" ]]; then
        tail -n "$auszug" -- "$log" | sed 's/^/  /'
    else
        printf '  QEMU hat nichts auf die serielle Konsole geschrieben.\n'
    fi
    printf -- '--- Ende der seriellen Konsole ---\n\n'
}

# --------------------------------------------------------------------------
# Testkopie mit serieller Konsole
# --------------------------------------------------------------------------

# Haengt console=ttyS0,115200 und das Weiterleiten des Journals an jede
# Kernel-Zeile. Debian trennt Schluesselwort und Adresse mal mit Leerzeichen,
# mal mit Tabulator; darum [[:space:]].
# systemd.journald.forward_to_console=1 schickt die Meldungen von lightdm,
# Xorg und der Sitzung an /dev/console, also an ttyS0. Ohne das ist im Log nur
# zu sehen, dass lightdm startet, aber nicht warum es haengt.
# tty0 bleibt dran: der Bildschirm soll weiter zeigen, was passiert. ttyS0
# kommt dazu. Ohne tty0 blieb der UEFI-Start schwarz, weil der Kernel dann
# nur auf die serielle Konsole schreibt.
KONSOLE_ARGS="console=tty0 console=ttyS0,115200 systemd.journald.forward_to_console=1"

# Runde 28: Kernel-Zeile fuer den fbdev-Weg, nur noch UEFI. Wir lassen die
# Aufloesung in Ruhe: kein vga=, damit der Bildschirm nicht im Textmodus landet.
# efifb uebernimmt den Framebuffer, den die Firmware schon gesetzt hat.
# simplefb gibt es auf x86 nicht (das braucht einen Device-Tree), darum steht
# es hier nicht. lucavis.fbdev=1 laesst /lib/live/config/9000-lucavis-fbdev
# die xorg.conf schreiben; ohne den Schalter bleibt das echte ISO unveraendert.
if ((fbdev)); then
    KONSOLE_ARGS="$KONSOLE_ARGS nomodeset video=efifb lucavis.fbdev=1"
fi

ergaenze_konsole() {
    local datei="$1" zeile neu tmp
    [[ -f "$datei" ]] || return 1
    if grep -q 'console=ttyS0' -- "$datei"; then
        sed -i -E 's@console=ttyS0,115200@console=ttyS0,115200 systemd.journald.forward_to_console=1@' \
            -- "$datei"
        return 0
    fi
    tmp="$datei.neu"
    : >"$tmp"
    while IFS= read -r zeile || [[ -n "$zeile" ]]; do
        neu="$zeile"
        if [[ "$zeile" =~ ^[[:space:]]*(append|linux|linuxefi|linux16)[[:space:]]+[^[:space:]]+ ]]; then
            neu="${zeile} ${KONSOLE_ARGS}"
        elif [[ "$zeile" =~ ^[[:space:]]*set[[:space:]]+[A-Za-z_]*cmdline= ]]; then
            # Debian setzt die Kernel-Zeile aus einer Variablen zusammen:
            #   set cmdline="... quiet"
            # Darum die Argumente vor der letzten Anfuehrung einsetzen.
            if [[ "$zeile" == *\"* ]]; then
                neu="${zeile%\"} ${KONSOLE_ARGS}\""
            else
                neu="${zeile} ${KONSOLE_ARGS}"
            fi
        fi
        printf '%s\n' "$neu" >>"$tmp"
    done <"$datei"
    mv -- "$tmp" "$datei"
    grep -q 'console=ttyS0' -- "$datei"
}

# Die Boot-Menues von Debian warten auf ENTER ("Press ENTER to boot"). In der
# Testkopie soll das Menue nach einer Sekunde selbst den ersten Eintrag starten.
# isolinux zaehlt in Zehntelsekunden, GRUB in Sekunden.
setze_kurze_wartezeit() {
    local datei="$1"
    [[ -f "$datei" ]] || return 0
    sed -i -E 's/^([[:space:]]*timeout[[:space:]]+)0([[:space:]]*)$/\110/' -- "$datei"
    sed -i -E 's/^([[:space:]]*set[[:space:]]+timeout=)-?[0-9]+.*$/\11/' -- "$datei"
}

# Debian legt die Kernel-Zeilen nicht in isolinux.cfg selbst: die Datei
# enthaelt nur "include menu.cfg" und "include live.cfg". Darum wird der ganze
# Baum isolinux/ und boot/grub/ ausgepackt und jede *.cfg gepatcht.
baue_testiso() {
    local quelle="$1" ziel="$2" code gepatcht=0 datei iso_pfad
    local -a args=() cfgdateien=()
    log_schritt "Baue die Testkopie mit Konsole auf der seriellen Schnittstelle ..."
    mkdir -p -- "$work/isolinux" "$work/grub"
    xorriso -osirrox on -indev "$quelle" \
        -extract /isolinux "$work/isolinux" >/dev/null 2>&1 || true
    xorriso -osirrox on -indev "$quelle" \
        -extract /boot/grub "$work/grub" >/dev/null 2>&1 || true
    mapfile -t cfgdateien < <(find "$work/isolinux" "$work/grub" -type f -name '*.cfg' 2>/dev/null | sort)
    ((${#cfgdateien[@]} > 0)) \
        || die "Im ISO steht keine Boot-Konfiguration (isolinux/*.cfg oder boot/grub/*.cfg)."
    log_schritt "Boot-Konfigurationen im ISO: ${#cfgdateien[@]} Datei(en)"

    for datei in "${cfgdateien[@]}"; do
        iso_pfad="${datei#"$work"}"
        if ergaenze_konsole "$datei"; then
            setze_kurze_wartezeit "$datei"
            gepatcht=$((gepatcht + 1))
            args+=(-map "$datei" "$iso_pfad")
            log_schritt "Serielle Konsole eingetragen: $iso_pfad"
        else
            log_schritt "Ohne Kernel-Zeile, unveraendert: $iso_pfad"
        fi
    done

    if ((gepatcht == 0)); then
        printf 'FEHLER: In keiner Boot-Konfiguration steht eine Kernel-Zeile.\n' >&2
        for datei in "${cfgdateien[@]}"; do
            printf -- '--- %s ---\n' "${datei#"$work"}" >&2
            head -10 -- "$datei" >&2 || true
        done
        die "Testkopie ohne serielle Konsole. Ohne Konsole gibt es kein Protokoll."
    fi

    # UEFI: auch das EFI-Bild patchen und ersetzen. Nur so laeuft die serielle
    # Konsole in UEFI mit.
    if [[ "$basis" == "uefi" ]]; then
        # Runde 25: GRUB liest offenbar /boot/grub/grub.cfg aus dem ISO und
        # nicht die Datei im EFI-Bild (die echo-Zeilen fehlten im Log). Darum
        # bekommt auch diese Datei den eigenen Eintrag mit den echo-Zeilen.
        if [[ -f "$work/grub/grub.cfg" ]] && setze_start_eintrag "$work/grub/grub.cfg"; then
            args+=(-map "$work/grub/grub.cfg" "/boot/grub/grub.cfg")
            log_schritt "Eigener Eintrag mit echo-Zeilen in /boot/grub/grub.cfg des ISO"
        else
            log_schritt "WARNUNG: /boot/grub/grub.cfg liess sich nicht ergaenzen."
        fi
        efi_bild_patchen "$quelle"
        if [[ -n "$efi_pfad" && -s "$work/efi.img" ]]; then
            args+=(-map "$work/efi.img" "$efi_pfad")
        fi
    fi

    set +e
    xorriso -indev "$quelle" -outdev "$ziel" -boot_image any replay \
        "${args[@]}" -commit >"$work/xorriso.log" 2>&1
    code=$?
    set -e
    # 32 ist xorriso SORRY (Hybrid-MBR laesst sich nicht neu vorschlagen).
    # El Torito bleibt erhalten; das wird gleich geprueft.
    if [[ "$code" -ne 0 && "$code" -ne 32 ]]; then
        tail -20 -- "$work/xorriso.log" >&2 || true
        die "xorriso konnte die Testkopie nicht bauen (Code $code)."
    fi
    xorriso -indev "$ziel" -report_el_torito plain 2>/dev/null \
        | grep -q 'boot img' || die "Die Testkopie hat keinen El-Torito-Eintrag."
    mkdir -p -- "$work/pruef-isolinux" "$work/pruef-grub"
    xorriso -osirrox on -indev "$ziel" \
        -extract /isolinux "$work/pruef-isolinux" >/dev/null 2>&1 || true
    xorriso -osirrox on -indev "$ziel" \
        -extract /boot/grub "$work/pruef-grub" >/dev/null 2>&1 || true
    if ! grep -rqs 'console=ttyS0' "$work/pruef-isolinux" "$work/pruef-grub"; then
        printf 'FEHLER: Die Testkopie hat nach dem Umbau keine serielle Konsole.\n' >&2
        printf 'Neu ausgepackt:\n' >&2
        find "$work/pruef-isolinux" "$work/pruef-grub" -maxdepth 2 -type f -print >&2 2>&1 || true
        printf 'Ende des xorriso-Logs:\n' >&2
        tail -20 -- "$work/xorriso.log" >&2 || true
        die "Ohne serielle Konsole gibt es kein Protokoll. Test abgebrochen."
    fi
    # UEFI: steht der eigene Eintrag wirklich in der Datei, die GRUB liest?
    if [[ "$basis" == "uefi" ]]; then
        if grep -qs 'LUCAVIS-GRUB vor linux' "$work/pruef-grub/grub.cfg"; then
            log_schritt "Kontrolle: /boot/grub/grub.cfg der Testkopie hat die echo-Zeilen."
        else
            log_schritt "WARNUNG: /boot/grub/grub.cfg der Testkopie hat keinen eigenen Eintrag."
        fi
    fi
    # UEFI: nachsehen, ob die serielle Konsole wirklich im EFI-Bild steht.
    if [[ "$basis" == "uefi" ]]; then
        if [[ -n "$efi_pfad" ]]; then
            if xorriso -osirrox on -indev "$ziel" -extract "$efi_pfad" \
                    "$work/efi-pruef.img" >/dev/null 2>&1 \
                && mcopy -n -i "$work/efi-pruef.img" "::/boot/grub/grub.cfg" - \
                    2>/dev/null | grep -q 'console=ttyS0'; then
                log_schritt "Kontrolle: das EFI-Bild in der Testkopie hat console=ttyS0."
            else
                log_schritt "WARNUNG: das EFI-Bild in der Testkopie hat keine serielle Konsole. UEFI bleibt ohne Log."
            fi
        else
            log_schritt "UEFI-Bild nicht gepatcht. Der UEFI-Test sieht nur das, was auf ttyS0 kommt."
        fi
    fi
    if [[ "$code" -eq 32 ]]; then
        log_schritt "Hinweis: xorriso meldete SORRY 32 (Hybrid-MBR). El Torito ist da, Testkopie ist nutzbar."
    fi
    log_schritt "Testkopie fertig: $ziel"
}

# --------------------------------------------------------------------------
# EFI-Bild (boot/grub/efi.img): eigene FAT-Partition mit eigenem grub.cfg
# --------------------------------------------------------------------------
# Die UEFI-Firmware startet aus dem El-Torito-Bild boot/grub/efi.img. Darin
# liegt eine kleine FAT-Partition mit einem eigenen grub.cfg. Ohne Patch bleibt
# die UEFI-Konsole stumm, und der Test kann UEFI nicht ehrlich bewerten.
# Das Bild wird mit mtools bearbeitet: auspacken, jede *.cfg patchen, mit
# mcopy zurueckschreiben, per xorriso -map ersetzen.
efi_pfad=""
efi_gepatcht=0

# Wenn im EFI-Bild keine Kernel-Zeile steht, schreibt der Test seinen eigenen
# Eintrag davor. Er startet denselben Kernel wie das ISO, mit serieller
# Konsole. Damit haengt der UEFI-Start nicht davon ab, welche Datei die
# Firmware liest.
setze_start_eintrag() {
    local datei="$1" tmp
    [[ -f "$datei" ]] || return 1
    if grep -q 'LUCAVIS-TEST-EINTRAG' -- "$datei"; then
        return 0
    fi
    tmp="$datei.neu"
    {
        printf '%s\n' '# LUCAVIS-TEST-EINTRAG: eigener Eintrag fuer den UEFI-Test.'
        # Ohne serial/terminal_output bleibt GRUB auf der seriellen Konsole
        # stumm; in Lauf 16/17 kam nach "Welcome to GRUB!" nichts mehr.
        # pager=0 ist Absicht: pager=1 wartet auf eine Taste, die niemand drueckt.
        printf '%s\n' 'serial --unit=0 --speed=115200'
        printf '%s\n' 'terminal_input console serial'
        printf '%s\n' 'terminal_output console serial'
        printf '%s\n' 'set debug=all'
        printf '%s\n' 'set pager=0'
        # shellcheck disable=SC2016  # $grub_platform ist GRUB-Syntax, nicht Shell.
        printf '%s\n' 'echo LUCAVIS-GRUB start platform=$grub_platform'
        # Erst das CD-Laufwerk direkt nehmen; search ist nicht in jedem
        # grubx64.efi enthalten und scheiterte in Lauf 16 still.
        printf '%s\n' 'if [ -f (cd0)/live/vmlinuz ]; then set root=(cd0); fi'
        # shellcheck disable=SC2016  # $root ist GRUB-Syntax, nicht Shell.
        printf '%s\n' 'echo LUCAVIS-GRUB root=$root'
        printf '%s\n' 'if [ -f /live/vmlinuz ]; then'
        printf '%s\n' '  echo LUCAVIS-GRUB vmlinuz=da'
        printf '%s\n' '  menuentry "LucavisOS UEFI Test" {'
        printf '%s\n' '    echo LUCAVIS-GRUB vor linux'
        printf '    linux /live/vmlinuz boot=live components quiet %s\n' "$KONSOLE_ARGS"
        printf '%s\n' '    echo LUCAVIS-GRUB nach linux'
        printf '%s\n' '    initrd /live/initrd.img'
        printf '%s\n' '    echo LUCAVIS-GRUB nach initrd'
        printf '%s\n' '    boot'
        printf '%s\n' '  }'
        printf '%s\n' '  set default=0'
        printf '%s\n' '  set timeout=0'
        printf '%s\n' 'else'
        printf '%s\n' '  echo LUCAVIS-GRUB vmlinuz=fehlt'
        printf '%s\n' 'fi'
        cat -- "$datei"
    } >"$tmp"
    mv -- "$tmp" "$datei"
}

efi_bild_patchen() {
    local quelle="$1" ziel="$work/efi.img" kandidat datei rel eintrag
    mkdir -p -- "$work/efi"
    for kandidat in /boot/grub/efi.img /EFI/boot/efi.img /efi/boot/efi.img; do
        rm -f -- "$ziel"
        if xorriso -osirrox on -indev "$quelle" -extract "$kandidat" "$ziel" \
            >/dev/null 2>&1 && [[ -s "$ziel" ]]; then
            efi_pfad="$kandidat"
            break
        fi
    done
    if [[ -z "$efi_pfad" ]]; then
        log_schritt "Kein EFI-Bild (efi.img) im ISO gefunden."
        return 0
    fi
    log_schritt "EFI-Bild im ISO: $efi_pfad ($(stat -c %s -- "$ziel") Bytes)"
    if ! command -v mcopy >/dev/null 2>&1 || ! command -v mdir >/dev/null 2>&1; then
        log_schritt "WARNUNG: mtools fehlt. Das EFI-Bild bleibt unveraendert, UEFI bleibt ohne serielle Konsole."
        rm -f -- "$ziel"
        efi_pfad=""
        return 0
    fi
    rm -rf -- "$work/efi"
    mkdir -p -- "$work/efi"
    if ! mcopy -s -n -i "$ziel" "::/" "$work/efi/" >"$work/mcopy.log" 2>&1 \
        && ! mcopy -s -n -i "$ziel" "::/*" "$work/efi/" >>"$work/mcopy.log" 2>&1; then
        log_schritt "WARNUNG: mcopy konnte das EFI-Bild nicht lesen."
        tail -5 -- "$work/mcopy.log" >&2 || true
        rm -f -- "$ziel"
        efi_pfad=""
        return 0
    fi
    printf 'Inhalt des EFI-Bildes (mdir):\n'
    mdir -b -i "$ziel" -/ "::/" 2>/dev/null | sed 's/^/  /' || true
    while IFS= read -r datei; do
        if grep -q -E '^[[:space:]]*(linux|linuxefi|append)[[:space:]]' -- "$datei"; then
            printf -- '--- %s ---\n' "${datei#"$work/efi"}"
            head -20 -- "$datei" | sed 's/^/  /'
        fi
    done < <(find "$work/efi" -type f -name '*.cfg' 2>/dev/null | sort)

    while IFS= read -r datei; do
        if ergaenze_konsole "$datei"; then
            setze_kurze_wartezeit "$datei"
            rel="${datei#"$work"/efi}"
            if mcopy -o -i "$ziel" "$datei" "::$rel" >>"$work/mcopy.log" 2>&1; then
                efi_gepatcht=$((efi_gepatcht + 1))
                log_schritt "EFI-Konfiguration gepatcht: $rel"
            else
                log_schritt "WARNUNG: mcopy konnte $rel nicht schreiben."
            fi
        fi
    done < <(find "$work/efi" -type f -name '*.cfg' 2>/dev/null | sort)

    if ((efi_gepatcht == 0)); then
        # Keine Kernel-Zeile zum Ergaenzen. Dann einen eigenen Eintrag mit
        # serieller Konsole vorschreiben.
        eintrag=""
        for kandidat in "$work/efi/boot/grub/grub.cfg" "$work/efi/EFI/boot/grub.cfg"; do
            if [[ -f "$kandidat" ]]; then
                eintrag="$kandidat"
                break
            fi
        done
        if [[ -z "$eintrag" ]]; then
            eintrag="$(find "$work/efi" -type f -name 'grub.cfg' 2>/dev/null | head -n1 || true)"
        fi
        if [[ -n "$eintrag" ]] && setze_start_eintrag "$eintrag"; then
            rel="${eintrag#"$work"/efi}"
            if mcopy -o -i "$ziel" "$eintrag" "::$rel" >>"$work/mcopy.log" 2>&1; then
                efi_gepatcht=$((efi_gepatcht + 1))
                log_schritt "Eigener Start-Eintrag mit Konsole geschrieben: $rel"
                printf -- '--- %s (Anfang) ---\n' "$rel"
                head -12 -- "$eintrag" | sed 's/^/  /'
            else
                log_schritt "WARNUNG: mcopy konnte $rel nicht schreiben."
            fi
        fi
        if ((efi_gepatcht == 0)); then
            log_schritt "WARNUNG: im EFI-Bild steht keine Kernel-Zeile und keine grub.cfg zum Ergaenzen."
            rm -f -- "$ziel"
            efi_pfad=""
            return 0
        fi
    fi
    log_schritt "EFI-Bild gepatcht: $efi_gepatcht Datei(en). Kontrolle folgt nach dem Umbau."
}

# --------------------------------------------------------------------------
# QEMU
# --------------------------------------------------------------------------

ovmf_code=""
ovmf_vars=""
finde_ovmf() {
    local kandidat
    for kandidat in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd \
        /usr/share/ovmf/OVMF.fd; do
        if [[ -f "$kandidat" ]]; then
            ovmf_code="$kandidat"
            break
        fi
    done
    for kandidat in /usr/share/OVMF/OVMF_VARS_4M.fd /usr/share/OVMF/OVMF_VARS.fd; do
        if [[ -f "$kandidat" ]]; then
            ovmf_vars="$kandidat"
            break
        fi
    done
    [[ -n "$ovmf_code" && -n "$ovmf_vars" ]] \
        || die "OVMF fehlt (Paket ovmf). UEFI-Test nicht moeglich."
}

baue_testiso "$iso" "$testiso"

# VNC statt nur screendump: der Monitor-Screenshot war seit Runde 10 schwarz,
# obwohl die Sitzung lief. VNC liefert dieselbe Flaeche ueber das Netzprotokoll;
# vnc-bild.py holt sie ab (RFB 3.8, Raw, ohne Pakete).
vnc_port=5901
args=(-m "$SPEICHER" -smp "$SMP" -accel "tcg,thread=multi" -cpu max -display none -no-reboot
    -vga "$vga" -vnc "127.0.0.1:1"
    -serial "file:$log" -monitor "unix:$mon,server,nowait" -net none)
if [[ "$basis" == "uefi" ]]; then
    finde_ovmf
    cp -- "$ovmf_vars" "$work/OVMF_VARS.fd"
    args+=(-drive "if=pflash,format=raw,readonly=on,file=$ovmf_code"
        -drive "if=pflash,format=raw,file=$work/OVMF_VARS.fd")
fi
args+=(-drive "file=$testiso,media=cdrom,format=raw,readonly=on" -boot d)

# Kleine FAT-Platte als Austausch: die Sitzung legt dort ein echtes Bild von
# ihrem X-Bildschirm ab. Der QEMU-Screenshot bleibt schwarz, seit Runde 10
# ohne Ausnahme; so kommt das Bild aus dem Gast selbst.
bild_platte="$work/bild.img"
bild_platte_da=0
if command -v mformat >/dev/null 2>&1; then
    # 64 MB: zwei xwd-Abzuege (je 4 MB), zwei Framebuffer-Abzuege (je 8 MB)
    # und die PNGs muessen zusammen Platz haben. 16 MB waren in Lauf 19 zu
    # klein, darum fehlten die xwd-Dateien im Artefakt.
    dd if=/dev/zero of="$bild_platte" bs=1M count="${BILD_PLATTE_MB:-64}" status=none 2>/dev/null || true
    if [[ -s "$bild_platte" ]] && mformat -i "$bild_platte" :: >"$work/mformat.log" 2>&1; then
        args+=(-drive "file=$bild_platte,if=virtio,format=raw")
        bild_platte_da=1
        log_schritt "Bild-Platte angehaengt: $(basename -- "$bild_platte") (${BILD_PLATTE_MB:-64} MB, FAT)"
    else
        log_schritt "WARNUNG: mformat konnte die Bild-Platte nicht anlegen."
    fi
else
    log_schritt "Hinweis: mformat fehlt (mtools). Kein Bild aus dem Gast."
fi

log_schritt "Starte QEMU ($variante, $SPEICHER MB, $SMP Kerne, ohne Grafik am Host) ..."
qemu-system-x86_64 "${args[@]}" >"$work/qemu.log" 2>&1 &
qemu_pid=$!
# QEMU legt die Logdatei selbst an. Fehlt sie (Startfehler), gibt es trotzdem
# eine leere Datei, damit die Bewertung "kein Kernel" sagen kann.
[[ -f "$log" ]] || : >"$log"
start="$(date +%s)"

aufraeumen() {
    if kill -0 "$qemu_pid" 2>/dev/null; then
        sleep 1
        kill "$qemu_pid" 2>/dev/null || true
    fi
    wait "$qemu_pid" 2>/dev/null || true
}
trap 'aufraeumen; rm -rf -- "$work"' EXIT

qemu_lebt() { kill -0 "$qemu_pid" 2>/dev/null; }

# Bild ueber VNC holen. vnc-bild.py spricht RFB mit QEMU und schreibt ein PPM.
# Das ist der neue Weg: screendump lieferte seit Runde 10 nur Schwarz.
vnc_bild() {
    local datei="$1" zeile
    [[ -f "$SCRIPT_DIR/vnc-bild.py" ]] || { log_schritt "Hinweis: vnc-bild.py fehlt."; return 0; }
    command -v python3 >/dev/null 2>&1 || { log_schritt "Hinweis: python3 fehlt, kein VNC-Bild."; return 0; }
    zeile="$(python3 "$SCRIPT_DIR/vnc-bild.py" --host 127.0.0.1 --port "$vnc_port" \
        --ausgabe "$datei" --sekunden 60 2>"$work/vnc.log" || true)"
    if [[ -n "$zeile" ]]; then
        log_schritt "$zeile"
    else
        log_schritt "VNC-Bild fehlgeschlagen: $(tail -n 2 -- "$work/vnc.log" 2>/dev/null | tr '\n' ' ')"
    fi
}

# Sicherheitsnetz: ENTER an das Boot-Menue, falls es trotzdem wartet.
enter_senden() {
    [[ -S "$mon" ]] || return 0
    command -v socat >/dev/null 2>&1 || return 0
    { sleep 1; printf 'sendkey ret\n'; sleep 1; } \
        | socat - "UNIX-CONNECT:$mon" >/dev/null 2>&1 || true
}

# Stufe 1: Kommt ueberhaupt ein Kernel? Ohne Kernel ist Warten sinnlos.
kernel_da=0
while :; do
    jetzt="$(date +%s)"
    ((jetzt - start < kernel_frist)) || break
    qemu_lebt || break
    if bash "$PRUEF" --log "$log" --nur-kernel 2>/dev/null; then
        kernel_da=1
        break
    fi
    enter_senden
    sleep 4
done
kernel_wartezeit=$(( $(date +%s) - start ))

if ((kernel_da)); then
    log_schritt "Kernel-Zeilen nach ${kernel_wartezeit} s da. Warte auf den Anmeldebildschirm (bis ${grenze} s)."
else
    log_schritt "Nach ${kernel_wartezeit} s kein Kernel im seriellen Log. Warte nicht weiter."
fi

# Stufe 2: fertige Sitzung, aber nur wenn der Kernel laeuft.
# "Starting lightdm.service" genuegt nicht: lightdm startet, X kann trotzdem
# scheitern. Darum zaehlt nur die Marke, die das Sitzungsprogramm selbst
# schreibt (lucavis-sitzung-marke, Autostart in der XFCE-Sitzung).
sitzung_da=0
if ((kernel_da)); then
    while :; do
        jetzt="$(date +%s)"
        ((jetzt - start < grenze)) || break
        qemu_lebt || break
        if bash "$PRUEF" --log "$log" --sitzung 2>/dev/null; then
            sitzung_da=1
            break
        fi
        sleep 5
    done
fi
dauer=$(( $(date +%s) - start ))

# Nach der Marke laufen Panel und Fenstermanager noch an. In Lauf 8 brauchte
# xfce4-panel 627 s nach dem Sitzungsstart, und kurz danach uebernahm wieder
# der Greeter. Darum gibt es zwei Bilder: eines kurz nach der Marke und eines
# nach der Panel-Zeile. Bewertet wird das Bild mit mehr Farben.
sitzung_ppm="$ordner/$variante-sitzung.ppm"
sitzung_vnc_ppm="$ordner/$variante-vnc-sitzung.ppm"
if ((sitzung_da)); then
    sleep 15
    log_schritt "VNC-Bild kurz nach der Sitzungsmarke ..."
    vnc_bild "$sitzung_vnc_ppm"
    if [[ -S "$mon" ]] && command -v socat >/dev/null 2>&1; then
        { sleep 1; printf 'screendump %s\n' "$sitzung_ppm"; sleep 2; } \
            | socat - "UNIX-CONNECT:$mon" >/dev/null 2>&1 || true
    fi
    panel_frist=$(( $(date +%s) + 900 ))
    while :; do
        [[ "$(date +%s)" -lt "$panel_frist" ]] || break
        qemu_lebt || break
        grep -q 'xfce4-panel' "$log" 2>/dev/null && break
        sleep 5
    done
    dauer=$(( $(date +%s) - start ))
    log_schritt "Sitzung und Panel nach ${dauer} s. Warte 15 s fuer den Screenshot."
    sleep 15
    # Lauf 23: QEMU endete, bevor der Bildtest im Gast seine Dateien auf die
    # Bild-Platte kopiert hatte. Darum warten wir auf seine letzte Zeile.
    # Runde 28: 150 s reichten nicht. Lauf 28 nahm den VNC-Abzug 5 Minuten vor
    # dem Ende des Gasttests, also bevor der Hintergrund gesetzt war, und
    # bewertete ein altes Bild. Jetzt 600 s, damit der Abzug wirklich nach
    # dem Setzen entsteht.
    test_frist=$(( $(date +%s) + 600 ))
    while :; do
        [[ "$(date +%s)" -lt "$test_frist" ]] || break
        qemu_lebt || break
        grep -q 'LUCAVIS-TEST fertig' "$log" 2>/dev/null && break
        sleep 5
    done
    log_schritt "Bildtest im Gast: $(grep -c 'LUCAVIS-TEST fertig' -- "$log" 2>/dev/null || echo 0) Fertig-Zeile(n)."
fi

# Bild ueber VNC. Danach der alte Monitor-Screenshot als Vergleich.
vnc_ppm="$ordner/$variante-vnc.ppm"
log_schritt "Bild ueber VNC ..."
vnc_bild "$vnc_ppm"
# Runde 27: Der Gast hat vor seiner letzten Zeile den Hintergrund gesetzt.
# Dieser Abzug muss mehr als zwei Farben zeigen, und die haeufigste darf
# nicht schwarz sein. Das Urteil schreibt der Lauf selbst ins Protokoll.
hintergrund_urteil="nicht gemessen"
hintergrund_ok=0
if [[ -s "$vnc_ppm" ]]; then
    if hintergrund_urteil="$(python3 "$SCRIPT_DIR/bild-pruefen.py" --datei "$vnc_ppm" 2>&1)"; then
        hintergrund_ok=1
    fi
fi
log_schritt "Bild nach dem Hintergrund: $hintergrund_urteil"
if ((hintergrund_ok)); then
    log_schritt "Hintergrund ist zu sehen: mehr als 2 Farben, Mehrheit nicht schwarz."
else
    log_schritt "Hintergrund ist nicht belegt: $hintergrund_urteil"
fi
if [[ -s "$vnc_ppm" ]]; then
    printf 'VNC-Bild nach dem Hintergrund als Text (%s):\n' "$(basename -- "$vnc_ppm")"
    python3 "$SCRIPT_DIR/ppm-text.py" --datei "$vnc_ppm" --breite 60 --hoehe 20 2>/dev/null \
        | sed 's/^/  |/'
fi
if [[ -S "$mon" ]]; then
    log_schritt "Vergleichsbild ueber den QEMU-Monitor ..."
    if command -v socat >/dev/null 2>&1; then
        { sleep 1; printf 'screendump %s\n' "$ppm"; sleep 2; } \
            | socat - "UNIX-CONNECT:$mon" >/dev/null 2>&1 || true
    else
        printf 'WARNUNG: socat fehlt, kein Screenshot.\n' >&2
    fi
fi

qemu_log="$(tail -n 20 -- "$work/qemu.log" 2>/dev/null || true)"
aufraeumen

# Zweiter Bildversuch mit einer anderen Grafikkarte. qxl ist der
# Paravirtual-Treiber, den das ISO mitbringt; std ist QEMUs Standard-VGA.
# So steht im Protokoll, welche Kombination ein Bild liefert.
vga_zweiter_versuch() {
    local karte="$1" nummer="$2" datei="$3" pid
    [[ -f "$testiso" ]] || return 0
    log_schritt "Zweiter Bildversuch: -vga $karte, VNC-Port $((5900 + nummer)) ..."
    qemu-system-x86_64 -m "$SPEICHER" -smp "$SMP" -accel "tcg,thread=multi" -cpu max \
        -display none -vga "$karte" -vnc "127.0.0.1:$nummer" -no-reboot \
        -serial "file:$work/$karte.log" -monitor "unix:$work/$karte-mon,server,nowait" \
        -net none -drive "file=$testiso,media=cdrom,format=raw,readonly=on" -boot d \
        >"$work/$karte-qemu.log" 2>&1 &
    pid=$!
    # Runde 27: Der QXL-Versuch blieb im Boot-Menue stehen, weil niemand ENTER
    # drueckte. Jetzt geht alle 20 s ein ENTER in die Maschine, bis sie bootet.
    probe_mon="$work/$karte-mon"
    if command -v socat >/dev/null 2>&1; then
        (
            for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14; do
                [[ -S "$probe_mon" ]] || { sleep 10; continue; }
                grep -q 'Starting lightdm\|Kernel command line' "$work/$karte.log" 2>/dev/null && break
                { sleep 1; printf 'sendkey ret\n'; sleep 1; } \
                    | socat - "UNIX-CONNECT:$probe_mon" >/dev/null 2>&1 || true
                sleep 20
            done
        ) >/dev/null 2>&1 &
    fi
    sleep "${VGA_PROBE_SEKUNDEN:-300}"
    vnc_port=$((5900 + nummer))
    vnc_bild "$datei"
    vnc_port=5901
    # Warum der Versuch scheiterte, steht in der QEMU-Ausgabe dieser Karte.
    if [[ ! -s "$datei" || ! -f "$datei" ]]; then
        log_schritt "QEMU-Ausgabe von -vga $karte (letzte 10 Zeilen):"
        tail -n 10 -- "$work/$karte-qemu.log" 2>/dev/null | sed 's/^/  /' || true
    fi
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
    bild_base64 "$datei" "$variante-vga-$karte"
}

probe_ppm=""
if [[ "$variante" == "bios" ]]; then
    probe_ppm="$ordner/$variante-vga-qxl.ppm"
    vga_zweiter_versuch qxl 2 "$probe_ppm" || true
fi

# Bild aus dem Gast holen, solange die Bild-Platte noch da ist. Die Sitzung
# schreibt desktop.png selbst (Gdk, ohne QEMU-Screenshot).
gast_png="$ordner/$variante-gast.png"
gast_text="nicht versucht"
if ((bild_platte_da)) && [[ -f "$bild_platte" ]]; then
    if mdir -b -i "$bild_platte" "::/desktop.png" >/dev/null 2>&1; then
        if mcopy -o -i "$bild_platte" "::/desktop.png" "$gast_png" >/dev/null 2>&1 \
            && [[ -s "$gast_png" ]]; then
            gast_text="$(stat -c %s -- "$gast_png") Bytes"
        else
            gast_text="desktop.png ist auf der Platte, mcopy scheitert"
        fi
    else
        gast_text="kein desktop.png auf der Bild-Platte"
    fi
else
    gast_text="keine Bild-Platte"
fi
log_schritt "Bild aus der Sitzung (Gast): $gast_text"
if grep -q 'LUCAVIS-BILD' "$log" 2>/dev/null; then
    printf 'Zeilen der Sitzung zum Bild:\n'
    tr -d '\r' <"$log" | grep 'LUCAVIS-BILD' | tail -n 5 | sed 's/^/  /'
fi

# Gegenprobe von innen: der Gast legt einen rohen Abzug von /dev/fb0 und die
# Werte aus /sys/class/graphics/fb0 auf die Bild-Platte. Hier wird daraus ein
# PPM. Ist der Framebuffer gefuellt und das QEMU-Bild schwarz, liegt es an der
# Anzeige und nicht an X.
fb_ppm=""
fb_text="nicht versucht"
if ((bild_platte_da)) && [[ -f "$bild_platte" ]]; then
    roh="$ordner/$variante-fb.raw"
    info="$ordner/$variante-fb.info"
    if mcopy -o -i "$bild_platte" "::/lucavis-fb.raw" "$roh" >/dev/null 2>&1 \
        && mcopy -o -i "$bild_platte" "::/lucavis-fb.info" "$info" >/dev/null 2>&1; then
        fb_ppm="$ordner/$variante-fb.ppm"
        fb_text="$(python3 "$SCRIPT_DIR/fb-bild.py" --roh "$roh" --info "$info" \
            --ausgabe "$fb_ppm" 2>&1 || true)"
        [[ -n "$fb_text" ]] || fb_text="fb-bild.py gab nichts aus"
    else
        fb_text="kein lucavis-fb.raw auf der Bild-Platte"
    fi
fi
log_schritt "Framebuffer aus dem Gast: $fb_text"
if grep -q 'LUCAVIS-FB\|LUCAVIS-WERKZEUGE' "$log" 2>/dev/null; then
    printf 'Zeilen der Sitzung zum Framebuffer:\n'
    tr -d '\r' <"$log" | grep 'LUCAVIS-FB\|LUCAVIS-WERKZEUGE' | tail -n 8 | sed 's/^/  /'
fi

# Runde 25: der trennende Test. xwd -root (was X sieht) gegen /dev/fb0.
# rot_ppm ist das Bild, das X selbst nach xsetroot -solid red zeigt.
rot_ppm=""
rot_text="nicht versucht"
fbtest_text="nicht versucht"
if ((bild_platte_da)) && [[ -f "$bild_platte" ]] \
    && mdir -b -i "$bild_platte" ::/xwd-rot.xwd >/dev/null 2>&1; then
    for datei in xwd-vorher.xwd xwd-rot.xwd fb-rot.raw fb-rot.info fenster.txt; do
        mcopy -o -i "$bild_platte" "::/$datei" "$ordner/$variante-$datei" >/dev/null 2>&1 || true
    done
    if [[ -s "$ordner/$variante-xwd-rot.xwd" ]]; then
        rot_ppm="$ordner/$variante-xwd-rot.ppm"
        rot_text="$(python3 "$SCRIPT_DIR/xwd-bild.py" --xwd "$ordner/$variante-xwd-rot.xwd" \
            --ausgabe "$rot_ppm" 2>&1 || true)"
        [[ -n "$rot_text" ]] || rot_text="xwd-bild.py gab nichts aus"
    fi
    if [[ -s "$ordner/$variante-xwd-vorher.xwd" ]]; then
        python3 "$SCRIPT_DIR/xwd-bild.py" --xwd "$ordner/$variante-xwd-vorher.xwd" \
            --ausgabe "$ordner/$variante-xwd-vorher.ppm" 2>&1 || true
    fi
    if [[ -s "$ordner/$variante-fb-rot.raw" && -s "$ordner/$variante-fb-rot.info" ]]; then
        fbtest_text="$(python3 "$SCRIPT_DIR/fb-bild.py" --roh "$ordner/$variante-fb-rot.raw" \
            --info "$ordner/$variante-fb-rot.info" \
            --ausgabe "$ordner/$variante-fb-rot.ppm" 2>&1 || true)"
    fi
else
    rot_text="kein xwd-rot.xwd auf der Bild-Platte"
fi
log_schritt "X-Sicht nach xsetroot rot: $rot_text"
# Der Artefakt-Upload ist in Runde 25 voll (Speichergrenze bei GitHub). Darum
# steht das Bild zusaetzlich als grobe Textfassung im Job-Protokoll.
if [[ -n "$rot_ppm" && -s "$rot_ppm" ]]; then
    printf 'X-Sicht rot als Text (%s):\n' "$(basename -- "$rot_ppm")"
    python3 "$SCRIPT_DIR/ppm-text.py" --datei "$rot_ppm" --breite 60 --hoehe 20 2>/dev/null \
        | sed 's/^/  |/'
fi
log_schritt "Framebuffer nach xsetroot rot: $fbtest_text"
if [[ -s "$ordner/$variante-fb-rot.ppm" ]]; then
    printf 'Framebuffer rot als Text (%s):\n' "$(basename -- "$ordner/$variante-fb-rot.ppm")"
    python3 "$SCRIPT_DIR/ppm-text.py" --datei "$ordner/$variante-fb-rot.ppm" --breite 60 --hoehe 20 2>/dev/null \
        | sed 's/^/  |/'
fi
# Die Beweisbilder als Base64 (siehe bild_base64 oben).
if [[ -n "$rot_ppm" && -s "$rot_ppm" ]]; then
    bild_base64 "$rot_ppm" "$variante-xwd-rot"
fi
if [[ -s "$ordner/$variante-fb-rot.ppm" ]]; then
    bild_base64 "$ordner/$variante-fb-rot.ppm" "$variante-fb-rot"
fi
bild_base64 "$vnc_ppm" "$variante-vnc"
if [[ -s "$ordner/$variante-vnc-sitzung.ppm" ]]; then
    bild_base64 "$ordner/$variante-vnc-sitzung.ppm" "$variante-vnc-sitzung"
fi
if grep -q 'LUCAVIS-TEST\|LUCAVIS-FENSTERTEST' "$log" 2>/dev/null; then
    printf 'Zeilen des Bild- und Fenstertests:\n'
    tr -d '\r' <"$log" | grep 'LUCAVIS-TEST\|LUCAVIS-FENSTERTEST' | tail -n 40 | sed 's/^/  /'
fi

trap 'rm -rf -- "$work"' EXIT

# Eine Kopie des Rasterbildes fuers Messen behalten; das PPM selbst wird
# gleich geloescht, wenn das PNG daraus entstanden ist.
if [[ -s "$ppm" ]] && command -v pnmtopng >/dev/null 2>&1; then
    pnmtopng "$ppm" >"$png" 2>/dev/null || true
fi
[[ -f "$png" ]] || png="$ppm"
if [[ -f "$png" && "$png" != "$ppm" ]]; then
    rm -f -- "$ppm"
fi
# Die Testkopie ist mehrere GB gross; sie wird nicht gebraucht.
rm -f -- "$testiso"

log_schritt "Dauer bis zur Sitzung oder Abbruch: $dauer s (Kernel: $kernel_da, Sitzung: $sitzung_da, Grenze: $grenze s)"
if [[ -n "$qemu_log" ]]; then
    printf 'QEMU-Ausgabe (stderr, letzte 20 Zeilen):\n'
    printf '%s\n' "$qemu_log" | sed 's/^/  /'
else
    printf 'Hinweis: QEMU hat nichts auf stderr geschrieben.\n'
fi

zeige_auszug "Lauf beendet"

# Sitzungsprotokoll: die Zeilen, die erklaeren, warum X startet oder nicht.
# Mit systemd.journald.forward_to_console stehen sie auf der seriellen Konsole.
zeige_sitzungslog() {
    local treffer
    treffer="$(tr -d '\r' <"$log" 2>/dev/null \
        | grep -i -E 'lightdm|xorg|xfce|[Ss]itzung|LUCAVIS-SITZUNG|greeter' \
        | tail -n 60 || true)"
    printf '\n--- Sitzungsprotokoll (%s): lightdm, Xorg, XFCE, letzte 60 Zeilen ---\n' "$variante"
    if [[ -n "$treffer" ]]; then
        printf '%s\n' "$treffer" | sed 's/^/  /'
    else
        printf '  Keine Zeile zu lightdm, Xorg oder XFCE im seriellen Log.\n'
    fi
    local fehler
    fehler="$(tr -d '\r' <"$log" 2>/dev/null | grep -E '\(EE\)|Fatal server error|Cannot open|No screens found' \
        | head -n 10 || true)"
    if [[ -n "$fehler" ]]; then
        printf '  X-Fehler (Auswahl):\n'
        printf '%s\n' "$fehler" | sed 's/^/    /'
    else
        printf '  Keine X-Fehlerzeile ((EE), Fatal server error, No screens found).\n'
    fi
    printf -- '--- Ende des Sitzungsprotokolls ---\n\n'
}

# Bild messen: Farben und Anteil der Pixel, die nicht fast schwarz sind.
# Ein schwarzer Bildschirm mit einem Textcursor ergibt wenige Farben. Ein
# Desktop mit Panel und Hintergrund ergibt viele.
bild_ok="unbekannt"
bild_text="kein Bild"
bild_messen() {
    local datei="$1" roh wert farben anteil
    if [[ ! -s "$datei" ]] || ! command -v pnmtoplainpnm >/dev/null 2>&1 \
        || ! command -v python3 >/dev/null 2>&1; then
        bild_text="Bild nicht messbar (kein PPM oder netpbm/python3 fehlt)"
        bild_ok="unbekannt"
        return 0
    fi
    roh="$work/bild.ppm"
    if ! pnmtoplainpnm "$datei" >"$roh" 2>/dev/null; then
        bild_text="Bild nicht lesbar (pnmtoplainpnm gescheitert)"
        bild_ok="unbekannt"
        return 0
    fi
    wert="$(python3 - "$roh" <<'PY'
import sys

try:
    with open(sys.argv[1], "rb") as datei:
        teile = datei.read().split()
except OSError:
    print("farben=0 nicht_schwarz=0.0")
    raise SystemExit(0)

if len(teile) < 5 or teile[0] != b"P3":
    print("farben=0 nicht_schwarz=0.0")
    raise SystemExit(0)

daten = teile[4:]
pixel = [tuple(int(v) for v in daten[i:i + 3]) for i in range(0, len(daten) - 2, 3)]
if not pixel:
    print("farben=0 nicht_schwarz=0.0")
    raise SystemExit(0)

farben = len(set(pixel))
hell = sum(1 for r, g, b in pixel if r + g + b > 60)
print("farben=%d nicht_schwarz=%.1f" % (farben, 100.0 * hell / len(pixel)))
PY
)"
    farben="$(sed -n 's/.*farben=\([0-9]*\).*/\1/p' <<<"$wert")"
    anteil="$(sed -n 's/.*nicht_schwarz=\([0-9.]*\).*/\1/p' <<<"$wert")"
    bild_text="${farben:-0} Farben, ${anteil:-0}% der Pixel nicht schwarz"
    if [[ "${farben:-0}" -ge 16 ]] && awk -v a="${anteil:-0}" 'BEGIN { exit !(a >= 5.0) }'; then
        bild_ok="ja"
    else
        bild_ok="nein"
    fi
}

# Ein Bild in PPM umwandeln und messen. Gibt "Farben|ok|Text" aus. Die
# Messung laeuft in einer Unterschale, darum kommt alles im Text zurueck.
kandidat_messen() {
    local datei="$1" roh="$work/kandidat.ppm" farben
    [[ -s "$datei" ]] || return 1
    case "$datei" in
        *.png)
            command -v pngtopnm >/dev/null 2>&1 || return 1
            pngtopnm "$datei" >"$roh" 2>/dev/null || return 1
            ;;
        *) cp -- "$datei" "$roh" 2>/dev/null || return 1 ;;
    esac
    bild_messen "$roh"
    farben="$(sed -n 's/^\([0-9]*\) Farben.*/\1/p' <<<"$bild_text")"
    printf '%s|%s|%s\n' "${farben:-0}" "$bild_ok" "$bild_text"
}

if [[ -s "$sitzung_ppm" ]] && command -v pnmtopng >/dev/null 2>&1; then
    pnmtopng "$sitzung_ppm" >"$ordner/$variante-sitzung.png" 2>/dev/null || true
fi

# Drei Kandidaten: Bild aus dem Gast, QEMU-Screenshot am Ende, QEMU-Bild kurz
# nach der Marke. Das mit den meisten Farben zaehlt.
bild_farben=-1
bild_ok="nein"
bild_text="kein Bild"
bild_ok_gut="nein"
bild_text_gut="kein Bild"
for kandidat in "$gast_png" "$vnc_ppm" "$sitzung_vnc_ppm" "$probe_ppm" "$fb_ppm" \
    "$png" "$ordner/$variante-sitzung.png"; do
    [[ -f "$kandidat" ]] || continue
    if ! werte="$(kandidat_messen "$kandidat")"; then
        log_schritt "Bild nicht messbar: $(basename -- "$kandidat")"
        continue
    fi
    IFS='|' read -r farben farben_ok farben_text <<<"$werte"
    farben="${farben:-0}"
    log_schritt "Bild $(basename -- "$kandidat"): $farben_text"
    if (( farben > bild_farben )); then
        bild_farben=$farben
        bild_ok_gut="${farben_ok:-nein}"
        bild_text_gut="$farben_text"
        png="$kandidat"
    fi
done
bild_ok="$bild_ok_gut"
bild_text="$bild_text_gut"
printf 'Bild: %s (Screenshot: %s)\n' "$bild_text" "$(basename -- "$png")"

zeige_sitzungslog

set +e
bash "$PRUEF" --log "$log" --variante "$variante" --dauer "$dauer" --grenze "$grenze" \
    --auszug "$auszug" --bild-ok "$bild_ok" --bild-text "$bild_text" \
    | tee "$ordner/$variante-ergebnis.txt"
code=${PIPESTATUS[0]}
set -e

fall="gescheitert"
[[ "$code" -eq 0 ]] && fall="bestanden"
[[ "$code" -eq 3 ]] && fall="Warnung"
zeile="$(sed -n 's/^Grund: //p' "$ordner/$variante-ergebnis.txt" | head -n1)"
[[ -n "$zeile" ]] || zeile="kein Grund angegeben"
shot_name="${png##*/}"
[[ -e "$png" ]] || shot_name="keiner"
{
    printf '| %s | %s | %s s | %s | %s |\n' \
        "$(tr '[:lower:]' '[:upper:]' <<<"$variante")" "$fall" "$dauer" \
        "$zeile" "$shot_name"
} >"$ordner/$variante-zeile.md"

if [[ "$code" -eq 3 ]]; then
    printf '\nWARNUNG: Boot-Test %s ist nicht ganz durchgelaufen, aber der Kernel laeuft. Log: %s\n' \
        "$variante" "$log" >&2
    exit 3
fi
if [[ "$code" -ne 0 ]]; then
    printf '\nFEHLER: Boot-Test %s ist gescheitert. Log: %s\n' "$variante" "$log" >&2
    exit 1
fi
printf '\nBoot-Test %s ist bestanden.\n' "$variante"
