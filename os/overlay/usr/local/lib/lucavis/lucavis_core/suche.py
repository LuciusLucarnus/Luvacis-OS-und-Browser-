"""Lucavis-Suche: eine Frage, Treffer aus fuenf Gruppen. Kein GTK, kein Netz.

Die Suche trennt drei Dinge:

1. **Datenquellen** sind einfache Funktionen, die Eintraege liefern:
   Programme, Einstellungen, Aufgaben aus dem Tagesplan, Dateien im
   Benutzerordner, Aktionen. Tests setzen eigene Listen ein.
2. **Bewertung** ordnet jeden Eintrag einer Stufe zu:
   exakt, wortanfang, teilwort, tippfehler. Die Begruendung steht bei jedem
   Treffer, damit die Reihenfolge pruefbar ist.
3. **Auswahl** ist die Tastatur: runter, hoch, Enter, Esc.

Die Suche liest nur. Sie startet nichts; das macht ``starte``, und Tests
geben dort eine eigene Funktion hinein.
"""

from __future__ import annotations

import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

MAX_TREFFER = 50
MAX_DATEIEN = 300
MAX_DATEI_TIEFE = 3
MIN_TIPFEHLER_LAENGE = 3

# Stufe und Grundpunkte. Hoeher ist besser.
STUFEN: tuple[tuple[str, int], ...] = (
    ("exakt", 1000),
    ("wortanfang", 700),
    ("teilwort", 400),
    ("tippfehler", 150),
)
STUFE_PUNKTE: dict[str, int] = dict(STUFEN)
STUFE_TEXT: dict[str, str] = {
    "exakt": "genau diese Eingabe",
    "wortanfang": "Wortanfang",
    "teilwort": "Teilwort",
    "tippfehler": "kleiner Tippfehler",
}

GRUPPEN: tuple[str, ...] = (
    "EVE",
    "Programme",
    "Einstellungen",
    "Aufgaben",
    "Dateien",
    "Aktionen",
)

# Verzeichnisse, die die Dateisuche nicht betritt (gross, unnuetz, versteckt).
UEBERSPRUNGENE_ORDNER = frozenset(
    {
        ".cache",
        ".config",
        ".git",
        ".local",
        ".mozilla",
        ".steam",
        ".thumbs",
        ".var",
        "node_modules",
        "__pycache__",
        "venv",
        ".venv",
        "snap",
    }
)

LEER_HINWEIS = "Tippe, um zu suchen."
KEIN_TREFFER_HINWEIS = "Kein Treffer. Andere Schreibweise versuchen."


# --------------------------------------------------------------------------
# Text falten und vergleichen
# --------------------------------------------------------------------------


def falten(text: object) -> str:
    """Kleinschreibung, Umlaute als ae/oe/ue/ss, Akzente weg."""
    if text is None:
        return ""
    roh = str(text).lower()
    roh = roh.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    zerlegt = unicodedata.normalize("NFD", roh)
    ohne = "".join(zeichen for zeichen in zerlegt if not unicodedata.combining(zeichen))
    return ohne


def woerter(text: object) -> list[str]:
    """Woerter einer Zeile: Buchstaben und Ziffern, alles andere trennt."""
    return [wort for wort in re.split(r"[^0-9a-z]+", falten(text)) if wort]


def normal(text: object) -> str:
    return " ".join(woerter(text))


def _entfernung_osa(a: str, b: str, grenze: int = 1) -> int | None:
    """Damerau-Levenshtein (eine Auslassung, ein Zusatz, ein Dreher).

    Gibt None zurueck, wenn die Entfernung groesser als ``grenze`` ist.
    """
    if abs(len(a) - len(b)) > grenze:
        return None
    laenge_a, laenge_b = len(a), len(b)
    vorher = list(range(laenge_b + 1))
    vorvorher: list[int] = []
    for i in range(1, laenge_a + 1):
        aktuell = [i] + [0] * laenge_b
        for j in range(1, laenge_b + 1):
            kosten = 0 if a[i - 1] == b[j - 1] else 1
            aktuell[j] = min(
                vorher[j] + 1,
                aktuell[j - 1] + 1,
                vorher[j - 1] + kosten,
            )
            if (
                i > 1
                and j > 1
                and a[i - 1] == b[j - 2]
                and a[i - 2] == b[j - 1]
                and vorvorher
            ):
                aktuell[j] = min(aktuell[j], vorvorher[j - 2] + 1)
        if min(aktuell) > grenze:
            return None
        vorvorher = vorher
        vorher = aktuell
    wert = vorher[laenge_b]
    return wert if wert <= grenze else None


