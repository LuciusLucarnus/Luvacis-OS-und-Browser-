"""Medien-Ecke: Wiedergabeliste, Zufall, Wiederholen, Lautstaerke, Position.

Nur lokale Dateien. Kein Netzwerk, keine Konten. Kein GTK: das Fenster liegt in
``lucavis_ui.medien`` und ruft nur diese Funktionen auf.

Das Abspielen uebernimmt ein Programm, das im Debian-Live-Image schon da ist
(Parole). MPV und FFplay werden bevorzugt, wenn sie installiert sind. Ohne
Abspielprogramm bleibt die Liste bedienbar und sagt ehrlich, was fehlt.
"""

from __future__ import annotations

import json
import os
import random
import struct
import tempfile
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Iterable, Mapping, Sequence

MUSIK_ENDUNGEN: tuple[str, ...] = (
    ".mp3",
    ".flac",
    ".ogg",
    ".oga",
    ".opus",
    ".wav",
    ".m4a",
    ".aac",
)
VIDEO_ENDUNGEN: tuple[str, ...] = (
    ".mp4",
    ".m4v",
    ".mkv",
    ".webm",
    ".avi",
    ".mov",
)
ENDUNGEN: tuple[str, ...] = MUSIK_ENDUNGEN + VIDEO_ENDUNGEN

MAX_DATEIEN = 2000
MAX_TIEFE = 6

LAUTSTAERKE_MIN = 0
LAUTSTAERKE_MAX = 100
LAUTSTAERKE_STEP = 5
LAUTSTAERKE_DEFAULT = 60

WIEDERHOLEN: tuple[tuple[str, str], ...] = (
    ("aus", "Aus"),
    ("alle", "Alle"),
    ("eins", "Eins"),
)
WIEDERHOLEN_KEYS: tuple[str, ...] = tuple(key for key, _ in WIEDERHOLEN)
WIEDERHOLEN_DEFAULT = "aus"

ENGINES: tuple[tuple[str, str], ...] = (
    ("mpv", "MPV"),
    ("ffplay", "FFplay"),
    ("parole", "Parole"),
    ("gst-play-1.0", "GStreamer"),
)
ENGINE_KEYS: tuple[str, ...] = tuple(key for key, _ in ENGINES)
POSITION_ENGINES: tuple[str, ...] = ("mpv", "ffplay")

MIXER: tuple[tuple[str, str], ...] = (("pactl", "PulseAudio"), ("amixer", "ALSA"))

STATE_RELPATH = ".local/state/lucavis/medien.json"
STATE_ENV = "LUCAVIS_MEDIEN"
STATE_VERSION = 1

HINWEIS_OHNE_ENGINE = (
    "Kein Abspielprogramm gefunden. Die Liste funktioniert, aber es kommt kein Ton. "
    "Installiere mpv, ffplay oder parole."
)


@dataclass(frozen=True)
class Titel:
    pfad: Path
    name: str
    art: str
    dauer: float | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "pfad": str(self.pfad),
            "name": self.name,
            "art": self.art,
            "dauer": self.dauer,
        }

    def label(self) -> str:
        return f"{self.name} ({'Video' if self.art == 'video' else 'Musik'})"


def art(pfad: str | Path) -> str:
    return "video" if Path(pfad).suffix.lower() in VIDEO_ENDUNGEN else "musik"


def ist_medium(pfad: str | Path) -> bool:
    return Path(pfad).suffix.lower() in ENDUNGEN


def titel_name(pfad: str | Path) -> str:
    name = Path(pfad).stem
    for zeichen in ("_", "."):
        name = name.replace(zeichen, " ")
    return " ".join(name.split()) or Path(pfad).name


