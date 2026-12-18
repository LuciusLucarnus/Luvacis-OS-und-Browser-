"""Zwischenablage-Verlauf: die letzten 30 Kopien, ohne GTK.

Der Kern merkt Text und Bilder, filtert Geheimes heraus und speichert den
Verlauf in ``~/.local/state/lucavis/zwischenablage.json``.

Regeln:

* Hoechstens 30 Eintraege. Der aelteste ohne Pin faellt heraus.
* Angepinnte Eintraege bleiben oben und werden nie von selbst entfernt.
* Geheimes wird nicht gemerkt: Passwortfelder (``x-kde-passwordManagerHint``)
  und Fensterklassen aus der Ausschlussliste.
* Grosse Texte werden gekuerzt gespeichert (Standard: 2000 Zeichen). Der
  Volltext bleibt in der Zwischenablage; der Eintrag sagt, dass er gekuerzt ist.
* Nur im Speicher und auf Platte, kein Netz. Loeschen ist ein Knopf und ein
  Befehl. Zeitstempel werden nicht erfasst; die Reihenfolge zaehlt.

Die Zwischenablage selbst kommt ueber ``xclip`` (Stubs in den Tests).
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

STATE_RELPATH = ".local/state/lucavis/zwischenablage.json"
STATE_ENV = "LUCAVIS_ZWISCHENABLAGE"
STATE_VERSION = 1

MAX_EINTRAEGE = 30
MAX_TEXT = 2000
MAX_BILD_BYTES = 400_000
VORSCHAU_ZEICHEN = 120

ART_TEXT = "text"
ART_BILD = "bild"
ARTEN = (ART_TEXT, ART_BILD)

# Fensterklassen, aus denen nie gemerkt wird. Kleingeschrieben vergleichen.
AUSSCHLUSS_KLASSEN: tuple[str, ...] = (
    "keepassxc",
    "keepassx",
    "keepass",
    "bitwarden",
    "1password",
    "enpass",
    "seahorse",
    "gnome-keyring",
    "password",
    "passwort",
    "keepassxc-proxy",
)
# Ziele, die ein Passwortfeld setzt. Dann wird nichts gemerkt.
GEHEIM_ZIELE: tuple[str, ...] = (
    "x-kde-passwordManagerHint",
    "application/x-kde-passwordManagerHint",
)

FEIERABEND_HINWEIS = (
    "Der Zwischenablage-Verlauf gehoert zum Arbeitsplatz. "
    "Wechsle das Profil, dann ist er da."
)
GEHEIM_HINWEIS = "Geheimer Inhalt wird nicht gemerkt."
KEIN_PLATZ = "Der Verlauf ist voll."

KURZBEFEHL = "Ctrl+Alt+V"
XFCONF_BEFEHL = "/commands/custom/<Primary><Alt>v"
START_BEFEHL = "lucavis-zwischenablage"

Runner = Callable[..., "tuple[int, str]"]


@dataclass
class Eintrag:
    """Eine Kopie. ``id`` ist stabil und dient Befehlen und Tasten."""

    id: str
    art: str = ART_TEXT
    text: str = ""
    bild: str = ""          # base64, nur bei art == bild
    breite: int = 0
    hoehe: int = 0
    quelle: str = ""        # Fensterklasse, wenn bekannt
    angepinnt: bool = False
    gekuerzt: bool = False
    groesse: int = 0        # Zeichen oder Bytes im Original

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "art": self.art,
            "text": self.text,
            "bild": self.bild,
            "breite": self.breite,
            "hoehe": self.hoehe,
            "quelle": self.quelle,
            "angepinnt": self.angepinnt,
            "gekuerzt": self.gekuerzt,
            "groesse": self.groesse,
        }

    @classmethod
    def from_dict(cls, daten: object) -> "Eintrag | None":
        if not isinstance(daten, dict):
            return None
        art = daten.get("art")
        if art not in ARTEN:
            return None
        text = daten.get("text")
        bild = daten.get("bild")
        kennung = daten.get("id")
        if not isinstance(kennung, str) or not kennung:
            kennung = new_id()
        eintrag = cls(
            id=kennung,
            art=art,
            text=text if isinstance(text, str) else "",
            bild=bild if isinstance(bild, str) else "",
            breite=_zahl(daten.get("breite")),
            hoehe=_zahl(daten.get("hoehe")),
            quelle=daten.get("quelle") if isinstance(daten.get("quelle"), str) else "",
            angepinnt=bool(daten.get("angepinnt", False)),
            gekuerzt=bool(daten.get("gekuerzt", False)),
            groesse=_zahl(daten.get("groesse")),
        )
        if art == ART_TEXT and not eintrag.text.strip():
            return None
        return eintrag

    # -- Anzeige ---------------------------------------------------------

    def titel(self) -> str:
        if self.art == ART_BILD:
            masse = f" {self.breite}x{self.hoehe}" if self.breite and self.hoehe else ""
            return f"Bild{masse}"
        erste = (self.text or "").strip().splitlines()[0] if self.text.strip() else ""
        return erste[:VORSCHAU_ZEICHEN] or "(leerer Text)"

    def vorschau(self) -> str:
        if self.art == ART_BILD:
            return f"Bild, {self.groesse} Bytes"
        rest = " ".join((self.text or "").split())
        if len(rest) > VORSCHAU_ZEICHEN:
            rest = rest[:VORSCHAU_ZEICHEN] + "…"
        return rest

    def als_text(self) -> str:
        """Was in die Zwischenablage zurueckgeht (nur Text)."""
        return self.text

    def dauerhaft(self) -> bool:
        """Bleibt der Eintrag beim Aufraeumen?"""
        return self.angepinnt


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def _zahl(wert: object) -> int:
    if isinstance(wert, int) and not isinstance(wert, bool) and wert >= 0:
        return wert
    return 0


@dataclass
class Verlauf:
    eintraege: list[Eintrag] = field(default_factory=list)

    # -- Reihenfolge -----------------------------------------------------

    def sortiert(self) -> list[Eintrag]:
        """Angepinnte zuerst (in ihrer Reihenfolge), dann die neuesten."""
        oben = [e for e in self.eintraege if e.angepinnt]
        rest = [e for e in self.eintraege if not e.angepinnt]
        return oben + rest

    def finde(self, kennung: str) -> Eintrag | None:
        for eintrag in self.eintraege:
            if eintrag.id == kennung:
                return eintrag
        return None

    def anzahl(self) -> int:
        return len(self.eintraege)

    # -- Aenderungen -----------------------------------------------------

    def hinzufuegen(self, eintrag: Eintrag) -> tuple[bool, str]:
        """Legt oben ab. Ein gleicher Text direkt oben wird nur nach vorn geholt."""
        if eintrag.art == ART_TEXT and not eintrag.text.strip():
            return False, "Leerer Text wird nicht gemerkt."
        if self.eintraege:
            oben = self.eintraege[0]
            if (oben.art == eintrag.art and oben.text == eintrag.text
                    and oben.bild == eintrag.bild):
                self.eintraege.pop(0)
                self.eintraege.insert(0, oben)
                oben.angepinnt = oben.angepinnt or eintrag.angepinnt
                return True, "War schon oben."
        if eintrag.art == ART_TEXT:
            if len(eintrag.text) > MAX_TEXT:
                eintrag.text = eintrag.text[:MAX_TEXT]
                eintrag.gekuerzt = True
            eintrag.groesse = eintrag.groesse or len(eintrag.text)
        self.eintraege.insert(0, eintrag)
        verdraengt = self.aufraeumen()
        if verdraengt:
            return True, f"{eintrag.titel()} gemerkt. Aeltester Eintrag entfernt."
        return True, f"{eintrag.titel()} gemerkt."

    def aufraeumen(self) -> bool:
        """Haelt den Verlauf bei 30. Gibt True, wenn etwas entfernt wurde."""
        entfernt = False
        while len(self.eintraege) > MAX_EINTRAEGE:
            for index in range(len(self.eintraege) - 1, -1, -1):
                if not self.eintraege[index].angepinnt:
                    del self.eintraege[index]
                    entfernt = True
                    break
            else:
                # Alles angepinnt: dann muss der letzte trotzdem weichen.
                self.eintraege.pop()
                entfernt = True
        return entfernt

    def pinnen(self, kennung: str, an: bool | None = None) -> tuple[bool, str]:
        eintrag = self.finde(kennung)
        if eintrag is None:
            return False, "Diesen Eintrag gibt es nicht."
        eintrag.angepinnt = (not eintrag.angepinnt) if an is None else bool(an)
        return True, ("Angepinnt." if eintrag.angepinnt else "Pin geloest.")

    def entfernen(self, kennung: str) -> tuple[bool, str]:
        for index, eintrag in enumerate(self.eintraege):
            if eintrag.id == kennung:
                del self.eintraege[index]
                return True, "Eintrag entfernt."
        return False, "Diesen Eintrag gibt es nicht."

    def leeren(self, mit_pins: bool = True) -> tuple[bool, str]:
        if not self.eintraege:
            return False, "Der Verlauf ist schon leer."
        if mit_pins:
            self.eintraege.clear()
            return True, "Alles geloescht."
        self.eintraege = [e for e in self.eintraege if e.angepinnt]
        return True, "Alles ausser den Pins geloescht."

    # -- Suche -----------------------------------------------------------

    def filtern(self, text: str = "") -> list[Eintrag]:
        """Tippen filtert. Leer zeigt alles, Pins zuerst."""
        suche = (text or "").strip().lower()
        if not suche:
            return self.sortiert()
        treffer = []
        for eintrag in self.sortiert():
            heu = f"{eintrag.titel()} {eintrag.vorschau()} {eintrag.quelle}".lower()
            if all(wort in heu for wort in suche.split()):
                treffer.append(eintrag)
        return treffer

    # -- Speichern -------------------------------------------------------

    def to_dict(self) -> dict[str, object]:
        return {
            "version": STATE_VERSION,
            "eintraege": [e.to_dict() for e in self.eintraege],
        }

    @classmethod
    def from_dict(cls, daten: object) -> "Verlauf":
        if not isinstance(daten, dict):
            return cls()
        roh = daten.get("eintraege")
        if not isinstance(roh, list):
            return cls()
        verlauf = cls()
        for teil in roh[:MAX_EINTRAEGE]:
            eintrag = Eintrag.from_dict(teil)
            if eintrag is not None:
                verlauf.eintraege.append(eintrag)
        return verlauf

    def als_dict(self) -> dict[str, object]:
        return {
            **self.to_dict(),
            "anzahl": self.anzahl(),
            "pins": sum(1 for e in self.eintraege if e.angepinnt),
            "arten": {
                ART_TEXT: sum(1 for e in self.eintraege if e.art == ART_TEXT),
                ART_BILD: sum(1 for e in self.eintraege if e.art == ART_BILD),
            },
        }


# --------------------------------------------------------------------------
# Geheimnisse erkennen
# --------------------------------------------------------------------------


def ist_ausgeschlossen(klasse: str, ausschluss: Sequence[str] = AUSSCHLUSS_KLASSEN) -> bool:
    """Ist die Fensterklasse in der Ausschlussliste?"""
    wert = (klasse or "").strip().lower()
    if not wert:
        return False
    return any(teil in wert for teil in (a.lower() for a in ausschluss))


def ziele_sind_geheim(ziele: Iterable[str]) -> bool:
    """Setzt das Passwortfeld seinen Hinweis in die Ziele?"""
    return any(ziel in GEHEIM_ZIELE for ziel in (z or "" for z in ziele))


def ziele_von(text: str) -> list[str]:
    return [z.strip() for z in (text or "").splitlines() if z.strip()]


# --------------------------------------------------------------------------
# Zwischenablage ueber xclip
# --------------------------------------------------------------------------


def _run_standard(cmd: Sequence[str], eingabe: str | None = None) -> tuple[int, str]:
    try:
        ergebnis = subprocess.run(
            list(cmd), input=eingabe, check=False, capture_output=True, text=True
        )
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def xclip_befehl(art: str = ART_TEXT) -> list[str]:
    """Der Befehl zum Lesen. Bilder kommen als PNG."""
    ziel = "image/png" if art == ART_BILD else "UTF8_STRING"
    return ["xclip", "-selection", "clipboard", "-t", ziel, "-o"]


def ziele_lesen(run: Runner | None = None) -> list[str]:
    """Die Ziele der aktuellen Zwischenablage. Leer, wenn xclip fehlt."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(
        ["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"]
    )
    return ziele_von(ausgabe) if code == 0 else []


