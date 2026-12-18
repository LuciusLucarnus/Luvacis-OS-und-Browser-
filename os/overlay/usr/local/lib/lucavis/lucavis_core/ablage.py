"""Ablage: ein schmaler Rand fuer Dateien und Text. Kein GTK.

Die Ablage liegt nur im Arbeitsspeicher. Beim Abmelden ist sie leer, das ist
Absicht: sie ist ein kurzer Zwischenstop, kein Speicher.

Was diese Datei ohne Bildschirm kann:

* Eintraege aufnehmen: Datei, Bild, Text; Doppelte einmal
* Grenzen: hoechstens 20 Eintraege, Dateien ueber 100 MB nur als Verweis
* geloeschte Quellen als „fehlt“ markieren, ohne Absturz
* Aktionen: oeffnen, im Dateimanager zeigen, kopieren, entfernen, leeren
* Uebergabe an EVE ueber die bestehende Schnittstelle (``eve.anfrage_schreiben``)
* Tastenkuerzel Ctrl+Alt+D ueber xfconf, wie bei EVE und der Suche

Das Fenster liegt in ``lucavis_ui.ablage``.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

from . import eve

MAX_EINTRAEGE = 20
MAX_BYTES = 100 * 1024 * 1024
MAX_TEXT = 4000
MAX_VORSCHAU = 600
MAX_NAME = 120
MAX_PFAD = 400

ART_DATEI = "datei"
ART_BILD = "bild"
ART_TEXT = "text"
ART_VERWEIS = "verweis"
ARTEN: tuple[str, ...] = (ART_DATEI, ART_BILD, ART_TEXT, ART_VERWEIS)
ART_LABELS: dict[str, str] = {
    ART_DATEI: "Datei",
    ART_BILD: "Bild",
    ART_TEXT: "Text",
    ART_VERWEIS: "Verweis",
}

BILD_ENDUNGEN: tuple[str, ...] = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg")
TEXT_ENDUNGEN: tuple[str, ...] = (
    ".txt", ".md", ".csv", ".log", ".json", ".py", ".sh", ".html", ".css", ".js",
    ".ini", ".conf", ".yaml", ".yml", ".xml", ".toml",
)

KURZBEFEHL = "Ctrl+Alt+D"
XFCONF_BEFEHL = "/commands/custom/<Primary><Alt>d"
TOGGLE_BEFEHL = "lucavis-ablage"
ANFRAGE_NAME = "ablage-anfrage"

FEIERABEND_HINWEIS = (
    "Die Ablage gehoert zum Arbeitsplatz. Im Feierabend ist sie gesperrt. "
    "Wechsle zum Arbeitsplatz, dann ist sie da."
)
ABMELDE_HINWEIS = (
    "Die Ablage wird nicht gespeichert. Nach dem Abmelden ist sie leer."
)
VOLL_HINWEIS = f"Ablage voll: hoechstens {MAX_EINTRAEGE} Eintraege."

Runner = Callable[[list[str]], "tuple[int, str]"]


@dataclass(frozen=True)
class Eintrag:
    """Ein Eintrag der Ablage. kennung ist eindeutig und stabil."""

    kennung: str
    name: str
    art: str = ART_DATEI
    pfad: str = ""
    groesse: int = 0
    text: str = ""
    fehlt: bool = False
    gross: bool = False
    zeit: float | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> "Eintrag | None":
        if not isinstance(data, dict):
            return None
        kennung = data.get("kennung")
        if not isinstance(kennung, str) or not kennung.strip():
            return None
        art = data.get("art") if data.get("art") in ARTEN else ART_DATEI
        pfad = data.get("pfad")
        text = data.get("text")
        zeit = data.get("zeit")
        return cls(
            kennung=kennung.strip()[:160],
            name=str(data.get("name") or "(ohne Namen)")[:MAX_NAME],
            art=art,
            pfad=pfad.strip()[:MAX_PFAD] if isinstance(pfad, str) else "",
            groesse=_zahl(data.get("groesse"), 0, 0, MAX_BYTES * 100),
            text=text[:MAX_TEXT] if isinstance(text, str) else "",
            fehlt=bool(data.get("fehlt")) if isinstance(data.get("fehlt"), bool) else False,
            gross=bool(data.get("gross")) if isinstance(data.get("gross"), bool) else False,
            zeit=float(zeit) if isinstance(zeit, (int, float)) and not isinstance(zeit, bool) else None,
        )

    def with_(self, **changes: object) -> "Eintrag":
        return replace(self, **changes)


def _zahl(raw: object, fallback: int, klein: int, gross: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    return max(klein, min(gross, int(raw)))


def profil_erlaubt(profil: object) -> tuple[bool, str]:
    """Die Ablage gehoert zum Arbeitsplatz, wie EVE und der Tagesplan."""
    if profil == "arbeit":
        return True, "Arbeitsplatz: die Ablage ist erlaubt."
    return False, FEIERABEND_HINWEIS


# --------------------------------------------------------------------------
# Groesse, Art, Vorschau
# --------------------------------------------------------------------------


def groesse_text(bytes_: object) -> str:
    """Kurz und lesbar: 812 B, 4,1 kB, 2,3 MB."""
    try:
        wert = max(0, int(bytes_))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        wert = 0
    if wert < 1000:
        return f"{wert} B"
    for einheit, teiler in (("kB", 1024), ("MB", 1024 ** 2), ("GB", 1024 ** 3)):
        if wert < teiler * 1024 or einheit == "GB":
            return f"{wert / teiler:.1f}".replace(".", ",") + f" {einheit}"
    return f"{wert} B"


def _endung(pfad: Path) -> str:
    return pfad.suffix.lower()


def _art_fuer(pfad: Path, gross: bool) -> str:
    if gross:
        return ART_VERWEIS
    if _endung(pfad) in BILD_ENDUNGEN:
        return ART_BILD
    return ART_DATEI


def _kennung_datei(pfad: Path) -> str:
    return "datei:" + str(pfad)


def _kennung_text(text: str) -> str:
    kurz = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return "text:" + kurz


def _text_vorschau(pfad: Path, max_bytes: int = MAX_TEXT) -> str:
    """Liest den Anfang einer Datei als Text. Binaeres gibt einen leeren Text."""
    try:
        roh = pfad.read_bytes()[:max_bytes]
    except OSError:
        return ""
    try:
        return roh.decode("utf-8", "strict")[:MAX_TEXT]
    except UnicodeDecodeError:
        return ""


def als_pfad(quelle: object) -> Path | None:
    """Nur absolute Pfade oder ~/... gelten als Datei, nicht jeder Text."""
    if not isinstance(quelle, str):
        return None
    text = quelle.strip()
    if not text or "\n" in text:
        return None
    if text.startswith("file://"):
        text = text[len("file://"):]
    if not (text.startswith("/") or text.startswith("~/")):
        return None
    try:
        return Path(text).expanduser()
    except (OSError, RuntimeError, ValueError):
        return None


def eintrag_fuer(quelle: object, jetzt: float | None = None) -> Eintrag:
    """Baut einen Eintrag. Eine fehlende Quelle wird als „fehlt“ markiert."""
    pfad = als_pfad(quelle)
    if pfad is not None:
        ziel = _sicher(pfad)
        try:
            angaben = ziel.stat()
            da = True
        except OSError:
            angaben = None
            da = False
        if not da or angaben is None:
            return Eintrag(
                kennung=_kennung_datei(ziel),
                name=ziel.name or str(ziel),
                art=ART_DATEI,
                pfad=str(ziel)[:MAX_PFAD],
                fehlt=True,
                zeit=jetzt,
            )
        groesse = int(angaben.st_size)
        gross = groesse > MAX_BYTES
        art = _art_fuer(ziel, gross)
        text = "" if gross else _text_vorschau(ziel)
        if art == ART_BILD:
            text = ""
        return Eintrag(
            kennung=_kennung_datei(ziel),
            name=ziel.name or str(ziel),
            art=art,
            pfad=str(ziel)[:MAX_PFAD],
            groesse=groesse,
            text=text,
            gross=gross,
            zeit=jetzt,
        )
    text = "" if quelle is None else str(quelle).strip()
    return Eintrag(
        kennung=_kennung_text(text),
        name=_text_name(text),
        art=ART_TEXT,
        text=text[:MAX_TEXT],
        groesse=len(text.encode("utf-8")),
        zeit=jetzt,
    )


def _sicher(pfad: Path) -> Path:
    try:
        return pfad.resolve(strict=False)
    except (OSError, RuntimeError):
        return pfad


def _text_name(text: str) -> str:
    kurz = " ".join(text.split())
    if not kurz:
        return "(leerer Text)"
    return kurz[:MAX_NAME - 3] + "..." if len(kurz) > MAX_NAME else kurz


# --------------------------------------------------------------------------
# Aufnehmen, entfernen, leeren
# --------------------------------------------------------------------------


def _entdoppeln(eintraege: Iterable[Eintrag]) -> list[Eintrag]:
    gesehen: set[str] = set()
    ergebnis: list[Eintrag] = []
    for eintrag in eintraege:
        if eintrag.kennung in gesehen:
            continue
        gesehen.add(eintrag.kennung)
        ergebnis.append(eintrag)
    return ergebnis


def aufnehmen(
    eintraege: Sequence[Eintrag],
    quelle: object,
    jetzt: float | None = None,
    max_eintraege: int = MAX_EINTRAEGE,
) -> tuple[list[Eintrag], list[str]]:
    """Nimmt eine Datei oder einen Text auf. Doppelte und Volle werden gemeldet."""
    grenze = max(1, min(int(max_eintraege), 100))
    neu = eintrag_fuer(quelle, jetzt)
    meldungen: list[str] = []
    if any(eintrag.kennung == neu.kennung for eintrag in eintraege):
        return list(eintraege), [f"{neu.name}: schon in der Ablage."]
    if len(eintraege) >= grenze:
        return list(eintraege), [f"Ablage voll: hoechstens {grenze} Eintraege."]
    ergebnis = list(eintraege) + [neu]
    if neu.fehlt:
        meldungen.append(f"{neu.name}: Quelle fehlt.")
    elif neu.gross:
        meldungen.append(f"{neu.name}: nur als Verweis gemerkt (ueber 100 MB).")
    else:
        meldungen.append(f"{neu.name}: in der Ablage.")
    return ergebnis, meldungen


def aufnehmen_viele(
    eintraege: Sequence[Eintrag],
    quellen: Iterable[object],
    jetzt: float | None = None,
    max_eintraege: int = MAX_EINTRAEGE,
) -> tuple[list[Eintrag], list[str]]:
    stand = list(eintraege)
    meldungen: list[str] = []
    for quelle in quellen:
        stand, texte = aufnehmen(stand, quelle, jetzt, max_eintraege)
        meldungen.extend(texte)
    return _entdoppeln(stand), meldungen


def entfernen(eintraege: Sequence[Eintrag], kennung: str) -> tuple[list[Eintrag], str]:
    """Entfernt einen Eintrag. Nur die Ablage, nie die Datei selbst."""
    rest = [eintrag for eintrag in eintraege if eintrag.kennung != kennung]
    if len(rest) == len(eintraege):
        return list(eintraege), "Der Eintrag war nicht in der Ablage."
    return rest, "Eintrag entfernt. Die Datei bleibt, wo sie ist."


def leeren(eintraege: Sequence[Eintrag]) -> tuple[list[Eintrag], str]:
    if not eintraege:
        return [], "Die Ablage ist schon leer."
    return [], f"Ablage geleert: {len(eintraege)} Eintraege weg."


def frisch(eintrag: Eintrag) -> Eintrag:
    """Prueft die Quelle neu. So wird eine geloeschte Datei sichtbar markiert."""
    if not eintrag.pfad:
        return eintrag
    try:
        da = Path(eintrag.pfad).exists()
    except OSError:
        da = False
    if da == (not eintrag.fehlt):
        return eintrag
    return eintrag.with_(fehlt=not da)


def frisch_alle(eintraege: Iterable[Eintrag]) -> list[Eintrag]:
    return [frisch(eintrag) for eintrag in eintraege]


# --------------------------------------------------------------------------
# Aktionen
# --------------------------------------------------------------------------


def _run_standard(cmd: Sequence[str]) -> tuple[int, str]:
    try:
        ergebnis = subprocess.run(list(cmd), check=False, capture_output=True, text=True)
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def oeffnen(eintrag: Eintrag, run: Runner | None = None) -> tuple[bool, str]:
    """Oeffnet die Datei mit dem Standardprogramm."""
    if not eintrag.pfad:
        return False, "Text wird im Fenster gezeigt, nicht geoeffnet."
    if eintrag.fehlt:
        return False, f"{eintrag.name}: die Quelle fehlt."
    ausfuehren = run or _run_standard
    code, _ = ausfuehren(["xdg-open", eintrag.pfad])
    if code != 0:
        return False, f"{eintrag.name}: oeffnet nicht (xdg-open {code})."
    return True, f"{eintrag.name}: geoeffnet."


def im_dateimanager(eintrag: Eintrag, run: Runner | None = None) -> tuple[bool, str]:
    """Zeigt die Datei im Dateimanager: das Verzeichnis oeffnen."""
    if not eintrag.pfad:
        return False, "Ein Text hat kein Verzeichnis."
    if eintrag.fehlt:
        return False, f"{eintrag.name}: die Quelle fehlt."
    ausfuehren = run or _run_standard
    ordner = str(Path(eintrag.pfad).parent)
    code, _ = ausfuehren(["thunar", ordner])
    if code != 0:
        return False, f"Dateimanager startet nicht (thunar {code})."
    return True, f"{eintrag.name}: in {ordner} gezeigt."


def kopieren(eintrag: Eintrag) -> str:
    """Der Text fuer die Zwischenablage: Inhalt oder Pfad."""
    if eintrag.art == ART_TEXT:
        return eintrag.text
    if eintrag.pfad:
        return eintrag.pfad
    return eintrag.name


def vorschau(eintrag: Eintrag) -> list[str]:
    """Kurze Vorschau: Name, Art, Groesse und ein Stueck Inhalt."""
    zustand = frisch(eintrag)
    kopf = [zustand.name, f"{ART_LABELS.get(zustand.art, zustand.art)} · {groesse_text(zustand.groesse)}"]
    if zustand.fehlt:
        kopf.append(f"Quelle fehlt: {zustand.pfad}")
        kopf.append("Der Eintrag bleibt stehen, bis du ihn entfernst.")
        return kopf
    if zustand.gross:
        kopf.append("Nur ein Verweis: die Datei ist ueber 100 MB gross.")
        kopf.append(zustand.pfad)
        return kopf
    if zustand.art == ART_BILD:
        kopf.append(zustand.pfad)
        return kopf
    stueck = " ".join(zustand.text.split())[:MAX_VORSCHAU]
    if stueck:
        kopf.append(stueck)
    return kopf


def bild_pfad(eintrag: Eintrag) -> str:
    """Pfad fuer das Bild in der Vorschau. Leer, wenn es kein Bild ist."""
    zustand = frisch(eintrag)
    if zustand.art != ART_BILD or zustand.fehlt or not zustand.pfad:
        return ""
    return zustand.pfad


# --------------------------------------------------------------------------
# Uebergabe an EVE
# --------------------------------------------------------------------------


def eve_text(eintraege: Sequence[Eintrag], frage: object = "") -> str:
    """Baut die Uebergabe mit ``eve.kontext_text``. Eine Frage ist optional."""
    dateien = [
        eintrag.pfad
        for eintrag in eintraege
        if eintrag.pfad and not eintrag.gross and not eintrag.fehlt
    ]
    texte = "\n\n".join(
        eintrag.text for eintrag in eintraege if eintrag.art == ART_TEXT and eintrag.text
    )
    kontext = eve.kontext_text(texte, dateien)
    frage_text = " ".join(str(frage or "").split()) or "Was sind das fuer Dateien? Fasse sie kurz zusammen."
    teile = [frage_text]
    if kontext:
        teile.append("Kontext aus der Ablage:\n" + kontext)
    return "\n\n".join(teile)[:eve.MAX_FRAGE]


def uebergabe(
    eintraege: Sequence[Eintrag],
    frage: object = "",
    profil: object = "arbeit",
    schreiben: Callable[[str], object] | None = None,
    starten: Callable[[list[str]], object] | None = None,
) -> tuple[bool, str]:
    """Uebergibt die Eintraege an EVE. Ein Weg: die Anfrage-Datei von EVE."""
    erlaubt, hinweis = profil_erlaubt(profil)
    if not erlaubt:
        return False, hinweis
    liste = list(eintraege)
    if not liste:
        return False, "Keine Eintraege markiert."
    schreibe = schreiben or eve.anfrage_schreiben
    try:
        schreibe(eve_text(liste, frage))
    except OSError as fehler:
        return False, f"EVE-Anfrage nicht schreibbar: {fehler}"
    starter = starten or _popen
    try:
        starter(["lucavis-eve", "--toggle"])
    except OSError as fehler:
        return False, f"EVE startet nicht: {fehler}"
    if len(liste) == 1:
        return True, "1 Eintrag an EVE uebergeben."
    return True, f"{len(liste)} Eintraege an EVE uebergeben."


def _popen(cmd: list[str]) -> object:
    return subprocess.Popen(
        cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True
    )


# --------------------------------------------------------------------------
# Anfrage-Datei: ein zweiter Aufruf legt nur ab, das Fenster nimmt es auf
# --------------------------------------------------------------------------


SPIEGEL_RELPATH = ".local/state/lucavis/ablage-spiegel.json"
SPIEGEL_ENV = "LUCAVIS_ABLAGE_SPIEGEL"
LOCK_RELPATH = ".local/state/lucavis/ablage.lock"
LOCK_ENV = "LUCAVIS_ABLAGE_LOCK"


def _state_pfad(rel: str, env_name: str, env: Mapping[str, str] | None) -> Path:
    werte = os.environ if env is None else env
    aus_env = werte.get(env_name)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / rel


def spiegel_pfad(env: Mapping[str, str] | None = None) -> Path:
    return _state_pfad(SPIEGEL_RELPATH, SPIEGEL_ENV, env)


def lock_pfad(env: Mapping[str, str] | None = None) -> Path:
    return _state_pfad(LOCK_RELPATH, LOCK_ENV, env)


def spiegel_schreiben(eintraege: Sequence[Eintrag], pfad: Path | None = None) -> Path:
    """Schreibt den Stand des offenen Fensters. Nur fuer Abfragen von aussen."""
    ziel = pfad or spiegel_pfad()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps([eintrag.to_dict() for eintrag in eintraege], ensure_ascii=False)
    fd, tmp = tempfile.mkstemp(prefix=".ablage-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            datei.write(inhalt + "\n")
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


def spiegel_nehmen(pfad: Path | None = None) -> list[Eintrag]:
    """Liest den Stand des Fensters. Nie der eigene Speicher, nur eine Kopie."""
    ziel = pfad or spiegel_pfad()
    try:
        roh = json.loads(ziel.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    if not isinstance(roh, list):
        return []
    eintraege: list[Eintrag] = []
    for eintrag in roh:
        gebaut = Eintrag.from_dict(eintrag)
        if gebaut is not None:
            eintraege.append(gebaut)
    return eintraege[:MAX_EINTRAEGE]


def spiegel_entfernen(pfad: Path | None = None) -> None:
    ziel = pfad or spiegel_pfad()
    try:
        ziel.unlink()
    except OSError:
        pass


def fenster_laeuft(lock: Path | None = None) -> bool:
    """Prueft die Sperre des Fensters, ohne sie zu halten.

    Ist die Sperre frei, laeuft kein Fenster: der Spiegel ist dann alt und
    wird nicht mehr angezeigt. So ist die Ablage nach dem Abmelden leer.
    """
    ziel = lock or lock_pfad()
    if not ziel.exists():
        return False
    try:
        import fcntl

        with ziel.open("r+b") as datei:
            try:
                fcntl.flock(datei.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(datei.fileno(), fcntl.LOCK_UN)
            return False
    except (OSError, ValueError, ImportError):
        return False


def befehl_bauen(befehl: str, **felder: object) -> str:
    """Ein Auftrag an das offene Fenster, als eine JSON-Zeile."""
    return json.dumps({"befehl": befehl, **felder}, ensure_ascii=False) + "\n"


def befehl_lesen(roh: object) -> dict[str, object]:
    """Liest einen Auftrag. Unbekanntes gibt einen leeren Auftrag."""
    try:
        daten = json.loads(str(roh or ""))
    except (json.JSONDecodeError, TypeError):
        return {}
    return daten if isinstance(daten, dict) else {}


def anfrage_pfad(env: Mapping[str, str] | None = None) -> Path:
    werte = os.environ if env is None else env
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / ".local/state/lucavis" / ANFRAGE_NAME


def anfrage_schreiben(text: str, pfad: Path | None = None) -> Path:
    ziel = pfad or anfrage_pfad()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(str(text)[:MAX_TEXT] + "\n", encoding="utf-8")
    return ziel


def anfrage_nehmen(pfad: Path | None = None) -> str:
    ziel = pfad or anfrage_pfad()
    try:
        text = ziel.read_text(encoding="utf-8")
    except OSError:
        return ""
    try:
        ziel.unlink()
    except OSError:
        pass
    return text.rstrip("\n")[:MAX_TEXT]


# --------------------------------------------------------------------------
# Tastenkuerzel, wie bei EVE und der Suche
# --------------------------------------------------------------------------


def kurzbefehl_setzen(run: Runner | None = None,
                      befehl: str = TOGGLE_BEFEHL) -> tuple[bool, str]:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([
        "xfconf-query", "-c", "xfce4-keyboard-shortcuts",
        "-p", XFCONF_BEFEHL, "-s", befehl,
    ])
    if code != 0:
        return False, f"xfconf-query ist gescheitert: {(ausgabe or '').strip()}"
    return True, f"{KURZBEFEHL} oeffnet die Ablage."


def kurzbefehl_lesen(run: Runner | None = None) -> tuple[str, str]:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([
        "xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", XFCONF_BEFEHL,
    ])
    if code != 0:
        return "", "nicht gesetzt"
    return (ausgabe or "").strip(), ""


# --------------------------------------------------------------------------
# Text und JSON
# --------------------------------------------------------------------------


def zeilen(eintraege: Sequence[Eintrag]) -> list[str]:
    """Eine Zeile je Eintrag, mit Marken fuer fehlt und Verweis."""
    stand = frisch_alle(eintraege)
    erg: list[str] = []
    for nummer, eintrag in enumerate(stand, start=1):
        marken: list[str] = []
        if eintrag.fehlt:
            marken.append("Quelle fehlt")
        elif eintrag.gross:
            marken.append("nur Verweis")
        marke = f" ({', '.join(marken)})" if marken else ""
        erg.append(
            f"{nummer}. {eintrag.name} — {ART_LABELS.get(eintrag.art, eintrag.art)}, "
            f"{groesse_text(eintrag.groesse)}{marke}"
        )
    if not erg:
        erg.append("Die Ablage ist leer.")
        erg.append(ABMELDE_HINWEIS)
    return erg


def als_json(eintraege: Sequence[Eintrag]) -> str:
    stand = frisch_alle(eintraege)
    return json.dumps(
        {
            "version": 1,
            "anzahl": len(stand),
            "max": MAX_EINTRAEGE,
            "groesse_grenze": MAX_BYTES,
            "gespeichert": False,
            "hinweis": ABMELDE_HINWEIS,
            "eintraege": [eintrag.to_dict() for eintrag in stand],
        },
        ensure_ascii=False,
        indent=2,
    )


def fehlende_text(anzahl: int) -> str:
    if anzahl == 1:
        return "1 Quelle fehlt."
    return f"{anzahl} Quellen fehlen."
