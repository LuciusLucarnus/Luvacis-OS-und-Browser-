"""Macht die Programme aus dem Overlay importierbar.

Die Apps liegen nur einmal da: im Overlay, an ihrem endgueltigen Pfad im ISO.
Die Tests importieren genau diese Dateien. So gibt es keine zweite Kopie,
die auseinanderlaufen kann.
"""

from __future__ import annotations

import sys
from pathlib import Path

LUCAVIS = Path(__file__).resolve().parents[1]
OVERLAY = LUCAVIS / "overlay"
LIB = OVERLAY / "usr" / "local" / "lib" / "lucavis"
BIN = OVERLAY / "usr" / "local" / "bin"
SCRIPTS = LUCAVIS / "scripts"
REPO = LUCAVIS.parent
WORKFLOW = REPO / ".github" / "workflows" / "lucavis-iso.yml"

if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))