def text_lesen(run: Runner | None = None) -> str:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(xclip_befehl(ART_TEXT))
    return ausgabe if code == 0 else ""


def bild_lesen(run: Runner | None = None) -> str:
    """Bild als base64. Leer, wenn keins da oder zu gross.

    xclip gibt PNG-Bytes aus. Mit ``run`` (Tests, Stubs) kommt schon base64.
    """
    if run is not None:
        code, ausgabe = run(xclip_befehl(ART_BILD))
        if code != 0 or not ausgabe.strip():
            return ""
        try:
            roh = base64.b64decode(ausgabe.strip(), validate=True)
        except (ValueError, TypeError):
            return ""
        if len(roh) > MAX_BILD_BYTES:
            return ""
        return base64.b64encode(roh).decode("ascii")
    try:
        ergebnis = subprocess.run(xclip_befehl(ART_BILD), check=False, capture_output=True)
    except (FileNotFoundError, PermissionError, OSError):
        return ""
    roh = ergebnis.stdout or b""
    if ergebnis.returncode != 0 or not roh or len(roh) > MAX_BILD_BYTES:
        return ""
    return base64.b64encode(roh).decode("ascii")


def text_kopieren(text: str, run: Runner | None = None) -> tuple[bool, str]:
    """Legt Text in die Zwischenablage zurueck."""
    ausfuehren = run or _run_standard
    code, _ = ausfuehren(["xclip", "-selection", "clipboard", "-i"], text)
    if code != 0:
        return False, "xclip konnte den Text nicht setzen."
    return True, "In die Zwischenablage kopiert."


