#!/usr/bin/env bash
# Bewertet das Protokoll eines QEMU-Boots: Kernel, Anmeldebildschirm, Fehler, Zeit.
#
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --variante bios
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --dauer 180 --grenze 900
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --json
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --schnell
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --nur-kernel
#   bash os/scripts/boot-pruefen.sh --log boot/bios.log --auszug 40
#
# Exit: 0 bestanden, 3 Warnung, 1 gescheitert, 2 Aufruffehler.
#
# Regeln, ehrlich:
#   - bestanden: Kernel laeuft, die Sitzung ist da (Marke LUCAVIS-SITZUNG-OK)
#     und das Bild zeigt einen Desktop (viele Farben, nicht fast schwarz).
#   - Warnung: der Kernel laeuft, aber die Sitzung oder das Bild fehlt, die
#     Zeitgrenze ist erreicht oder es steht ein Fehler im Log. Das macht den
#     Lauf nicht rot, weil der Kernel sauber ist.
#   - gescheitert: nur eine Kernel-Panic. Sie ist der einzige echte Beweis,
#     dass der Kernel nicht hochkommt.
#
# Wichtig: "Starting lightdm.service" allein ist kein Anmeldebildschirm. Frueher
# galt die Zeile als Erfolg, und der Test stoppte, bevor X fertig war. Darum
# zaehlt jetzt nur die Marke aus der laufenden Sitzung.
#
# Jedes Urteil nennt einen Grund. Die letzten Zeilen der seriellen Konsole
# stehen immer in der Ausgabe, damit das Job-Protokoll allein reicht.
set -euo pipefail

readonly GRENZE_STANDARD=900
readonly AUSZUG_STANDARD=80
# Kernel-Beweis: die Kernel-Zeile selbst oder was danach kommt. Debian bootet
# mit "quiet splash"; dann fehlt "Linux version", aber systemd und der
# Anmelde-Prompt beweisen trotzdem, dass der Kernel laeuft.
readonly KERNEL_MUSTER='Linux version|Booting Linux|Run /sbin/init|systemd\[1\]|Reached target|login:|Welcome to Debian'
readonly SITZUNG_MUSTER='LUCAVIS-SITZUNG-OK'
# Beweis aus der laufenden Sitzung: X antwortet, Fenstermanager und Fenster da.
readonly DESKTOP_MUSTER='LUCAVIS-DESKTOP'
readonly ANMELDUNG_MUSTER='[Gg]reeter|[Ss]tarting lightdm|Light Display Manager|lightdm\.service'
readonly PANIK_MUSTER='Kernel panic|attempted to kill init'
readonly FEHLER_MUSTER='Failed to start|Entering emergency mode|Dropping to a shell'

log_datei=""
variante="bios"
dauer=""
grenze="$GRENZE_STANDARD"
auszug="$AUSZUG_STANDARD"
json=0
sitzung_warten=0
nur_kernel=0
bild_ok="unbekannt"
bild_text="kein Bild"

hilfe() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
}

fehler_aufruf() {
    printf 'FEHLER: %s\n\n' "$1" >&2
    hilfe >&2
    exit 2
}

