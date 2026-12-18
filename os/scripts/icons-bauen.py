#!/usr/bin/env python3
"""Baut aus den Lucavis-SVGs PNGs und Kontaktboegen - ohne fremde Pakete.

Runde 29. Die SVG-Dateien im Overlay sind die Quelle. Dieses Programm liest
sie und schreibt PNGs in den Groessen 16, 24, 32, 48, 64, 128 und 256 Pixel.
Es braucht keine Bibliothek: XML, zlib und struct reichen. Gezeichnet wird
mit Distanzfeldern; dadurch sind Kanten auch klein sauber.

Unterstuetzt werden die Formen, die die Lucavis-Icons nutzen:
rect (auch mit rx), circle, ellipse, line, polyline, polygon und path mit
M/L/H/V/C/Q/Z. Kein Text, kein Bild, kein Verlauf, kein Filter.

Ausserdem entstehen die Fensterknoepfe fuer xfwm4 (aus design/fenster) und
die Kontaktboegen in os/belege.

    python3 os/scripts/icons-bauen.py
    python3 os/scripts/icons-bauen.py --kontaktboegen-nur
"""

from __future__ import annotations

import argparse
import math
import re
import struct
import sys
import zlib
from pathlib import Path

NOVAOS = Path(__file__).resolve().parent.parent
OVERLAY = NOVAOS / "overlay"
ICONS_HICOLOR = OVERLAY / "usr/share/icons/hicolor"
ICONS_LUCAVIS = OVERLAY / "usr/share/icons/Lucavis"
QUELLEN_FENSTER = NOVAOS / "design/fenster"
BELEGE = NOVAOS / "belege"
GROESSEN = (16, 24, 32, 48, 64, 128, 256)
VIEW = 64.0

# Die Farben des Lucavis-Designs (Runde 29). Tests pruefen, dass die SVGs
# nur diese Farben nutzen.
FARBEN = {
    "grund": "#1C2535",
    "rand": "#33425A",
    "hell": "#EEF1F5",
    "grau": "#93A2B8",
    "rot": "#E63E4A",
}


class BildFehler(Exception):
    """Das SVG nutzt etwas, das der Rasterizer nicht kann."""


# --------------------------------------------------------------------------
# SVG lesen
# --------------------------------------------------------------------------

_NUMMER = re.compile(r"[MmLlHhVvCcQqZz]|-?\d+(?:\.\d+)?|-?\.\d+")


def _farbe(wert: str | None) -> tuple[int, int, int] | None:
    if not wert or wert == "none":
        return None
    if not wert.startswith("#") or len(wert) != 7:
        raise BildFehler(f"Farbe nicht unterstuetzt: {wert}")
    return (int(wert[1:3], 16), int(wert[3:5], 16), int(wert[5:7], 16))


def _zahl(wert: str | None, standard: float = 0.0) -> float:
    if wert is None or wert == "":
        return standard
    return float(wert)