def dienst_klasse(run: Runner | None = None) -> str:
    """Fensterklasse des aktiven Fensters, wenn xdotool da ist."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(["xdotool", "getactivewindow", "getwindowclassname"])
    return ausgabe.strip() if code == 0 else ""


# --------------------------------------------------------------------------
# Aufnahme
# --------------------------------------------------------------------------


def eintrag_aus_zwischenablage(run: Runner | None = None,
                               klasse: str | None = None) -> tuple[Eintrag | None, str]:
    """Liest die Zwischenablage und macht daraus einen Eintrag. Oder nicht."""
    ziele = ziele_lesen(run)
    if ziele_sind_geheim(ziele):
        return None, GEHEIM_HINWEIS
    fenster = dienst_klasse(run) if klasse is None else klasse
    if ist_ausgeschlossen(fenster):
        return None, f"{GEHEIM_HINWEIS} ({fenster})"
    if any(z.startswith("image/") for z in ziele):
        bild = bild_lesen(run)
        if bild:
            return Eintrag(id=new_id(), art=ART_BILD, bild=bild,
                           quelle=fenster, groesse=len(bild) * 3 // 4), "Bild gemerkt."
        return None, "Bild ist zu gross oder nicht lesbar."
    text = text_lesen(run)
    if not text.strip():
        return None, "Die Zwischenablage ist leer."
    eintrag = Eintrag(id=new_id(), art=ART_TEXT, text=text, quelle=fenster,
                      groesse=len(text))
    if len(text) > MAX_TEXT:
        eintrag.text = text[:MAX_TEXT]
        eintrag.gekuerzt = True
    return eintrag, "Text gemerkt."


def aufnehmen(verlauf: Verlauf, run: Runner | None = None,
              klasse: str | None = None) -> tuple[bool, str]:
    """Einmal die Zwischenablage pruefen und in den Verlauf legen."""
    eintrag, meldung = eintrag_aus_zwischenablage(run, klasse)
    if eintrag is None:
        return False, meldung
    ok, text = verlauf.hinzufuegen(eintrag)
    return ok, text


# --------------------------------------------------------------------------
# EVE
# --------------------------------------------------------------------------


def eve_frage(eintrag: Eintrag, frage: str = "") -> str:
    """Der Text, den EVE bekommt. Der Ausschnitt bleibt kurz."""
    inhalt = eintrag.text if eintrag.art == ART_TEXT else "(Bild aus der Zwischenablage)"
    ausschnitt = " ".join(inhalt.split())[:800]
    frage = (frage or "").strip()
    if frage:
        return f"{frage}\n\nAus der Zwischenablage:\n{ausschnitt}"
    return f"Was ist das? Erklaere kurz.\n\nAus der Zwischenablage:\n{ausschnitt}"


def an_eve(eintrag: Eintrag, frage: str = "", schreiben: Callable[[str], object] | None = None
           ) -> tuple[bool, str]:
    """Schreibt die Frage in die EVE-Anfrage. Das Fenster liest sie gleich."""
    text = eve_frage(eintrag, frage)
    if schreiben is None:
        from . import eve

        schreiben = eve.anfrage_schreiben
    try:
        schreiben(text)
    except OSError:
        return False, "Die EVE-Anfrage liess sich nicht schreiben."
    return True, "An EVE gegeben."


# --------------------------------------------------------------------------
# Speichern
# --------------------------------------------------------------------------


def state_path(pfad: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if pfad:
        return Path(pfad)
    werte = os.environ if env is None else env
    aus_env = werte.get(STATE_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / STATE_RELPATH


def _lesen(pfad: Path) -> dict[str, object]:
    try:
        roh = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return roh if isinstance(roh, dict) else {}


def speichern(verlauf: Verlauf, pfad: str | Path | None = None,
              env: Mapping[str, str] | None = None) -> Path:
    ziel = state_path(pfad, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".zwischenablage-", suffix=".json", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            json.dump(verlauf.to_dict(), datei, indent=2, ensure_ascii=False)
            datei.write("\n")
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


def laden(pfad: str | Path | None = None,
          env: Mapping[str, str] | None = None) -> Verlauf:
    """Der gespeicherte Verlauf. Fehlt die Datei, ist er leer."""
    return Verlauf.from_dict(_lesen(state_path(pfad, env)))


def loeschen(pfad: str | Path | None = None,
             env: Mapping[str, str] | None = None) -> bool:
    """Loescht die Verlaufsdatei. True, wenn sie weg ist."""
    ziel = state_path(pfad, env)
    try:
        ziel.unlink()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


# --------------------------------------------------------------------------
# Tastenkuerzel und Profil
# --------------------------------------------------------------------------


def kurzbefehl_setzen(run: Runner | None = None, befehl: str = START_BEFEHL) -> tuple[bool, str]:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([
        "xfconf-query", "-c", "xfce4-keyboard-shortcuts",
        "-p", XFCONF_BEFEHL, "-s", befehl,
    ])
    if code != 0:
        return False, f"xfconf-query ist gescheitert: {(ausgabe or '').strip()}"
    return True, f"{KURZBEFEHL} oeffnet den Zwischenablage-Verlauf."


def profil_erlaubt(profil: str) -> tuple[bool, str]:
    """Im Arbeitsplatz sichtbar, im Feierabend gesperrt."""
    if profil == "arbeit":
        return True, "Arbeitsplatz: der Zwischenablage-Verlauf ist da."
    return False, FEIERABEND_HINWEIS