def _durchlaufen(ordner: Path, tiefe: int) -> list[Path]:
    gefunden: list[Path] = []
    try:
        eintraege = sorted(ordner.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return gefunden
    for eintrag in eintraege:
        try:
            if eintrag.is_dir() and not eintrag.is_symlink():
                if tiefe < MAX_TIEFE:
                    gefunden.extend(_durchlaufen(eintrag, tiefe + 1))
            elif eintrag.is_file() and ist_medium(eintrag):
                gefunden.append(eintrag)
        except OSError:
            continue
    return gefunden


def sammeln(pfade: Iterable[str | Path], max_dateien: int = MAX_DATEIEN) -> list[Titel]:
    """Dateien und Ordner einlesen. Doppelte Pfade zaehlen einmal."""
    roh: list[Path] = []
    for eintrag in pfade:
        pfad = Path(eintrag).expanduser()
        try:
            if pfad.is_dir():
                roh.extend(_durchlaufen(pfad, 0))
            elif pfad.is_file() and ist_medium(pfad):
                roh.append(pfad)
        except OSError:
            continue
    gesehen: set[str] = set()
    titel: list[Titel] = []
    for pfad in roh:
        try:
            schluessel = str(pfad.resolve())
        except OSError:
            schluessel = str(pfad)
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        titel.append(Titel(pfad=pfad, name=titel_name(pfad), art=art(pfad)))
        if len(titel) >= max_dateien:
            break
    titel.sort(key=lambda t: (t.name.lower(), str(t.pfad)))
    return titel


def format_dauer(sekunden: float | None) -> str:
    if sekunden is None:
        return "--:--"
    gesamt = max(0, int(round(float(sekunden))))
    stunden, rest = divmod(gesamt, 3600)
    minuten, sek = divmod(rest, 60)
    if stunden:
        return f"{stunden}:{minuten:02d}:{sek:02d}"
    return f"{minuten:02d}:{sek:02d}"


# ---- Laenge aus der Datei lesen ---------------------------------------


def _wav_dauer(pfad: Path) -> float | None:
    try:
        with pfad.open("rb") as datei:
            kopf = datei.read(12)
            if len(kopf) < 12 or kopf[:4] != b"RIFF" or kopf[8:12] != b"WAVE":
                return None
            rate = 0
            for _ in range(64):
                kopfstueck = datei.read(8)
                if len(kopfstueck) < 8:
                    return None
                kennung = kopfstueck[:4]
                groesse = struct.unpack("<I", kopfstueck[4:])[0]
                if kennung == b"fmt ":
                    daten = datei.read(groesse)
                    if len(daten) < 16:
                        return None
                    _, kanaele, rate, _, _, bits = struct.unpack("<HHIIHH", daten[:16])
                    if groesse % 2:
                        datei.read(1)
                elif kennung == b"data":
                    if not rate or not kanaele or not bits:
                        return None
                    bps = (kanaele * bits) // 8
                    if bps <= 0:
                        return None
                    return groesse / bps / rate
                else:
                    datei.seek(groesse + (groesse % 2), 1)
    except (OSError, struct.error):
        return None
    return None


def _flac_dauer(pfad: Path) -> float | None:
    try:
        with pfad.open("rb") as datei:
            if datei.read(4) != b"fLaC":
                return None
            kopf = datei.read(4)
            if len(kopf) < 4:
                return None
            block_typ = kopf[0] & 0x7F
            groesse = int.from_bytes(kopf[1:4], "big")
            if block_typ != 0 or groesse < 34:
                return None
            block = datei.read(groesse)
            if len(block) < 18:
                return None
            wert = int.from_bytes(block[10:18], "big")
            rate = (wert >> 44) & 0xFFFFF
            abtastungen = wert & ((1 << 36) - 1)
            if not rate or not abtastungen:
                return None
            return abtastungen / rate
    except (OSError, ValueError):
        return None


# Schluessel: (MPEG-Version 1 oder 2, Layer 1, 2 oder 3). Werte in kbit/s.
_MP3_BITRATEN: dict[tuple[int, int], tuple[int, ...]] = {
    (1, 3): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
    (1, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (1, 1): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
    (2, 3): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (2, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (2, 1): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
}
_MP3_RATEN: dict[int, tuple[int, int, int]] = {
    3: (44100, 48000, 32000),
    2: (22050, 24000, 16000),
    0: (11025, 12000, 8000),
}


def _id3_groesse(daten: bytes) -> int:
    if len(daten) < 10 or daten[:3] != b"ID3":
        return 0
    groesse = (
        (daten[6] & 0x7F) << 21
        | (daten[7] & 0x7F) << 14
        | (daten[8] & 0x7F) << 7
        | (daten[9] & 0x7F)
    )
    return 10 + groesse


def _mp3_kopf(daten: bytes, start: int) -> tuple[int, int, int] | None:
    """Gibt (frame_laenge, abtastungen_pro_frame, rate) oder None."""
    if start + 4 > len(daten):
        return None
    b1, b2 = daten[start + 1], daten[start + 2]
    if daten[start] != 0xFF or (b1 & 0xE0) != 0xE0:
        return None
    version = (b1 >> 3) & 0x03
    layer = (b1 >> 1) & 0x03
    if version == 1 or layer == 0:
        return None
    bitrate_index = (b2 >> 4) & 0x0F
    rate_index = (b2 >> 2) & 0x03
    padding = (b2 >> 1) & 0x01
    if bitrate_index in (0, 15) or rate_index == 3:
        return None
    mpeg1 = version == 3
    # Im Kopf heisst Layer III 01, Layer II 10, Layer I 11.
    layer_nummer = {1: 3, 2: 2, 3: 1}.get(layer, 0)
    tabelle = _MP3_BITRATEN.get((1 if mpeg1 else 2, layer_nummer))
    if tabelle is None:
        return None
    bitrate = tabelle[bitrate_index] * 1000
    rate = _MP3_RATEN[version][rate_index]
    if layer_nummer == 3:
        laenge = int((144 if mpeg1 else 72) * bitrate / rate) + padding
        abtastungen = 1152 if mpeg1 else 576
    elif layer_nummer == 2:
        laenge = int(144 * bitrate / rate) + padding
        abtastungen = 1152
    else:
        laenge = (int(12 * bitrate / rate) + padding) * 4
        abtastungen = 384
    if laenge <= 4:
        return None
    return laenge, abtastungen, rate


def _mp3_dauer(pfad: Path) -> float | None:
    try:
        daten = pfad.read_bytes()
    except OSError:
        return None
    start = _id3_groesse(daten)
    sekunden = 0.0
    rahmen = 0
    while start + 4 <= len(daten) and rahmen < 500000:
        kopf = _mp3_kopf(daten, start)
        if kopf is None:
            start += 1
            continue
        laenge, abtastungen, rate = kopf
        sekunden += abtastungen / rate
        start += laenge
        rahmen += 1
    return sekunden if rahmen else None


def dauer(pfad: str | Path) -> float | None:
    """Laenge in Sekunden, soweit sie ohne Zusatzprogramm lesbar ist."""
    datei = Path(pfad)
    endung = datei.suffix.lower()
    if endung == ".wav":
        return _wav_dauer(datei)
    if endung == ".flac":
        return _flac_dauer(datei)
    if endung == ".mp3":
        return _mp3_dauer(datei)
    return None


# ---- Wiedergabeliste --------------------------------------------------


@dataclass(frozen=True)
class Liste:
    titel: tuple[Titel, ...] = ()
    index: int = 0
    zufall: bool = False
    wiederholen: str = WIEDERHOLEN_DEFAULT
    lautstaerke: int = LAUTSTAERKE_DEFAULT
    reihenfolge: tuple[int, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "titel": [eintrag.to_dict() for eintrag in self.titel],
            "index": self.index,
            "zufall": self.zufall,
            "wiederholen": self.wiederholen,
            "lautstaerke": self.lautstaerke,
            "reihenfolge": list(self.reihenfolge),
        }


def liste_aus(titeln: Sequence[Titel], zufall: bool = False) -> Liste:
    liste = Liste(titel=tuple(titeln), index=0, zufall=bool(zufall))
    if zufall and liste.titel:
        return set_zufall(liste, True)
    return liste


def aktuell(liste: Liste) -> Titel | None:
    if not liste.titel:
        return None
    if 0 <= liste.index < len(liste.titel):
        return liste.titel[liste.index]
    return liste.titel[0]


def clamp_lautstaerke(raw: object, fallback: int = LAUTSTAERKE_DEFAULT) -> int:
    if isinstance(raw, bool):
        return fallback
    if isinstance(raw, (int, float)):
        wert = int(round(float(raw)))
    elif isinstance(raw, str):
        text = raw.strip().rstrip("%")
        try:
            wert = int(round(float(text)))
        except ValueError:
            return fallback
    else:
        return fallback
    gerundet = (wert + LAUTSTAERKE_STEP // 2) // LAUTSTAERKE_STEP * LAUTSTAERKE_STEP
    return max(LAUTSTAERKE_MIN, min(LAUTSTAERKE_MAX, gerundet))


def wiederholen_label(key: str) -> str:
    for schluessel, label in WIEDERHOLEN:
        if schluessel == key:
            return label
    return WIEDERHOLEN[0][1]


def zufallsreihenfolge(n: int, start: int = 0, rng: random.Random | None = None) -> tuple[int, ...]:
    """Eine Reihenfolge ohne Doppelte. Der aktuelle Titel steht vorn."""
    anzahl = max(0, int(n))
    if anzahl == 0:
        return ()
    anfang = start if 0 <= start < anzahl else 0
    reste = [i for i in range(anzahl) if i != anfang]
    (rng or random).shuffle(reste)
    return (anfang, *reste)


def set_zufall(liste: Liste, an: object, rng: random.Random | None = None) -> Liste:
    wert = bool(an)
    if wert == liste.zufall:
        return liste
    if not liste.titel:
        return replace(liste, zufall=wert)
    if wert:
        return replace(
            liste,
            zufall=True,
            reihenfolge=zufallsreihenfolge(len(liste.titel), liste.index, rng),
        )
    return replace(liste, zufall=False, reihenfolge=())


def reihenfolge_erneuern(liste: Liste, rng: random.Random | None = None) -> Liste:
    """Neue Zufallsreihenfolge fuer die vorhandene Liste, ohne Doppelte."""
    if not liste.zufall or not liste.titel:
        return liste
    return replace(
        liste, reihenfolge=zufallsreihenfolge(len(liste.titel), liste.index, rng)
    )


def set_wiederholen(liste: Liste, raw: object) -> tuple[Liste, str]:
    if isinstance(raw, str) and raw.strip().lower() in WIEDERHOLEN_KEYS:
        wert = raw.strip().lower()
    else:
        return liste, f"Wiederholen '{raw}' ist unbekannt. Es bleibt {wiederholen_label(liste.wiederholen)}."
    if wert == liste.wiederholen:
        return liste, f"Wiederholen ist schon {wiederholen_label(wert)}."
    return replace(liste, wiederholen=wert), f"Wiederholen: {wiederholen_label(wert)}."


def naechste_wiederholung(wert: str) -> str:
    try:
        stelle = WIEDERHOLEN_KEYS.index(wert)
    except ValueError:
        return WIEDERHOLEN_KEYS[0]
    return WIEDERHOLEN_KEYS[(stelle + 1) % len(WIEDERHOLEN_KEYS)]


def set_lautstaerke(liste: Liste, raw: object) -> tuple[Liste, str]:
    wert = clamp_lautstaerke(raw, fallback=liste.lautstaerke)
    if wert == liste.lautstaerke:
        return liste, f"Lautstaerke bleibt {wert} Prozent."
    return replace(liste, lautstaerke=wert), f"Lautstaerke {wert} Prozent."


def set_index(liste: Liste, index: int) -> Liste:
    if not liste.titel:
        return liste
    if 0 <= index < len(liste.titel):
        return replace(liste, index=index)
    return liste


def springen(liste: Liste, index: int) -> tuple[Liste, str]:
    titel = aktuell(liste)
    if titel is None:
        return liste, "Die Wiedergabeliste ist leer."
    if not (0 <= index < len(liste.titel)):
        return liste, "Diesen Platz gibt es nicht."
    neu = replace(liste, index=index)
    return neu, f"Titel {index + 1} von {len(liste.titel)}: {liste.titel[index].name}."


def weiter(
    liste: Liste, rng: random.Random | None = None
) -> tuple[Liste, str, bool]:
    """Naechster Titel. Rueckgabe: Liste, Meldung, weiterspielen."""
    anzahl = len(liste.titel)
    if anzahl == 0:
        return liste, "Die Wiedergabeliste ist leer.", False
    if liste.wiederholen == "eins":
        return liste, f"Titel wird wiederholt: {liste.titel[liste.index].name}.", True
    if liste.zufall:
        reihenfolge = list(liste.reihenfolge)
        if len(reihenfolge) != anzahl:
            reihenfolge = list(zufallsreihenfolge(anzahl, liste.index, rng))
        try:
            stelle = reihenfolge.index(liste.index)
        except ValueError:
            stelle = -1
        if stelle + 1 < len(reihenfolge):
            neuer_index = reihenfolge[stelle + 1]
            neu = replace(liste, index=neuer_index, reihenfolge=tuple(reihenfolge))
            return neu, f"Naechster Titel: {neu.titel[neuer_index].name}.", True
        if liste.wiederholen == "alle":
            neu_reihe = zufallsreihenfolge(anzahl, 0, rng)
            neu = replace(liste, index=neu_reihe[0], reihenfolge=neu_reihe)
            return neu, f"Neu gemischt, von vorn: {neu.titel[neu.index].name}.", True
        return liste, "Ende der Wiedergabeliste.", False
    naechster = liste.index + 1
    if naechster < anzahl:
        neu = replace(liste, index=naechster)
        return neu, f"Naechster Titel: {neu.titel[naechster].name}.", True
    if liste.wiederholen == "alle":
        neu = replace(liste, index=0)
        return neu, f"Von vorn: {neu.titel[0].name}.", True
    return liste, "Ende der Wiedergabeliste.", False


def zurueck(liste: Liste, rng: random.Random | None = None) -> tuple[Liste, str]:
    anzahl = len(liste.titel)
    if anzahl == 0:
        return liste, "Die Wiedergabeliste ist leer."
    if liste.zufall:
        reihenfolge = list(liste.reihenfolge)
        if len(reihenfolge) != anzahl:
            reihenfolge = list(zufallsreihenfolge(anzahl, liste.index, rng))
        try:
            stelle = reihenfolge.index(liste.index)
        except ValueError:
            stelle = 0
        neuer_index = reihenfolge[(stelle - 1) % len(reihenfolge)]
        neu = replace(liste, index=neuer_index, reihenfolge=tuple(reihenfolge))
        return neu, f"Vorheriger Titel: {neu.titel[neuer_index].name}."
    naechster = liste.index - 1
    if naechster >= 0:
        neu = replace(liste, index=naechster)
        return neu, f"Vorheriger Titel: {neu.titel[naechster].name}."
    if liste.wiederholen == "alle":
        neu = replace(liste, index=anzahl - 1)
        return neu, f"Letzter Titel: {neu.titel[anzahl - 1].name}."
    return liste, "Das ist der erste Titel."


# ---- Abspielprogramm --------------------------------------------------


def engine_for(verfuegbar: Iterable[str]) -> str | None:
    vorhanden = set(verfuegbar)
    for key, _ in ENGINES:
        if key in vorhanden:
            return key
    return None


def engine_label(engine: str | None) -> str:
    for key, label in ENGINES:
        if key == engine:
            return label
    return "kein Abspielprogramm"


def engine_kann_position(engine: str | None) -> bool:
    return engine in POSITION_ENGINES


def befehl(
    engine: str,
    titel: Titel,
    position: float = 0.0,
    lautstaerke: int = LAUTSTAERKE_DEFAULT,
) -> list[str]:
    """Startbefehl fuer ein Abspielprogramm."""
    pfad = str(titel.pfad)
    wert = clamp_lautstaerke(lautstaerke)
    start = max(0.0, float(position or 0.0))
    if engine == "mpv":
        return [
            "mpv",
            "--no-terminal",
            "--really-quiet",
            f"--volume={wert}",
            f"--start={start:.2f}",
            pfad,
        ]
    if engine == "ffplay":
        return [
            "ffplay",
            "-loglevel",
            "quiet",
            "-autoexit",
            "-volume",
            str(wert),
            "-ss",
            f"{start:.2f}",
            pfad,
        ]
    if engine == "gst-play-1.0":
        return ["gst-play-1.0", "--quiet", pfad]
    return ["parole", pfad]


def mixer_for(verfuegbar: Iterable[str]) -> str | None:
    vorhanden = set(verfuegbar)
    for key, _ in MIXER:
        if key in vorhanden:
            return key
    return None


def mixer_befehl(mixer: str, lautstaerke: int) -> list[str]:
    wert = clamp_lautstaerke(lautstaerke)
    if mixer == "pactl":
        return ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{wert}%"]
    if mixer == "amixer":
        return ["amixer", "-q", "sset", "Master", f"{wert}%"]
    return [mixer, f"{wert}%"]


# ---- Position merken --------------------------------------------------


@dataclass(frozen=True)
class Zustand:
    """Was die Medien-Ecke ueber einen Neustart hinweg behaelt."""

    version: int = STATE_VERSION
    pfad: str = ""
    position: float = 0.0
    lautstaerke: int = LAUTSTAERKE_DEFAULT
    zufall: bool = False
    wiederholen: str = WIEDERHOLEN_DEFAULT
    geaendert: float | None = None
    dauern: tuple[tuple[str, float], ...] = ()

    def to_dict(self) -> dict[str, object]:
        daten = asdict(self)
        daten["dauern"] = dict(self.dauern)
        return daten

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()
        pfad = data.get("pfad")
        position = data.get("position")
        geaendert = data.get("geaendert")
        zufall = data.get("zufall")
        wiederholen = data.get("wiederholen")
        dauern: list[tuple[str, float]] = []
        roh_dauern = data.get("dauern")
        if isinstance(roh_dauern, dict):
            for key, wert in roh_dauern.items():
                if isinstance(key, str) and isinstance(wert, (int, float)) and wert > 0:
                    dauern.append((key, float(wert)))
        return cls(
            pfad=pfad if isinstance(pfad, str) else "",
            position=float(position)
            if isinstance(position, (int, float)) and not isinstance(position, bool)
            else 0.0,
            lautstaerke=clamp_lautstaerke(data.get("lautstaerke")),
            zufall=zufall if isinstance(zufall, bool) else False,
            wiederholen=wiederholen
            if isinstance(wiederholen, str) and wiederholen in WIEDERHOLEN_KEYS
            else WIEDERHOLEN_DEFAULT,
            geaendert=float(geaendert)
            if isinstance(geaendert, (int, float)) and not isinstance(geaendert, bool)
            else None,
            dauern=tuple(dauern),
        )

    def dauer_von(self, pfad: str | Path) -> float | None:
        for key, wert in self.dauern:
            if key == str(pfad):
                return wert
        return None

    def mit_dauer(self, pfad: str | Path, wert: float) -> "Zustand":
        rest = tuple((key, d) for key, d in self.dauern if key != str(pfad))
        return replace(self, dauern=rest + ((str(pfad), float(wert)),))

    def mit_position(self, pfad: str | Path, position: float, now: float) -> "Zustand":
        return replace(self, pfad=str(pfad), position=max(0.0, float(position)), geaendert=now)

    def ohne_position(self) -> "Zustand":
        return replace(self, pfad="", position=0.0)

    def mit_lautstaerke(self, wert: object) -> "Zustand":
        return replace(self, lautstaerke=clamp_lautstaerke(wert, self.lautstaerke))

    def mit_schaltern(self, zufall: bool, wiederholen: str) -> "Zustand":
        return replace(self, zufall=bool(zufall), wiederholen=wiederholen)


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Zustand:
    ziel = state_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Zustand()
    except OSError:
        return Zustand()
    try:
        return Zustand.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Zustand()


def save(z: Zustand, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(z.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".medien-", suffix=".json", dir=str(ziel.parent))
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


def weiterhoeren(liste: Liste, z: Zustand) -> tuple[int, float, str]:
    """Wo die letzte Sitzung aufgehoert hat. Nur wenn die Datei noch da ist."""
    if not z.pfad or not liste.titel:
        return 0, 0.0, ""
    for nummer, titel in enumerate(liste.titel):
        if str(titel.pfad) == z.pfad:
            return nummer, z.position, f"Weiterhoeren bei {format_dauer(z.position)}: {titel.name}."
    return 0, 0.0, ""


def summary(liste: Liste, z: Zustand | None = None) -> list[str]:
    titel = aktuell(liste)
    zeilen = [
        f"Titel: {titel.name if titel else 'keine Dateien'}",
        f"Anzahl: {len(liste.titel)}",
        f"Platz: {liste.index + 1} von {max(1, len(liste.titel))}",
        f"Zufall: {'an' if liste.zufall else 'aus'}",
        f"Wiederholen: {wiederholen_label(liste.wiederholen)}",
        f"Lautstaerke: {liste.lautstaerke} Prozent",
    ]
    if titel is not None:
        dauer_wert = dauer(titel.pfad)
        zeilen.append(f"Dauer: {format_dauer(dauer_wert)}")
    if z is not None and z.pfad:
        zeilen.append(f"Letzte Position: {z.pfad} bei {format_dauer(z.position)}")
    return zeilen
