"""Klangraum: sechs ruhige Spuren, Mix, Presets, Einschlaf-Timer. Kein GTK.

Alle Klaenge entstehen hier im Programm: kein Netz, keine Datei, keine
Aufnahme. Jede Spur ist eine Mischung aus Rauschen, tiefen Toenen und kleinen
Ereignissen (Tropfen, Knistern, Klicks). Der Startwert ist fest, damit die
Klaenge bei jedem Start gleich klingen.

Die Wiedergabe macht lucavis_ui/klangraum.py. Diese Datei liefert nur Zahlen,
Zustand und WAV-Daten.
"""

from __future__ import annotations

import io
import json
import math
import os
import random
import struct
import tempfile
import wave
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Mapping

STATE_RELPATH = ".local/state/lucavis/klangraum.json"
STATE_ENV = "LUCAVIS_KLANGRAUM"
STATE_VERSION = 1

SAMPLE_RATE = 22050
CHANNELS = 1
SAMPLE_WIDTH = 2
MAX_PEGEL = 100
FADE_SEKUNDEN = 20
MAX_CHUNK_SEKUNDEN = 2.0
TIMER_MINUTEN: tuple[int, ...] = (5, 15, 30, 60)

SPUREN: tuple[tuple[str, str], ...] = (
    ("regen", "Regen"),
    ("cafe", "Cafe"),
    ("kamin", "Kamin"),
    ("nacht", "Nacht"),
    ("zug", "Zug"),
    ("rauschen", "Weisses Rauschen"),
)
SPUR_KEYS: tuple[str, ...] = tuple(key for key, _ in SPUREN)
SPUR_LABEL: dict[str, str] = dict(SPUREN)

PRESETS: dict[str, tuple[str, dict[str, int]]] = {
    "regen-stadt": ("Regen ueber der Stadt", {"regen": 60, "zug": 25}),
    "cafe-morgen": ("Cafe am Morgen", {"cafe": 55, "rauschen": 15}),
    "kamin-buch": ("Kamin und Buch", {"kamin": 55, "nacht": 25}),
}
PRESET_KEYS: tuple[str, ...] = tuple(PRESETS)
EIGENER_MIX = "eigener"
EIGENER_LABEL = "Eigener Mix"

SEEDS: dict[str, int] = {
    "regen": 1147,
    "cafe": 2203,
    "kamin": 3319,
    "nacht": 4409,
    "zug": 5501,
    "rauschen": 6607,
}

PLAYER_KANDIDATEN: tuple[str, ...] = ("paplay", "aplay")


@dataclass(frozen=True)
class Zustand:
    """Was in klangraum.json steht."""

    version: int = STATE_VERSION
    pegel: dict[str, int] = field(default_factory=dict)
    preset: str = ""
    eigener_mix: dict[str, int] = field(default_factory=dict)
    timer_minuten: int = 0
    timer_ende: float | None = None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Zustand":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()
        preset = data.get("preset")
        if not isinstance(preset, str):
            preset = ""
        return cls(
            version=STATE_VERSION,
            pegel=_pegel_dict(data.get("pegel")),
            preset=preset if preset in PRESET_KEYS or preset == EIGENER_MIX else "",
            eigener_mix=_pegel_dict(data.get("eigener_mix")),
            timer_minuten=_int(data.get("timer_minuten"), 0, 0, 24 * 60),
            timer_ende=_zeit(data.get("timer_ende")),
        )


def _int(raw: object, fallback: int, klein: int, gross: int) -> int:
    if isinstance(raw, str) and raw.strip().isdigit():
        raw = int(raw.strip())
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    wert = int(raw)
    if not math.isfinite(float(raw)):
        return fallback
    return max(klein, min(gross, wert))


def _zeit(raw: object) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        wert = float(raw)
        if math.isfinite(wert) and wert > 0:
            return wert
    return None


def _pegel_dict(raw: object) -> dict[str, int]:
    ergebnis: dict[str, int] = {}
    if isinstance(raw, dict):
        for key in SPUR_KEYS:
            wert = raw.get(key)
            if isinstance(wert, bool) or not isinstance(wert, (int, float)):
                continue
            ergebnis[key] = _int(wert, 0, 0, MAX_PEGEL)
        return ergebnis
    if isinstance(raw, (list, tuple)):
        for key, wert in zip(SPUR_KEYS, raw):
            ergebnis[key] = _int(wert, 0, 0, MAX_PEGEL)
    return ergebnis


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
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError, OSError):
        return Zustand()
    try:
        return Zustand.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Zustand()