def fehler_art(frage_wort: str, text_wort: str) -> str:
    """Wie weit liegt das gefragte Wort vom Textwort weg?"""
    if len(frage_wort) < len(text_wort):
        return "eine Auslassung"
    if len(frage_wort) > len(text_wort):
        return "ein Zusatz"
    if sorted(frage_wort) == sorted(text_wort):
        return "ein Dreher"
    return "ein falsches Zeichen"


def _passend_wortanfang(wort: str, text_woerter: Sequence[str]) -> str | None:
    for kandidat in text_woerter:
        if kandidat.startswith(wort):
            return kandidat
    return None


def _passend_teilwort(wort: str, text_woerter: Sequence[str]) -> str | None:
    for kandidat in text_woerter:
        if wort in kandidat:
            return kandidat
    return None


def _passend_tippfehler(wort: str, text_woerter: Sequence[str]) -> tuple[str, str] | None:
    if len(wort) < MIN_TIPFEHLER_LAENGE:
        return None
    for kandidat in text_woerter:
        if abs(len(kandidat) - len(wort)) > 1:
            continue
        if _entfernung_osa(wort, kandidat, 1) is not None and wort != kandidat:
            return kandidat, fehler_art(wort, kandidat)
    return None


# --------------------------------------------------------------------------
# Eintraege und Treffer
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Eintrag:
    """Ein moeglicher Treffer, bevor die Frage bekannt ist."""

    gruppe: str
    titel: str
    untertitel: str = ""
    art: str = "programm"
    befehl: tuple[str, ...] = ()
    ziel: str = ""
    suchtext: str = ""


@dataclass(frozen=True)
class Treffer:
    eintrag: Eintrag
    stufe: str
    punkte: int
    begruendung: str

    @property
    def gruppe(self) -> str:
        return self.eintrag.gruppe

    @property
    def titel(self) -> str:
        return self.eintrag.titel

    @property
    def untertitel(self) -> str:
        return self.eintrag.untertitel

    @property
    def art(self) -> str:
        return self.eintrag.art

    @property
    def befehl(self) -> tuple[str, ...]:
        return self.eintrag.befehl

    @property
    def ziel(self) -> str:
        return self.eintrag.ziel

    def to_dict(self) -> dict[str, object]:
        return {
            "gruppe": self.gruppe,
            "titel": self.titel,
            "untertitel": self.untertitel,
            "art": self.art,
            "stufe": self.stufe,
            "punkte": self.punkte,
            "begruendung": self.begruendung,
            "befehl": list(self.befehl),
            "ziel": self.ziel,
        }


@dataclass(frozen=True)
class Ergebnis:
    frage: str = ""
    normalisiert: str = ""
    treffer: tuple[Treffer, ...] = ()
    gesamt: int = 0
    gekuerzt: bool = False
    hinweis: str = ""
    gruppen: tuple[tuple[str, int], ...] = ()

    @property
    def leer(self) -> bool:
        return not self.treffer

    def to_dict(self) -> dict[str, object]:
        return {
            "frage": self.frage,
            "normalisiert": self.normalisiert,
            "anzahl": len(self.treffer),
            "gesamt": self.gesamt,
            "gekuerzt": self.gekuerzt,
            "hinweis": self.hinweis,
            "grenze": MAX_TREFFER,
            "gruppen": [{"gruppe": name, "anzahl": anzahl} for name, anzahl in self.gruppen],
            "treffer": [treffer.to_dict() for treffer in self.treffer],
        }

    def als_text(self) -> list[str]:
        zeilen = [f"Frage: {self.frage or '(leer)'}"]
        if self.hinweis:
            zeilen.append(self.hinweis)
        letzte = ""
        for treffer in self.treffer:
            if treffer.gruppe != letzte:
                zeilen.append(f"[{treffer.gruppe}]")
                letzte = treffer.gruppe
            zusatz = f" — {treffer.untertitel}" if treffer.untertitel else ""
            zeilen.append(
                f"  {treffer.titel}{zusatz}  ({treffer.stufe}, {treffer.punkte} Punkte: "
                f"{treffer.begruendung})"
            )
        return zeilen


# --------------------------------------------------------------------------
# Bewertung eines Eintrags
# --------------------------------------------------------------------------


