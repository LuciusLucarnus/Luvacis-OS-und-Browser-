"""Tagesplan: drei Prioritaeten und eine freie Liste, je Tag getrennt.

Alles liegt lokal in ~/.local/state/lucavis/tagesplan.json. Kein Netzwerk,
kein Konto. Kein GTK: das Fenster liegt in lucavis_ui.tagesplan.
"""

from __future__ import annotations

import datetime as _datum
import json
import os
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping

PRIORITAETEN = 3
MAX_TEXT = 200
MAX_LISTE = 50
STATE_RELPATH = ".local/state/lucavis/tagesplan.json"
STATE_ENV = "LUCAVIS_TAGESPLAN"
STATE_VERSION = 1
JETZT_MINUTEN = 25
ARTEN: tuple[str, ...] = ("prioritaet", "liste")


@dataclass(frozen=True)
class Aufgabe:
    text: str = ""
    erledigt: bool = False

    def to_dict(self) -> dict[str, object]:
        return {"text": self.text, "erledigt": self.erledigt}

    @classmethod
    def from_dict(cls, data: object) -> "Aufgabe":
        if not isinstance(data, dict):
            return cls()
        text = sauber(data.get("text"))
        erledigt = data.get("erledigt")
        return cls(text=text, erledigt=erledigt if isinstance(erledigt, bool) else False)

    def leer(self) -> bool:
        return not self.text


@dataclass(frozen=True)
class Tag:
    datum: str
    prioritaeten: tuple[Aufgabe, ...] = ()
    liste: tuple[Aufgabe, ...] = ()
    start_gesehen: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "datum": self.datum,
            "prioritaeten": [eintrag.to_dict() for eintrag in self.prioritaeten],
            "liste": [eintrag.to_dict() for eintrag in self.liste],
            "start_gesehen": self.start_gesehen,
        }

    @classmethod
    def from_dict(cls, data: object) -> "Tag | None":
        if not isinstance(data, dict):
            return None
        datum = data.get("datum")
        if not isinstance(datum, str) or not gueltiges_datum(datum):
            return None
        roh_prio = data.get("prioritaeten")
        roh_liste = data.get("liste")
        prio = [Aufgabe.from_dict(eintrag) for eintrag in roh_prio] if isinstance(roh_prio, list) else []
        liste = [Aufgabe.from_dict(eintrag) for eintrag in roh_liste] if isinstance(roh_liste, list) else []
        gesehen = data.get("start_gesehen")
        return cls(
            datum=datum,
            prioritaeten=mit_drei(prio),
            liste=tuple(eintrag for eintrag in liste if not eintrag.leer())[:MAX_LISTE],
            start_gesehen=gesehen if isinstance(gesehen, bool) else False,
        )