def _pfad(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Wandelt einen SVG-Pfad in Linienzuege um (Bezier wird aufgeloest)."""
    teile = _NUMMER.findall(d)
    if not teile:
        return []
    zuege: list[tuple[list[tuple[float, float]], bool]] = []
    aktuell: list[tuple[float, float]] | None = None
    geschlossen = False
    x = y = 0.0
    start = (0.0, 0.0)
    befehl = ""
    i = 0

    def ende() -> None:
        nonlocal aktuell, geschlossen
        if aktuell:
            zuege.append((aktuell, geschlossen))
        aktuell = None
        geschlossen = False

    while i < len(teile):
        if teile[i].isalpha():
            befehl = teile[i]
            i += 1
        if befehl in "Zz":
            if aktuell:
                x, y = start
                ende()
            befehl = ""
            continue
        if befehl in "Mm":
            nx, ny = float(teile[i]), float(teile[i + 1])
            i += 2
            if befehl == "m":
                nx, ny = x + nx, y + ny
            ende()
            aktuell = [(nx, ny)]
            x, y = nx, ny
            start = (nx, ny)
            befehl = "L" if befehl == "M" else "l"
            continue
        if aktuell is None:
            aktuell = [(x, y)]
            start = (x, y)
        if befehl in "Ll":
            nx, ny = float(teile[i]), float(teile[i + 1])
            i += 2
            if befehl == "l":
                nx, ny = x + nx, y + ny
            aktuell.append((nx, ny))
            x, y = nx, ny
        elif befehl in "Hh":
            nx = float(teile[i])
            i += 1
            if befehl == "h":
                nx = x + nx
            aktuell.append((nx, y))
            x = nx
        elif befehl in "Vv":
            ny = float(teile[i])
            i += 1
            if befehl == "v":
                ny = y + ny
            aktuell.append((x, ny))
            y = ny
        elif befehl in "Cc":
            x1, y1, x2, y2, nx, ny = (float(teile[i + k]) for k in range(6))
            i += 6
            if befehl == "c":
                x1, y1 = x + x1, y + y1
                x2, y2 = x + x2, y + y2
                nx, ny = x + nx, y + ny
            for schritt in range(1, 15):
                t = schritt / 14.0
                mt = 1.0 - t
                px = mt**3 * x + 3 * mt**2 * t * x1 + 3 * mt * t**2 * x2 + t**3 * nx
                py = mt**3 * y + 3 * mt**2 * t * y1 + 3 * mt * t**2 * y2 + t**3 * ny
                aktuell.append((px, py))
            x, y = nx, ny
        elif befehl in "Qq":
            x1, y1, nx, ny = (float(teile[i + k]) for k in range(4))
            i += 4
            if befehl == "q":
                x1, y1 = x + x1, y + y1
                nx, ny = x + nx, y + ny
            for schritt in range(1, 11):
                t = schritt / 10.0
                mt = 1.0 - t
                px = mt**2 * x + 2 * mt * t * x1 + t**2 * nx
                py = mt**2 * y + 2 * mt * t * y1 + t**2 * ny
                aktuell.append((px, py))
            x, y = nx, ny
        else:
            raise BildFehler(f"Pfad-Befehl nicht unterstuetzt: {befehl!r}")
    ende()
    return zuege


def _punkte(text: str) -> list[tuple[float, float]]:
    zahlen = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text)]
    return [(zahlen[k], zahlen[k + 1]) for k in range(0, len(zahlen) - 1, 2)]


def _formen(element, prims: list[dict]) -> None:
    tag = element.tag.split("}")[-1]
    if tag in ("svg", "title", "desc"):
        for kind in element:
            _formen(kind, prims)
        return
    if tag not in ("rect", "circle", "ellipse", "line", "polyline", "polygon", "path"):
        raise BildFehler(f"Element nicht unterstuetzt: <{tag}>")
    if element.get("transform"):
        raise BildFehler("transform wird nicht unterstuetzt")

    def attribute(wert: str | None, standard: str = "1") -> float:
        return _zahl(wert, float(standard))

    füllung = _farbe(element.get("fill", "none"))
    strich = _farbe(element.get("stroke"))
    strichbreite = attribute(element.get("stroke-width"), "0")
    deckkraft = attribute(element.get("opacity"), "1")
    füll_deckkraft = attribute(element.get("fill-opacity"), "1") * deckkraft
    strich_deckkraft = attribute(element.get("stroke-opacity"), "1") * deckkraft
    if element.get("stroke-linecap") not in (None, "round"):
        raise BildFehler("nur runde Strich-Enden sind erlaubt")
    if element.get("stroke-linejoin") not in (None, "round"):
        raise BildFehler("nur runde Ecken sind erlaubt")

    basis: dict = {"fill": füllung, "stroke": strich, "width": strichbreite}
    if tag == "rect":
        x, y = attribute(element.get("x"), "0"), attribute(element.get("y"), "0")
        w, h = attribute(element.get("width"), "0"), attribute(element.get("height"), "0")
        r = min(attribute(element.get("rx"), "0"), w / 2, h / 2)
        basis.update(kind="rr", cx=x + w / 2, cy=y + h / 2, hw=w / 2, hh=h / 2, r=r)
    elif tag == "circle":
        basis.update(
            kind="circle",
            cx=attribute(element.get("cx"), "0"),
            cy=attribute(element.get("cy"), "0"),
            r=attribute(element.get("r"), "0"),
        )
    elif tag == "ellipse":
        basis.update(
            kind="ellipse",
            cx=attribute(element.get("cx"), "0"),
            cy=attribute(element.get("cy"), "0"),
            rx=attribute(element.get("rx"), "0"),
            ry=attribute(element.get("ry"), "0"),
        )
    elif tag == "line":
        basis.update(
            kind="poly",
            zuege=[
                (
                    [
                        (attribute(element.get("x1"), "0"), attribute(element.get("y1"), "0")),
                        (attribute(element.get("x2"), "0"), attribute(element.get("y2"), "0")),
                    ],
                    False,
                )
            ],
        )
    elif tag in ("polyline", "polygon"):
        punkte = _punkte(element.get("points", ""))
        if punkte:
            basis.update(kind="poly", zuege=[(punkte, tag == "polygon")])
        else:
            return
    else:  # path
        zuege = _pfad(element.get("d", ""))
        if not zuege:
            return
        basis.update(kind="poly", zuege=zuege)

    if füllung is not None:
        prims.append(dict(basis, art="fuellung", farbe=füllung, alpha=füll_deckkraft))
    if strich is not None and strichbreite > 0:
        prims.append(dict(basis, art="strich", farbe=strich, alpha=strich_deckkraft))


def svg_lesen(text: str) -> list[dict]:
    import xml.etree.ElementTree as ET

    try:
        wurzel = ET.fromstring(text)
    except ET.ParseError as fehler:
        raise BildFehler(f"SVG ist kein gueltiges XML: {fehler}") from fehler
    if wurzel.tag.split("}")[-1] != "svg":
        raise BildFehler("Wurzel ist nicht <svg>")
    if wurzel.get("viewBox", "").split() != ["0", "0", "64", "64"]:
        raise BildFehler("viewBox muss 0 0 64 64 sein")
    prims: list[dict] = []
    _formen(wurzel, prims)
    return prims


# --------------------------------------------------------------------------
# Zeichnen mit Distanzfeldern
# --------------------------------------------------------------------------


def _abstand_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    laenge = dx * dx + dy * dy
    if laenge <= 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / laenge
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _im_polygon(px, py, zuege) -> bool:
    drin = False
    for punkte, _geschlossen in zuege:
        anzahl = len(punkte)
        if anzahl < 3:
            continue
        for i in range(anzahl):
            ax, ay = punkte[i]
            bx, by = punkte[(i + 1) % anzahl]
            if (ay > py) != (by > py):
                x_schnitt = ax + (py - ay) * (bx - ax) / (by - ay)
                if px < x_schnitt:
                    drin = not drin
    return drin


def _abstand_polygon(px, py, zuege) -> float:
    minimum = float("inf")
    for punkte, geschlossen in zuege:
        anzahl = len(punkte)
        if anzahl == 1:
            minimum = min(minimum, math.hypot(px - punkte[0][0], py - punkte[0][1]))
            continue
        for i in range(anzahl - 1):
            ax, ay = punkte[i]
            bx, by = punkte[i + 1]
            minimum = min(minimum, _abstand_segment(px, py, ax, ay, bx, by))
        if geschlossen and anzahl > 2:
            ax, ay = punkte[-1]
            bx, by = punkte[0]
            minimum = min(minimum, _abstand_segment(px, py, ax, ay, bx, by))
            if _im_polygon(px, py, zuege):
                return -minimum
        elif _im_polygon(px, py, zuege):
            return -minimum
    return minimum


def _sdf(prim: dict, px: float, py: float) -> float:
    kind = prim["kind"]
    if kind == "circle":
        return math.hypot(px - prim["cx"], py - prim["cy"]) - prim["r"]
    if kind == "ellipse":
        rx, ry = prim["rx"], prim["ry"]
        if rx <= 0 or ry <= 0:
            return float("inf")
        k = math.hypot((px - prim["cx"]) / rx, (py - prim["cy"]) / ry)
        return (k - 1.0) * min(rx, ry)
    if kind == "rr":
        qx = abs(px - prim["cx"]) - (prim["hw"] - prim["r"])
        qy = abs(py - prim["cy"]) - (prim["hh"] - prim["r"])
        aussen = math.hypot(max(qx, 0.0), max(qy, 0.0))
        innen = min(max(qx, qy), 0.0)
        return aussen + innen - prim["r"]
    # poly: fuer Fuellung zaehlt der Abstand zur Kante mit Vorzeichen
    if prim["art"] == "fuellung":
        return _abstand_polygon(px, py, prim["zuege"])
    # fuer Strich: Abstand ohne Vorzeichen zur Linie
    minimum = float("inf")
    for punkte, geschlossen in prim["zuege"]:
        if len(punkte) == 1:
            minimum = min(minimum, math.hypot(px - punkte[0][0], py - punkte[0][1]))
            continue
        for i in range(len(punkte) - 1):
            ax, ay = punkte[i]
            bx, by = punkte[i + 1]
            minimum = min(minimum, _abstand_segment(px, py, ax, ay, bx, by))
        if geschlossen and len(punkte) > 2:
            ax, ay = punkte[-1]
            bx, by = punkte[0]
            minimum = min(minimum, _abstand_segment(px, py, ax, ay, bx, by))
    return minimum


def _bbox(prim: dict, rand: float) -> tuple[float, float, float, float]:
    kind = prim["kind"]
    if kind == "circle":
        x0, y0 = prim["cx"] - prim["r"], prim["cy"] - prim["r"]
        x1, y1 = prim["cx"] + prim["r"], prim["cy"] + prim["r"]
    elif kind == "ellipse":
        x0, y0 = prim["cx"] - prim["rx"], prim["cy"] - prim["ry"]
        x1, y1 = prim["cx"] + prim["rx"], prim["cy"] + prim["ry"]
    elif kind == "rr":
        x0, y0 = prim["cx"] - prim["hw"], prim["cy"] - prim["hh"]
        x1, y1 = prim["cx"] + prim["hw"], prim["cy"] + prim["hh"]
    else:
        xs = [p[0] for punkte, _ in prim["zuege"] for p in punkte]
        ys = [p[1] for punkte, _ in prim["zuege"] for p in punkte]
        if not xs:
            return 0.0, 0.0, 0.0, 0.0
        x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    return x0 - rand, y0 - rand, x1 + rand, y1 + rand


def zeichnen(prims: list[dict], breite: int, hoehe: int | None = None) -> bytearray:
    """Rendert prims in ein RGBA-Bild. Gibt 4 Bytes pro Pixel zurueck."""
    if hoehe is None:
        hoehe = breite
    ss = 2 if breite <= 48 else 1
    bw, bh = breite * ss, hoehe * ss
    sx = bw / VIEW
    sy = bh / VIEW
    leinwand = bytearray(bw * bh * 4)

    for prim in prims:
        art = prim["art"]
        farbe = prim["farbe"]
        sr, sg, sb = farbe
        alpha = max(0.0, min(1.0, prim["alpha"]))
        if alpha <= 0:
            continue
        if art == "strich":
            halb = prim["width"] / 2.0
            rand = halb + 1.5
        else:
            halb = 0.0
            rand = 1.5
        x0, y0, x1, y1 = _bbox(prim, rand)
        px0 = max(0, int(math.floor(x0 * sx)))
        py0 = max(0, int(math.floor(y0 * sy)))
        px1 = min(bw - 1, int(math.ceil(x1 * sx)))
        py1 = min(bh - 1, int(math.ceil(y1 * sy)))
        if px0 > px1 or py0 > py1:
            continue
        for py in range(py0, py1 + 1):
            uy = (py + 0.5) / sy
            zeile = py * bw * 4
            for px in range(px0, px1 + 1):
                ux = (px + 0.5) / sx
                d = _sdf(prim, ux, uy)
                if art == "strich":
                    # SDF ist fuer Strich der Abstand zur Mittellinie
                    if prim["kind"] == "poly":
                        di = d - halb
                    else:
                        di = abs(d) - halb
                else:
                    di = d
                dex = di * sx
                deckung = 0.5 - dex
                if deckung <= 0.0:
                    continue
                if deckung > 1.0:
                    deckung = 1.0
                sa = int(deckung * alpha * 255.0 + 0.5)
                if sa <= 0:
                    continue
                pos = zeile + px * 4
                da = leinwand[pos + 3]
                if da == 0 or sa >= 255:
                    leinwand[pos] = sr
                    leinwand[pos + 1] = sg
                    leinwand[pos + 2] = sb
                    leinwand[pos + 3] = sa
                    continue
                oa = sa + da * (255 - sa) // 255
                if oa <= 0:
                    continue
                rest = da * (255 - sa) // 255
                leinwand[pos] = (sr * sa + leinwand[pos] * rest) // oa
                leinwand[pos + 1] = (sg * sa + leinwand[pos + 1] * rest) // oa
                leinwand[pos + 2] = (sb * sa + leinwand[pos + 2] * rest) // oa
                leinwand[pos + 3] = oa

    if ss == 1:
        return leinwand
    # Herunterrechnen (Box-Filter).
    ziel = bytearray(breite * hoehe * 4)
    for y in range(hoehe):
        for x in range(breite):
            r = g = b = a = 0
            for dy in range(ss):
                for dx in range(ss):
                    pos = ((y * ss + dy) * bw + x * ss + dx) * 4
                    r += leinwand[pos]
                    g += leinwand[pos + 1]
                    b += leinwand[pos + 2]
                    a += leinwand[pos + 3]
            n = ss * ss
            ziel[(y * breite + x) * 4 : (y * breite + x) * 4 + 4] = bytes(
                (r // n, g // n, b // n, a // n)
            )
    return ziel


def png_bytes(breite: int, hoehe: int, rgba: bytes | bytearray) -> bytes:
    """Schreibt ein PNG mit Alphakanal (RGBA, 8 Bit)."""
    def block(art: bytes, daten: bytes) -> bytes:
        return (
            struct.pack(">I", len(daten))
            + art
            + daten
            + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
        )

    schritt = breite * 4
    roh = bytearray()
    for y in range(hoehe):
        roh.append(0)
        roh += rgba[y * schritt : (y + 1) * schritt]
    kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", kopf)
        + block(b"IDAT", zlib.compress(bytes(roh), 9))
        + block(b"IEND", b"")
    )


def bild_aus_svg(text: str, groesse: int) -> bytearray:
    return zeichnen(svg_lesen(text), groesse)


# --------------------------------------------------------------------------
# Kontaktboegen
# --------------------------------------------------------------------------

DUNKEL = (11, 16, 25)
HELL = (244, 246, 250)


def _rgb_leinwand(breite: int, hoehe: int, farbe: tuple[int, int, int]) -> bytearray:
    return bytearray(bytes(farbe) * (breite * hoehe))


def _einsetzen(leinwand: bytearray, lw: int, lh: int, bild: bytearray, bw: int, bh: int, x0: int, y0: int) -> None:
    for y in range(bh):
        zy = y0 + y
        if zy < 0 or zy >= lh:
            continue
        for x in range(bw):
            zx = x0 + x
            if zx < 0 or zx >= lw:
                continue
            pos = (y * bw + x) * 4
            sa = bild[pos + 3]
            if sa == 0:
                continue
            ziel = (zy * lw + zx) * 3
            if sa == 255:
                leinwand[ziel : ziel + 3] = bild[pos : pos + 3]
                continue
            rest = 255 - sa
            for k in range(3):
                leinwand[ziel + k] = (bild[pos + k] * sa + leinwand[ziel + k] * rest) // 255


def _rgb_png(breite: int, hoehe: int, rgb: bytearray) -> bytes:
    def block(art: bytes, daten: bytes) -> bytes:
        return (
            struct.pack(">I", len(daten))
            + art
            + daten
            + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
        )

    roh = bytearray()
    for y in range(hoehe):
        roh.append(0)
        roh += rgb[y * breite * 3 : (y + 1) * breite * 3]
    kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", kopf)
        + block(b"IDAT", zlib.compress(bytes(roh), 9))
        + block(b"IEND", b"")
    )


def kontaktbogen(icons: list[tuple[str, str]], art: str, hintergrund: tuple[int, int, int], ziel: Path) -> tuple[int, int]:
    """Baut einen Kontaktbogen. art: gross, mittel oder klein."""
    if art == "gross":
        groesse, spalten, rand, abstand = 128, 8, 10, 8
        zell_h = groesse + 2 * rand
        daten = [(name, bild_aus_svg(text, groesse), groesse) for name, text in icons]
        zell_b = groesse + 2 * rand
    elif art == "mittel":
        groesse, spalten, rand, abstand = 48, 12, 8, 6
        zell_h = groesse + 2 * rand
        daten = [(name, bild_aus_svg(text, groesse), groesse) for name, text in icons]
        zell_b = groesse + 2 * rand
    else:
        spalten, rand, abstand = 6, 8, 10
        zell_b = 16 + 8 + 24 + 8 + 32 + 2 * rand
        zell_h = 32 + 2 * rand
        daten = []
        for name, text in icons:
            teile = [bild_aus_svg(text, g) for g in (16, 24, 32)]
            daten.append((name, teile, 0))
    reihen = (len(icons) + spalten - 1) // spalten or 1
    breite = spalten * zell_b + abstand * (spalten + 1)
    hoehe = reihen * zell_h + abstand * (reihen + 1)
    leinwand = _rgb_leinwand(breite, hoehe, hintergrund)
    for nummer, (name, bild, _g) in enumerate(daten):
        reihe, spalte = divmod(nummer, spalten)
        x = abstand + spalte * (zell_b + abstand)
        y = abstand + reihe * (zell_h + abstand)
        if art == "klein":
            versatz = rand
            for teil, g in zip(bild, (16, 24, 32)):
                _einsetzen(leinwand, breite, hoehe, teil, g, g, x + versatz, y + (zell_h - g) // 2)
                versatz += g + 8
        else:
            _einsetzen(leinwand, breite, hoehe, bild, groesse, groesse, x + rand, y + rand)
    ziel.write_bytes(_rgb_png(breite, hoehe, leinwand))
    return breite, hoehe


# --------------------------------------------------------------------------
# xfwm4-Fensterknoepfe und Rahmen
# --------------------------------------------------------------------------

RAHMEN_FARBEN = {
    "Lucavis-Dunkel": {
        "aktiv": "#202B3D",
        "inaktiv": "#151D2A",
        "rand": "#0A0F18",
        "knopf_aktiv": "#EEF1F5",
        "knopf_inaktiv": "#8291A6",
        "knopf_hover": "#2B3A52",
        "knopf_rot": "#E63E4A",
    },
    "Lucavis-Hell": {
        "aktiv": "#E7ECF4",
        "inaktiv": "#D5DCE8",
        "rand": "#9AA8BC",
        "knopf_aktiv": "#1B2433",
        "knopf_inaktiv": "#7F8CA0",
        "knopf_hover": "#CBD5E4",
        "knopf_rot": "#E63E4A",
    },
}


def _knopf_svg(zeichen: str, farbe: str, hintergrund: str | None) -> str:
    teile = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
    ]
    if hintergrund:
        teile.append(f'<rect x="0" y="0" width="64" height="64" fill="{hintergrund}"/>')
    teile.append(zeichen)
    teile.append("</svg>")
    return "".join(teile)


def fenster_bauen() -> int:
    """Schreibt die PNGs der xfwm4-Themes aus design/fenster."""
    import xml.etree.ElementTree as ET

    zeichen = {}
    for pfad in sorted(QUELLEN_FENSTER.glob("*.svg")):
        text = pfad.read_text(encoding="utf-8")
        svg_lesen(text)  # prueft die Quelle
        wurzel = ET.fromstring(text)
        innen = []
        for kind in wurzel:
            if kind.tag.split("}")[-1] in ("title", "desc"):
                continue
            innen.append(ET.tostring(kind, encoding="unicode"))
        zeichen[pfad.stem] = "".join(innen)
    if not zeichen:
        raise BildFehler(f"keine Fensterzeichen in {QUELLEN_FENSTER}")

    geschrieben = 0
    for thema, farben in RAHMEN_FARBEN.items():
        ordner = OVERLAY / "usr/share/themes" / thema / "xfwm4"
        ordner.mkdir(parents=True, exist_ok=True)

        # Rahmen und Titelleiste als einfache Farbflaechen.
        def flaeche(name: str, breite: int, hoehe: int, farbe: str) -> None:
            nonlocal geschrieben
            r, g, b = _farbe(farbe)
            rgb = bytes((r, g, b))
            roh = bytearray()
            for _ in range(hoehe):
                roh.append(0)
                roh += rgb * breite
            kopf = struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0)

            def block(art: bytes, daten: bytes) -> bytes:
                return (
                    struct.pack(">I", len(daten))
                    + art
                    + daten
                    + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
                )

            daten = (
                b"\x89PNG\r\n\x1a\n"
                + block(b"IHDR", kopf)
                + block(b"IDAT", zlib.compress(bytes(roh), 9))
                + block(b"IEND", b"")
            )
            (ordner / f"{name}.png").write_bytes(daten)
            geschrieben += 1

        for zustand, farbe in (("active", farben["aktiv"]), ("inactive", farben["inaktiv"])):
            for n in range(1, 6):
                flaeche(f"title-{n}-{zustand}", 4, 32, farbe)
            flaeche(f"top-left-{zustand}", 8, 32, farbe)
            flaeche(f"top-right-{zustand}", 8, 32, farbe)
            flaeche(f"left-{zustand}", 2, 8, farben["rand"])
            flaeche(f"right-{zustand}", 2, 8, farben["rand"])
            flaeche(f"bottom-{zustand}", 4, 2, farben["rand"])
            flaeche(f"bottom-left-{zustand}", 8, 2, farben["rand"])
            flaeche(f"bottom-right-{zustand}", 8, 2, farben["rand"])

        knoepfe = {
            "hide": zeichen.get("minimieren", ""),
            "maximize": zeichen.get("maximieren", ""),
            "maximize-toggled": zeichen.get("wiederherstellen", ""),
            "close": zeichen.get("schliessen", ""),
            "menu": zeichen.get("menue", ""),
        }
        for knopf, form in knoepfe.items():
            varianten = [
                ("active", farben["knopf_aktiv"], None),
                ("inactive", farben["knopf_inaktiv"], None),
                ("prelight", farben["knopf_aktiv"], farben["knopf_hover"]),
                ("pressed", farben["knopf_aktiv"], farben["knopf_hover"]),
            ]
            if knopf == "close":
                varianten = [
                    ("active", farben["knopf_aktiv"], None),
                    ("inactive", farben["knopf_inaktiv"], None),
                    ("prelight", "#FFFFFF", farben["knopf_rot"]),
                    ("pressed", "#FFFFFF", farben["knopf_rot"]),
                ]
            for zustand, farbe, hinter in varianten:
                # Die Zeichen sind fuer dunkle Titelleisten gezeichnet; hier
                # bekommen sie die Knopffarbe des jeweiligen Themes.
                gefaerbt = form.replace("#EEF1F5", farbe).replace("#93A2B8", farbe)
                svg = _knopf_svg(gefaerbt, farbe, hinter)
                bild = zeichnen(svg_lesen(svg), 32)
                (ordner / f"{knopf}-{zustand}.png").write_bytes(png_bytes(32, 32, bild))
                geschrieben += 1
    return geschrieben


# --------------------------------------------------------------------------
# Hauptlauf
# --------------------------------------------------------------------------


def icons_sammeln() -> list[tuple[str, str, Path]]:
    """Alle SVG-Quellen: (Name, Text, Zielwurzel)."""
    ergebnis = []
    for wurzel in (ICONS_HICOLOR, ICONS_LUCAVIS):
        for pfad in sorted((wurzel / "scalable/apps").glob("*.svg")):
            ergebnis.append((pfad.stem, pfad.read_text(encoding="utf-8"), wurzel))
    return ergebnis


def pngs_bauen() -> tuple[int, int]:
    anzahl_icons = 0
    anzahl_dateien = 0
    for name, text, wurzel in icons_sammeln():
        prims = svg_lesen(text)
        for groesse in GROESSEN:
            ordner = wurzel / f"{groesse}x{groesse}" / "apps"
            ordner.mkdir(parents=True, exist_ok=True)
            bild = zeichnen(prims, groesse)
            (ordner / f"{name}.png").write_bytes(png_bytes(groesse, groesse, bild))
            anzahl_dateien += 1
        anzahl_icons += 1
    return anzahl_icons, anzahl_dateien


def kontaktboegen_bauen() -> list[tuple[str, int, int]]:
    BELEGE.mkdir(parents=True, exist_ok=True)
    quellen = [(name, text) for name, text, wurzel in icons_sammeln() if wurzel == ICONS_HICOLOR]
    ergebnis = []
    for art in ("gross", "mittel", "klein"):
        for ton, farbe in (("dunkel", DUNKEL), ("hell", HELL)):
            ziel = BELEGE / f"icons-{art}-{ton}.png"
            breite, hoehe = kontaktbogen(quellen, art, farbe, ziel)
            ergebnis.append((ziel.name, breite, hoehe))
    return ergebnis


def main(argv: list[str] | None = None) -> int:
    taster = argparse.ArgumentParser(description="Lucavis-Icons als PNG bauen")
    taster.add_argument(
        "--nur-kontaktboegen",
        action="store_true",
        help="PNGs nicht neu schreiben, nur die Kontaktboegen",
    )
    args = taster.parse_args(argv)
    try:
        if not args.nur_kontaktboegen:
            icons, dateien = pngs_bauen()
            knoepfe = fenster_bauen()
            print(f"ICONS gebaut={icons} groessen={len(GROESSEN)} dateien={dateien} fensterknoepfe={knoepfe}")
        else:
            print("ICONS PNGs uebersprungen")
        for name, breite, hoehe in kontaktboegen_bauen():
            print(f"KONTAKTBOGEN datei=belege/{name} breite={breite} hoehe={hoehe}")
    except (BildFehler, OSError) as fehler:
        print(f"FEHLER: {fehler}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
