"""Bildschirmfoto ohne Zusatzpakete: xwd lesen, PNG schreiben.

Runde 28: ``xwd`` und ``xmessage`` sind im ISO (Paket x11-apps). Damit geht
ein Foto ohne ImageMagick, ohne Pillow und ohne Netz.

Reine Logik: XWD kommt als Bytes hinein, PNG geht als Bytes hinaus. Wer das
setzt und anzeigt, macht ``lucavis-foto``.
"""

from __future__ import annotations

import struct
import time
import zlib
from dataclasses import dataclass
from pathlib import Path


class FotoFehler(ValueError):
    """Der Abzug passt nicht zum erwarteten XWD."""


@dataclass(frozen=True)
class Bild:
    breite: int
    hoehe: int
    rgb: bytes

    @property
    def bildpunkte(self) -> int:
        return self.breite * self.hoehe

    def farben(self) -> int:
        """Zahl der verschiedenen Farben, grob ueber jedes 17. Pixel."""
        gesehen: set[bytes] = set()
        for i in range(0, len(self.rgb), 51):
            gesehen.add(self.rgb[i : i + 3])
        return len(gesehen)


def _kanal(wert: int, maske: int) -> int:
    if not maske:
        return 0
    versatz = (maske & -maske).bit_length() - 1
    breite = maske.bit_length() - versatz
    roh = (wert & maske) >> versatz
    return roh * 255 // ((1 << breite) - 1)


def xwd_lesen(daten: bytes) -> Bild:
    """Liest ein XWD (ZPixmap, 24 oder 32 Bit) in ein RGB-Bild."""
    if len(daten) < 100:
        raise FotoFehler("Datei ist kuerzer als ein XWD-Kopf")
    felder = struct.unpack(">25I", daten[:100])
    (
        header_size,
        _version,
        format_,
        _tiefe,
        breite,
        hoehe,
        _xoffset,
        byte_order,
        _unit,
        _bit_order,
        _pad,
        bpp,
        schritt,
        _visual,
        rot_m,
        gruen_m,
        blau_m,
        _bits_rgb,
        _cmap,
        ncolors,
        *_rest,
    ) = felder
    if breite <= 0 or hoehe <= 0:
        raise FotoFehler(f"Groesse ist leer: {breite}x{hoehe}")
    if format_ != 2:
        raise FotoFehler("kein ZPixmap")
    if bpp not in (24, 32):
        raise FotoFehler(f"{bpp} Bit je Pixel wird nicht unterstuetzt")
    versatz = header_size + 12 * ncolors
    if versatz + schritt * hoehe > len(daten):
        raise FotoFehler("Pixeldaten sind kuerzer als der Kopf verspricht")
    if not (rot_m or gruen_m or blau_m):
        rot_m, gruen_m, blau_m = 0xFF0000, 0xFF00, 0xFF
    schritt_px = bpp // 8
    order = "little" if byte_order == 0 else "big"
    rgb = bytearray(breite * hoehe * 3)
    ziel = 0
    for y in range(hoehe):
        start = versatz + y * schritt
        zeile = daten[start : start + breite * schritt_px]
        for i in range(0, len(zeile) - schritt_px + 1, schritt_px):
            wert = int.from_bytes(zeile[i : i + schritt_px], order)
            rgb[ziel] = _kanal(wert, rot_m)
            rgb[ziel + 1] = _kanal(wert, gruen_m)
            rgb[ziel + 2] = _kanal(wert, blau_m)
            ziel += 3
    return Bild(breite=breite, hoehe=hoehe, rgb=bytes(rgb))


def png_schreiben(bild: Bild) -> bytes:
    """Ein PNG (8 Bit, RGB) aus dem Bild."""

    def block(art: bytes, daten: bytes) -> bytes:
        return (
            struct.pack(">I", len(daten))
            + art
            + daten
            + struct.pack(">I", zlib.crc32(art + daten) & 0xFFFFFFFF)
        )

    kopf = struct.pack(">IIBBBBB", bild.breite, bild.hoehe, 8, 2, 0, 0, 0)
    schritt = bild.breite * 3
    roh = bytearray()
    for y in range(bild.hoehe):
        roh.append(0)
        roh += bild.rgb[y * schritt : (y + 1) * schritt]
    return (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", kopf)
        + block(b"IDAT", zlib.compress(bytes(roh), 6))
        + block(b"IEND", b"")
    )


def dateiname(zeit: float, fenster: bool = False) -> str:
    """Bildschirmfoto-2026-12-11-012345.png, mit Art im Namen."""
    stempel = time.strftime("%Y-%m-%d-%H%M%S", time.localtime(zeit))
    art = "Fensterfoto" if fenster else "Bildschirmfoto"
    return f"{art}-{stempel}.png"


def ziel_pfad(ordner: str | Path, zeit: float, fenster: bool = False) -> Path:
    """Ziel im Bilderordner; gibt es den Namen schon, kommt eine Nummer dazu."""
    basis = Path(ordner).expanduser()
    name = dateiname(zeit, fenster)
    ziel = basis / name
    nummer = 2
    while ziel.exists():
        ziel = basis / f"{name[:-4]}-{nummer}.png"
        nummer += 1
    return ziel


def ordner_waehlen(heim: str | Path | None = None) -> Path:
    """~/Bilder, wie im Handoff versprochen."""
    basis = Path(heim).expanduser() if heim else Path.home()
    return basis / "Bilder"


def foto_speichern(daten: bytes, ordner: str | Path, zeit: float, fenster: bool = False) -> Path:
    """XWD hinein, PNG auf die Platte, Pfad heraus."""
    bild = xwd_lesen(daten)
    ziel = ziel_pfad(ordner, zeit, fenster)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_bytes(png_schreiben(bild))
    return ziel