def save(z: Zustand, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(z.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".klangraum-", suffix=".json", dir=str(ziel.parent))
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


def pegel(z: Zustand, key: str) -> int:
    if key not in SPUR_KEYS:
        return 0
    return z.pegel.get(key, 0)


def pegeln(z: Zustand, key: str) -> float:
    """Pegel als Zahl von 0 bis 1."""
    return pegel(z, key) / MAX_PEGEL


def set_pegel(z: Zustand, key: str, wert: object) -> tuple[Zustand, str]:
    if key not in SPUR_KEYS:
        return z, f"Unbekannte Spur: {key}"
    zahl = _int(wert, pegel(z, key), 0, MAX_PEGEL)
    neu = dict(z.pegel)
    neu[key] = zahl
    name = SPUR_LABEL[key]
    text = f"{name}: aus." if zahl == 0 else f"{name}: {zahl} Prozent."
    return z.with_(pegel=neu, preset=""), text


def hoerbar(z: Zustand) -> dict[str, int]:
    return {key: pegel(z, key) for key in SPUR_KEYS if pegel(z, key) > 0}


def aktive_spuren(z: Zustand) -> tuple[str, ...]:
    return tuple(key for key in SPUR_KEYS if pegel(z, key) > 0)


def preset_name(z: Zustand) -> str:
    if z.preset == EIGENER_MIX:
        return EIGENER_LABEL
    if z.preset in PRESETS:
        return PRESETS[z.preset][0]
    return "kein Preset"


def preset_anwenden(z: Zustand, key: object) -> tuple[Zustand, str]:
    if not isinstance(key, str) or key not in PRESETS:
        return z, f"Unbekanntes Preset: {key}"
    label, werte = PRESETS[key]
    pegel_neu = {spur: werte.get(spur, 0) for spur in SPUR_KEYS}
    return z.with_(pegel=pegel_neu, preset=key), f"Preset: {label}."


def mix_speichern(z: Zustand) -> tuple[Zustand, str]:
    if not hoerbar(z):
        return z, "Der Mix ist leer. Erst eine Spur lauter stellen."
    return (
        z.with_(eigener_mix=dict(z.pegel), preset=EIGENER_MIX),
        "Eigener Mix gespeichert.",
    )


def mix_laden(z: Zustand) -> tuple[Zustand, str]:
    if not hoerbar(z.with_(pegel=z.eigener_mix)):
        return z, "Es gibt noch keinen eigenen Mix."
    neu = {spur: z.eigener_mix.get(spur, 0) for spur in SPUR_KEYS}
    return z.with_(pegel=neu, preset=EIGENER_MIX), "Eigener Mix geladen."


def timer_setzen(z: Zustand, minuten: object, jetzt: float) -> tuple[Zustand, str]:
    if minuten in (None, 0, "aus", "0"):
        return z.with_(timer_minuten=0, timer_ende=None), "Einschlaf-Timer aus."
    zahl = _int(minuten, 0, 0, 24 * 60)
    if zahl not in TIMER_MINUTEN:
        return z, f"Unbekannte Zeit: {minuten}. Erlaubt sind 5, 15, 30 und 60 Minuten."
    return (
        z.with_(timer_minuten=zahl, timer_ende=jetzt + zahl * 60),
        f"Einschlaf-Timer: {zahl} Minuten.",
    )


def timer_rest(z: Zustand, jetzt: float) -> int | None:
    if z.timer_ende is None:
        return None
    return max(0, int(round(z.timer_ende - jetzt)))


def timer_abgelaufen(z: Zustand, jetzt: float) -> bool:
    rest = timer_rest(z, jetzt)
    return rest == 0


def fade_faktor(z: Zustand, jetzt: float, sekunden: int = FADE_SEKUNDEN) -> float:
    """1.0 bis zum Beginn des Ausblendens, danach bis 0.0."""
    rest = timer_rest(z, jetzt)
    if rest is None:
        return 1.0
    if rest <= 0:
        return 0.0
    if sekunden <= 0:
        return 1.0
    return max(0.0, min(1.0, rest / float(sekunden)))


def pegel_mit_fade(z: Zustand, jetzt: float, sekunden: int = FADE_SEKUNDEN) -> dict[str, float]:
    faktor = fade_faktor(z, jetzt, sekunden)
    return {key: pegeln(z, key) * faktor for key in SPUR_KEYS}


def timer_text(z: Zustand, jetzt: float) -> str:
    rest = timer_rest(z, jetzt)
    if rest is None:
        return "Einschlaf-Timer: aus."
    if rest <= 0:
        return "Einschlaf-Timer: abgelaufen."
    return f"Einschlaf-Timer: noch {max(1, (rest + 59) // 60)} Minuten."


def text(z: Zustand, jetzt: float = 0.0) -> list[str]:
    teile = [f"Preset: {preset_name(z)}"]
    aktiv = hoerbar(z)
    if not aktiv:
        teile.append("Keine Spur an.")
    else:
        teile.append(
            "Spuren: " + ", ".join(f"{SPUR_LABEL[k]} {v}%" for k, v in aktiv.items())
        )
    teile.append(timer_text(z, jetzt))
    return teile


def samples(spur: str, sekunden: float, seed: int | None = None) -> list[float]:
    """Eine Spur als Werte von -1 bis 1. Fest, also bei jedem Aufruf gleich."""
    anzahl = max(1, int(sekunden * SAMPLE_RATE))
    if spur not in SPUR_KEYS:
        return [0.0] * anzahl
    start = SEEDS.get(spur, 0) if seed is None else int(seed)
    zufall = random.Random(start)
    werte: list[float] = []

    if spur == "rauschen":
        return [0.65 * (zufall.random() * 2 - 1) for _ in range(anzahl)]

    if spur == "regen":
        tief = 0.0
        for _ in range(anzahl):
            rausch = zufall.random() * 2 - 1
            tief = 0.82 * tief + 0.18 * rausch
            tropfen = 0.4 if zufall.random() < 0.00045 else 0.0
            werte.append(0.55 * tief + tropfen * (zufall.random() * 2 - 1))
        return werte

    if spur == "kamin":
        tief = 0.0
        knistern = 0.0
        for i in range(anzahl):
            rausch = zufall.random() * 2 - 1
            tief = 0.987 * tief + 0.013 * rausch
            if zufall.random() < 0.0008:
                knistern = 0.85
            knistern *= 0.9985
            wert = 1.9 * tief + 0.4 * knistern * (zufall.random() * 2 - 1)
            werte.append(wert)
        return werte

    if spur == "cafe":
        tief = 0.0
        for i in range(anzahl):
            t = i / SAMPLE_RATE
            rausch = zufall.random() * 2 - 1
            tief = 0.97 * tief + 0.03 * rausch
            stimmen = 0.12 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.31 * t))
            klirren = 0.0
            if zufall.random() < 0.00018:
                klirren = 0.5
            wert = 1.7 * tief + stimmen * (zufall.random() * 2 - 1)
            wert += klirren * math.sin(2 * math.pi * 1450.0 * t)
            werte.append(wert)
        return werte

    if spur == "nacht":
        for i in range(anzahl):
            t = i / SAMPLE_RATE
            lfo = 0.6 + 0.4 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.06 * t))
            zikade = 0.0
            if zufall.random() < 0.00035:
                zikade = 0.35
            wert = (
                0.30 * math.sin(2 * math.pi * 54.0 * t)
                + 0.08 * (zufall.random() * 2 - 1)
                + zikade * math.sin(2 * math.pi * 3800.0 * t)
            ) * lfo
            werte.append(wert)
        return werte

    # zug: tiefes Rollen plus gleichmaessige Radschlaege
    tief = 0.0
    naechster_schlag = 0.0
    for i in range(anzahl):
        t = i / SAMPLE_RATE
        rausch = zufall.random() * 2 - 1
        tief = 0.992 * tief + 0.008 * rausch
        if t >= naechster_schlag:
            naechster_schlag = t + 1.15
            schlag = 0.6
        else:
            schlag = max(0.0, 0.6 - (t % 1.15) * 8.0)
        wert = 2.2 * tief + 0.18 * schlag * (zufall.random() * 2 - 1)
        werte.append(wert)
    return werte