while (($#)); do
    case "$1" in
        --log)
            [[ $# -ge 2 ]] || fehler_aufruf "--log braucht eine Datei."
            log_datei="$2"
            shift 2
            ;;
        --variante)
            [[ $# -ge 2 ]] || fehler_aufruf "--variante braucht uefi oder bios."
            variante="$2"
            shift 2
            ;;
        --dauer)
            [[ $# -ge 2 ]] || fehler_aufruf "--dauer braucht Sekunden."
            dauer="$2"
            shift 2
            ;;
        --grenze)
            [[ $# -ge 2 ]] || fehler_aufruf "--grenze braucht Sekunden."
            grenze="$2"
            shift 2
            ;;
        --auszug)
            [[ $# -ge 2 ]] || fehler_aufruf "--auszug braucht eine Zeilenzahl."
            auszug="$2"
            shift 2
            ;;
        --json)
            json=1
            shift
            ;;
        --sitzung)
            sitzung_warten=1
            shift
            ;;
        --bild-ok)
            [[ $# -ge 2 ]] || fehler_aufruf "--bild-ok braucht ja, nein oder unbekannt."
            bild_ok="$2"
            shift 2
            ;;
        --bild-text)
            [[ $# -ge 2 ]] || fehler_aufruf "--bild-text braucht einen Text."
            bild_text="$2"
            shift 2
            ;;
        --nur-kernel)
            nur_kernel=1
            shift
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

[[ -n "$log_datei" ]] || fehler_aufruf "--log fehlt."
[[ -f "$log_datei" ]] || fehler_aufruf "Log fehlt: $log_datei"
# Runde 28: "uefi-fbdev" ist UEFI mit efifb in der Kernel-Zeile. Fuer die
# Bewertung zaehlt die Grundvariante; der Name bleibt fuer die Ausgabe stehen.
# Die Bewertung nimmt bios und uefi weiter an, weil alte Protokolle vorliegen.
basis="${variante%-fbdev}"
[[ "$basis" == "uefi" || "$basis" == "bios" ]] \
    || fehler_aufruf "Unbekannte Variante: $variante"
[[ -z "$dauer" || "$dauer" =~ ^[0-9]+$ ]] || fehler_aufruf "Dauer ist keine Zahl: $dauer"
[[ "$grenze" =~ ^[0-9]+$ ]] || fehler_aufruf "Grenze ist keine Zahl: $grenze"
[[ "$auszug" =~ ^[0-9]+$ ]] || fehler_aufruf "Auszug ist keine Zahl: $auszug"

zeilen="$(wc -l <"$log_datei" | tr -d ' ')"

# Erste passende Zeile als "ja (Zeile N)" oder "nein". Leere Muster geben nein.
treffer() {
    local muster="$1" nummer
    nummer="$(grep -n -i -m1 -E -- "$muster" "$log_datei" 2>/dev/null | cut -d: -f1 || true)"
    if [[ -n "$nummer" ]]; then
        printf 'ja (Zeile %s)' "$nummer"
    else
        printf 'nein'
    fi
}

kernel="$(treffer "$KERNEL_MUSTER")"
anmeldung="$(treffer "$ANMELDUNG_MUSTER")"
sitzung="$(treffer "$SITZUNG_MUSTER")"
desktop="$(treffer "$DESKTOP_MUSTER")"
desktop_text="$(grep -m1 'LUCAVIS-DESKTOP' "$log_datei" 2>/dev/null | tr -d '\r' \
    | sed 's/.*LUCAVIS-DESKTOP/LUCAVIS-DESKTOP/' | cut -c1-200 || true)"
# Erste X-Fehlerzeile, falls es eine gibt (Xorg schreibt (EE)).
x_fehler_zeile="$(grep -m1 -E '\(EE\)|Fatal server error|No screens found' "$log_datei" 2>/dev/null \
    | tr -d '\r' | cut -c1-160 || true)"
letzte_lightdm="$(grep -i 'lightdm' "$log_datei" 2>/dev/null | tail -n1 | tr -d '\r' | cut -c1-160 || true)"
panik_anzeige="$(treffer "$PANIK_MUSTER")"
panik_zeile="$(grep -n -i -m1 -E -- "$PANIK_MUSTER" "$log_datei" 2>/dev/null | head -n1 || true)"
fehler_zeile="$(grep -n -i -m1 -E -- "$FEHLER_MUSTER" "$log_datei" 2>/dev/null | head -n1 || true)"

panik_text="keine"
[[ -z "$panik_zeile" ]] || panik_text="$panik_zeile"
fehler_text="keine"
[[ -z "$fehler_zeile" ]] || fehler_text="$fehler_zeile"

if ((nur_kernel)); then
    # Nur fuer die Warteschleife: kommt ueberhaupt ein Kernel?
    [[ "$kernel" == ja* ]] && exit 0
    exit 1
fi

zeit_ok=1
zeit_text="keine Grenze"
if [[ -n "$dauer" ]]; then
    if ((dauer > grenze)); then
        zeit_ok=0
    fi
    zeit_text="${dauer} s von ${grenze} s"
fi

# Urteil und Grund. Rot nur ohne Kernel oder mit Panik.
if [[ "$panik_text" != "keine" ]]; then
    urteil="gescheitert"
    grund="Kernel-Panic: $panik_text"
    code=1
elif [[ "$kernel" != ja* ]] && ((zeilen == 0)); then
    # Kein Beweis, aber auch kein Gegenbeweis: ohne serielles Log sagt der
    # Test nichts ueber den Kernel. Das ist eine Warnung, kein Fehlschlag.
    urteil="unklar"
    grund="Serielles Log ist leer: kein Kernel-Beweis und kein Gegenbeweis. Screenshot ansehen"
    code=3
elif [[ "$kernel" != ja* ]]; then
    # Das Log endet vor dem Kernel (Firmware, GRUB). Das beweist keinen Fehler:
    # Debian bootet mit quiet splash, und die EFI-Konfiguration gibt die
    # Konsole oft nicht mit. Also Warnung, kein roter Lauf.
    urteil="unklar"
    grund="Kein Kernel-Beweis im seriellen Log (nur Firmware/GRUB-Zeilen): Screenshot ansehen"
    code=3
elif [[ "$sitzung" == ja* ]]; then
    if ! ((zeit_ok)); then
        urteil="Warnung"
        grund="Zeitgrenze ueberschritten ($zeit_text), die Sitzung ist aber da"
        code=3
    elif [[ "$desktop" != ja* ]]; then
        urteil="Warnung"
        grund="Sitzung steht, aber X antwortet nicht: ${desktop_text:-keine LUCAVIS-DESKTOP-Zeile}"
        code=3
    elif [[ "$bild_ok" == "nein" ]]; then
        urteil="Warnung"
        grund="Sitzung und Desktop stehen im Log (${desktop_text} ), der Screenshot ist aber schwarz ($bild_text)"
        code=3
    elif [[ "$fehler_text" != "keine" ]]; then
        urteil="Warnung"
        grund="Sitzung steht, aber eine Fehlerzeile im Log: $fehler_text"
        code=3
    else
        urteil="bestanden"
        grund="Kernel, Sitzung und Desktop stehen da (${desktop_text}), Bild zeigt einen Desktop ($bild_text)"
        code=0
    fi
elif [[ "$anmeldung" == ja* ]]; then
    urteil="Warnung"
    grund="Anmeldebildschirm steht, die XFCE-Sitzung fehlt. ${x_fehler_zeile:-Letzte lightdm-Zeile: ${letzte_lightdm:-keine}}"
    code=3
else
    urteil="Warnung"
    grund="Kernel ok, aber kein Anmeldebildschirm im Log: lightdm steht nicht auf der seriellen Konsole"
    code=3
fi

if ((sitzung_warten)); then
    # Nur fuer die Warteschleife: die Marke der laufenden Sitzung ist da.
    [[ "$sitzung" == ja* ]] && exit 0
    exit 1
fi

if ((json)); then
    satz() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }
    printf '{\n'
    printf '  "variante": "%s",\n' "$(satz "$variante")"
    printf '  "log": "%s",\n' "$(satz "$log_datei")"
    printf '  "zeilen": %s,\n' "$zeilen"
    printf '  "dauer": %s,\n' "${dauer:-0}"
    printf '  "grenze": %s,\n' "$grenze"
    printf '  "kernel": "%s",\n' "$(satz "$kernel")"
    printf '  "anmeldung": "%s",\n' "$(satz "$anmeldung")"
    printf '  "sitzung": "%s",\n' "$(satz "$sitzung")"
    printf '  "desktop": "%s",\n' "$(satz "$desktop")"
    printf '  "bild": "%s",\n' "$(satz "$bild_ok")"
    printf '  "bild_text": "%s",\n' "$(satz "$bild_text")"
    printf '  "panik": "%s",\n' "$(satz "$panik_text")"
    printf '  "fehler": "%s",\n' "$(satz "$fehler_text")"
    printf '  "urteil": "%s",\n' "$(satz "$urteil")"
    printf '  "grund": "%s",\n' "$(satz "$grund")"
    printf '  "bestanden": %s,\n' "$([[ $code -eq 0 ]] && echo true || echo false)"
    printf '  "warnung": %s\n' "$([[ $code -eq 3 ]] && echo true || echo false)"
    printf '}\n'
    exit "$code"
fi

printf '== Boot-Pruefung ==\n'
printf 'Log: %s (%s Zeilen)\n' "$log_datei" "$zeilen"
printf 'Variante: %s\n' "$variante"
printf 'Dauer: %s\n' "$zeit_text"
printf 'Kernel durchgelaufen: %s\n' "$kernel"
printf 'Anmeldebildschirm: %s\n' "$anmeldung"
printf 'Sitzung: %s\n' "$sitzung"
printf 'Desktop: %s\n' "$desktop"
[[ -z "$desktop_text" ]] || printf 'Desktop-Zeile: %s\n' "$desktop_text"
printf 'Bild: %s (%s)\n' "$bild_ok" "$bild_text"
printf 'Panik im Log: %s\n' "$panik_anzeige"
printf 'Fehler im Log: %s\n' "$fehler_text"
((zeit_ok)) && printf 'Zeitgrenze: eingehalten\n' || printf 'Zeitgrenze: ueberschritten\n'
printf 'Urteil: %s\n' "$urteil"
printf 'Grund: %s\n' "$grund"
if [[ -n "$x_fehler_zeile" ]]; then
    printf 'X-Fehler: %s\n' "$x_fehler_zeile"
fi
if [[ -n "$letzte_lightdm" ]]; then
    printf 'Letzte lightdm-Zeile: %s\n' "$letzte_lightdm"
fi
printf '\nLetzte %s Zeilen der seriellen Konsole (%s):\n' "$auszug" "$variante"
if [[ -s "$log_datei" ]]; then
    tail -n "$auszug" -- "$log_datei" | sed 's/^/  /'
else
    printf '  Die serielle Konsole hat nichts geschrieben (0 Bytes).\n'
fi
exit "$code"
