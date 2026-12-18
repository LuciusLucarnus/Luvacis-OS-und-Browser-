"""Drei Umgebungsklaenge als WAV, im Programm erzeugt. Kein Netzwerk, keine Downloads.

Die Klaenge entstehen aus Rauschen und Sinuswellen mit festem Startwert. Damit
sind sie bei jedem Start gleich und in Tests pruefbar.
"""

from __future__ import annotations

import math
import random
import struct
from pathlib import Path

SAMPLE_RATE = 22050
CHANNELS = 1
SAMPLE_WIDTH = 2
SECONDS = 20
MAX_AMPLITUDE = 32000

SEEDS: dict[str, int] = {"regen": 1147, "nacht": 2203, "feuer": 3319}
SOUND_LENGTHS: dict[str, int] = {"regen": SECONDS, "nacht": SECONDS, "feuer": SECONDS}


def sample_count(sound: str, seconds: int | None = None, sample_rate: int = SAMPLE_RATE) -> int:
    dauer = SOUND_LENGTHS.get(sound, SECONDS) if seconds is None else int(seconds)
    return max(1, int(dauer) * int(sample_rate))


def samples(sound: str, seconds: int | None = None, sample_rate: int = SAMPLE_RATE) -> list[int]:
    """Abtastwerte als ganze Zahlen zwischen -MAX_AMPLITUDE und +MAX_AMPLITUDE."""
    anzahl = sample_count(sound, seconds, sample_rate)
    zufall = random.Random(SEEDS.get(sound, 0))
    werte: list[int] = []

    if sound == "nacht":
        for i in range(anzahl):
            t = i / sample_rate
            lfo = 0.6 + 0.4 * (0.5 + 0.5 * math.sin(2 * math.pi * 0.07 * t))
            wert = (
                0.30 * math.sin(2 * math.pi * 55.0 * t)
                + 0.18 * math.sin(2 * math.pi * 82.5 * t + 1.1)
                + 0.05 * (zufall.random() * 2 - 1)
            ) * lfo
            werte.append(int(max(-1.0, min(1.0, wert)) * MAX_AMPLITUDE))
        return werte

    if sound == "feuer":
        tief = 0.0
        knistern = 0.0
        for _ in range(anzahl):
            rausch = zufall.random() * 2 - 1
            tief = 0.985 * tief + 0.015 * rausch
            if zufall.random() < 0.0009:
                knistern = 0.9
            knistern *= 0.9985
            wert = 1.9 * tief + 0.35 * knistern * (zufall.random() * 2 - 1)
            werte.append(int(max(-1.0, min(1.0, wert)) * MAX_AMPLITUDE))
        return werte

    # regen: gefiltertes Rauschen mit leisen Tropfen
    gefiltert = 0.0
    for _ in range(anzahl):
        rausch = zufall.random() * 2 - 1
        gefiltert = 0.75 * gefiltert + 0.25 * rausch
        tropfen = 0.15 * (zufall.random() * 2 - 1) if zufall.random() < 0.0004 else 0.0
        wert = 0.55 * gefiltert + tropfen
        werte.append(int(max(-1.0, min(1.0, wert)) * MAX_AMPLITUDE))
    return werte


def pcm_bytes(sound: str, seconds: int | None = None, sample_rate: int = SAMPLE_RATE) -> bytes:
    werte = samples(sound, seconds, sample_rate)
    return struct.pack("<%dh" % len(werte), *werte)


def wav_bytes(sound: str, seconds: int | None = None, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Vollstaendige WAV-Datei als Bytes (PCM, 16 Bit, mono)."""
    daten = pcm_bytes(sound, seconds, sample_rate)
    block_align = CHANNELS * SAMPLE_WIDTH
    byte_rate = sample_rate * block_align
    kopf = b"RIFF" + struct.pack("<I", 36 + len(daten)) + b"WAVE"
    kopf += b"fmt " + struct.pack(
        "<IHHIIHH", 16, 1, CHANNELS, sample_rate, byte_rate, block_align, SAMPLE_WIDTH * 8
    )
    kopf += b"data" + struct.pack("<I", len(daten))
    return kopf + daten


def write_wav(ziel: str | Path, sound: str, seconds: int | None = None) -> Path:
    pfad = Path(ziel)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(wav_bytes(sound, seconds))
    return pfad


def peak(sound: str, seconds: int | None = 2) -> int:
    return max(abs(wert) for wert in samples(sound, seconds))