def _felder(eintrag: Eintrag) -> list[tuple[str, str, list[str]]]:
    """Titel zuerst, dann Untertitel, dann Stichworte."""
    felder = [("Titel", eintrag.titel, woerter(eintrag.titel))]
    if eintrag.untertitel:
        felder.append(("Untertitel", eintrag.untertitel, woerter(eintrag.untertitel)))
    if eintrag.suchtext:
        felder.append(("Stichworte", eintrag.suchtext, woerter(eintrag.suchtext)))
    return felder


def _stufe_fuer(eintrag: Eintrag, frage: str, frage_woerter: Sequence[str]) -> tuple[str, str] | None:
    """Stufe und Begruendung fuer diesen Eintrag, oder None."""
    felder = _felder(eintrag)
    if not felder:
        return None
    # 1. exakt: die ganze Eingabe ist ein Feld oder der ganze zusammengesetzte Text.
    gesamt = " ".join(t for _, _, woerter_feld in felder for t in woerter_feld)
    for name, roh, woerter_feld in felder:
        if frage and frage == " ".join(woerter_feld):
            if name == "Titel":
                return "exakt", f"'{roh}' ist genau die Eingabe"
            return "exakt", f"{name} '{roh}' ist genau die Eingabe"
    if frage and frage == gesamt:
        return "exakt", "Titel und Untertitel zusammen sind genau die Eingabe"

    # 2. wortanfang: jedes gefragte Wort beginnt ein Wort im Eintrag.
    beginnt = []
    for wort in frage_woerter:
        for name, _roh, woerter_feld in felder:
            kandidat = _passend_wortanfang(wort, woerter_feld)
            if kandidat:
                beginnt.append((wort, kandidat, name))
                break
        else:
            beginnt = []
            break

    # 3. teilwort: jedes gefragte Wort steht irgendwo drin.
    enthalten = []
    for wort in frage_woerter:
        for name, _roh, woerter_feld in felder:
            kandidat = _passend_teilwort(wort, woerter_feld)
            if kandidat:
                enthalten.append((wort, kandidat, name))
                break
        else:
            enthalten = []
            break

    if beginnt and enthalten:
        # Wortanfang schlaegt Teilwort: 'ruch' -> 'Rueckruf', nicht 'Bruch'.
        wort, kandidat, name = beginnt[0]
        rest = len(beginnt)
        return (
            "wortanfang",
            f"'{wort}' beginnt '{kandidat}' ({name}{', ' + str(rest - 1) + ' weitere Woerter' if rest > 1 else ''})",
        )
    if enthalten:
        wort, kandidat, name = enthalten[0]
        return "teilwort", f"'{wort}' steht in '{kandidat}' ({name})"

    # 4. tippfehler: jedes gefragte Wort liegt ein Zeichen neben einem Wort.
    tippfehler = []
    for wort in frage_woerter:
        for name, _roh, woerter_feld in felder:
            passend = _passend_tippfehler(wort, woerter_feld)
            if passend:
                kandidat, art = passend
                tippfehler.append((wort, kandidat, name, art))
                break
        else:
            tippfehler = []
            break
    if tippfehler:
        wort, kandidat, name, art = tippfehler[0]
        return "tippfehler", f"'{wort}' ist {art} neben '{kandidat}' ({name})"
    return None


