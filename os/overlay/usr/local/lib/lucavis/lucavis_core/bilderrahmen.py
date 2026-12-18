"""Bilderrahmen: ein ruhiger Bildschirmschoner mit eigenen Fotos. Kein GTK.

Der Rahmen startet nach einer Ruhezeit ohne Eingabe, zeigt die Bilder eines
Ordners bildschirmfuellend und blendet langsam ueber. Jede Eingabe beendet ihn
sofort.

Was diese Datei ohne Bildschirm kann:

* Ordner waehlen, Ruhezeit und Uhr speichern (~/.config/lucavis/bilderrahmen.json)
* Bilder finden: nur jpg, jpeg, png, webp; kaputte Dateien still ueberspringen
* Reihenfolge: zufaellig, nie zweimal dasselbe Bild in Folge
* Ruhezeit lesen (``xprintidle``) und pruefen
* Start sperren, wenn der Fokus-Modus oder ein Vollbild laeuft
* ruhiger Hinweis bei leerem oder fehlendem Ordner

Gelesen wird nur. An den Fotos aendert der Rahmen nichts, und er spricht mit
keinem Netz. Das Fenster liegt in ``lucavis_ui.bilderrahmen``.
"""

from __future__ import annotations

import json
import os
import random
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable, Mapping, Sequence

KONFIG_RELPATH = ".config/lucavis/bilderrahmen.json"
KONFIG_ENV = "LUCAVIS_BILDERRAHMEN"
KONFIG_VERSION = 1

STANDARD_RUHE = 5
STANDARD_UHR = True
MIN_RUHE = 1
MAX_RUHE = 120
BILD_SEKUNDEN = 8
UEBERBLEND_SEKUNDEN = 2
MAX_BILDER = 500
MAX_FENSTER = 40

FORMATE: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp")
FORMAT_TEXT = "jpg, png oder webp"

MAGIC: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "jpeg"),
    (b"\x89PNG\r\n\x1a\n", "png"),
)

IDLE_BEFEHL = "xprintidle"
FENSTER_BEFEHL = "wmctrl"
ZUSTAND_BEFEHL = "xprop"
VOLLBILD_MARKE = "_NET_WM_STATE_FULLSCREEN"

ART_ARBEIT = "arbeit"
ART_FEIERABEND = "feierabend"

FEIERABEND_HINWEIS = (
    "Der Bilderrahmen gehoert zum Feierabend. Im Arbeitsplatz ist er gesperrt. "
    "Wechsle zum Feierabend, dann ist er da."
)
FOKUS_HINWEIS = "Der Fokus-Modus laeuft. Der Bilderrahmen wartet."
VOLLBILD_HINWEIS = "Ein Film oder ein Vollbild laeuft. Der Bilderrahmen wartet."

Runner = Callable[[list[str]], "tuple[int, str]"]


@dataclass(frozen=True)
class Konfiguration:
    """Was in bilderrahmen.json steht."""

    version: int = KONFIG_VERSION
    ordner: str = ""
    ruhe_minuten: int = STANDARD_RUHE
    uhr: bool = True

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Konfiguration":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Konfiguration":
        if not isinstance(data, dict):
            return cls()
        ordner = data.get("ordner")
        uhr = data.get("uhr")
        return cls(
            version=KONFIG_VERSION,
            ordner=ordner.strip()[:400] if isinstance(ordner, str) else "",
            ruhe_minuten=_zahl(data.get("ruhe_minuten"), STANDARD_RUHE, MIN_RUHE, MAX_RUHE),
            uhr=uhr if isinstance(uhr, bool) else STANDARD_UHR,
        )


