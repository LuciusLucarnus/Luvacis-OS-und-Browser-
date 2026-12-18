#!/usr/bin/env bash
# Prueft alles, was ohne ISO-Bau pruefbar ist: Syntax der Skripte (auch des
# Quest-Installers im Overlay), Shellcheck,
# Python-Syntax, Unit-Tests der Apps, YAML des Workflows.
#
#   bash os/scripts/pruefen.sh
#
# Die Werkzeuge shellcheck und yamllint sind optional. Fehlen sie, sagt das Skript das.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
LUCAVIS_DIR="$(dirname -- "$SCRIPT_DIR")"
REPO_DIR="$(dirname -- "$LUCAVIS_DIR")"
readonly SCRIPT_DIR LUCAVIS_DIR REPO_DIR
readonly WORKFLOW="$REPO_DIR/.github/workflows/lucavis-iso.yml"
readonly QUEST_SKRIPT="$LUCAVIS_DIR/overlay/usr/local/share/lucavis/pakete/quest-installieren.sh"

fehler=0

# Zwischendateien ausserhalb des Overlays ablegen: sie sollen nicht ins ISO.
export PYTHONPYCACHEPREFIX="$LUCAVIS_DIR/build/pycache"

log() { printf '\n==> %s\n' "$*"; }
merke() { fehler=$((fehler + 1)); }

log "bash -n fuer alle Skripte"
for skript in "$SCRIPT_DIR"/*.sh "$QUEST_SKRIPT"; do
    printf '  %s\n' "$skript"
    bash -n "$skript" || merke
done

log "Shellcheck"
if command -v shellcheck >/dev/null 2>&1; then
    for skript in "$SCRIPT_DIR"/*.sh "$QUEST_SKRIPT"; do
        printf '  %s\n' "$skript"
        shellcheck --severity=style --external-sources "$skript" || merke
    done
else
    printf '  shellcheck fehlt. Uebersprungen.\n'
fi

log "Python-Syntax"
find "$LUCAVIS_DIR/overlay/usr/local/lib/lucavis" -name '*.py' -print0 \
    | xargs -0 python3 -m py_compile || merke

log "Unit-Tests der Apps"
(cd "$LUCAVIS_DIR" && python3 -m unittest discover -s tests) || merke

log "YAML des Workflows"
if command -v yamllint >/dev/null 2>&1 && [[ -f "$WORKFLOW" ]]; then
    yamllint -c "$LUCAVIS_DIR/.yamllint.yml" "$WORKFLOW" || merke
elif [[ -f "$WORKFLOW" ]]; then
    printf '  yamllint fehlt. Uebersprungen.\n'
else
    printf '  %s fehlt.\n' "$WORKFLOW"
    merke
fi

log "GitHub-Workflow mit actionlint"
if command -v actionlint >/dev/null 2>&1 && [[ -f "$WORKFLOW" ]]; then
    actionlint -shellcheck= "$WORKFLOW" || merke
else
    printf '  actionlint fehlt. Uebersprungen. Der Test tests/test_iso_workflow.py prueft die Struktur.\n'
fi

if ((fehler > 0)); then
    printf '\n%d Pruefung(en) sind fehlgeschlagen.\n' "$fehler" >&2
    exit 1
fi
printf '\nAlle Pruefungen sind gruen.\n'
