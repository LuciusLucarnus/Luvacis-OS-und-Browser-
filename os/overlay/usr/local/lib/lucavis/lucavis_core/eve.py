"""EVE: der Lucavis-Assistent. Kein GTK, kein Netz ohne ausdruecklichen Aufruf.

EVE spricht mit einem Modell auf derselben Maschine. Standard ist Ollama unter
http://localhost:11434 mit dem Modell llama3.1:8b. Wer will, traegt einen
OpenAI-kompatiblen Endpoint ein. Der Key liegt nur im Schluesselbund
(secret-tool), nie in der Konfiguration.

Diese Datei enthaelt alles, was ohne Bildschirm pruefbar ist:

* Konfiguration lesen und schreiben (~/.config/lucavis/eve.conf)
* Schluessel im Schluesselbund setzen, holen, loeschen
* Modell fragen, mit und ohne Fluss (Streaming)
* Lage pruefen: laeuft Ollama, ist das Modell da
* Kontext bauen: Zwischenablage, Dateien, getippter Text
* Tastenkuerzel Ctrl+Alt+A ueber xfconf, wie bei der Suche
"""

from __future__ import annotations

import configparser
import json
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Iterator, Mapping, Sequence

CONFIG_RELPATH = ".config/lucavis/eve.conf"
CONFIG_ENV = "LUCAVIS_EVE_CONFIG"
CONFIG_VERSION = 1

ENDPOINT_STANDARD = "http://localhost:11434"
MODELL_STANDARD = "llama3.1:8b"
ART_OLLAMA = "ollama"
ART_OPENAI = "openai"
ARTEN: tuple[str, ...] = (ART_OLLAMA, ART_OPENAI)

MAX_VERLAUF = 40
MAX_FRAGE = 8000
MAX_KONTEXT = 24000
MAX_DATEI_BYTES = 12000
MAX_DATEIEN = 3
TIMEOUT = 120.0

KURZBEFEHL = "Ctrl+Alt+A"
XFCONF_BEFEHL = "/commands/custom/<Primary><Alt>a"
TOGGLE_BEFEHL = "lucavis-eve --toggle"
ANFRAGE_NAME = "eve-anfrage"
# Ein zweiter Aufruf ohne Frage will nur das Fenster nach vorn holen.
TOGGLE_TEXT = "\x00toggle"

SCHLUESSEL_DIENST = "lucavis-eve"
SCHLUESSEL_LABEL = "Lucavis EVE"

OLLAMA_HINWEIS = (
    "Ollama starten: `ollama serve`. Installieren: https://ollama.com/download. "
    "Ohne lokales Modell braucht EVE einen eigenen Endpoint."
)
MODELL_HINWEIS = "Modell holen: `ollama pull llama3.1:8b`."
KEIN_MODELL = "Kein Modell erreichbar."
FEIERABEND_HINWEIS = (
    "EVE ist im Feierabend gesperrt. Wechsle zum Arbeitsplatz, dann ist EVE da."
)

SYSTEM_PROMPT = (
    "Du bist EVE, der Assistent von Lucavis. Antworte kurz, klar und auf "
    "Deutsch. Du laeufst auf dem Rechner des Benutzers. Sage ehrlich, wenn du "
    "etwas nicht weisst. Du hast kein Netzwerk, ausser der Benutzer gibt Texte "
    "oder Dateien mit."
)

Runner = Callable[..., "tuple[int, str]"]
Transport = Callable[[str, "dict[str, object] | None", "dict[str, str]", float],
                     "tuple[int, str]"]


@dataclass(frozen=True)
class Konfiguration:
    version: int = CONFIG_VERSION
    endpoint: str = ENDPOINT_STANDARD
    modell: str = MODELL_STANDARD
    art: str = ART_OLLAMA

    def to_dict(self) -> dict[str, object]:
        return {
            "version": self.version,
            "endpoint": self.endpoint,
            "modell": self.modell,
            "art": self.art,
        }

    def with_(self, **changes: object) -> "Konfiguration":
        return Konfiguration(
            version=self.version,
            endpoint=str(changes.get("endpoint", self.endpoint)),
            modell=str(changes.get("modell", self.modell)),
            art=str(changes.get("art", self.art)),
        )


