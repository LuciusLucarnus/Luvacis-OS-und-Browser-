#!/usr/bin/env bash
# Erzeugt pruefungen/BERICHT.md und pruefungen/BERICHT.html aus echten Quellen.
#
#   bash os/scripts/bericht.sh
#   bash os/scripts/bericht.sh --ohne-pruefen
#
# Quellen: model.py (Version, Runde), ein frischer Lauf von pruefen.sh,
# ein frischer Trockenlauf (build.sh --trockenlauf), die Apps im Overlay
# (Beschreibung und Selbstpruefung aus ihrer eigenen --help) und die Logs
# in pruefungen/.
#
# Ist pruefen.sh rot, schreibt der Bericht "Pruefungen rot" und endet mit 1.
#
# Optionen: --ausgabe-ordner DIR, --pruefen-log DATEI,
#   --trockenlauf-log DATEI, --trockenlauf-dir DIR, --apps-datei DATEI, --hilfe
# Exit: 0 Bericht geschrieben, 1 Pruefungen rot, 2 Aufruffehler.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LUCAVIS_DIR="$(dirname -- "$SCRIPT_DIR")"
readonly SCRIPT_DIR LUCAVIS_DIR
readonly LIB="$LUCAVIS_DIR/overlay/usr/local/lib/lucavis"
readonly OVERLAY="$LUCAVIS_DIR/overlay"

