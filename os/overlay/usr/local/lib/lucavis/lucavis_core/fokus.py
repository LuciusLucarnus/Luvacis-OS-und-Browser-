"""Fokus-Modus: Stoerungen aus, drei Laengen, Tagesstatistik. Kein GTK.

Der Modus merkt sich vor dem Einschalten, wie Benachrichtigungen, Ton,
Bildschirmschoner und Dock standen. Diese Werte liegen in
~/.local/state/lucavis/fokus.json. Beim Ausschalten werden genau diese Werte
wieder gesetzt. Bleibt eine Sitzung haengen (Absturz, Stromausfall), bietet der
naechste Start an, den alten Zustand wiederherzustellen.

Alle Systembefehle laufen ueber einen austauschbaren Runner. Tests benutzen
einen Stub und starten kein echtes xfconf und kein pactl.
"""

from __future__ import annotations

import io
import json
import math
import os
import struct
import tempfile
import wave
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Callable, Mapping

STATE_RELPATH = ".local/state/lucavis/fokus.json"
STATE_ENV = "LUCAVIS_FOKUS"
STATE_VERSION = 1
MAX_TAGE = 14
FADE_SEKUNDEN = 20

ART_KURZ = "kurz"
ART_TIEF = "tief"
ART_FREI = "frei"
LAENGEN: tuple[tuple[str, int], ...] = (
    (ART_KURZ, 25),
    (ART_TIEF, 50),
    (ART_FREI, 0),
)
LAENGEN_LABEL: dict[str, str] = {
    ART_KURZ: "Kurz, 25 Minuten",
    ART_TIEF: "Tief, 50 Minuten",
    ART_FREI: "Frei, ohne Ende",
}

# Ein Runner gibt (Rueckgabewert, Ausgabe) zurueck. So sieht der Stub in Tests
# jede Anfrage und kann sie beantworten, ohne das System zu aendern.
Runner = Callable[[list[str]], "tuple[int, str]"]

TON_BEFEHL = "pactl"
TON_SENKE = "@DEFAULT_SINK@"


@dataclass(frozen=True)
class Schritt:
    """Eine Einstellung, die der Fokus-Modus aendert."""

    key: str
    kanal: str
    pfad: str
    wert: str
    label: str
    art: str = "bool"


SCHRITTE: tuple[Schritt, ...] = (
    Schritt("benachrichtigungen", "xfce4-notifyd", "/do-not-disturb", "true",
            "Benachrichtigungen aus"),
    Schritt("bildschirmschoner", "xfce4-screensaver", "/saver/enabled", "false",
            "Bildschirmschoner aus"),
    Schritt("sperre", "xfce4-screensaver", "/lock/enabled", "false",
            "Sperre beim Leerlauf aus"),
    Schritt("dock", "xfce4-panel", "/panels/panel-1/autohide-behavior", "2",
            "Dock blendet sich aus", art="int"),
)

SCHRITT_KEYS: tuple[str, ...] = tuple(s.key for s in SCHRITTE) + ("ton",)
SCHRITT_LABEL: dict[str, str] = {s.key: s.label for s in SCHRITTE}
SCHRITT_LABEL["ton"] = "Ton stumm"


@dataclass(frozen=True)
class Tag:
    """Ein Tag in der Fokus-Statistik."""

    datum: str
    minuten: int = 0
    sitzungen: int = 0
    laengste: int = 0

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> "Tag | None":
        if not isinstance(data, dict):
            return None
        datum = data.get("datum")
        if not isinstance(datum, str) or not datum:
            return None
        return cls(
            datum=datum,
            minuten=_zahl(data.get("minuten"), 0, 0, 24 * 60 * 30),
            sitzungen=_zahl(data.get("sitzungen"), 0, 0, 10_000),
            laengste=_zahl(data.get("laengste"), 0, 0, 24 * 60 * 30),
        )


