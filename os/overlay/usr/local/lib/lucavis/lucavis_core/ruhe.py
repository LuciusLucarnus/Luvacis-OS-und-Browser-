"""Ruhe-Ecke: Timer, Umgebungsklaenge, Fokus-Modus. Kein GTK, kein Netzwerk.

Alle Entscheidungen stehen hier und sind ohne Bildschirm testbar. Das Fenster
liegt in lucavis_ui.ruhe und ruft nur diese Funktionen auf.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Mapping

from . import effects

PRESET_MINUTES: tuple[int, ...] = (5, 15, 25, 50)
DEFAULT_MINUTES = 25
MINUTES_MIN = 1
MINUTES_MAX = 180

SOUNDS: tuple[tuple[str, str], ...] = (
    ("regen", "Regen"),
    ("nacht", "Nacht"),
    ("feuer", "Feuer"),
)
SOUND_KEYS: tuple[str, ...] = tuple(key for key, _ in SOUNDS)
DEFAULT_SOUND = "regen"

TITEL_MAX = 80

VOLUME_MIN = 0
VOLUME_MAX = 100
VOLUME_STEP = 5
DEFAULT_VOLUME = 40

FADE_SECONDS = 4.0
FADE_MIN_OPACITY = 0.15
FADE_STEPS = 24

STATE_RELPATH = ".config/lucavis/ruhe.json"
STATE_ENV = "LUCAVIS_RUHE_STATE"
STATE_VERSION = 1

PLAYERS: tuple[str, ...] = ("paplay", "aplay")


@dataclass(frozen=True)
class Zustand:
    """Alles, was die Ruhe-Ecke ueber einen Neustart hinweg behaelt."""

    version: int = STATE_VERSION
    titel: str = ""
    minutes: int = DEFAULT_MINUTES
    sound: str = DEFAULT_SOUND
    volume: int = DEFAULT_VOLUME
    sound_on: bool = False
    focus_on: bool = False
    focus_restore: bool = False
    focus_by_timer: bool = False
    timer_ends_at: float | None = None
    finished: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def with_(self, **changes: object) -> "Zustand":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()

        def zahl(key: str, default: float) -> float:
            wert = data.get(key)
            if isinstance(wert, (int, float)) and not isinstance(wert, bool):
                return float(wert)
            return default

        def flag(key: str, default: bool = False) -> bool:
            wert = data.get(key)
            return wert if isinstance(wert, bool) else default

        ende = data.get("timer_ends_at")
        ends = float(ende) if isinstance(ende, (int, float)) and not isinstance(ende, bool) else None

        return cls(
            titel=normalize_titel(data.get("titel")),
            minutes=normalize_minutes(data.get("minutes")),
            sound=normalize_sound(data.get("sound")),
            volume=clamp_volume(data.get("volume")),
            sound_on=flag("sound_on"),
            focus_on=flag("focus_on"),
            focus_restore=flag("focus_restore"),
            focus_by_timer=flag("focus_by_timer"),
            timer_ends_at=ends,
            finished=flag("finished"),
        )


def normalize_titel(raw: object) -> str:
    """Aufgaben-Titel fuer die Ruhe-Ecke. Leer heisst: kein Titel."""
    if not isinstance(raw, str):
        return ""
    text = " ".join(raw.split())
    text = "".join(zeichen for zeichen in text if zeichen.isprintable())
    return text[:TITEL_MAX].strip()


def set_titel(z: Zustand, raw: object) -> tuple[Zustand, str]:
    wert = normalize_titel(raw)
    if not wert:
        return z.with_(titel=""), "Ohne Titel gestartet."
    return z.with_(titel=wert), f"Aufgabe: {wert}"


def normalize_minutes(raw: object, fallback: int = DEFAULT_MINUTES) -> int:
    if isinstance(raw, bool):
        return fallback
    if isinstance(raw, int):
        wert = raw
    elif isinstance(raw, float):
        wert = int(round(raw))
    elif isinstance(raw, str):
        text = raw.strip().lower().replace("min", "").strip()
        if not text.isdigit():
            return fallback
        wert = int(text)
    else:
        return fallback
    if wert < MINUTES_MIN or wert > MINUTES_MAX:
        return fallback
    return wert


def normalize_sound(raw: object, fallback: str = DEFAULT_SOUND) -> str:
    if isinstance(raw, str) and raw.strip().lower() in SOUND_KEYS:
        return raw.strip().lower()
    return fallback


def clamp_volume(raw: object, fallback: int = DEFAULT_VOLUME) -> int:
    """Lautstaerke in Prozent, gerundet auf VOLUME_STEP und hart begrenzt."""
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
    wert = (wert + VOLUME_STEP // 2) // VOLUME_STEP * VOLUME_STEP
    return max(VOLUME_MIN, min(VOLUME_MAX, wert))


def sound_label(key: str) -> str:
    for schluessel, label in SOUNDS:
        if schluessel == key:
            return label
    return SOUNDS[0][1]


def minutes_label(minutes: int) -> str:
    return f"{minutes} Minuten" if minutes != 1 else "1 Minute"


# ---- Schalter ---------------------------------------------------------


def set_minutes(z: Zustand, raw: object) -> tuple[Zustand, str]:
    wert = normalize_minutes(raw)
    if wert == z.minutes:
        return z, f"{minutes_label(wert)} ist schon gewaehlt."
    return z.with_(minutes=wert), f"Timer: {minutes_label(wert)}."


def set_volume(z: Zustand, raw: object) -> tuple[Zustand, str]:
    wert = clamp_volume(raw, fallback=z.volume)
    if wert == z.volume:
        return z, f"Lautstaerke bleibt {wert} Prozent."
    if wert == VOLUME_MIN:
        return z.with_(volume=wert, sound_on=False), "Lautstaerke 0: Klang ist aus."
    return z.with_(volume=wert), f"Lautstaerke {wert} Prozent."


def set_sound(z: Zustand, raw: object) -> tuple[Zustand, str]:
    wert = normalize_sound(raw, fallback=z.sound)
    if wert == z.sound:
        return z, f"{sound_label(wert)} ist schon gewaehlt."
    return z.with_(sound=wert), f"Klang: {sound_label(wert)}."


def toggle_sound(z: Zustand) -> tuple[Zustand, str]:
    if z.sound_on:
        return z.with_(sound_on=False), "Klang ist aus."
    if z.volume == VOLUME_MIN:
        return z.with_(sound_on=False), "Klang bleibt aus: Lautstaerke ist 0."
    return z.with_(sound_on=True), f"Klang ist an: {sound_label(z.sound)}."


# ---- Fokus-Modus ------------------------------------------------------


def set_focus(z: Zustand, raw: object) -> tuple[Zustand, str]:
    """Schalter von Hand. Danach stellt der Timer den Wert nicht mehr zurueck."""
    if isinstance(raw, bool):
        wert = raw
    elif isinstance(raw, str) and raw.strip().lower() in ("an", "ein", "true", "ja", "1", "on"):
        wert = True
    elif isinstance(raw, str) and raw.strip().lower() in ("aus", "false", "nein", "0", "off"):
        wert = False
    else:
        return z, "Der Fokus-Schalter ist unklar. Nichts geaendert."
    if wert == z.focus_on and not z.focus_by_timer:
        return z, "Fokus ist schon so eingestellt."
    meldung = "Nicht stoeren ist an: keine Benachrichtigungen." if wert else "Nicht stoeren ist aus."
    return z.with_(focus_on=wert, focus_by_timer=False), meldung


def focus_effect(z: Zustand) -> effects.Effect:
    return effects.Effect(effects.NOTIFYD, "/do-not-disturb", "true" if z.focus_on else "false")


# ---- Timer ------------------------------------------------------------


def start_timer(z: Zustand, now: float, minutes: object = None) -> tuple[Zustand, str]:
    dauer = z.minutes if minutes is None else normalize_minutes(minutes)
    ende = now + dauer * 60
    neu = z.with_(
        minutes=dauer,
        timer_ends_at=ende,
        finished=False,
        focus_restore=z.focus_on if not z.focus_by_timer else z.focus_restore,
        focus_on=True,
        focus_by_timer=True,
    )
    return neu, f"Timer laeuft: {minutes_label(dauer)}. Nicht stoeren ist an."


def stop_timer(z: Zustand, now: float = 0.0) -> tuple[Zustand, str]:
    if z.timer_ends_at is None and not z.finished:
        return z, "Es laeuft kein Timer."
    neu = restore_focus(z.with_(timer_ends_at=None, finished=False))
    return neu, "Timer gestoppt. Nicht stoeren ist wieder wie vorher."


def remaining_seconds(z: Zustand, now: float) -> int:
    if z.timer_ends_at is None:
        return 0
    rest = int(round(z.timer_ends_at - now))
    return max(0, rest)


def timer_running(z: Zustand, now: float) -> bool:
    return z.timer_ends_at is not None and remaining_seconds(z, now) > 0


def format_remaining(seconds: int) -> str:
    sekunden = max(0, int(seconds))
    return f"{sekunden // 60:02d}:{sekunden % 60:02d}"


def restore_focus(z: Zustand) -> Zustand:
    """Nicht stoeren nur zurueckstellen, wenn unser Timer es eingeschaltet hat."""
    if not z.focus_by_timer:
        return z
    return z.with_(focus_on=z.focus_restore, focus_by_timer=False, focus_restore=False)


def tick(z: Zustand, now: float) -> tuple[Zustand, str]:
    """Einmal pro Sekunde aufrufen. Gibt bei Ablauf 'Zeit ist um.' zurueck."""
    if z.timer_ends_at is None or now < z.timer_ends_at:
        return z, ""
    neu = restore_focus(
        z.with_(timer_ends_at=None, finished=True, sound_on=False)
    )
    return neu, "Zeit ist um. Nicht stoeren ist wieder wie vorher."


def resume_after_restart(z: Zustand, now: float) -> tuple[Zustand, str]:
    """Nach dem Start: laufenden Timer weiterlaufen lassen, abgelaufenen beenden."""
    if z.timer_ends_at is None:
        if z.finished:
            return z.with_(finished=False), "Der letzte Timer ist abgelaufen."
        return z, ""
    if now < z.timer_ends_at:
        rest = remaining_seconds(z, now)
        return z, f"Timer laeuft weiter: {format_remaining(rest)}."
    return tick(z, now)


def fade_schedule(seconds: float = FADE_SECONDS, steps: int = FADE_STEPS) -> list[float]:
    """Weiches Ausblenden: Deckkraft von 1,0 bis FADE_MIN_OPACITY."""
    anzahl = max(1, int(steps))
    schritte: list[float] = []
    for i in range(anzahl + 1):
        anteil = i / anzahl
        wert = 1.0 - (1.0 - FADE_MIN_OPACITY) * anteil
        schritte.append(round(wert, 4))
    return schritte


def fade_interval_ms(seconds: float = FADE_SECONDS, steps: int = FADE_STEPS) -> int:
    return max(10, int(round(seconds * 1000 / max(1, int(steps)))))


# ---- Klang -----------------------------------------------------------


def volume_to_paplay(volume: object) -> int:
    """paplay nimmt 0 bis 65536, nicht Prozent."""
    prozent = clamp_volume(volume)
    return int(round(prozent / VOLUME_MAX * 65536)) if prozent else 0


def player_for(available: list[str]) -> str | None:
    for kandidat in PLAYERS:
        if kandidat in available:
            return kandidat
    return None


def player_command(player: str, pfad: str | Path, volume: object) -> list[str]:
    if player == "paplay":
        return ["paplay", f"--volume={volume_to_paplay(volume)}", str(pfad)]
    if player == "aplay":
        # aplay kann die Lautstaerke nicht regeln. mixer im System regelt sie.
        return ["aplay", "-q", str(pfad)]
    return [player, str(pfad)]


# ---- Speichern -------------------------------------------------------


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
    fd, tmp = tempfile.mkstemp(prefix=".ruhe-", suffix=".json", dir=str(ziel.parent))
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


def summary(z: Zustand, now: float | None = None) -> list[str]:
    jetzt = time.time() if now is None else now
    zeilen = []
    if z.titel:
        zeilen.append(f"Aufgabe: {z.titel}")
    zeilen += [
        f"Timer: {minutes_label(z.minutes)}",
        f"Restzeit: {format_remaining(remaining_seconds(z, jetzt))}"
        if z.timer_ends_at
        else "Restzeit: kein Timer",
        f"Klang: {sound_label(z.sound)}, {'an' if z.sound_on else 'aus'}, {z.volume} Prozent",
        f"Nicht stoeren: {'an' if z.focus_on else 'aus'}",
        "Netzwerk: nicht noetig",
    ]
    return zeilen
