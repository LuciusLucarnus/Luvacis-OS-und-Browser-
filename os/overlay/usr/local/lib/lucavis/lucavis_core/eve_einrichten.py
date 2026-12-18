"""EVE einrichten: Ollama pruefen, Modell holen, Schluessel setzen. Kein GTK.

Das Fenster ``lucavis-eve-einrichten`` benutzt nur diese Datei. Sie entscheidet
in drei Schritten, was fehlt:

1. Ollama antwortet nicht: der genaue Befehl zum Installieren.
2. Ollama antwortet, das Modell fehlt: ``ollama pull <modell>``, mit Groesse
   vorher und Abbruch jederzeit.
3. Das Modell ist da: fertig.

Der zweite Weg (eigener Endpoint, eigener Key) liegt in ``speichern`` und
``key_pruefen``. Der Key geht in den Schluesselbund, nie in die Datei.

Alles hier ist ohne Bildschirm pruefbar. Netz nur auf Aufruf, immer mit
Zeitgrenze.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Iterator, Sequence

from . import eve

SCHRITT_OLLAMA = "ollama"
SCHRITT_MODELL = "modell"
SCHRITT_FERTIG = "fertig"
SCHRITTE = (SCHRITT_OLLAMA, SCHRITT_MODELL, SCHRITT_FERTIG)

EMPFEHLUNG = eve.MODELL_STANDARD
MODELL_GROESSE = "4,9 GB"
MODELL_GROESSE_QUELLE = "ollama.com/library/llama3.1:8b, Stand 9.12.2026"
INSTALL_BEFEHL = "curl -fsSL ollama.com/install.sh | sh"
START_BEFEHL = "ollama serve"
DOWNLOAD_SEITE = "https://ollama.com/download"
PRUEF_FRAGE = "Antworte mit einem kurzen Satz. Sag dabei: EVE ist bereit."
BEISPIEL = "Was kann Lucavis?"
KEY_FEHLT = "Kein Key im Schluesselbund. Ohne Key fragt EVE den Endpoint ohne Anmeldung."

INSTALL_TEXT = (
    "Ollama ist nicht erreichbar. Ollama ist ein Programm, das Modelle lokal "
    "ausfuehrt. Es braucht kein Konto und schickt nichts ins Netz, ausser dem "
    "Modell-Download.",
    "So installieren: diesen Befehl im Terminal ausfuehren.",
)
START_TEXT = (
    "Danach Ollama starten. Der Befehl bleibt im Terminal offen; das ist normal.",
)


@dataclass(frozen=True)
class Zustand:
    """Was EVE braucht, in einem Stueck. Nur gelesen, nichts geaendert."""

    cfg: eve.Konfiguration
    erreichbar: bool = False
    modell_da: bool = False
    modelle: tuple[str, ...] = ()
    empfohlen_da: bool = False
    groesse: str = MODELL_GROESSE
    fehler: str = ""
    hinweis: str = ""

    def schritt(self) -> str:
        if not self.erreichbar:
            return SCHRITT_OLLAMA
        if not self.modell_da:
            return SCHRITT_MODELL
        return SCHRITT_FERTIG

    def als_dict(self) -> dict[str, object]:
        return {
            **self.cfg.to_dict(),
            "schritt": self.schritt(),
            "erreichbar": self.erreichbar,
            "modell_da": self.modell_da,
            "empfohlen_da": self.empfohlen_da,
            "modelle": list(self.modelle),
            "empfehlung": EMPFEHLUNG,
            "groesse": self.groesse,
            "fehler": self.fehler,
            "hinweis": self.hinweis,
        }

    def als_text(self) -> list[str]:
        if self.schritt() == SCHRITT_OLLAMA:
            zeilen = [f"Ollama antwortet nicht an {self.cfg.endpoint}."]
            if self.fehler:
                zeilen.append(self.fehler)
            return [
                *zeilen,
                INSTALL_TEXT[0],
                f"Befehl: {INSTALL_BEFEHL}",
                START_TEXT[0],
                f"Danach: {START_BEFEHL}",
            ]
        if self.schritt() == SCHRITT_MODELL:
            zeilen = [
                f"Ollama laeuft an {self.cfg.endpoint}.",
                f"Modell {self.cfg.modell} fehlt.",
                f"Empfohlen: {EMPFEHLUNG}, etwa {self.groesse} Download.",
            ]
            if self.modelle:
                zeilen.append("Vorhanden: " + ", ".join(self.modelle) + ".")
            zeilen.append(f"Holen: ollama pull {self.cfg.modell}")
            return zeilen
        return [
            f"EVE ist bereit: {self.cfg.modell} an {self.cfg.endpoint}.",
            f"Beispiel: {BEISPIEL}",
        ]


def empfohlen(name: str) -> bool:
    """Ist das die empfohlene Modellfamilie?"""
    return name == EMPFEHLUNG or name.startswith(EMPFEHLUNG.split(":")[0] + ":")


def modelle_sortiert(namen: Sequence[str]) -> list[str]:
    """Empfehlung zuerst, der Rest alphabetisch, ohne Doppel."""
    eindeutig = list(dict.fromkeys(n for n in namen if isinstance(n, str) and n.strip()))
    vorne = [n for n in eindeutig if empfohlen(n)]
    rest = sorted(n for n in eindeutig if not empfohlen(n))
    return vorne + rest


def zustand(cfg: eve.Konfiguration | None = None, transport: eve.Transport | None = None,
            key: str = "") -> Zustand:
    """Prueft Endpoint und Modell. Aendert nichts."""
    konfiguration = cfg or eve.load()
    lage = eve.lage(konfiguration, transport, key)
    namen = tuple(modelle_sortiert(lage.texte))
    return Zustand(
        cfg=konfiguration,
        erreichbar=lage.erreichbar,
        modell_da=lage.modell_da,
        modelle=namen,
        empfohlen_da=any(empfohlen(n) for n in namen),
        fehler=lage.fehler,
        hinweis=lage.hinweis,
    )


def braucht_einrichtung(cfg: eve.Konfiguration | None = None,
                        transport: eve.Transport | None = None, key: str = "") -> bool:
    """True, wenn EVE noch kein Modell erreicht."""
    return zustand(cfg, transport, key).schritt() != SCHRITT_FERTIG


def installations_text() -> list[str]:
    """Die ehrliche Erklaerung fuer Schritt 2, ohne Netz und ohne Annahmen."""
    return [*INSTALL_TEXT, f"  {INSTALL_BEFEHL}", START_TEXT[0], f"  {START_BEFEHL}"]


def befehl_kopieren() -> str:
    """Genau das, was 'Befehl kopieren' in die Zwischenablage legt."""
    return INSTALL_BEFEHL


def start_befehl() -> str:
    return START_BEFEHL


def download_seite() -> str:
    return DOWNLOAD_SEITE


def pull_befehl(modell: str) -> list[str]:
    """Der Befehl fuer das Modell. Leerer Name faellt auf die Empfehlung zurueck."""
    name = (modell or "").strip() or EMPFEHLUNG
    return ["ollama", "pull", name]


def groesse_text(modell: str) -> str:
    """Groesse vor dem Download. Nur fuer die Empfehlung bekannt."""
    if empfohlen(modell or EMPFEHLUNG):
        return f"etwa {MODELL_GROESSE} ({MODELL_GROESSE_QUELLE})"
    return "Groesse unbekannt, ollama.com/library zeigt sie an"


def prozent(zeile: str) -> int | None:
    """Liest 'pulling 42%' aus einer Zeile. Sonst None."""
    treffer = re.search(r"(\d{1,3})\s*%", zeile or "")
    if not treffer:
        return None
    wert = int(treffer.group(1))
    return wert if 0 <= wert <= 100 else None


def ollama_da() -> bool:
    """Ist der Befehl ollama installiert? Nur fuer den Hinweis im Fenster."""
    return shutil.which("ollama") is not None


class PullLauf:
    """Startet ``ollama pull`` und liest die Ausgabe. Abbrechen ist jederzeit da."""

    def __init__(self, modell: str, prozess: "subprocess.Popen[str] | None" = None) -> None:
        self.modell = (modell or "").strip() or EMPFEHLUNG
        self.befehl = pull_befehl(self.modell)
        self._prozess = prozess
        self._gestartet = prozess is not None
        self.abgebrochen = False

    @property
    def prozess(self) -> "subprocess.Popen[str] | None":
        return self._prozess

    def starten(self) -> "PullLauf":
        if self._prozess is None:
            self._prozess = subprocess.Popen(
                self.befehl,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        self._gestartet = True
        return self

    def zeilen(self) -> Iterator[str]:
        """Ausgabe Zeile fuer Zeile, bis der Prozess endet oder abgebrochen wird."""
        if self._prozess is None:
            return iter(())
        assert self._prozess.stdout is not None
        for zeile in self._prozess.stdout:
            yield zeile.rstrip("\n")
        self._prozess.wait()

    def abbrechen(self) -> None:
        """Beendet den Download. Danach bleibt ein halbes Modell auf der Platte."""
        self.abgebrochen = True
        if self._prozess is None or self._prozess.poll() is not None:
            return
        self._prozess.terminate()
        try:
            self._prozess.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._prozess.kill()
            self._prozess.wait(timeout=5)

    def warte(self) -> int:
        if self._prozess is None:
            return 1
        return self._prozess.wait()

    def fertig(self) -> bool:
        return self._prozess is not None and self._prozess.poll() == 0 and not self.abgebrochen


def key_pruefen(cfg: eve.Konfiguration, key: str = "",
                transport: eve.Transport | None = None) -> eve.Antwort:
    """Ein echter Testaufruf. Die Antwort oder der Fehler gehen im Klartext zurueck."""
    return eve.frage(cfg, (), PRUEF_FRAGE, transport=transport, key=key)


def speichern(cfg: eve.Konfiguration, key: str = "",
              run: eve.Runner | None = None) -> tuple[bool, str, str]:
    """Schreibt die Konfiguration und legt den Key in den Schluesselbund.

    Gibt (ok, Meldung zur Datei, Meldung zum Key) zurueck. Der Key wird nie in
    die Datei geschrieben.
    """
    ziel = eve.save(cfg)
    datei_text = f"Gespeichert: {ziel}. Modell {cfg.modell}, Endpoint {cfg.endpoint}."
    if not (key or "").strip():
        return True, datei_text, "Kein Key eingegeben."
    ok, meldung = eve.schluessel_setzen(key, run)
    if ok:
        return True, datei_text, "Key im Schluesselbund gespeichert."
    return False, datei_text, meldung


def key_status(run: eve.Runner | None = None) -> str:
    return eve.schluessel_status(run)


def bereit_text(cfg: eve.Konfiguration) -> list[str]:
    """Die Zusammenfassung nach dem letzten Schritt."""
    return [
        "EVE ist bereit.",
        f"Modell: {cfg.modell}",
        f"Endpoint: {cfg.endpoint}",
        f"Zum Ausprobieren: {BEISPIEL}",
    ]


def profil_ok(profil_name: str) -> tuple[bool, str]:
    """Profilregel wie bei EVE selbst."""
    return eve.profil_erlaubt(profil_name)