@dataclass(frozen=True)
class Zustand:
    """Was in fokus.json steht."""

    version: int = STATE_VERSION
    laenge: str = ART_KURZ
    start: float | None = None
    ende: float | None = None
    dauer: int = 0
    vorher: dict[str, str] = field(default_factory=dict)
    fehlend: tuple[str, ...] = ()
    tage: tuple[Tag, ...] = ()
    letzter_grund: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "laenge": self.laenge,
            "start": self.start,
            "ende": self.ende,
            "dauer": self.dauer,
            "vorher": dict(self.vorher),
            "fehlend": list(self.fehlend),
            "tage": [tag.to_dict() for tag in self.tage],
            "letzter_grund": self.letzter_grund,
        }

    def with_(self, **changes: object) -> "Zustand":
        return replace(self, **changes)

    @classmethod
    def from_dict(cls, data: object) -> "Zustand":
        if not isinstance(data, dict):
            return cls()
        laenge = data.get("laenge")
        if laenge not in LAENGEN_LABEL:
            laenge = ART_KURZ
        vorher: dict[str, str] = {}
        roh = data.get("vorher")
        if isinstance(roh, dict):
            for key, wert in roh.items():
                if key in SCHRITT_KEYS and isinstance(wert, str):
                    vorher[key] = wert
        fehlend: list[str] = []
        roh_fehlt = data.get("fehlend")
        if isinstance(roh_fehlt, (list, tuple)):
            fehlend = [str(x) for x in roh_fehlt if isinstance(x, str)]
        tage: list[Tag] = []
        roh_tage = data.get("tage")
        if isinstance(roh_tage, (list, tuple)):
            for eintrag in roh_tage:
                tag = Tag.from_dict(eintrag)
                if tag is not None:
                    tage.append(tag)
        grund = data.get("letzter_grund")
        return cls(
            version=STATE_VERSION,
            laenge=laenge,
            start=_zeit(data.get("start")),
            ende=_zeit(data.get("ende")),
            dauer=_zahl(data.get("dauer"), 0, 0, 24 * 60 * 30),
            vorher=vorher,
            fehlend=tuple(fehlend),
            tage=tuple(sorted(tage, key=lambda t: t.datum)[-MAX_TAGE:]),
            letzter_grund=grund if isinstance(grund, str) else "",
        )


def _zeit(raw: object) -> float | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        wert = float(raw)
        if math.isfinite(wert) and wert > 0:
            return wert
    return None


def _zahl(raw: object, fallback: int, klein: int, gross: int) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    wert = int(raw)
    return max(klein, min(gross, wert))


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
    fd, tmp = tempfile.mkstemp(prefix=".fokus-", suffix=".json", dir=str(ziel.parent))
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


def _tag(zeit: float) -> str:
    return datetime.fromtimestamp(zeit).date().isoformat()


def laenge_zu_dauer(laenge: object) -> tuple[str, int]:
    """Unbekannte Laenge gibt die kuerzeste Sitzung."""
    if isinstance(laenge, str):
        for key, minuten in LAENGEN:
            if key == laenge.strip().lower():
                return key, minuten
    return ART_KURZ, 25


def profil_erlaubt(profil: str) -> tuple[bool, str]:
    """Der Fokus-Schalter ist im Arbeitsplatz erlaubt, im Feierabend gesperrt."""
    if profil == "arbeit":
        return True, "Arbeitsplatz: Fokus ist erlaubt."
    return (
        False,
        "Im Feierabend ist der Fokus-Schalter gesperrt. Wechsle zum Arbeitsplatz.",
    )


def _xfconf_lesen(run: Runner, kanal: str, pfad: str) -> tuple[str | None, str]:
    code, ausgabe = run(["xfconf-query", "-c", kanal, "-p", pfad])
    text = (ausgabe or "").strip()
    if code != 0 or not text:
        return None, f"{kanal}{pfad} ist nicht lesbar"
    return text, ""


def _xfconf_setzen(run: Runner, kanal: str, pfad: str, wert: str) -> tuple[bool, str]:
    code, ausgabe = run(["xfconf-query", "-c", kanal, "-p", pfad, "-s", wert])
    if code != 0:
        return False, f"{kanal}{pfad} liess sich nicht setzen: {(ausgabe or '').strip()}"
    return True, ""


def _ton_lesen(run: Runner) -> tuple[str | None, str]:
    code, ausgabe = run([TON_BEFEHL, "get-sink-mute", TON_SENKE])
    text = (ausgabe or "").strip().lower()
    if code != 0 or not text:
        return None, "pactl get-sink-mute ist nicht lesbar"
    return ("1" if "yes" in text else "0"), ""


def _ton_setzen(run: Runner, wert: str) -> tuple[bool, str]:
    zahl = "1" if wert.strip() in ("1", "true", "yes", "an") else "0"
    code, ausgabe = run([TON_BEFEHL, "set-sink-mute", TON_SENKE, zahl])
    if code != 0:
        return False, f"Ton liess sich nicht setzen: {(ausgabe or '').strip()}"
    return True, ""


def vorher_lesen(run: Runner) -> tuple[dict[str, str], tuple[str, ...]]:
    """Liest alle vier Einstellungen und die Tonlage. Unlesbares wird notiert."""
    werte: dict[str, str] = {}
    fehlend: list[str] = []
    for schritt in SCHRITTE:
        wert, problem = _xfconf_lesen(run, schritt.kanal, schritt.pfad)
        if wert is None:
            fehlend.append(schritt.key)
            continue
        werte[schritt.key] = wert
    ton, problem = _ton_lesen(run)
    if ton is None:
        fehlend.append("ton")
    else:
        werte["ton"] = ton
    return werte, tuple(fehlend)