def _zahl(raw: object, fallback: int, klein: int, gross: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    return max(klein, min(gross, int(raw)))


def config_path(path: str | Path | None = None,
                env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(KONFIG_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / KONFIG_RELPATH


def load(path: str | Path | None = None,
         env: Mapping[str, str] | None = None) -> Konfiguration:
    ziel = config_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return Konfiguration()
    try:
        return Konfiguration.from_dict(json.loads(roh))
    except json.JSONDecodeError:
        return Konfiguration()


def save(cfg: Konfiguration, path: str | Path | None = None,
         env: Mapping[str, str] | None = None) -> Path:
    ziel = config_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".bilderrahmen-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(tmp, ziel)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return ziel


# --------------------------------------------------------------------------
# Einstellungen
# --------------------------------------------------------------------------


def ordner_pfad(cfg: Konfiguration) -> Path | None:
    """Der gewaehlte Ordner. Leer heisst: noch keiner gewaehlt."""
    if not cfg.ordner.strip():
        return None
    try:
        return Path(cfg.ordner).expanduser()
    except (OSError, RuntimeError, ValueError):
        return None


def ordner_setzen(cfg: Konfiguration, pfad: object) -> tuple[Konfiguration, str]:
    """Nimmt einen Ordner an, wenn es ein Verzeichnis ist."""
    text = "" if pfad is None else str(pfad).strip()
    if not text:
        return cfg.with_(ordner=""), "Bildordner geleert."
    ziel = Path(text).expanduser()
    try:
        ist_ordner = ziel.is_dir()
    except OSError:
        ist_ordner = False
    if not ist_ordner:
        return cfg, f"Kein Ordner: {text}"
    return cfg.with_(ordner=str(ziel)), f"Bildordner: {ziel}"


def ruhe_setzen(cfg: Konfiguration, wert: object) -> tuple[Konfiguration, str]:
    try:
        minuten = int(str(wert).strip())
    except (TypeError, ValueError):
        return cfg, "Die Ruhezeit muss eine Zahl in Minuten sein."
    minuten = max(MIN_RUHE, min(MAX_RUHE, minuten))
    return cfg.with_(ruhe_minuten=minuten), f"Ruhezeit: {minuten} Minuten."


def uhr_setzen(cfg: Konfiguration, wert: object) -> tuple[Konfiguration, str]:
    """an, aus, true, false, 1, 0."""
    if isinstance(wert, bool):
        an = wert
    else:
        text = str(wert or "").strip().lower()
        if text in ("an", "ein", "true", "ja", "yes", "1", "on"):
            an = True
        elif text in ("aus", "false", "nein", "no", "0", "off"):
            an = False
        else:
            return cfg, "Die Uhr kennt nur an oder aus."
    return cfg.with_(uhr=an), f"Uhr: {'an' if an else 'aus'}."


def profil_erlaubt(profil: object) -> tuple[bool, str]:
    """Der Bilderrahmen gehoert zum Feierabend."""
    if profil == ART_FEIERABEND:
        return True, "Feierabend: der Bilderrahmen ist erlaubt."
    return False, FEIERABEND_HINWEIS


# --------------------------------------------------------------------------
# Bilder finden
# --------------------------------------------------------------------------


def _kopf(pfad: Path, anzahl: int = 12) -> bytes:
    try:
        with pfad.open("rb") as datei:
            return datei.read(anzahl)
    except OSError:
        return b""


def ist_bild(pfad: str | Path) -> bool:
    """Prueft Endung und die ersten Bytes. Eine kaputte Datei ist kein Bild."""
    ziel = Path(pfad)
    if ziel.suffix.lower() not in FORMATE:
        return False
    kopf = _kopf(ziel)
    if not kopf:
        return False
    for muster, _name in MAGIC:
        if kopf.startswith(muster):
            return True
    if kopf.startswith(b"RIFF") and kopf[8:12] == b"WEBP":
        return True
    return False


def bilder(ordner: object) -> list[Path]:
    """Alle brauchbaren Bilder eines Ordners, nach Namen sortiert."""
    if not ordner:
        return []
    basis = Path(ordner).expanduser()
    try:
        eintraege = sorted(basis.iterdir(), key=lambda p: p.name.lower())
    except (OSError, ValueError):
        return []
    ergebnis: list[Path] = []
    for eintrag in eintraege:
        if len(ergebnis) >= MAX_BILDER:
            break
        if eintrag.suffix.lower() not in FORMATE:
            continue
        try:
            if not eintrag.is_file():
                continue
        except OSError:
            continue
        if ist_bild(eintrag):
            ergebnis.append(eintrag)
    return ergebnis


def fehlende(ordner: object) -> int:
    """Wie viele Dateien mit Bildendung nicht lesbar sind. Nur zur Anzeige."""
    if not ordner:
        return 0
    basis = Path(ordner).expanduser()
    try:
        eintraege = list(basis.iterdir())
    except (OSError, ValueError):
        return 0
    kaputt = 0
    for eintrag in eintraege:
        if eintrag.suffix.lower() in FORMATE and not ist_bild(eintrag):
            kaputt += 1
    return kaputt


def naechstes_bild(
    liste: Sequence[Path | str],
    letzter: str | None = None,
    zufall: Callable[[Sequence[str]], str] | None = None,
) -> str | None:
    """Ein Bild, nie dasselbe wie zuletzt. Bei einem Bild bleibt es dasselbe."""
    kandidaten = [str(p) for p in liste]
    if not kandidaten:
        return None
    rest = [pfad for pfad in kandidaten if pfad != letzter]
    if not rest:
        rest = kandidaten
    ziehen = zufall or random.choice
    return ziehen(rest)


def reihenfolge(
    liste: Sequence[Path | str],
    anzahl: int,
    zufall: Callable[[Sequence[str]], str] | None = None,
) -> list[str]:
    """Eine Folge ohne Doppel direkt hintereinander. Nur fuer Tests und Anzeige."""
    gewaehlt: list[str] = []
    letzter: str | None = None
    for _ in range(max(0, int(anzahl))):
        naechster = naechstes_bild(liste, letzter, zufall)
        if naechster is None:
            break
        gewaehlt.append(naechster)
        letzter = naechster
    return gewaehlt


# --------------------------------------------------------------------------
# Ruhezeit und Sperren
# --------------------------------------------------------------------------


def _run_standard(cmd: Sequence[str]) -> tuple[int, str]:
    import subprocess

    try:
        ergebnis = subprocess.run(list(cmd), check=False, capture_output=True, text=True)
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def idle_sekunden(run: Runner | None = None) -> int | None:
    """Sekunden ohne Eingabe ueber xprintidle. None heisst: nicht messbar."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([IDLE_BEFEHL])
    if code != 0:
        return None
    text = (ausgabe or "").strip().split()
    if not text:
        return None
    try:
        millisekunden = int(float(text[0]))
    except (TypeError, ValueError):
        return None
    return max(0, millisekunden // 1000)


def ruhe_erreicht(idle: object, ruhe_minuten: object) -> bool:
    """Ist die Ruhezeit vorbei? Unlesbares zaehlt als nicht erreicht."""
    if isinstance(idle, bool) or not isinstance(idle, (int, float)):
        return False
    try:
        minuten = int(ruhe_minuten)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        minuten = STANDARD_RUHE
    minuten = max(MIN_RUHE, min(MAX_RUHE, minuten))
    return float(idle) >= minuten * 60


def vollbild_aktiv(run: Runner | None = None) -> bool:
    """Laeuft ein Vollbild? wmctrl nennt die Fenster, xprop ihren Zustand."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([FENSTER_BEFEHL, "-l"])
    if code != 0:
        return False
    zeilen = [zeile for zeile in (ausgabe or "").splitlines() if zeile.strip()]
    for zeile in zeilen[:MAX_FENSTER]:
        kennung = zeile.split(None, 1)[0]
        if not kennung:
            continue
        code_zustand, zustand = ausfuehren(
            [ZUSTAND_BEFEHL, "-id", kennung, "_NET_WM_STATE"]
        )
        if code_zustand == 0 and VOLLBILD_MARKE in (zustand or ""):
            return True
    return False


def fokus_aktiv(run: Runner | None = None) -> bool:
    """Laeuft eine Fokus-Sitzung? Liest den gespeicherten Stand."""
    from . import fokus

    try:
        return bool(fokus.laeuft(fokus.load()))
    except (OSError, ValueError):
        return False


def start_erlaubt(
    cfg: Konfiguration,
    profil: object,
    fokus: bool = False,
    vollbild: bool = False,
    klangraum: bool = False,
) -> tuple[bool, str]:
    """Darf der Rahmen starten? Klangraum stoert nicht, Fokus und Film schon."""
    erlaubt, hinweis = profil_erlaubt(profil)
    if not erlaubt:
        return False, hinweis
    if fokus:
        return False, FOKUS_HINWEIS
    if vollbild:
        return False, VOLLBILD_HINWEIS
    if ordner_pfad(cfg) is None:
        return False, "Kein Bildordner gewaehlt. Erst einen Ordner einstellen."
    if not bilder(ordner_pfad(cfg)).__len__():
        return False, "Keine Bilder im Ordner. " + FORMAT_TEXT + " hineinlegen."
    return True, "Der Bilderrahmen kann starten."


# --------------------------------------------------------------------------
# Anzeige
# --------------------------------------------------------------------------


def uhr_text(zeit: object) -> str:
    """Uhrzeit als HH:MM. Unlesbares gibt eine leere Zeile."""
    from datetime import datetime

    if isinstance(zeit, bool) or not isinstance(zeit, (int, float)):
        return ""
    return datetime.fromtimestamp(float(zeit)).strftime("%H:%M")


def hinweis(cfg: Konfiguration) -> list[str]:
    """Ruhiger Text fuer das Fenster, wenn nichts zu zeigen ist."""
    ordner = ordner_pfad(cfg)
    if ordner is None:
        return [
            "Noch kein Bildordner gewaehlt.",
            "Ordner waehlen: lucavis-bilderrahmen --ordner /pfad/zu/fotos",
            "Danach startet der Rahmen nach " + str(cfg.ruhe_minuten) + " Minuten Ruhe.",
        ]
    if not ordner.exists():
        return [
            f"Der Ordner fehlt: {ordner}",
            "Der Bilderrahmen bleibt ruhig. Ordner neu waehlen, dann geht es weiter.",
        ]
    anzahl = len(bilder(ordner))
    if not anzahl:
        return [
            f"Keine Bilder in {ordner}.",
            f"Nur {FORMAT_TEXT} werden gezeigt. Nichts wird geaendert oder hochgeladen.",
            "Der Bilderrahmen bleibt ruhig, bis ein Bild da ist.",
        ]
    kaputt = fehlende(ordner)
    zeilen = [f"{anzahl} Bilder in {ordner}."]
    if kaputt:
        zeilen.append(f"{kaputt} Datei(en) mit Bildendung sind nicht lesbar und werden uebersprungen.")
    return zeilen


def status_text(cfg: Konfiguration) -> list[str]:
    ordner = ordner_pfad(cfg)
    anzahl = len(bilder(ordner)) if ordner else 0
    zeilen = [
        f"Ordner: {ordner if ordner else 'keiner'}",
        f"Bilder: {anzahl}",
        f"Ruhezeit: {cfg.ruhe_minuten} Minuten",
        f"Uhr: {'an' if cfg.uhr else 'aus'}",
        f"Bildwechsel: {BILD_SEKUNDEN} Sekunden, Ueberblenden {UEBERBLEND_SEKUNDEN} Sekunden",
    ]
    zeilen.extend(hinweis(cfg))
    return zeilen


def als_json(cfg: Konfiguration) -> str:
    ordner = ordner_pfad(cfg)
    return json.dumps(
        {
            **cfg.to_dict(),
            "bilder": len(bilder(ordner)) if ordner else 0,
            "formate": list(FORMATE),
            "bild_sekunden": BILD_SEKUNDEN,
            "ueberblend_sekunden": UEBERBLEND_SEKUNDEN,
            "gespeichert": str(config_path()),
        },
        ensure_ascii=False,
        indent=2,
    )
