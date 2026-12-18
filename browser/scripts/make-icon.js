'use strict'

/**
 * Erzeugt das App-Icon ohne Bildprogramm: ein PNG (256 px) und daraus ein ICO
 * für Windows. Wird nur selten gebraucht – `npm run icon` schreibt beide Dateien
 * nach build/.
 */

const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')

const SIZE = 256
const SAMPLES = 3

function crcTable() {
  const table = new Int32Array(256)
  for (let n = 0; n < 256; n += 1) {
    let c = n
    for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    table[n] = c
  }
  return table
}

const CRC = crcTable()

function crc32(buffer) {
  let crc = -1
  for (const byte of buffer) crc = CRC[(crc ^ byte) & 0xff] ^ (crc >>> 8)
  return (crc ^ -1) >>> 0
}

function chunk(type, data) {
  const length = Buffer.alloc(4)
  length.writeUInt32BE(data.length)
  const body = Buffer.concat([Buffer.from(type, 'ascii'), data])
  const crc = Buffer.alloc(4)
  crc.writeUInt32BE(crc32(body))
  return Buffer.concat([length, body, crc])
}

function encodePng(width, height, rgba) {
  const stride = width * 4
  const raw = Buffer.alloc((stride + 1) * height)
  for (let y = 0; y < height; y += 1) {
    raw[y * (stride + 1)] = 0
    rgba.copy(raw, y * (stride + 1) + 1, y * stride, (y + 1) * stride)
  }
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8
  header[9] = 6
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })),
    chunk('IEND', Buffer.alloc(0))
  ])
}

/* ------------------------------------------------------------------ Zeichnung */

const RADIUS = 58

function inRoundedSquare(x, y) {
  const cx = Math.min(Math.max(x, RADIUS), SIZE - RADIUS)
  const cy = Math.min(Math.max(y, RADIUS), SIZE - RADIUS)
  return (x - cx) ** 2 + (y - cy) ** 2 <= RADIUS ** 2
}

function distanceToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1
  const dy = y2 - y1
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))
}

function inGlyph(x, y) {
  const left = x >= 66 && x <= 96 && y >= 62 && y <= 194
  const right = x >= 160 && x <= 190 && y >= 62 && y <= 194
  const diagonal = distanceToSegment(x, y, 82, 68, 174, 188) <= 14
  return left || right || diagonal
}

function sample(x, y) {
  if (!inRoundedSquare(x, y)) return [0, 0, 0, 0]
  if (inGlyph(x, y)) return [255, 255, 255, 255]
  const t = (x + y) / (2 * SIZE)
  return [Math.round(124 + (34 - 124) * t), Math.round(92 + (211 - 92) * t), Math.round(255 + (238 - 255) * t), 255]
}

function render() {
  const rgba = Buffer.alloc(SIZE * SIZE * 4)
  for (let y = 0; y < SIZE; y += 1) {
    for (let x = 0; x < SIZE; x += 1) {
      let r = 0
      let g = 0
      let b = 0
      let a = 0
      for (let sy = 0; sy < SAMPLES; sy += 1) {
        for (let sx = 0; sx < SAMPLES; sx += 1) {
          const [sr, sg, sb, sa] = sample(x + (sx + 0.5) / SAMPLES, y + (sy + 0.5) / SAMPLES)
          r += sr * sa
          g += sg * sa
          b += sb * sa
          a += sa
        }
      }
      const index = (y * SIZE + x) * 4
      const count = SAMPLES * SAMPLES
      rgba[index] = a ? Math.round(r / a) : 0
      rgba[index + 1] = a ? Math.round(g / a) : 0
      rgba[index + 2] = a ? Math.round(b / a) : 0
      rgba[index + 3] = Math.round(a / count)
    }
  }
  return rgba
}

function encodeIco(png) {
  const header = Buffer.alloc(6)
  header.writeUInt16LE(0, 0)
  header.writeUInt16LE(1, 2)
  header.writeUInt16LE(1, 4)
  const entry = Buffer.alloc(16)
  entry[0] = 0
  entry[1] = 0
  entry.writeUInt16LE(1, 4)
  entry.writeUInt16LE(32, 6)
  entry.writeUInt32LE(png.length, 8)
  entry.writeUInt32LE(22, 12)
  return Buffer.concat([header, entry, png])
}

const buildDir = path.join(__dirname, '..', 'build')
fs.mkdirSync(buildDir, { recursive: true })
const png = encodePng(SIZE, SIZE, render())
fs.writeFileSync(path.join(buildDir, 'icon.png'), png)
fs.writeFileSync(path.join(buildDir, 'icon.ico'), encodeIco(png))
console.log(`Icon geschrieben: build/icon.png (${png.length} Bytes), build/icon.ico`)