def anwenden(run: Runner) -> list[str]:
    """Setzt die Fokus-Werte. Gibt ein kurzes Protokoll zurueck."""
    protokoll: list[str] = []
    for schritt in SCHRITTE:
        ok, problem = _xfconf_setzen(run, schritt.kanal, schritt.pfad, schritt.wert)
        protokoll.append(f"{schritt.label}: {'ok' if ok else problem}")
    ok, problem = _ton_setzen(run, "1")
    protokoll.append(f"Ton stumm: {'ok' if ok else problem}")
    return protokoll


def zuruecksetzen(run: Runner, vorher: Mapping[str, str]) -> list[str]:
    """Setzt genau die gespeicherten Werte. Fehlende Schritte bleiben unberuehrt."""
    protokoll: list[str] = []
    for schritt in SCHRITTE:
        wert = vorher.get(schritt.key)
        if wert is None:
            protokoll.append(f"{schritt.label}: kein alter Wert, unberuehrt")
            continue
        ok, problem = _xfconf_setzen(run, schritt.kanal, schritt.pfad, wert)
        protokoll.append(f"{schritt.label}: {'ok' if ok else problem}")
    ton = vorher.get("ton")
    if ton is None:
        protokoll.append("Ton: kein alter Wert, unberuehrt")
    else:
        ok, problem = _ton_setzen(run, ton)
        protokoll.append(f"Ton: {'ok' if ok else problem}")
    return protokoll


def laeuft(z: Zustand, jetzt: float | None = None) -> bool:
    return z.start is not None and bool(z.vorher or z.fehlend)


def angelaufen(z: Zustand, jetzt: float) -> bool:
    """Eine Sitzung mit Ende ist abgelaufen, wenn die Zeit vorbei ist."""
    if z.start is None or z.ende is None:
        return False
    return jetzt >= z.ende


def rest_sekunden(z: Zustand, jetzt: float) -> int | None:
    if z.start is None:
        return None
    if z.ende is None:
        return None
    return max(0, int(round(z.ende - jetzt)))


def start(
    z: Zustand,
    laenge: object,
    run: Runner,
    jetzt: float,
) -> tuple[Zustand, list[str]]:
    """Schnappschuss sichern, dann die Stoerungen abschalten."""
    key, minuten = laenge_zu_dauer(laenge)
    werte, fehlend = vorher_lesen(run)
    ende = jetzt + minuten * 60 if minuten else None
    neu = z.with_(
        laenge=key,
        start=jetzt,
        ende=ende,
        dauer=minuten,
        vorher=werte,
        fehlend=fehlend,
        letzter_grund="laeuft",
    )
    protokoll = [f"Sitzung: {LAENGEN_LABEL[key]}"]
    if fehlend:
        protokoll.append(
            "Nicht lesbar, wird nicht zurueckgesetzt: " + ", ".join(fehlend)
        )
    protokoll.extend(anwenden(run))
    return neu, protokoll


def _statistik_mit(z: Zustand, minuten: int, jetzt: float) -> tuple[Tag, ...]:
    datum = _tag(jetzt)
    alt = {tag.datum: tag for tag in z.tage}
    eintrag = alt.get(datum, Tag(datum=datum))
    eintrag = Tag(
        datum=datum,
        minuten=eintrag.minuten + minuten,
        sitzungen=eintrag.sitzungen + 1,
        laengste=max(eintrag.laengste, minuten),
    )
    alt[datum] = eintrag
    return tuple(sorted(alt.values(), key=lambda t: t.datum)[-MAX_TAGE:])


def stop(
    z: Zustand,
    run: Runner,
    jetzt: float,
    grund: str = "manuell",
) -> tuple[Zustand, list[str]]:
    """Sitzung beenden: alte Werte zurueck, Statistik fortschreiben."""
    if z.start is None:
        return z.with_(letzter_grund="keine Sitzung"), ["Es laeuft keine Sitzung."]
    minuten = max(0, int(round((jetzt - z.start) / 60)))
    if z.dauer:
        minuten = min(minuten, z.dauer)
    if minuten < 1:
        minuten = 1
    protokoll = ["Alte Werte zurueck:"]
    protokoll.extend(zuruecksetzen(run, z.vorher))
    neu = z.with_(
        start=None,
        ende=None,
        dauer=0,
        vorher={},
        fehlend=(),
        tage=_statistik_mit(z, minuten, jetzt),
        letzter_grund=grund,
    )
    protokoll.append(f"Statistik: +{minuten} Minuten, Grund {grund}.")
    return neu, protokoll