@dataclass(frozen=True)
class Nachricht:
    rolle: str
    text: str

    def to_dict(self) -> dict[str, str]:
        return {"role": self.rolle, "content": self.text}


@dataclass(frozen=True)
class Antwort:
    """Was EVE zurueckgibt. ok=False heisst: das Modell hat nicht geantwortet."""

    text: str = ""
    ok: bool = False
    fehler: str = ""
    hinweis: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "ok": self.ok,
            "fehler": self.fehler,
            "hinweis": self.hinweis,
        }


@dataclass(frozen=True)
class Lage:
    """Zustand des Modells, ohne etwas zu aendern."""

    erreichbar: bool = False
    modell_da: bool = False
    texte: tuple[str, ...] = ()
    fehler: str = ""
    hinweis: str = ""

    def als_text(self) -> list[str]:
        if not self.erreichbar:
            return [KEIN_MODELL, self.fehler or "Der Endpoint antwortet nicht.", self.hinweis]
        if not self.modell_da:
            return [f"Modell fehlt: {self.fehler or 'nicht in der Liste'}. {self.hinweis}"]
        return ["Modell ist bereit."]


class EveFehler(Exception):
    """Ein Fehler, den das Fenster anzeigen kann, ohne abzustuerzen."""

    def __init__(self, text: str, hinweis: str = "") -> None:
        super().__init__(text)
        self.text = text
        self.hinweis = hinweis


# --------------------------------------------------------------------------
# Konfiguration
# --------------------------------------------------------------------------