def mischung(pegel_werte: Mapping[str, float], sekunden: float, seed: int | None = None) -> list[int]:
    """Alle Spuren mischen und auf 16 Bit bringen. Kein Uebersteuern."""
    anzahl = max(1, int(sekunden * SAMPLE_RATE))
    summe = [0.0] * anzahl
    for key in SPUR_KEYS:
        wert = float(pegel_werte.get(key, 0.0) or 0.0)
        if wert <= 0:
            continue
        werte = samples(key, sekunden, seed)
        faktor = min(1.0, wert)
        for i in range(anzahl):
            summe[i] += werte[i] * faktor
    ergebnis: list[int] = []
    for wert in summe:
        gedämpft = 0.55 * wert
        ergebnis.append(int(max(-1.0, min(1.0, gedämpft)) * 30000))
    return ergebnis


def wav_bytes(
    pegel_werte: Mapping[str, float],
    sekunden: float = 1.0,
    sample_rate: int = SAMPLE_RATE,
) -> bytes:
    pcm = pcm_bytes(pegel_werte, sekunden)
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(CHANNELS)
        datei.setsampwidth(SAMPLE_WIDTH)
        datei.setframerate(sample_rate)
        datei.writeframes(pcm)
    return puffer.getvalue()


def pcm_bytes(
    pegel_werte: Mapping[str, float],
    sekunden: float = 1.0,
    seed: int | None = None,
) -> bytes:
    """Rohdaten fuer einen Abspieler, der Rohstrom annimmt."""
    return b"".join(
        struct.pack("<h", wert) for wert in mischung(pegel_werte, sekunden, seed)
    )


def player_befehl(player: str, sample_rate: int = SAMPLE_RATE) -> list[str] | None:
    """Befehl fuer einen Abspieler, der PCM von stdin liest."""
    if player == "paplay":
        return [
            "paplay",
            "--raw",
            "--format=s16le",
            f"--rate={sample_rate}",
            "--channels=1",
        ]
    if player == "aplay":
        return [
            "aplay",
            "-q",
            "-t",
            "raw",
            "-f",
            "S16_LE",
            f"-r={sample_rate}",
            "-c",
            "1",
        ]
    return None


def player_finden(verfuegbar: list[str] | tuple[str, ...]) -> str | None:
    for kandidat in PLAYER_KANDIDATEN:
        if kandidat in verfuegbar:
            return kandidat
    return None