def ablauf(
    z: Zustand, run: Runner, jetzt: float
) -> tuple[Zustand, bool, list[str]]:
    """Beendet eine abgelaufene Sitzung. fertig sagt dem Fenster: Ton spielen."""
    if not angelaufen(z, jetzt):
        return z, False, []
    neu, protokoll = stop(z, run, jetzt, grund="ablauf")
    return neu.with_(letzter_grund="abgelaufen"), True, protokoll


def angebot(z: Zustand) -> str:
    """Text fuer den Start, wenn eine Sitzung haengen geblieben ist."""
    if not laeuft(z):
        return ""
    return (
        "Eine Fokus-Sitzung ist noch gespeichert. Ihre Einstellungen sind noch "
        "abgeschaltet. Jetzt wiederherstellen?"
    )


def wiederherstellen(z: Zustand, run: Runner, jetzt: float) -> tuple[Zustand, list[str]]:
    """Stellt einen alten Zustand her, ohne eine neue Sitzung zu zaehlen."""
    if not laeuft(z):
        return z, ["Nichts wiederherzustellen."]
    protokoll = ["Wiederherstellen nach einem Abbruch:"]
    protokoll.extend(zuruecksetzen(run, z.vorher))
    neu = z.with_(
        start=None,
        ende=None,
        dauer=0,
        vorher={},
        fehlend=(),
        letzter_grund="wiederhergestellt",
    )
    return neu, protokoll


def statistik(z: Zustand, tage: int = MAX_TAGE) -> tuple[Tag, ...]:
    anzahl = max(1, min(int(tage), MAX_TAGE))
    return tuple(z.tage[-anzahl:])


def statistik_text(z: Zustand, tage: int = MAX_TAGE) -> list[str]:
    zeilen = statistik(z, tage)
    if not zeilen:
        return ["Noch keine Fokus-Sitzung."]
    ergebnis = [
        "Tag         Minuten  Sitzungen  laengste",
        "----------  -------  ---------  --------",
    ]
    for tag in zeilen:
        ergebnis.append(
            f"{tag.datum}  {tag.minuten:7d}  {tag.sitzungen:9d}  {tag.laengste:8d}"
        )
    gesamt = sum(t.minuten for t in zeilen)
    ergebnis.append(f"Zusammen: {gesamt} Minuten an {len(zeilen)} Tagen.")
    return ergebnis


def statistik_json(z: Zustand, tage: int = MAX_TAGE) -> str:
    daten = [tag.to_dict() for tag in statistik(z, tage)]
    return json.dumps({"tage": daten}, ensure_ascii=False, indent=2)


def kurz_stand(z: Zustand, jetzt: float) -> str:
    if z.start is None:
        return "Fokus: aus."
    rest = rest_sekunden(z, jetzt)
    if rest is None:
        minuten = max(1, int(round((jetzt - z.start) / 60)))
        return f"Fokus: frei, seit {minuten} Minuten."
    minuten = max(0, (rest + 59) // 60)
    return f"Fokus: {LAENGEN_LABEL.get(z.laenge, z.laenge)}, noch {minuten} Minuten."


TON_RATE = 22050


def ton_bytes(dauer: float = 0.7) -> bytes:
    """Ein kurzer Zweiklang als WAV, im Programm erzeugt. Kein Netz, keine Datei."""
    rate = TON_RATE
    anzahl = max(1, int(dauer * rate))
    daten = bytearray()
    for i in range(anzahl):
        t = i / rate
        einblenden = min(1.0, i / (0.02 * rate))
        ausblenden = min(1.0, (anzahl - i) / (0.15 * rate))
        huell = einblenden * ausblenden
        wert = (
            0.45 * math.sin(2 * math.pi * 660.0 * t)
            + 0.35 * math.sin(2 * math.pi * 880.0 * t)
        ) * huell
        daten += struct.pack("<h", int(max(-1.0, min(1.0, wert)) * 30000))
    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as datei:
        datei.setnchannels(1)
        datei.setsampwidth(2)
        datei.setframerate(rate)
        datei.writeframes(bytes(daten))
    return puffer.getvalue()


def ton_schreiben(ziel: str | Path) -> Path:
    pfad = Path(ziel)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(ton_bytes())
    return pfad


def ton_befehl(pfad: str | Path, player: str | None = None) -> list[str] | None:
    """Befehl zum Abspielen. None heisst: kein Abspielprogramm bekannt."""
    for kandidat in (player, "paplay", "aplay"):
        if not kandidat:
            continue
        if kandidat == "paplay":
            return ["paplay", str(pfad)]
        if kandidat == "aplay":
            return ["aplay", "-q", str(pfad)]
        return [kandidat, str(pfad)]
    return None
