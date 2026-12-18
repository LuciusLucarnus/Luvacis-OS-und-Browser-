'use strict'

/**
 * Kopierverlauf: reine Regeln ohne Electron.
 *
 * Text und Bilder bleiben lokal. Die Grenzen sind bewusst klein und fest:
 * höchstens 200 Einträge, Text bis 20.000 Zeichen, ein Bild bis 4 MiB und
 * zusammen höchstens 32 MiB Bilder. Doppelte Kopien wandern nach oben, statt
 * die Liste zu füllen.
 */

const crypto = require('node:crypto')

const HISTORY_LIMIT = 200
const TEXT_LIMIT = 20000
const IMAGE_MAX_BYTES = 4 * 1024 * 1024
const IMAGE_BUDGET_BYTES = 32 * 1024 * 1024
const MAX_BLOCKLIST = 100

function hash(value) {
  return crypto.createHash('sha1').update(String(value)).digest('hex')
}

function normalizeText(value) {
  // Leerraum und Zeilenenden bleiben erhalten: Wiedereinfügen soll exakt
  // denselben Text liefern. Nur NUL-Zeichen fliegen raus.
  return String(value == null ? '' : value).replace(/\u0000/g, '')
}

function normalizeHost(value) {
  let text = String(value == null ? '' : value).trim().toLowerCase()
  if (!text) return ''
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(text)) {
    try {
      text = new URL(text).hostname
    } catch {
      return ''
    }
  } else {
    text = text.replace(/^.*@/, '').split('/')[0].split(':')[0]
  }
  text = text.replace(/^\*?\./, '').replace(/^www\./, '').replace(/\.$/, '')
  if (!text || text.length > 253) return ''
  // Mehrteilige Domains und einzelne Hosts (z. B. localhost) sind erlaubt.
  if (!/^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*$/.test(text)) return ''
  return text
}

/** Eine Domain pro Zeile; Subdomains gelten automatisch mit. */
function sanitizeBlocklist(value) {
  const source = Array.isArray(value) ? value : String(value || '').split(/\r?\n/)
  const out = []
  const seen = new Set()
  for (const item of source) {
    const host = normalizeHost(item)
    if (!host || seen.has(host)) continue
    seen.add(host)
    out.push(host)
    if (out.length >= MAX_BLOCKLIST) break
  }
  return out
}

function isBlockedHost(host, blocklist) {
  const target = normalizeHost(host)
  if (!target) return false
  for (const entry of sanitizeBlocklist(blocklist)) {
    if (target === entry || target.endsWith(`.${entry}`)) return true
  }
  return false
}

function dataUrlBytes(dataUrl) {
  const match = /^data:image\/(?:png|jpeg|webp);base64,([a-z0-9+/=\s]+)$/i.exec(String(dataUrl || ''))
  if (!match) return 0
  return Math.floor((match[1].replace(/\s/g, '').length * 3) / 4)
}

function textEntry({ text, title = '', url = '', host = '', at = Date.now(), limit = TEXT_LIMIT }) {
  const clean = normalizeText(text).slice(0, limit)
  if (!clean.trim()) return null
  return {
    id: `clip-${at.toString(36)}-${hash(clean).slice(0, 8)}`,
    kind: 'text',
    text: clean,
    hash: hash(clean),
    title: String(title || '').slice(0, 300),
    url: String(url || '').slice(0, 2000),
    host: normalizeHost(host) || normalizeHost(url),
    at
  }
}

function imageEntry({ dataUrl, thumb = '', width = 0, height = 0, title = '', url = '', host = '', at = Date.now() }) {
  const bytes = dataUrlBytes(dataUrl)
  if (!bytes || bytes > IMAGE_MAX_BYTES) return null
  return {
    id: `clip-${at.toString(36)}-${hash(dataUrl).slice(0, 8)}`,
    kind: 'image',
    dataUrl,
    // Ohne echtes Thumbnail bleibt das Feld leer; niemals die vollen Daten
    // als Vorschau an die Oberfläche geben.
    thumb: thumb || '',
    width: Math.max(0, Math.round(Number(width) || 0)),
    height: Math.max(0, Math.round(Number(height) || 0)),
    bytes,
    hash: hash(dataUrl),
    title: String(title || '').slice(0, 300),
    url: String(url || '').slice(0, 2000),
    host: normalizeHost(host) || normalizeHost(url),
    at
  }
}

/** Neuester Eintrag oben; gleiche Kopie ersetzt den alten Platz. */
function insertEntry(list, entry, { limit = HISTORY_LIMIT, imageBudget = IMAGE_BUDGET_BYTES } = {}) {
  const source = Array.isArray(list) ? list : []
  if (!entry || !entry.kind || !entry.hash) return source.slice()
  const out = [entry, ...source.filter((item) => item && item.hash !== entry.hash)]
  while (out.length > limit) out.pop()
  let imageBytes = out.reduce((sum, item) => sum + (item.kind === 'image' ? Number(item.bytes) || 0 : 0), 0)
  for (let index = out.length - 1; index >= 0 && imageBytes > imageBudget; index -= 1) {
    if (out[index].kind !== 'image') continue
    // Das neueste Bild bleibt immer erhalten, auch wenn es allein zu groß wäre.
    if (index === 0) break
    imageBytes -= Number(out[index].bytes) || 0
    out.splice(index, 1)
  }
  return out
}

function searchEntries(list, query) {
  const source = Array.isArray(list) ? list : []
  const needle = normalizeText(query).trim().toLowerCase()
  if (!needle) return source.slice()
  return source.filter((entry) => {
    const haystack = `${entry.text || ''} ${entry.title || ''} ${entry.host || ''} ${entry.url || ''} ${entry.kind === 'image' ? 'Bild' : ''}`.toLowerCase()
    return haystack.includes(needle)
  })
}

/** Nie die vollen Bilddaten an die Oberfläche schicken. */
function forRenderer(entry) {
  if (!entry || typeof entry !== 'object') return null
  const out = {
    id: entry.id,
    kind: entry.kind,
    text: entry.text || '',
    title: entry.title || '',
    url: entry.url || '',
    host: entry.host || '',
    at: entry.at || 0
  }
  if (entry.kind === 'image') {
    // Nur eine echte, kleinere Vorschau weitergeben. Ein fehlendes Thumbnail
    // wird nicht durch die vollen PNG-Daten ersetzt.
    out.thumb = entry.thumb && entry.thumb !== entry.dataUrl ? entry.thumb : ''
    out.width = entry.width || 0
    out.height = entry.height || 0
    out.bytes = entry.bytes || 0
  }
  return out
}

function summarize(list) {
  const entries = Array.isArray(list) ? list : []
  return {
    count: entries.length,
    images: entries.filter((entry) => entry.kind === 'image').length,
    bytes: entries.reduce((sum, entry) => sum + (Number(entry.bytes) || 0) + (entry.text ? Buffer.byteLength(entry.text) : 0), 0)
  }
}

module.exports = {
  HISTORY_LIMIT,
  TEXT_LIMIT,
  IMAGE_MAX_BYTES,
  IMAGE_BUDGET_BYTES,
  MAX_BLOCKLIST,
  hash,
  normalizeText,
  normalizeHost,
  sanitizeBlocklist,
  isBlockedHost,
  dataUrlBytes,
  textEntry,
  imageEntry,
  insertEntry,
  searchEntries,
  forRenderer,
  summarize
}