def config_path(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Path:
    if path:
        return Path(path)
    werte = os.environ if env is None else env
    aus_env = werte.get(CONFIG_ENV)
    if aus_env:
        return Path(aus_env)
    heim = werte.get("HOME") or str(Path.home())
    return Path(heim) / CONFIG_RELPATH


def normalisiere_endpoint(raw: object) -> str:
    """Nur http und https. Sonst bleibt der Standard."""
    if isinstance(raw, str):
        text = raw.strip().rstrip("/")
        if text.startswith(("http://", "https://")) and len(text) > len("https://"):
            return text
    return ENDPOINT_STANDARD


def normalisiere_modell(raw: object) -> str:
    if isinstance(raw, str):
        text = " ".join(raw.split())
        if text and len(text) <= 120:
            return text
    return MODELL_STANDARD


def normalisiere_art(raw: object, endpoint: str = ENDPOINT_STANDARD) -> str:
    if isinstance(raw, str):
        text = raw.strip().lower()
        if text in ARTEN:
            return text
    # Ein Endpoint mit /v1 ist meist OpenAI-kompatibel.
    if endpoint.rstrip("/").endswith("/v1"):
        return ART_OPENAI
    return ART_OLLAMA


def load(path: str | Path | None = None, env: Mapping[str, str] | None = None) -> Konfiguration:
    """Liest eve.conf. Fehlende oder kaputte Datei gibt sichere Standardwerte."""
    ziel = config_path(path, env)
    leser = configparser.ConfigParser()
    try:
        with ziel.open("r", encoding="utf-8") as datei:
            leser.read_file(datei)
    except (OSError, configparser.Error, UnicodeDecodeError):
        return Konfiguration()
    if not leser.has_section("eve"):
        return Konfiguration()
    abschnitt = leser["eve"]
    endpoint = normalisiere_endpoint(abschnitt.get("endpoint", ENDPOINT_STANDARD))
    modell = normalisiere_modell(abschnitt.get("modell", MODELL_STANDARD))
    art = normalisiere_art(abschnitt.get("art", ""), endpoint)
    return Konfiguration(endpoint=endpoint, modell=modell, art=art)


def save(cfg: Konfiguration, path: str | Path | None = None,
         env: Mapping[str, str] | None = None) -> Path:
    ziel = config_path(path, env)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    leser = configparser.ConfigParser()
    leser["eve"] = {
        "version": str(CONFIG_VERSION),
        "endpoint": cfg.endpoint,
        "modell": cfg.modell,
        "art": cfg.art,
    }
    fd, tmp = tempfile.mkstemp(prefix=".eve-", suffix=".conf", dir=str(ziel.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as datei:
            leser.write(datei)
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


# --------------------------------------------------------------------------
# Schluessel im Schluesselbund
# --------------------------------------------------------------------------


def _run_standard(cmd: Sequence[str], eingabe: str | None = None) -> tuple[int, str]:
    try:
        ergebnis = subprocess.run(
            list(cmd), input=eingabe, check=False, capture_output=True, text=True
        )
    except (FileNotFoundError, PermissionError, OSError):
        return 127, ""
    return ergebnis.returncode, ergebnis.stdout


def schluessel_setzen(key: str, run: Runner | None = None) -> tuple[bool, str]:
    """Legt den Key im Schluesselbund ab. Der Key wird nie geschrieben."""
    if not key or not key.strip():
        return False, "Der Key ist leer."
    ausfuehren = run or _run_standard
    code, _ = ausfuehren(
        ["secret-tool", "store", "--label", SCHLUESSEL_LABEL, "dienst", SCHLUESSEL_DIENST],
        key.strip(),
    )
    if code != 0:
        return False, "secret-tool ist nicht da oder der Schluesselbund ist gesperrt."
    return True, "Key im Schluesselbund gespeichert."


def schluessel_holen(run: Runner | None = None) -> tuple[str, str]:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren(["secret-tool", "lookup", "dienst", SCHLUESSEL_DIENST])
    if code != 0:
        return "", "kein Schluessel im Schluesselbund"
    return (ausgabe or "").strip(), ""


def schluessel_loeschen(run: Runner | None = None) -> tuple[bool, str]:
    ausfuehren = run or _run_standard
    code, _ = ausfuehren(["secret-tool", "clear", "dienst", SCHLUESSEL_DIENST])
    if code != 0:
        return False, "secret-tool konnte den Key nicht loeschen."
    return True, "Key geloescht."


def schluessel_status(run: Runner | None = None) -> str:
    key, fehler = schluessel_holen(run)
    if key:
        return "Key: im Schluesselbund."
    return "Key: keiner." if "kein Schluessel" in fehler or not fehler else f"Key: {fehler}."


# --------------------------------------------------------------------------
# Netz: nur auf Aufruf, immer mit Zeitgrenze
# --------------------------------------------------------------------------


def urlopen_transport(
    url: str,
    payload: dict[str, object] | None,
    headers: dict[str, str],
    timeout: float,
) -> tuple[int, str]:
    daten = None
    kopf = {"Content-Type": "application/json", **headers}
    if payload is not None:
        daten = json.dumps(payload).encode("utf-8")
    anfrage = urllib.request.Request(url, data=daten, headers=kopf,
                                     method="POST" if daten else "GET")
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            return antwort.status, antwort.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as fehler:
        return fehler.code, fehler.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as fehler:
        return 0, str(fehler)


def _headers(cfg: Konfiguration, key: str) -> dict[str, str]:
    if cfg.art == ART_OPENAI and key:
        return {"Authorization": f"Bearer {key}"}
    return {}


def _daten_pfad(cfg: Konfiguration) -> str:
    return "/chat/completions" if cfg.art == ART_OPENAI else "/api/chat"


def modelle(cfg: Konfiguration, transport: Transport | None = None,
            key: str = "") -> tuple[list[str], str]:
    """Liste der Modelle am Endpoint. Leer plus Fehlertext, wenn nichts geht."""
    ausfuehren = transport or urlopen_transport
    pfad = "/models" if cfg.art == ART_OPENAI else "/api/tags"
    code, roh = ausfuehren(cfg.endpoint + pfad, None, _headers(cfg, key), 5.0)
    if code == 0:
        return [], "Endpoint antwortet nicht."
    if code >= 400:
        return [], f"Endpoint meldet HTTP {code}."
    try:
        daten = json.loads(roh)
    except (json.JSONDecodeError, TypeError):
        return [], "Antwort ist kein JSON."
    namen: list[str] = []
    if isinstance(daten, dict):
        for eintrag in daten.get("models", []) or []:
            if isinstance(eintrag, dict):
                for feld in ("name", "model", "id"):
                    if isinstance(eintrag.get(feld), str):
                        namen.append(eintrag[feld])
                        break
        for eintrag in daten.get("data", []) or []:
            if isinstance(eintrag, dict) and isinstance(eintrag.get("id"), str):
                namen.append(eintrag["id"])
    return namen, ""


def lage(cfg: Konfiguration, transport: Transport | None = None,
         key: str = "") -> Lage:
    ausfuehren = transport or urlopen_transport
    pfad = "/models" if cfg.art == ART_OPENAI else "/api/tags"
    code, roh = ausfuehren(cfg.endpoint + pfad, None, _headers(cfg, key), 5.0)
    if code == 0:
        return Lage(
            erreichbar=False,
            fehler=f"{cfg.endpoint} antwortet nicht.",
            hinweis=OLLAMA_HINWEIS,
        )
    if code >= 400:
        return Lage(
            erreichbar=False,
            fehler=f"{cfg.endpoint} meldet HTTP {code}.",
            hinweis=OLLAMA_HINWEIS,
        )
    namen, fehler = modelle(cfg, ausfuehren, key)
    if fehler:
        return Lage(erreichbar=True, fehler=fehler, hinweis=OLLAMA_HINWEIS)
    da = any(name == cfg.modell or name.startswith(cfg.modell + ":") for name in namen)
    return Lage(
        erreichbar=True,
        modell_da=da,
        texte=tuple(namen),
        fehler="" if da else f"{cfg.modell} ist nicht geladen.",
        hinweis="" if da else MODELL_HINWEIS,
    )


# --------------------------------------------------------------------------
# Kontext: Zwischenablage, Dateien, getippter Text
# --------------------------------------------------------------------------


def kontext_text(zwischenablage: object = "", dateien: Iterable[str] = (), notiz: object = "") -> str:
    """Baut den Kontextblock. Leere Teile fallen weg. Grenzen werden gekuerzt."""
    teile: list[str] = []
    ablage = str(zwischenablage or "").strip()
    if ablage:
        teile.append("Zwischenablage:\n" + ablage[:MAX_KONTEXT // 3])
    for nummer, eintrag in enumerate(list(dateien)[:MAX_DATEIEN], start=1):
        text, fehler = datei_lesen(eintrag)
        if fehler:
            teile.append(f"Datei {nummer} ({eintrag}): {fehler}")
        else:
            teile.append(f"Datei {nummer} ({eintrag}):\n{text}")
    getippt = str(notiz or "").strip()
    if getippt:
        teile.append("Getippter Text:\n" + getippt[:MAX_KONTEXT // 3])
    return "\n\n".join(teile)[:MAX_KONTEXT]


def datei_lesen(pfad: str | Path, max_bytes: int = MAX_DATEI_BYTES) -> tuple[str, str]:
    """Text aus einer Datei. Binaeres und Unlesbares gibt einen klaren Fehler."""
    ziel = Path(pfad)
    try:
        if not ziel.is_file():
            return "", "keine Datei"
        roh = ziel.read_bytes()[:max_bytes]
    except OSError as fehler:
        return "", f"nicht lesbar: {fehler.strerror or fehler}"
    try:
        text = roh.decode("utf-8")
    except UnicodeDecodeError:
        return "", "kein Text (binaer)"
    return text, ""


def verlauf_anhaengen(
    verlauf: Sequence[Nachricht], rolle: str, text: str, max_nachrichten: int = MAX_VERLAUF
) -> tuple[Nachricht, ...]:
    """Haengt eine Nachricht an und haelt den Verlauf kurz."""
    if rolle not in ("user", "assistant"):
        return tuple(verlauf)
    neu = tuple(verlauf) + (Nachricht(rolle, str(text)[:MAX_FRAGE]),)
    return neu[-max_nachrichten:]


def anfrage_bauen(
    cfg: Konfiguration,
    verlauf: Sequence[Nachricht],
    frage: str,
    kontext: str = "",
    strom: bool = False,
) -> dict[str, object]:
    """Der JSON-Koerper fuer Ollama oder einen OpenAI-kompatiblen Endpoint."""
    system = SYSTEM_PROMPT
    if kontext:
        system += "\n\nKontext vom Benutzer:\n" + kontext
    nachrichten = [{"role": "system", "content": system}]
    nachrichten.extend(n.to_dict() for n in verlauf)
    nachrichten.append({"role": "user", "content": str(frage)[:MAX_FRAGE]})
    if cfg.art == ART_OPENAI:
        return {
            "model": cfg.modell,
            "messages": nachrichten,
            "temperature": 0.7,
            "stream": bool(strom),
        }
    return {"model": cfg.modell, "messages": nachrichten, "stream": bool(strom)}


def antwort_lesen(cfg: Konfiguration, roh: str) -> str:
    """Text aus der Antwort. Unbekanntes Format gibt einen leeren Text."""
    try:
        daten = json.loads(roh)
    except (json.JSONDecodeError, TypeError):
        return ""
    if not isinstance(daten, dict):
        return ""
    if cfg.art == ART_OPENAI:
        auswahl = daten.get("choices")
        if isinstance(auswahl, list) and auswahl:
            eins = auswahl[0]
            if isinstance(eins, dict):
                nachricht = eins.get("message")
                if isinstance(nachricht, dict) and isinstance(nachricht.get("content"), str):
                    return nachricht["content"].strip()
                if isinstance(eins.get("text"), str):
                    return eins["text"].strip()
        return ""
    nachricht = daten.get("message")
    if isinstance(nachricht, dict) and isinstance(nachricht.get("content"), str):
        return nachricht["content"].strip()
    if isinstance(daten.get("response"), str):
        return daten["response"].strip()
    return ""


def frage(
    cfg: Konfiguration,
    verlauf: Sequence[Nachricht],
    text: str,
    kontext: str = "",
    transport: Transport | None = None,
    key: str = "",
) -> Antwort:
    """Eine Frage an das Modell. Gibt immer eine Antwort, auch bei Fehlern."""
    if not str(text).strip():
        return Antwort(fehler="Die Frage ist leer.")
    ausfuehren = transport or urlopen_transport
    koerper = anfrage_bauen(cfg, verlauf, text, kontext)
    code, roh = ausfuehren(cfg.endpoint + _daten_pfad(cfg), koerper, _headers(cfg, key), TIMEOUT)
    if code == 0:
        return Antwort(
            fehler=f"{cfg.endpoint} antwortet nicht.",
            hinweis=OLLAMA_HINWEIS,
        )
    if code >= 400:
        return Antwort(
            fehler=f"Das Modell meldet HTTP {code}.",
            hinweis=roh.strip()[:300] or MODELL_HINWEIS,
        )
    antwort = antwort_lesen(cfg, roh)
    if not antwort:
        return Antwort(
            fehler="Die Antwort ist leer.",
            hinweis="Modell und Endpoint in den Einstellungen pruefen.",
        )
    return Antwort(text=antwort, ok=True)


def stream_texte(zeilen: Iterable[str], art: str = ART_OLLAMA) -> Iterator[str]:
    """Liest Stuecke aus einer Antwort im Fluss (eine JSON-Zeile je Stueck)."""
    for zeile in zeilen:
        text = (zeile or "").strip()
        if not text:
            continue
        try:
            daten = json.loads(text)
        except json.JSONDecodeError:
            continue
        if not isinstance(daten, dict):
            continue
        if art == ART_OPENAI:
            auswahl = daten.get("choices")
            if isinstance(auswahl, list) and auswahl and isinstance(auswahl[0], dict):
                delta = auswahl[0].get("delta")
                if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                    if delta["content"]:
                        yield delta["content"]
            continue
        nachricht = daten.get("message")
        if isinstance(nachricht, dict) and isinstance(nachricht.get("content"), str):
            if nachricht["content"]:
                yield nachricht["content"]
        elif isinstance(daten.get("response"), str) and daten["response"]:
            yield daten["response"]


def urlopen_zeilen(
    url: str,
    payload: dict[str, object] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = TIMEOUT,
) -> Iterator[str]:
    """Oeffnet eine Antwort und gibt sie Zeile fuer Zeile weiter (NDJSON)."""
    kopf = {"Content-Type": "application/json", **(headers or {})}
    daten = json.dumps(payload).encode("utf-8") if payload is not None else None
    anfrage = urllib.request.Request(url, data=daten, headers=kopf,
                                     method="POST" if daten else "GET")
    try:
        antwort = urllib.request.urlopen(anfrage, timeout=timeout)
    except urllib.error.HTTPError as fehler:
        raise EveFehler(f"Das Modell meldet HTTP {fehler.code}.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise EveFehler(f"{url} antwortet nicht.", OLLAMA_HINWEIS) from None
    try:
        for roh in antwort:
            yield roh.decode("utf-8", "replace")
    finally:
        antwort.close()


def frage_stream(
    cfg: Konfiguration,
    verlauf: Sequence[Nachricht],
    text: str,
    kontext: str = "",
    key: str = "",
    zeilen: Iterable[str] | None = None,
) -> Iterator[str]:
    """Frage im Fluss. Ohne ``zeilen`` wird der echte Endpoint gelesen."""
    if not str(text).strip():
        raise EveFehler("Die Frage ist leer.")
    if zeilen is None:
        koerper = anfrage_bauen(cfg, verlauf, text, kontext, strom=True)
        zeilen = urlopen_zeilen(
            cfg.endpoint + _daten_pfad(cfg), koerper, _headers(cfg, key), TIMEOUT
        )
    for stueck in stream_texte(zeilen, cfg.art):
        yield stueck


# --------------------------------------------------------------------------
# Tastenkuerzel und Anfrage-Datei
# --------------------------------------------------------------------------


def kurzbefehl_setzen(run: Runner | None = None, befehl: str = TOGGLE_BEFEHL) -> tuple[bool, str]:
    """Schreibt Ctrl+Alt+A ueber xfconf, wie die Suche ihr Ctrl+Space."""
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([
        "xfconf-query", "-c", "xfce4-keyboard-shortcuts",
        "-p", XFCONF_BEFEHL, "-s", befehl,
    ])
    if code != 0:
        return False, f"xfconf-query ist gescheitert: {(ausgabe or '').strip()}"
    return True, f"{KURZBEFEHL} oeffnet EVE."


def kurzbefehl_lesen(run: Runner | None = None) -> tuple[str, str]:
    ausfuehren = run or _run_standard
    code, ausgabe = ausfuehren([
        "xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", XFCONF_BEFEHL,
    ])
    if code != 0:
        return "", "nicht gesetzt"
    return (ausgabe or "").strip(), ""


def anfrage_pfad() -> Path:
    heim = os.environ.get("HOME") or str(Path.home())
    return Path(heim) / ".local/state/lucavis" / ANFRAGE_NAME


def anfrage_schreiben(text: str, pfad: Path | None = None) -> Path:
    ziel = pfad or anfrage_pfad()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(str(text)[:MAX_FRAGE], encoding="utf-8")
    return ziel


def anfrage_nehmen(pfad: Path | None = None) -> str:
    """Liest die Anfrage und loescht sie. Leer, wenn nichts da ist."""
    ziel = pfad or anfrage_pfad()
    try:
        text = ziel.read_text(encoding="utf-8")
    except OSError:
        return ""
    try:
        ziel.unlink()
    except OSError:
        pass
    return text[:MAX_FRAGE]


def profil_erlaubt(profil: str) -> tuple[bool, str]:
    """EVE ist im Arbeitsplatz erlaubt, im Feierabend gesperrt."""
    if profil == "arbeit":
        return True, "Arbeitsplatz: EVE ist erlaubt."
    return False, FEIERABEND_HINWEIS


def kurz_stand(cfg: Konfiguration, lage_: Lage | None = None) -> str:
    if lage_ is None:
        return f"EVE: {cfg.modell} an {cfg.endpoint}."
    if not lage_.erreichbar:
        return f"EVE: {cfg.modell} nicht erreichbar. {lage_.fehler}"
    if not lage_.modell_da:
        return f"EVE: Modell {cfg.modell} fehlt."
    return f"EVE: {cfg.modell} ist bereit."