ausgabe="$LUCAVIS_DIR/pruefungen"
pruefen_log=""
trockenlauf_log=""
trockenlauf_dir="$LUCAVIS_DIR/build-trockenlauf"
apps_datei=""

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
        --ausgabe-ordner)
            [[ $# -ge 2 ]] || fehler_aufruf "--ausgabe-ordner braucht einen Pfad."
            ausgabe="$2"
            shift 2
            ;;
        --pruefen-log)
            [[ $# -ge 2 ]] || fehler_aufruf "--pruefen-log braucht eine Datei."
            pruefen_log="$2"
            shift 2
            ;;
        --trockenlauf-log)
            [[ $# -ge 2 ]] || fehler_aufruf "--trockenlauf-log braucht eine Datei."
            trockenlauf_log="$2"
            shift 2
            ;;
        --trockenlauf-dir)
            [[ $# -ge 2 ]] || fehler_aufruf "--trockenlauf-dir braucht einen Pfad."
            trockenlauf_dir="$2"
            shift 2
            ;;
        --apps-datei)
            [[ $# -ge 2 ]] || fehler_aufruf "--apps-datei braucht eine Datei."
            apps_datei="$2"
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

[[ -d "$ausgabe" ]] || mkdir -p -- "$ausgabe"
[[ -f "$LIB/lucavis_core/model.py" ]] || fehler_aufruf "model.py fehlt: $LIB/lucavis_core/model.py"
[[ -n "$pruefen_log" ]] && [[ ! -f "$pruefen_log" ]] && fehler_aufruf "Log fehlt: $pruefen_log"
[[ -n "$trockenlauf_log" ]] && [[ ! -f "$trockenlauf_log" ]] && fehler_aufruf "Log fehlt: $trockenlauf_log"
[[ -n "$apps_datei" ]] && [[ ! -f "$apps_datei" ]] && fehler_aufruf "Datei fehlt: $apps_datei"

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
# Keine __pycache__ im Overlay: die wuerde sonst mit ins ISO wandern.
export PYTHONPYCACHEPREFIX="$work/pycache"

log_schritt() { printf '==> %s\n' "$*"; }

# --------------------------------------------------------------------------
# Werte aus model.py
# --------------------------------------------------------------------------

mapfile -t modell < <(python3 - "$LIB" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from lucavis_core import model
print(model.LUCAVIS_VERSION)
print(model.LUCAVIS_CODENAME)
print(model.LUCAVIS_RUNDE)
print(model.BUILD_ID)
PY
)
version="${modell[0]}"
codename="${modell[1]}"
runde="${modell[2]}"
build="${modell[3]}"
heute="$(date -u +%d.%m.%Y)"
readonly version codename runde build heute

# --------------------------------------------------------------------------
# Pruefungen
# --------------------------------------------------------------------------

pruef_log="$ausgabe/pruefen-bericht.log"
pruef_code=0
if [[ -n "$pruefen_log" ]]; then
    pruef_log="$pruefen_log"
    log_schritt "Pruefungen aus dem vorhandenen Log: $pruef_log"
else
    log_schritt "Starte pruefen.sh (dauert ein paar Sekunden) ..."
    set +e
    bash "$SCRIPT_DIR/pruefen.sh" >"$pruef_log" 2>&1
    pruef_code=$?
    set -e
    log_schritt "pruefen.sh beendet mit Exit $pruef_code."
fi

tests="$(grep -oE '^Ran [0-9]+ tests?' "$pruef_log" 2>/dev/null | tail -1 | grep -oE '[0-9]+' || true)"
[[ -n "$tests" ]] || tests=""
rot=0
[[ -z "$tests" ]] && rot=1
((pruef_code != 0)) && rot=1
grep -q '^FAILED' "$pruef_log" 2>/dev/null && rot=1
grep -q 'Pruefung(en) sind fehlgeschlagen' "$pruef_log" 2>/dev/null && rot=1

# --------------------------------------------------------------------------
# Trockenlauf
# --------------------------------------------------------------------------

tlog="$ausgabe/bericht-trockenlauf.log"
if [[ -n "$trockenlauf_log" ]]; then
    tlog="$trockenlauf_log"
    log_schritt "Trockenlauf aus dem vorhandenen Log: $tlog"
else
    log_schritt "Starte den Trockenlauf (dauert etwa eine halbe Minute) ..."
    if ! bash "$SCRIPT_DIR/build.sh" --trockenlauf >"$tlog" 2>&1; then
        printf 'Hinweis: der Trockenlauf ist gescheitert. Der Bericht nennt keine Zahlen.\n' >&2
    fi
fi

zahl() { sed -n "s/.*$1: \([0-9]\+\) $2.*/\1/p" "$tlog" 2>/dev/null | tail -1 || true; }
squash="$(zahl 'Squashfs' 'Bytes')"
overlay_anzahl="$(sed -n 's/.*Overlay im Squashfs: \([0-9]\+\) Dateien.*/\1/p' "$tlog" 2>/dev/null | tail -1 || true)"
iso_bios="$(sed -n 's/.*lucavisos-1\.0-bios\.iso: \([0-9]\+\) Bytes.*/\1/p' "$tlog" 2>/dev/null | tail -1 || true)"
iso_uefi="$(sed -n 's/.*lucavisos-1\.0-uefi\.iso: \([0-9]\+\) Bytes.*/\1/p' "$tlog" 2>/dev/null | tail -1 || true)"
sha_bios=""
sha_uefi=""
sha_stand="nicht geprueft"
sums="$trockenlauf_dir/SHA256SUMS"
if [[ -f "$sums" ]]; then
    sha_bios="$(grep -m1 'bios\.iso' "$sums" | cut -d' ' -f1 || true)"
    sha_uefi="$(grep -m1 'uefi\.iso' "$sums" | cut -d' ' -f1 || true)"
    if (cd "$trockenlauf_dir" && sha256sum -c SHA256SUMS >/dev/null 2>&1); then
        sha_stand="geprueft, alle Dateien stimmen"
    else
        sha_stand="Pruefsumme stimmt nicht"
    fi
fi
[[ -n "$squash" ]] || squash="keine Angabe"
[[ -n "$overlay_anzahl" ]] || overlay_anzahl="keine Angabe"
[[ -n "$iso_bios" ]] || iso_bios="keine Angabe"
[[ -n "$iso_uefi" ]] || iso_uefi="keine Angabe"
[[ -n "$sha_bios" ]] || sha_bios="keine Angabe"
[[ -n "$sha_uefi" ]] || sha_uefi="keine Angabe"

# --------------------------------------------------------------------------
# Apps: Version aus model.py, Beschreibung und Befehl aus ihrer --help
# --------------------------------------------------------------------------

apps="$work/apps.tsv"
if [[ -n "$apps_datei" ]]; then
    cp -- "$apps_datei" "$apps"
    log_schritt "Apps aus der Datei: $apps_datei"
else
    log_schritt "Frage die Apps nach Version, Beschreibung und Selbstpruefung ..."
    python3 - "$LIB" "$OVERLAY" >"$apps" <<'PY'
import os
import subprocess
import sys

lib, overlay = sys.argv[1], sys.argv[2]
sys.path.insert(0, lib)
from lucavis_core import model  # noqa: E402

# Anzeigename, Modul, Konstante in model.py (None: Teil von Lucavis),
# Selbstpruefung als Argumente.
APPS = [
    ("Einstellungen", "einstellungen", "lucavis-einstellungen", "APP_VERSION", ["--status"]),
    ("EVE", "eve", "lucavis-eve", "EVE_VERSION", ["--status"]),
    ("Suche", "suche", "lucavis-suche", "SUCHE_VERSION", ["--text", "Fokus"]),
    ("Sitzung", "sitzung", "lucavis-sitzung", "SITZUNG_VERSION", ["--liste"]),
    ("Ablage", "ablage", "lucavis-ablage", "ABLAGE_VERSION", ["--liste"]),
    ("Bilderrahmen", "bilderrahmen", "lucavis-bilderrahmen", "BILDERRAHMEN_VERSION", ["--status"]),
    ("Ruhe-Ecke", "ruhe", "lucavis-ruhe-ecke", "RUHE_VERSION", ["--status"]),
    ("Profil", "profil", "lucavis-profil", None, ["--status"]),
    ("Pruefbericht", "pruefbericht", "lucavis-pruefbericht", "PRUEFBERICHT_VERSION", ["--text"]),
    ("Medien-Ecke", "medien", "lucavis-medien-ecke", "MEDIEN_VERSION", ["--text"]),
    ("Tagesplan", "tagesplan", "lucavis-tagesplan", "TAGESPLAN_VERSION", ["--text"]),
    ("Aktualisierung", "aktualisierung", "lucavis-aktualisieren", "AKTUALISIERUNG_VERSION", ["--pruefen"]),
    ("Notizzettel", "zettel", "lucavis-zettel", "ZETTEL_VERSION", ["--text"]),
    ("Fokus-Modus", "fokus", "lucavis-fokus", "FOKUS_VERSION", ["--status"]),
    ("Klangraum", "klangraum", "lucavis-klangraum", "KLANGRAUM_VERSION", ["--status"]),
    ("Zwischenablage", "zwischenablage", "lucavis-zwischenablage", "ZWISCHENABLAGE_VERSION", ["--status"]),
    ("Kreativ", "kreativ", "lucavis-kreativ", "KREATIV_VERSION", ["--status"]),
    ("Quest", "quest", "lucavis-quest", None, ["--print-command"]),
    ("Erststart", "erststart", "lucavis-erststart", None, ["--status"]),
    ("EVE einrichten", "eve_einrichten", "lucavis-eve-einrichten", "EVE_EINRICHTEN_VERSION", ["--pruefen"]),
]

UMWELT = dict(os.environ, PYTHONPATH=lib, PYTHONPYCACHEPREFIX=os.environ.get("PYTHONPYCACHEPREFIX", ""))


def hilfe(modul: str) -> str:
    versuch = subprocess.run(
        [sys.executable, "-m", f"lucavis_cli.{modul}", "--help"],
        capture_output=True, text=True, env=UMWELT, timeout=30,
    )
    return versuch.stdout


def beschreibung(text: str) -> str:
    absaetze: list[str] = []
    puffer: list[str] = []
    im_usage = False
    for zeile in text.splitlines():
        if zeile.startswith("usage:"):
            im_usage = True
            continue
        if im_usage:
            if not zeile.strip():
                im_usage = False
            continue
        if not zeile.strip() or zeile[0].isspace():
            if puffer:
                absaetze.append(" ".join(puffer))
                puffer = []
            continue
        puffer.append(zeile.strip())
    if puffer:
        absaetze.append(" ".join(puffer))
    for absatz in absaetze:
        if len(absatz) >= 25 and not absatz.endswith(":"):
            return absatz
    return ""


for name, modul, binname, konstante, argumente in APPS:
    text = hilfe(modul)
    if not text:
        continue
    beschr = beschreibung(text)
    if not beschr:
        beschr = "Keine Beschreibung in --help gefunden."
    if konstante:
        wert = getattr(model, konstante, "?")
        anzeige = f"{wert} (model.py: {konstante})"
    else:
        anzeige = f"Teil von Lucavis {model.LUCAVIS_VERSION}"
    befehl = binname + " " + " ".join(argumente)
    fehlt = [a for a in argumente if a.startswith("-") and a not in text]
    if fehlt:
        befehl = binname + " --help"
    print("\t".join((name, anzeige, beschr, befehl)))
PY
fi

if [[ ! -s "$apps" ]]; then
    printf 'Warnung: keine App-Daten. Der Abschnitt "Die Apps" bleibt leer.\n' >&2
fi

# --------------------------------------------------------------------------
# Was noch nie auf echter Hardware lief: Belegzeilen aus den Logs
# --------------------------------------------------------------------------

grenzen="$work/grenzen.tsv"
: >"$grenzen"
muster='Ein echter QEMU-Boot lief hier nicht|kein echter QEMU|nicht gehoert|kein GTK|ohne GTK|GTK 3 ist nicht verfuegbar|war ein Stub|waren Stubs|nie gegen echt|lief nie|nicht gebootet|nicht gesehen|ungetestet'
for datei in "$ausgabe"/*.log; do
    [[ -f "$datei" ]] || continue
    [[ "$datei" == "$pruef_log" ]] && continue
    [[ "$datei" == "$tlog" ]] && continue
    name="$(basename -- "$datei")"
    grep -n -i -E -- "$muster" "$datei" 2>/dev/null \
        | while IFS=: read -r nummer text; do
            # Ueberschriften wie "=== 8. Ohne GTK" sind kein Beleg.
            [[ "$text" == *===* ]] && continue
            kurz="${text:0:140}"
            [[ "${#text}" -gt 140 ]] && kurz="$kurz …"
            printf '%s:%s\t%s\n' "$name" "$nummer" "$kurz"
        done >>"$grenzen" || true
done
# Doppelte Aussagen entfernen, hoechstens 12 Zeilen.
awk -F'\t' '!seen[$2]++ { print; if (++n == 12) exit }' "$grenzen" >"$grenzen.unique" || true
mv -- "$grenzen.unique" "$grenzen"

# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------

# Gebootet? Nur was das Boot-Log sagt, nicht was wir hoffen.
boot_stand="keine Angabe (kein Boot-Log)"
if [[ -f "$ausgabe/boot-test.log" ]]; then
    if grep -qi 'stub-qemu' "$ausgabe/boot-test.log"; then
        boot_stand="nur mit Stub-QEMU geprueft, nicht echt"
    elif grep -q 'ist bestanden' "$ausgabe/boot-test.log"; then
        boot_stand="ja, laut boot-test.log"
    elif grep -q 'Ein echter QEMU-Boot lief hier nicht' "$ausgabe/boot-test.log"; then
        boot_stand="nein, siehe unten"
    else
        boot_stand="unklar, siehe boot-test.log"
    fi
fi

md="$ausgabe/BERICHT.md"

# shellcheck disable=SC2016  # Backticks in den Ausgabetexten sind Markdown.
{
    printf '# Lucavis %s (%s) – Pruefbericht\n\n' "$version" "$codename"
    printf 'Stand: %s, Runde %s, Build %s. Eine Seite, erzeugt mit\n' "$heute" "$runde" "$build"
    printf '`bash os/scripts/bericht.sh` aus echten Laeufen.\n\n'
    printf '[Dieselbe Seite als HTML mit Inhaltsverzeichnis](BERICHT.html)\n\n'

    if ((rot)); then
        printf '## Pruefungen rot\n\n'
        printf '**Die Pruefungen sind rot.** Dieser Bericht nennt keine Testzahlen;\n'
        printf 'er zeigt nur, was der Lauf gesagt hat. Erst gruen machen, dann neu\n'
        printf 'erzeugen: `bash os/scripts/pruefen.sh`.\n\n'
        printf 'Log: `%s`\n\n' "${pruef_log#"$LUCAVIS_DIR"/}"
        printf '```\n'
        tail -n 5 -- "$pruef_log" 2>/dev/null || printf 'Kein Log.\n'
        printf '```\n\n'
        printf '## Was trotzdem gilt\n\n'
        printf 'Trockenlauf-Nachweise und App-Befehle stehen unten. Sie wurden von\n'
        printf 'diesem Lauf nicht neu geprueft.\n\n'
    fi

    printf '## In zwei Minuten\n\n'
    printf '| Punkt | Wert |\n'
    printf '| --- | --- |\n'
    printf '| Lucavis | %s (%s), Bau-Set Runde %s |\n' "$version" "$codename" "$runde"
    if ((rot)); then
        printf '| Tests | rot, siehe oben |\n'
    else
        printf '| Tests | %s, alle gruen |\n' "$tests"
    fi
    printf '| Trockenlauf | Squashfs %s Bytes, %s Overlay-Dateien |\n' "$squash" "$overlay_anzahl"
    printf '| ISOs (Trockenlauf) | BIOS %s Bytes, UEFI %s Bytes |\n' "$iso_bios" "$iso_uefi"
    printf '| Echtes ISO gebootet | %s |\n\n' "$boot_stand"

    printf '## Pruefungen\n\n'
    printf 'Ein Lauf von `os/scripts/pruefen.sh`:\n\n'
    printf '| Punkt | Wert |\n'
    printf '| --- | --- |\n'
    printf '| Ergebnis | %s |\n' "$([[ $rot -eq 0 ]] && printf 'gruen' || printf 'rot')"
    if ((rot)); then
        printf '| Tests | keine Zahl, der Lauf ist rot |\n'
    else
        printf '| Tests | %s |\n' "$tests"
    fi
    printf '| Log | `%s` |\n' "${pruef_log#"$LUCAVIS_DIR"/}"
    printf '| Werkzeuge | bash -n, shellcheck, py_compile, unittest, yamllint, actionlint |\n\n'
    printf 'Die Werkzeuge sind optional. Fehlt eines, steht das im Log; der Bericht\n'
    printf 'erfindet dann keine Zahl dazu.\n\n'

    printf '## Trockenlauf\n\n'
    printf '`bash os/scripts/build.sh --trockenlauf` baut ein kleines ISO ohne\n'
    printf 'Debian-Basis. Es bootet nicht, es zeigt nur, dass der Bau durchlaeuft.\n\n'
    printf '| Punkt | Wert |\n'
    printf '| --- | --- |\n'
    printf '| Squashfs | %s Bytes |\n' "$squash"
    printf '| Overlay im Squashfs | %s Dateien |\n' "$overlay_anzahl"
    printf '| BIOS-ISO | %s Bytes |\n' "$iso_bios"
    printf '| UEFI-ISO | %s Bytes |\n' "$iso_uefi"
    printf '| SHA-256 BIOS | `%s` |\n' "$sha_bios"
    printf '| SHA-256 UEFI | `%s` |\n' "$sha_uefi"
    printf '| Pruefsummen | %s |\n' "$sha_stand"
    printf '| Log | `%s` |\n\n' "${tlog#"$LUCAVIS_DIR"/}"

    printf '## Die Apps\n\n'
    printf 'Jede App nennt ihre Version, was sie kann und einen Befehl zum\n'
    printf 'Selbstpruefen. Die Beschreibung stammt aus der `--help` der App selbst,\n'
    printf 'die Version aus `model.py`.\n\n'
    if [[ -s "$apps" ]]; then
        while IFS=$'\t' read -r name anzeige beschr befehl; do
            printf '### %s\n\n' "$name"
            printf 'Version: %s. %s\n\n' "$anzeige" "$beschr"
            printf 'Selbst pruefen: `%s`\n\n' "$befehl"
        done <"$apps"
    else
        printf 'Keine App-Daten gefunden.\n\n'
    fi

    printf '## Was noch nie auf echter Hardware lief\n\n'
    printf 'Diese Liste ist aus den Logs in `pruefungen/` abgeleitet. Jede Zeile\n'
    printf 'nennt ihre Quelle. Die Zeilen stehen woertlich im Log, deshalb enden\n'
    printf 'manche mitten im Satz. Steht dort nichts, heisst das nicht, dass etwas\n'
    printf 'geprueft wurde.\n\n'
    if [[ -s "$grenzen" ]]; then
        while IFS=$'\t' read -r quelle text; do
            printf -- '- %s (Beleg: `%s`)\n' "$text" "$quelle"
        done <"$grenzen"
        printf '\n'
    else
        printf 'Keine Belegzeile gefunden. Dann ist auch nichts belegt.\n\n'
    fi

    printf '## So entsteht dieser Bericht\n\n'
    printf '```\n'
    printf 'bash os/scripts/bericht.sh\n'
    printf '```\n\n'
    printf 'Der Bericht liest nur: `model.py`, das Log des Pruefungslaufs, das Log\n'
    printf 'des Trockenlaufs, `SHA256SUMS`, die `--help` der Apps und die Logs in\n'
    printf '`pruefungen/`. Er schreibt keine Zahl, die nicht in einer dieser Quellen\n'
    printf 'steht. Ist der Pruefungslauf rot, schreibt er "Pruefungen rot" und endet\n'
    printf 'mit Exit 1.\n'
} >"$md"

# --------------------------------------------------------------------------
# HTML aus demselben Markdown
# --------------------------------------------------------------------------

python3 - "$md" "$ausgabe/BERICHT.html" "$version" "$codename" "$runde" "$heute" <<'PY'
import html
import re
import sys

md_datei, ziel, version, codename, runde, heute = sys.argv[1:7]
zeilen = open(md_datei, encoding="utf-8").read().splitlines()

titel = f"Lucavis {version} – Pruefbericht"


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def anker(text: str) -> str:
    roh = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return roh or "abschnitt"


koerper: list[str] = []
toc: list[tuple[str, str]] = []
benutzte: dict[str, int] = {}
i = 0
while i < len(zeilen):
    zeile = zeilen[i]
    if zeile.startswith("### "):
        koerper.append(f"<h3>{inline(zeile[4:])}</h3>")
        i += 1
        continue
    if zeile.startswith("## "):
        name = zeile[3:]
        basis = anker(name)
        nummer = benutzte.get(basis, 0)
        benutzte[basis] = nummer + 1
        kennung = basis if nummer == 0 else f"{basis}-{nummer}"
        toc.append((kennung, name))
        koerper.append(f'<h2 id="{kennung}">{inline(name)}</h2>')
        i += 1
        continue
    if zeile.startswith("# "):
        koerper.append(f"<h1>{inline(zeile[2:])}</h1>")
        i += 1
        continue
    if zeile.startswith("```"):
        i += 1
        block: list[str] = []
        while i < len(zeilen) and not zeilen[i].startswith("```"):
            block.append(zeilen[i])
            i += 1
        i += 1
        koerper.append("<pre><code>" + html.escape("\n".join(block)) + "</code></pre>")
        continue
    if zeile.startswith("|"):
        tabelle: list[list[str]] = []
        while i < len(zeilen) and zeilen[i].startswith("|"):
            zellen = [z.strip() for z in zeilen[i].strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", z) for z in zellen):
                tabelle.append(zellen)
            i += 1
        teile = ['<div class="tabelle"><table>']
        teile.append("<thead><tr>" + "".join(f"<th>{inline(z)}</th>" for z in tabelle[0]) + "</tr></thead>")
        teile.append("<tbody>")
        for reihe in tabelle[1:]:
            teile.append("<tr>" + "".join(f"<td>{inline(z)}</td>" for z in reihe) + "</tr>")
        teile.append("</tbody></table></div>")
        koerper.append("\n".join(teile))
        continue
    if zeile.startswith("- "):
        punkte: list[str] = []
        while i < len(zeilen) and zeilen[i].startswith("- "):
            punkte.append(f"<li>{inline(zeilen[i][2:])}</li>")
            i += 1
        koerper.append("<ul>" + "".join(punkte) + "</ul>")
        continue
    if not zeile.strip():
        i += 1
        continue
    absatz: list[str] = []
    while i < len(zeilen) and zeilen[i].strip() and not re.match(r"^(#|\||```|- )", zeilen[i]):
        absatz.append(zeilen[i].strip())
        i += 1
    koerper.append("<p>" + inline(" ".join(absatz)) + "</p>")

nav = "\n".join(f'<li><a href="#{k}">{html.escape(n)}</a></li>' for k, n in toc)
seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titel)}</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 2.5rem 1.25rem 4rem; background: #12141a; color: #e7e5e0;
  font: 17px/1.65 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
main {{ max-width: 46rem; margin: 0 auto; }}
h1 {{ font-size: 1.75rem; line-height: 1.25; margin: 0 0 .4rem; }}
h2 {{ font-size: 1.3rem; margin: 2.6rem 0 .8rem; padding-top: 1.2rem;
  border-top: 1px solid #262b35; }}
h3 {{ font-size: 1.05rem; margin: 1.8rem 0 .3rem; color: #f0d9a8; }}
p, li {{ margin: .6rem 0; }}
a {{ color: #e3bb7c; text-decoration: none; }}
a:hover, a:focus {{ text-decoration: underline; }}
nav {{ margin: 1.4rem 0 2rem; padding: 1rem 1.2rem; background: #171a21;
  border: 1px solid #262b35; border-radius: 8px; }}
nav p {{ margin: 0 0 .4rem; font-size: .85rem; letter-spacing: .08em;
  text-transform: uppercase; color: #9aa0ac; }}
nav ul {{ list-style: none; margin: 0; padding: 0; columns: 2; column-gap: 1.4rem; }}
nav li {{ margin: .25rem 0; font-size: .95rem; }}
table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; font-size: .95rem; }}
.tabelle {{ overflow-x: auto; }}
th, td {{ text-align: left; vertical-align: top; padding: .45rem .5rem;
  border-bottom: 1px solid #262b35; }}
th {{ color: #b9beca; font-weight: 600; white-space: nowrap; }}
code {{ background: #1b1f27; padding: .1em .35em; border-radius: 4px;
  font-size: .9em; overflow-wrap: anywhere; }}
pre {{ background: #1b1f27; padding: .9rem 1rem; border-radius: 8px;
  overflow-x: auto; }}
pre code {{ background: none; padding: 0; }}
hr {{ border: 0; border-top: 1px solid #262b35; }}
@media (max-width: 600px) {{
  body {{ padding: 1.4rem .9rem 3rem; font-size: 16px; }}
  h1 {{ font-size: 1.45rem; }}
  nav ul {{ columns: 1; }}
}}
</style>
</head>
<body>
<main>
<p style="color:#9aa0ac;font-size:.9rem;margin:0 0 .2rem">Lucavis {html.escape(version)} ({html.escape(codename)}), Runde {html.escape(runde)}, {html.escape(heute)}</p>
{koerper[0] if koerper and koerper[0].startswith("<h1>") else ""}
<nav aria-label="Inhalt">
<p>Inhalt</p>
<ul>
{nav}
</ul>
</nav>
{chr(10).join(koerper[1:] if koerper and koerper[0].startswith("<h1>") else koerper)}
</main>
</body>
</html>
"""
open(ziel, "w", encoding="utf-8").write(seite)
PY

log_schritt "Bericht geschrieben: ${md#"$LUCAVIS_DIR"/} und pruefungen/BERICHT.html"
if ((rot)); then
    printf 'Die Pruefungen sind rot. Der Bericht sagt das klar.\n' >&2
    exit 1
fi
printf 'Bericht fertig.\n'