def _punkte(eintrag: Eintrag, stufe: str, frage: str) -> int:
    basis = STUFE_PUNKTE[stufe]
    titel = normal(eintrag.titel)
    zuschlag = 0
    if titel.startswith(frage):
        zuschlag += 40
    elif frage and frage in titel:
        zuschlag += 20
    if not eintrag.untertitel:
        zuschlag += 3
    # Kurze Titel zuerst: 'Suche' vor 'Suche nach Dateien'.
    zuschlag += max(0, 10 - len(titel) // 4)
    return basis + zuschlag


def bewerte(eintrag: Eintrag, frage: str) -> Treffer | None:
    """Bewertet einen Eintrag. None heisst: passt nicht."""
    gefragt = normal(frage)
    if not gefragt:
        return None
    stufe = _stufe_fuer(eintrag, gefragt, woerter(gefragt))
    if stufe is None:
        return None
    name, begruendung = stufe
    return Treffer(
        eintrag=eintrag,
        stufe=name,
        punkte=_punkte(eintrag, name, gefragt),
        begruendung=begruendung,
    )


# --------------------------------------------------------------------------
# Datenquellen
# --------------------------------------------------------------------------


def programme() -> list[Eintrag]:
    """Startmenue-Eintraege, die immer da sind."""
    return [
        Eintrag("Programme", "Lucavis-Suche", "Programme, Dateien, Aktionen", "programm",
                ("lucavis-suche",), suchtext="suchen finder launcher start"),
        Eintrag("Programme", "Tagesplan", "Drei Prioritaeten und eine Liste", "programm",
                ("lucavis-tagesplan",), suchtext="aufgaben heute arbeit plan"),
        Eintrag("Programme", "Ruhe-Ecke", "Timer und Nicht stoeren", "programm",
                ("lucavis-ruhe-ecke",), suchtext="pause timer fokus ruhe"),
        Eintrag("Programme", "Medien-Ecke", "Lokale Musik und Videos", "programm",
                ("lucavis-medien-ecke",), suchtext="musik video film hoeren"),
        Eintrag("Programme", "Lucavis-Einstellungen", "Theme, Browser, Quest, Profil", "programm",
                ("lucavis-einstellungen",), suchtext="einstellungen konfiguration"),
        Eintrag("Programme", "Pruefbericht", "Prueft das laufende Lucavis", "programm",
                ("lucavis-pruefbericht",), suchtext="pruefen bericht system"),
        Eintrag("Programme", "Quest", "Aufgaben als Paket oder Web-App", "programm",
                ("lucavis-quest",), suchtext="quest web app"),
        Eintrag("Programme", "Dateien", "Dateien im Benutzerordner", "programm",
                ("thunar",), suchtext="dateien ordner explorer"),
        Eintrag("Programme", "Terminal", "Befehlszeile", "programm",
                ("xfce4-terminal",), suchtext="terminal shell konsole"),
        Eintrag("Programme", "Firefox", "Standardbrowser", "programm",
                ("firefox-esr",), suchtext="browser web internet"),
        Eintrag("Programme", "Parole", "Musik und Videos abspielen", "programm",
                ("parole",), suchtext="player video musik"),
        Eintrag("Programme", "Texteditor", "Notizen und Textdateien", "programm",
                ("mousepad",), suchtext="editor text schreiben"),
        Eintrag("Programme", "Bildschirmfoto", "Screenshot aufnehmen", "programm",
                ("xfce4-screenshooter",), suchtext="screenshot foto bild"),
        Eintrag("Programme", "Bildbetrachter", "Bilder ansehen", "programm",
                ("ristretto",), suchtext="bilder fotos ansehen"),
    ]


def einstellungen() -> list[Eintrag]:
    """Punkte im Einstellungsfenster. Sie oeffnen das Fenster."""
    befehl = ("lucavis-einstellungen",)
    return [
        Eintrag("Einstellungen", "Theme", "Hell oder dunkel", "einstellung", befehl,
                suchtext="design farbe dunkel hell aussehen"),
        Eintrag("Einstellungen", "Standardbrowser", "Lucavis Browser oder Firefox", "einstellung",
                befehl, suchtext="browser standard links"),
        Eintrag("Einstellungen", "Quest-Schalter", "Quest an oder aus", "einstellung", befehl,
                suchtext="quest an aus schalter"),
        Eintrag("Einstellungen", "Quest-Adresse", "Adresse der Web-App", "einstellung", befehl,
                suchtext="quest url adresse web"),
        Eintrag("Einstellungen", "Profil", "Arbeitsplatz oder Feierabend", "einstellung", befehl,
                suchtext="profil arbeit feierabend umschalten"),
        Eintrag("Einstellungen", "Version und Build", "Was installiert ist", "einstellung", befehl,
                suchtext="version build stand"),
    ]


def aufgaben(plan: object | None = None, datum: str | None = None) -> list[Eintrag]:
    """Offene Aufgaben aus dem Tagesplan. Ohne Tagesplan: leer."""
    from . import tagesplan

    if plan is None:
        plan = tagesplan.load()
    if datum is None:
        datum = tagesplan.heute()
    tag = tagesplan.tag_holen(plan, datum)
    ergebnis: list[Eintrag] = []
    for nummer, aufgabe in enumerate(tagesplan.prioritaeten(tag), start=1):
        if aufgabe.leer() or aufgabe.erledigt:
            continue
        ergebnis.append(
            Eintrag(
                "Aufgaben",
                aufgabe.text,
                f"Prioritaet {nummer} heute",
                "aufgabe",
                tuple(tagesplan.jetzt_befehl(aufgabe.text)),
                aufgabe.text,
                suchtext="tagesplan aufgabe heute arbeit",
            )
        )
    for aufgabe in tag.liste:
        if aufgabe.erledigt:
            continue
        ergebnis.append(
            Eintrag(
                "Aufgaben",
                aufgabe.text,
                "Liste heute",
                "aufgabe",
                tuple(tagesplan.jetzt_befehl(aufgabe.text)),
                aufgabe.text,
                suchtext="tagesplan aufgabe heute arbeit",
            )
        )
    return ergebnis


def dateien(basis: str | Path | None = None, max_dateien: int = MAX_DATEIEN) -> list[Eintrag]:
    """Dateien im Benutzerordner, hoechstens ``max_dateien`` Stueck."""
    heim = Path(basis) if basis else Path(os.environ.get("HOME") or Path.home())
    ergebnis: list[Eintrag] = []
    if not heim.is_dir():
        return ergebnis
    try:
        for wurzel, ordner, namen in os.walk(heim):
            tiefe = len(Path(wurzel).relative_to(heim).parts)
            ordner[:] = [
                name
                for name in ordner
                if not name.startswith(".") and name.lower() not in UEBERSPRUNGENE_ORDNER
            ]
            if tiefe >= MAX_DATEI_TIEFE:
                ordner[:] = []
            for name in sorted(namen):
                if name.startswith("."):
                    continue
                pfad = Path(wurzel) / name
                if not pfad.is_file():
                    continue
                relativ = pfad.parent.relative_to(heim)
                untertitel = str(relativ) if str(relativ) != "." else "Benutzerordner"
                ergebnis.append(
                    Eintrag("Dateien", name, untertitel, "datei",
                            ("xdg-open", str(pfad)), str(pfad))
                )
                if len(ergebnis) >= max_dateien:
                    return ergebnis
    except (OSError, ValueError):
        return ergebnis
    return ergebnis


def aktionen() -> list[Eintrag]:
    """Feste Befehle. Sie aendern das System, darum stehen sie am Ende."""
    return [
        Eintrag("Aktionen", "Ruhe-Ecke starten", "25 Minuten Fokus", "aktion",
                ("lucavis-ruhe-ecke",), "", "pause timer fokus"),
        Eintrag("Aktionen", "Profil umschalten", "Arbeitsplatz oder Feierabend", "aktion",
                ("lucavis-profil", "--toggle"), "", "profil arbeit feierabend"),
        Eintrag("Aktionen", "Pruefbericht oeffnen", "Elf Punkte pruefen", "aktion",
                ("lucavis-pruefbericht",), "", "pruefen bericht"),
        Eintrag("Aktionen", "Bildschirm sperren", "Sperrt die Sitzung", "aktion",
                ("xflock4",), "", "sperren lock bildschirm"),
        Eintrag("Aktionen", "Herunterfahren", "Rechner ausschalten", "aktion",
                ("systemctl", "poweroff"), "", "ausschalten herunterfahren poweroff"),
    ]


def eve_eintrag(frage: object) -> Eintrag:
    """Der Treffer 'EVE fragen'. Der Befehl traegt die Frage schon mit."""
    text = " ".join(str(frage or "").split())[:200]
    return Eintrag(
        "EVE",
        "EVE fragen",
        text or "Assistent oeffnen",
        "eve",
        ("lucavis-eve", "--frage", text),
        "",
        "eve ki assistent frage " + text,
    )


def eve_quelle(frage: object = "") -> list[Eintrag]:
    """Nur bei einer Frage. Leere Eingabe gibt keinen EVE-Treffer."""
    if not normal(frage):
        return []
    return [eve_eintrag(frage)]


Quelle = Callable[[], Iterable[Eintrag]]


def quellen() -> dict[str, Quelle]:
    return {
        "eve": eve_quelle,
        "programme": programme,
        "einstellungen": einstellungen,
        "aufgaben": aufgaben,
        "dateien": dateien,
        "aktionen": aktionen,
    }


def _gruppen_ordnung() -> dict[str, int]:
    return {name: nummer for nummer, name in enumerate(GRUPPEN)}


def suche(
    frage: object,
    quellen_: Mapping[str, Quelle] | None = None,
    max_treffer: int = MAX_TREFFER,
) -> Ergebnis:
    """Sucht in allen Quellen. Reine Funktion, kein Netz, kein GTK."""
    roh = "" if frage is None else str(frage)
    gefragt = normal(roh)
    if not gefragt:
        return Ergebnis(frage=roh.strip(), hinweis=LEER_HINWEIS)

    if quellen_ is not None:
        gewaehlt = quellen_
    else:
        # EVE braucht die Frage selbst; die anderen Quellen nicht.
        gewaehlt = {**quellen(), "eve": lambda: eve_quelle(roh)}
    treffer: list[Treffer] = []
    for name in GRUPPEN:
        quelle = gewaehlt.get(name.lower())
        if quelle is None:
            continue
        try:
            eintraege = list(quelle())
        except Exception:  # eine kaputte Quelle darf die Suche nicht stoppen
            continue
        for eintrag in eintraege:
            if not isinstance(eintrag, Eintrag):
                continue
            bewertet = bewerte(eintrag, gefragt)
            if bewertet is not None:
                treffer.append(bewertet)

    # Gruppe zuerst, damit die Anzeige gruppiert bleibt; in der Gruppe zaehlen
    # die Punkte (Stufe und Naehe), danach der Titel.
    ordnung = _gruppen_ordnung()
    treffer.sort(
        key=lambda t: (
            ordnung.get(t.gruppe, len(ordnung)),
            -t.punkte,
            normal(t.titel),
            len(t.titel),
        )
    )
    gesamt = len(treffer)
    gekuerzt = gesamt > max_treffer
    sichtbar = tuple(treffer[:max_treffer])
    zaehler: dict[str, int] = {}
    for eintrag_treffer in sichtbar:
        zaehler[eintrag_treffer.gruppe] = zaehler.get(eintrag_treffer.gruppe, 0) + 1
    hinweis = ""
    if gekuerzt:
        hinweis = (
            f"{max_treffer} von {gesamt} Treffern. Tippe mehr Zeichen fuer genauere Treffer."
        )
    elif not sichtbar:
        hinweis = KEIN_TREFFER_HINWEIS
    return Ergebnis(
        frage=roh.strip(),
        normalisiert=gefragt,
        treffer=sichtbar,
        gesamt=gesamt,
        gekuerzt=gekuerzt,
        hinweis=hinweis,
        gruppen=tuple((name, zaehler[name]) for name in GRUPPEN if zaehler.get(name)),
    )


# --------------------------------------------------------------------------
# Tastaturauswahl
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Auswahl:
    """Welcher Treffer ist markiert. Der erste ist immer vorausgewaehlt."""

    treffer: tuple[Treffer, ...] = ()
    index: int = 0

    @classmethod
    def von(cls, ergebnis: Ergebnis) -> "Auswahl":
        return cls(treffer=ergebnis.treffer, index=0 if ergebnis.treffer else -1)

    @property
    def leer(self) -> bool:
        return not self.treffer

    @property
    def anzahl(self) -> int:
        return len(self.treffer)

    def gewaehlt(self) -> Treffer | None:
        if 0 <= self.index < len(self.treffer):
            return self.treffer[self.index]
        return None

    def weiter(self) -> "Auswahl":
        if not self.treffer:
            return self
        return replace(self, index=(self.index + 1) % len(self.treffer))

    def zurueck(self) -> "Auswahl":
        if not self.treffer:
            return self
        return replace(self, index=(self.index - 1) % len(self.treffer))

    def springe(self, index: int) -> "Auswahl":
        if not self.treffer:
            return self
        return replace(self, index=max(0, min(int(index), len(self.treffer) - 1)))

    def enter(self) -> Treffer | None:
        """Enter: der markierte Treffer, oder None."""
        return self.gewaehlt()

    def esc(self) -> None:
        """Esc schliesst nur. Der Aufrufer entscheidet, was danach kommt."""
        return None


# --------------------------------------------------------------------------
# Starten
# --------------------------------------------------------------------------


def befehl_fuer(treffer: Treffer) -> list[str]:
    return list(treffer.befehl)


def starte(
    treffer: Treffer | None,
    run: Callable[[list[str]], object] | None = None,
) -> tuple[bool, str]:
    """Fuehrt den Befehl eines Treffers aus. Gibt (gestartet, Meldung)."""
    if treffer is None:
        return False, "Kein Treffer ausgewaehlt."
    befehl = befehl_fuer(treffer)
    if not befehl:
        return False, f"'{treffer.titel}' hat keinen Befehl."
    ausfuehren = run or _popen
    try:
        ausfuehren(befehl)
    except (OSError, ValueError) as fehler:
        return False, f"'{treffer.titel}' startet nicht: {fehler}"
    return True, f"Gestartet: {treffer.titel} ({' '.join(befehl)})"


def _popen(befehl: list[str]) -> object:
    return subprocess.Popen(
        befehl,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
