"""Schnell-Suche: schmales Feld, Treffer sofort, Rechnung inklusive.

Die Schnell-Suche baut auf :mod:`lucavis_core.suche` auf. Sie erfindet keine
zweite Bewertung, sondern ergaenzt drei Dinge:

1. **Rechnung.** ``12*8`` ist ein eigener Treffer ganz oben. Gerechnet wird
   ohne ``eval``, mit einem kleinen Parser fuer + - * / und Klammern.
2. **Zuletzt geoeffnete Dokumente** aus ``~/.local/share/recently-used.xbel``.
   Nur Dateien, die es noch gibt. Kein Netz, kein Hintergrundindex.
3. **Leerzustand.** Ohne Eingabe stehen die zuletzt gestarteten Programme da,
   hoechstens fuenf, aufgefuellt mit den bekannten Programmen.

Alles hier ist reine Logik, ohne GTK und ohne Netz.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import unquote, urlparse
from xml.etree import ElementTree

from . import suche as kern

GRUPPE_RECHNUNG = "Rechnung"
GRUPPE_ZULETZT = "Zuletzt"
GRUPPE_DOKUMENTE = "Zuletzt geoeffnet"
GRUPPE_GESCHLOSSEN = "Geschlossen"
GRUPPE_ZWISCHENABLAGE = "Zwischenablage"

LETZTE_PROGRAMME = 5
MAX_DOKUMENTE = 10
VERLAUF_ANZAHL = 20

LEER_HINWEIS = "Tippe, um zu suchen. Pfeile waehlen, Enter startet, Esc schliesst."
KEIN_TREFFER_HINWEIS = "Kein Treffer. Andere Schreibweise versuchen."

RECHEN_ZEICHEN = set("0123456789+-*/()., ")


# --------------------------------------------------------------------------
# Rechnen ohne eval
# --------------------------------------------------------------------------


class _Zahlen:
    """Zerlegt einen Ausdruck in Zahlen und Rechenzeichen."""

    def __init__(self, text: str) -> None:
        self.zeichen = [z for z in text.replace(",", ".") if z not in " \t"]
        self.pos = 0

    def schauen(self) -> str:
        return self.zeichen[self.pos] if self.pos < len(self.zeichen) else ""

    def nehmen(self) -> str:
        zeichen = self.schauen()
        self.pos += 1
        return zeichen


def _zahl(teile: _Zahlen) -> float:
    start = teile.pos
    while teile.schauen().isdigit() or teile.schauen() == ".":
        teile.nehmen()
    roh = "".join(teile.zeichen[start:teile.pos])
    if not roh or roh == ".":
        raise ValueError("Zahl fehlt")
    return float(roh)


def _klammer(teile: _Zahlen) -> float:
    if teile.schauen() == "(":
        teile.nehmen()
        wert = _summe(teile)
        if teile.schauen() != ")":
            raise ValueError("Klammer nicht zu")
        teile.nehmen()
        return wert
    if teile.schauen() == "-":
        teile.nehmen()
        return -_klammer(teile)
    if teile.schauen() == "+":
        teile.nehmen()
        return _klammer(teile)
    return _zahl(teile)


def _produkt(teile: _Zahlen) -> float:
    wert = _klammer(teile)
    while teile.schauen() in ("*", "/"):
        zeichen = teile.nehmen()
        rechts = _klammer(teile)
        if zeichen == "*":
            wert = wert * rechts
        else:
            if rechts == 0:
                raise ValueError("Teilen durch null")
            wert = wert / rechts
    return wert


def _summe(teile: _Zahlen) -> float:
    wert = _produkt(teile)
    while teile.schauen() in ("+", "-"):
        zeichen = teile.nehmen()
        rechts = _produkt(teile)
        wert = wert + rechts if zeichen == "+" else wert - rechts
    return wert


def rechne(text: object) -> float | None:
    """Rechnet ``12*8`` oder ``(3+4)/2``. Ungueltig: None.

    Erlaubt sind nur Ziffern, + - * / ( ) und ein Punkt oder Komma. Ein
    Ausdruck ohne Rechenzeichen oder eine Zahl allein ergibt None, damit
    die Suche bei ``1200`` nicht jede Zahl als Rechnung zeigt.
    """
    roh = "" if text is None else str(text).strip()
    if not roh or len(roh) > 80:
        return None
    if any(zeichen not in RECHEN_ZEICHEN for zeichen in roh):
        return None
    if not any(zeichen in "+-*/" for zeichen in roh):
        return None
    teile = _Zahlen(roh)
    try:
        wert = _summe(teile)
    except (ValueError, ZeroDivisionError, IndexError):
        return None
    if teile.pos != len(teile.zeichen):
        return None
    if wert != wert or wert in (float("inf"), float("-inf")):
        return None
    return wert


def zahl_text(wert: float) -> str:
    """96.0 wird zu '96', 3.5 bleibt '3.5'."""
    gerundet = round(wert, 6)
    if gerundet == int(gerundet):
        return str(int(gerundet))
    return f"{gerundet:g}"


def rechen_eintrag(text: object) -> kern.Eintrag | None:
    """Eintrag fuer eine Rechnung, oder None."""
    wert = rechne(text)
    if wert is None:
        return None
    frage = " ".join(str(text).split())
    return kern.Eintrag(
        GRUPPE_RECHNUNG,
        f"{frage} = {zahl_text(wert)}",
        "Ergebnis",
        "rechnung",
        ("lucavis-schnell-suche", "--rechnen", frage),
        "",
        suchtext="rechnen ergebnis",
    )


# --------------------------------------------------------------------------
# Zuletzt geoeffnete Dokumente
# --------------------------------------------------------------------------


def _xbel_pfad(heim: Path | None = None) -> Path:
    basis = Path(heim) if heim else Path(os.environ.get("HOME") or "~").expanduser()
    return basis / ".local" / "share" / "recently-used.xbel"


def _pfad_aus_href(href: str) -> str:
    if not href:
        return ""
    teile = urlparse(href)
    if teile.scheme and teile.scheme != "file":
        return ""
    pfad = unquote(teile.path) if teile.scheme else unquote(href)
    return pfad


def letzte_dokumente(
    heim: str | Path | None = None,
    max_dateien: int = MAX_DOKUMENTE,
) -> list[kern.Eintrag]:
    """Zuletzt geoeffnete Dateien aus der XBEL-Datei des Desktops.

    Fehlt die Datei oder ist sie kaputt, gibt es eine leere Liste.
    """
    pfad = _xbel_pfad(Path(heim) if heim else None)
    try:
        roh = pfad.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    try:
        baum = ElementTree.fromstring(roh)
    except ElementTree.ParseError:
        return []
    gefunden: list[tuple[str, str]] = []
    for knoten in baum.iter("bookmark"):
        ziel = _pfad_aus_href(knoten.get("href", ""))
        if not ziel:
            continue
        if knoten.get("modified") and not knoten.get("href", "").startswith("file:"):
            continue
        try:
            datei = Path(ziel)
            if not datei.is_file():
                continue
        except (OSError, ValueError):
            continue
        gefunden.append((knoten.get("modified", ""), str(datei)))
    gefunden.sort(key=lambda paar: paar[0], reverse=True)
    ergebnis: list[kern.Eintrag] = []
    gesehen: set[str] = set()
    for _zeit, datei in gefunden:
        if datei in gesehen:
            continue
        gesehen.add(datei)
        datei_pfad = Path(datei)
        ergebnis.append(
            kern.Eintrag(
                GRUPPE_DOKUMENTE,
                datei_pfad.name,
                str(datei_pfad.parent),
                "datei",
                ("xdg-open", datei),
                datei,
            )
        )
        if len(ergebnis) >= max_dateien:
            break
    return ergebnis


# --------------------------------------------------------------------------
# Verlauf der gestarteten Programme
# --------------------------------------------------------------------------


def verlauf_pfad(heim: str | Path | None = None) -> Path:
    basis = Path(heim) if heim else Path(os.environ.get("HOME") or "~").expanduser()
    return basis / ".local" / "state" / "lucavis" / "schnell-suche.json"


def verlauf_lesen(heim: str | Path | None = None) -> list[str]:
    try:
        daten = json.loads(verlauf_pfad(heim).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(daten, list):
        return []
    return [eintrag for eintrag in daten if isinstance(eintrag, str)][:VERLAUF_ANZAHL]


def verlauf_merken(titel: object, heim: str | Path | None = None) -> list[str]:
    """Setzt einen Titel nach vorn. Gibt den neuen Verlauf zurueck."""
    name = " ".join(str(titel or "").split())
    if not name:
        return verlauf_lesen(heim)
    liste = [name] + [eintrag for eintrag in verlauf_lesen(heim) if eintrag != name]
    liste = liste[:VERLAUF_ANZAHL]
    ziel = verlauf_pfad(heim)
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(json.dumps(liste, ensure_ascii=False), encoding="utf-8")
    except OSError:
        return liste
    return liste


def letzte_programme(
    anzahl: int = LETZTE_PROGRAMME,
    heim: str | Path | None = None,
    programme_: Sequence[kern.Eintrag] | None = None,
) -> list[kern.Eintrag]:
    """Zuletzt gestartete Programme, aufgefuellt mit den bekannten."""
    bekannt = list(programme_ if programme_ is not None else kern.programme())
    nach_titel = {eintrag.titel: eintrag for eintrag in bekannt}
    ergebnis: list[kern.Eintrag] = []
    genutzt: set[str] = set()
    for titel in verlauf_lesen(heim):
        eintrag = nach_titel.get(titel)
        if eintrag is None or titel in genutzt:
            continue
        genutzt.add(titel)
        ergebnis.append(eintrag)
    for eintrag in bekannt:
        if len(ergebnis) >= anzahl:
            break
        if eintrag.titel in genutzt:
            continue
        genutzt.add(eintrag.titel)
        ergebnis.append(eintrag)
    return ergebnis[:anzahl]


# --------------------------------------------------------------------------
# Die Suche selbst
# --------------------------------------------------------------------------


def _als_zuletzt(eintrag: kern.Eintrag) -> kern.Treffer:
    return kern.Treffer(
        eintrag=replace(eintrag, gruppe=GRUPPE_ZULETZT),
        stufe="zuletzt",
        punkte=0,
        begruendung="zuletzt gestartet",
    )


def _dokument_treffer(frage: str, dokumente: Sequence[kern.Eintrag]) -> list[kern.Treffer]:
    treffer: list[kern.Treffer] = []
    for eintrag in dokumente:
        bewertet = kern.bewerte(eintrag, frage)
        if bewertet is not None:
            treffer.append(bewertet)
    return treffer


def geschlossene_eintraege(heim: str | Path | None = None) -> list[kern.Eintrag]:
    """Zuletzt geschlossene Fenster als Eintraege der Gruppe 'Geschlossen'."""
    from . import fenster

    return fenster.eintraege(heim)


def zwischenablage_eintraege(heim: str | Path | None = None) -> list[kern.Eintrag]:
    """Die letzten kopierten Texte als Eintraege der Gruppe 'Zwischenablage'."""
    from . import verlauf

    return verlauf.eintraege(heim)


def _als_zwischenablage(eintrag: kern.Eintrag) -> kern.Treffer:
    return kern.Treffer(
        eintrag=eintrag,
        stufe="zuletzt",
        punkte=0,
        begruendung="zuletzt kopiert",
    )


def _als_geschlossen(eintrag: kern.Eintrag) -> kern.Treffer:
    return kern.Treffer(
        eintrag=eintrag,
        stufe="zuletzt",
        punkte=0,
        begruendung="zuletzt geschlossen",
    )


def schnell_suche(
    text: object,
    quellen_: Mapping[str, kern.Quelle] | None = None,
    heim: str | Path | None = None,
    max_treffer: int = kern.MAX_TREFFER,
) -> kern.Ergebnis:
    """Sucht alles auf einmal: Rechnung, Programme, Dateien, Dokumente.

    Leere Eingabe gibt genau die letzten Programme, hoechstens fuenf.
    """
    roh = "" if text is None else str(text)
    gefragt = kern.normal(roh)
    if not gefragt:
        zuletzt = [_als_zuletzt(e) for e in letzte_programme(heim=heim)]
        geschlossen = [_als_geschlossen(e) for e in geschlossene_eintraege(heim)]
        ablage = [_als_zwischenablage(e) for e in zwischenablage_eintraege(heim)]
        treffer = zuletzt + geschlossen + ablage
        gruppen: list[tuple[str, int]] = []
        if zuletzt:
            gruppen.append((GRUPPE_ZULETZT, len(zuletzt)))
        if geschlossen:
            gruppen.append((GRUPPE_GESCHLOSSEN, len(geschlossen)))
        if ablage:
            gruppen.append((GRUPPE_ZWISCHENABLAGE, len(ablage)))
        return kern.Ergebnis(
            frage="",
            hinweis=LEER_HINWEIS,
            treffer=tuple(treffer),
            gesamt=len(treffer),
            gruppen=tuple(gruppen),
        )

    basis = kern.suche(roh, quellen_, max_treffer=max_treffer)
    treffer: list[kern.Treffer] = []
    rechnung = rechen_eintrag(roh)
    if rechnung is not None:
        treffer.append(
            kern.Treffer(
                eintrag=rechnung,
                stufe="exakt",
                punkte=2000,
                begruendung="das ist eine Rechnung",
            )
        )
    treffer.extend(basis.treffer)
    vorhanden = {t.ziel for t in treffer if t.ziel}
    for dokument in _dokument_treffer(gefragt, letzte_dokumente(heim)):
        if dokument.ziel and dokument.ziel in vorhanden:
            continue
        treffer.append(dokument)
    for geschlossen in _dokument_treffer(gefragt, geschlossene_eintraege(heim)):
        if geschlossen.ziel and geschlossen.ziel in vorhanden:
            continue
        treffer.append(geschlossen)
    for ablage in _dokument_treffer(gefragt, zwischenablage_eintraege(heim)):
        if ablage.ziel and ablage.ziel in vorhanden:
            continue
        treffer.append(ablage)
    if not treffer:
        return kern.Ergebnis(frage=roh.strip(), normalisiert=gefragt, hinweis=KEIN_TREFFER_HINWEIS)

    zaehler: dict[str, int] = {}
    for eintrag_treffer in treffer:
        zaehler[eintrag_treffer.gruppe] = zaehler.get(eintrag_treffer.gruppe, 0) + 1
    return kern.Ergebnis(
        frage=roh.strip(),
        normalisiert=gefragt,
        treffer=tuple(treffer),
        gesamt=len(treffer),
        gekuerzt=False,
        hinweis=basis.hinweis if basis.hinweis and basis.treffer else "",
        gruppen=tuple(zaehler.items()),
    )


def taste_aktion(name: str | None) -> str:
    """Was eine Taste tut: schliessen, weiter, zurueck, starten oder nichts."""
    if name in ("Escape", "Esc"):
        return "schliessen"
    if name in ("Down", "KP_Down"):
        return "weiter"
    if name in ("Up", "KP_Up"):
        return "zurueck"
    if name in ("Return", "KP_Enter", "ISO_Enter"):
        return "starten"
    return ""


def starte(treffer: kern.Treffer | None, run=None, heim: str | Path | None = None) -> tuple[bool, str]:
    """Startet einen Treffer und merkt Programme im Verlauf."""
    if treffer is None:
        return False, "Kein Treffer ausgewaehlt."
    if treffer.art == "rechnung":
        return True, f"{treffer.titel}"
    erfolg, meldung = kern.starte(treffer, run=run)
    if erfolg and treffer.art == "programm":
        verlauf_merken(treffer.titel, heim)
    return erfolg, meldung