@dataclass(frozen=True)
class Plan:
    version: int = STATE_VERSION
    tage: tuple[Tag, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {"version": self.version, "tage": [tag.to_dict() for tag in self.tage]}

    @classmethod
    def from_dict(cls, data: object) -> "Plan":
        if not isinstance(data, dict):
            return cls()
        roh = data.get("tage")
        if not isinstance(roh, list):
            return cls()
        gesehen: dict[str, Tag] = {}
        for eintrag in roh:
            tag = Tag.from_dict(eintrag)
            if tag is not None and tag.datum not in gesehen:
                gesehen[tag.datum] = tag
        return cls(tage=tuple(gesehen[d] for d in sorted(gesehen)))


def sauber(raw: object) -> str:
    """Text putzen: Leerraum zusammenfassen, Steuerzeichen weg, begrenzen."""
    if raw is None:
        return ""
    text = " ".join(str(raw).split())
    text = "".join(zeichen for zeichen in text if zeichen.isprintable())
    return text[:MAX_TEXT].strip()


def mit_drei(aufgaben: list[Aufgabe]) -> tuple[Aufgabe, ...]:
    """Immer genau drei Plaetze, leere mit leerem Text."""
    liste = list(aufgaben[:PRIORITAETEN])
    while len(liste) < PRIORITAETEN:
        liste.append(Aufgabe())
    return tuple(liste)


def gueltiges_datum(datum: str) -> bool:
    try:
        _datum.date.fromisoformat(datum)
    except (TypeError, ValueError):
        return False
    return True


def heute(now: float | None = None) -> str:
    """Heutiges Datum als JJJJ-MM-TT.

    ``now`` ist Sekunden seit 1970 (time.time()), wie in den anderen Apps.
    """
    if now is None:
        return _datum.date.today().isoformat()
    return _datum.datetime.fromtimestamp(now).date().isoformat()


def datum_plus(datum: str, tage: int = 1) -> str:
    if not gueltiges_datum(datum):
        return datum
    return (_datum.date.fromisoformat(datum) + _datum.timedelta(days=int(tage))).isoformat()


def datum_text(datum: str) -> str:
    if not gueltiges_datum(datum):
        return datum
    tag = _datum.date.fromisoformat(datum)
    return tag.strftime("%d.%m.%Y")


def tag_holen(plan: Plan, datum: str) -> Tag:
    for tag in plan.tage:
        if tag.datum == datum:
            return tag
    return Tag(datum=datum, prioritaeten=mit_drei([]))


def tag_setzen(plan: Plan, neuer: Tag) -> Plan:
    tage = [tag for tag in plan.tage if tag.datum != neuer.datum]
    tage.append(neuer)
    return replace(plan, tage=tuple(sorted(tage, key=lambda t: t.datum)))


def _mit(plan: Plan, datum: str, **felder: object) -> Plan:
    tag = replace(tag_holen(plan, datum), **felder)
    return tag_setzen(plan, tag)


def prioritaeten(tag: Tag) -> tuple[Aufgabe, ...]:
    return mit_drei(list(tag.prioritaeten))


# ---- Aenderungen, die immer (Plan, Meldung) zurueckgeben ----------------


def prioritaet_setzen(
    plan: Plan, datum: str, nummer: int, text: object
) -> tuple[Plan, str]:
    if not 0 <= int(nummer) < PRIORITAETEN:
        return plan, f"Prioritaet {int(nummer) + 1} gibt es nicht."
    wert = sauber(text)
    if not wert:
        return plan, "Leerer Text: nichts geaendert."
    tag = tag_holen(plan, datum)
    prio = list(prioritaeten(tag))
    alt = prio[nummer]
    if alt.text == wert and not alt.erledigt:
        return plan, f"Prioritaet {nummer + 1} heisst schon so."
    prio[nummer] = Aufgabe(text=wert, erledigt=False)
    return _mit(plan, datum, prioritaeten=tuple(prio)), f"Prioritaet {nummer + 1}: {wert}"


def prioritaet_abhaken(
    plan: Plan, datum: str, nummer: int, wert: bool | None = None
) -> tuple[Plan, str]:
    if not 0 <= int(nummer) < PRIORITAETEN:
        return plan, f"Prioritaet {int(nummer) + 1} gibt es nicht."
    tag = tag_holen(plan, datum)
    prio = list(prioritaeten(tag))
    if prio[nummer].leer():
        return plan, f"Prioritaet {nummer + 1} ist leer."
    neu = (not prio[nummer].erledigt) if wert is None else bool(wert)
    prio[nummer] = replace(prio[nummer], erledigt=neu)
    stand = "erledigt" if neu else "offen"
    return _mit(plan, datum, prioritaeten=tuple(prio)), f"Prioritaet {nummer + 1} ist {stand}."


def aufgabe_hinzufuegen(plan: Plan, datum: str, text: object) -> tuple[Plan, str]:
    wert = sauber(text)
    if not wert:
        return plan, "Leerer Text: nichts hinzugefuegt."
    tag = tag_holen(plan, datum)
    if len(tag.liste) >= MAX_LISTE:
        return plan, f"Die Liste ist voll ({MAX_LISTE} Aufgaben)."
    neu = tag.liste + (Aufgabe(text=wert),)
    return _mit(plan, datum, liste=neu), f"Dazugekommen: {wert}"


def aufgabe_abhaken(
    plan: Plan, datum: str, index: int, wert: bool | None = None
) -> tuple[Plan, str]:
    tag = tag_holen(plan, datum)
    if not 0 <= int(index) < len(tag.liste):
        return plan, "Diese Aufgabe gibt es nicht."
    aufgabe = tag.liste[index]
    neu = (not aufgabe.erledigt) if wert is None else bool(wert)
    liste = list(tag.liste)
    liste[index] = replace(aufgabe, erledigt=neu)
    stand = "erledigt" if neu else "offen"
    return _mit(plan, datum, liste=tuple(liste)), f"{aufgabe.text} ist {stand}."


def aufgabe_aendern(plan: Plan, datum: str, index: int, text: object) -> tuple[Plan, str]:
    """Text einer Aufgabe aus der freien Liste ersetzen, Platz bleibt."""
    wert = sauber(text)
    tag = tag_holen(plan, datum)
    if not 0 <= int(index) < len(tag.liste):
        return plan, "Diese Aufgabe gibt es nicht."
    if not wert:
        return plan, "Leerer Text: nichts geaendert."
    liste = list(tag.liste)
    liste[index] = Aufgabe(text=wert)
    return _mit(plan, datum, liste=tuple(liste)), f"Geaendert: {wert}"


def loeschen(plan: Plan, datum: str, art: str, index: int) -> tuple[Plan, str]:
    tag = tag_holen(plan, datum)
    if art == "prioritaet":
        if not 0 <= int(index) < PRIORITAETEN:
            return plan, "Diese Prioritaet gibt es nicht."
        prio = list(prioritaeten(tag))
        if prio[index].leer():
            return plan, "Die Prioritaet ist schon leer."
        prio[index] = Aufgabe()
        return _mit(plan, datum, prioritaeten=tuple(prio)), "Prioritaet geleert."
    if art == "liste":
        if not 0 <= int(index) < len(tag.liste):
            return plan, "Diese Aufgabe gibt es nicht."
        liste = list(tag.liste)
        entfernt = liste.pop(index)
        return _mit(plan, datum, liste=tuple(liste)), f"Geloescht: {entfernt.text}"
    return plan, f"Unbekannte Art: {art}"


def verschieben(
    plan: Plan, datum: str, art: str, index: int, ziel: str | None = None
) -> tuple[Plan, str]:
    """Aufgabe auf einen anderen Tag schieben (Vorgabe: morgen)."""
    ziel = ziel or datum_plus(datum, 1)
    if ziel == datum:
        return plan, "Quelle und Ziel sind derselbe Tag."
    tag = tag_holen(plan, datum)
    if art == "prioritaet":
        if not 0 <= int(index) < PRIORITAETEN:
            return plan, "Diese Prioritaet gibt es nicht."
        prio = list(prioritaeten(tag))
        aufgabe = prio[index]
        if aufgabe.leer():
            return plan, "Die Prioritaet ist leer."
        prio[index] = Aufgabe()
        neu = _mit(plan, datum, prioritaeten=tuple(prio))
    elif art == "liste":
        if not 0 <= int(index) < len(tag.liste):
            return plan, "Diese Aufgabe gibt es nicht."
        liste = list(tag.liste)
        aufgabe = liste.pop(index)
        neu = _mit(plan, datum, liste=tuple(liste))
    else:
        return plan, f"Unbekannte Art: {art}"
    ziel_tag = tag_holen(neu, ziel)
    if len(ziel_tag.liste) >= MAX_LISTE:
        return plan, f"Am {datum_text(ziel)} ist die Liste voll."
    neu = _mit(
        neu, ziel, liste=ziel_tag.liste + (replace(aufgabe, erledigt=False),)
    )
    return neu, f"Verschoben auf {datum_text(ziel)}: {aufgabe.text}"


def start_ansicht_offen(plan: Plan, datum: str) -> bool:
    return not tag_holen(plan, datum).start_gesehen


def start_ansicht_fertig(plan: Plan, datum: str) -> tuple[Plan, str]:
    if not start_ansicht_offen(plan, datum):
        return plan, "Die Startansicht war schon offen."
    return _mit(plan, datum, start_gesehen=True), "Startansicht geschlossen."


def heute_tag(plan: Plan, now: float | None = None) -> Tag:
    return tag_holen(plan, heute(now))


def jetzt_befehl(text: str) -> list[str]:
    """Startbefehl fuer die Ruhe-Ecke mit 25 Minuten und der Aufgabe als Titel."""
    return [
        "lucavis-ruhe-ecke",
        "--aufgabe",
        sauber(text),
        "--minuten",
        str(JETZT_MINUTEN),
    ]


# ---- Speichern ---------------------------------------------------------


def state_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Plan:
    ziel = state_path(path, env)
    try:
        roh = ziel.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError):
        return Plan()
    except OSError:
        return Plan()
    try:
        return Plan.from_dict(json.loads(roh))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Plan()


def save(plan: Plan, path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    inhalt = json.dumps(plan.to_dict(), indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".tagesplan-", suffix=".json", dir=str(ziel.parent))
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


def summary(plan: Plan, datum: str) -> list[str]:
    tag = tag_holen(plan, datum)
    zeilen = [f"Tag: {datum_text(datum)}"]
    if start_ansicht_offen(plan, datum):
        zeilen.append("Startansicht: offen (noch nicht gefragt)")
    for nummer, aufgabe in enumerate(prioritaeten(tag), start=1):
        stand = "x" if aufgabe.erledigt else " "
        text = aufgabe.text or "(leer)"
        zeilen.append(f"Prioritaet {nummer}: [{stand}] {text}")
    zeilen.append(f"Liste: {len(tag.liste)} Aufgaben")
    for nummer, aufgabe in enumerate(tag.liste, start=1):
        stand = "x" if aufgabe.erledigt else " "
        zeilen.append(f"  {nummer}. [{stand}] {aufgabe.text}")
    return zeilen
