'use strict'

/**
 * Reader-Einstellungen.
 *
 * Es gibt eine Vorgabe für alle Seiten und je Website eine gemerkte Wahl
 * (Schriftgröße, Zeilenbreite, Schriftart, Farbschema). Die Wahl liegt im
 * Hauptprozess und nicht in localStorage der Seite: So übersteht sie das
 * Löschen der Browserdaten und gilt für jede Seite nur an ihrer Adresse.
 */

const THEMES = ['dark', 'sepia', 'light']
const FONTS = ['serif', 'sans']
const MIN_SIZE = 0.85
const MAX_SIZE = 1.7
const MAX_SITES = 200

const DEFAULT_READER_PREFS = Object.freeze({ theme: 'dark', size: 1.05, wide: false, font: 'serif' })

function clampSize(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return DEFAULT_READER_PREFS.size
  const clamped = Math.min(MAX_SIZE, Math.max(MIN_SIZE, number))
  return Math.round(clamped * 100) / 100
}

/** Nimmt beliebige Eingaben und gibt immer eine vollständige, gültige Wahl zurück. */
function sanitizePrefs(input, base = DEFAULT_READER_PREFS) {
  const source = input && typeof input === 'object' ? input : {}
  const fallback = base && typeof base === 'object' ? base : DEFAULT_READER_PREFS
  return {
    theme: THEMES.includes(source.theme) ? source.theme : THEMES.includes(fallback.theme) ? fallback.theme : 'dark',
    size: 'size' in source ? clampSize(source.size) : clampSize(fallback.size),
    wide: 'wide' in source ? !!source.wide : !!fallback.wide,
    font: FONTS.includes(source.font) ? source.font : FONTS.includes(fallback.font) ? fallback.font : 'serif'
  }
}

/** Nur http(s) haben eine sinnvolle Seite; about:, file: und Fehlerseiten nicht. */
function hostKey(url) {
  try {
    const parsed = new URL(String(url || ''))
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return ''
    return parsed.hostname.replace(/^www\./i, '').toLowerCase()
  } catch {
    return ''
  }
}

function prefsForHost(data, url) {
  const host = hostKey(url)
  const global = sanitizePrefs(data?.settings?.reader)
  if (!host) return global
  const site = data?.readerSites && typeof data.readerSites === 'object' ? data.readerSites[host] : null
  return site ? sanitizePrefs(site, global) : global
}

/**
 * Merkt sich die Wahl für eine Seite. Liefert den Host zurück oder '' wenn
 * die Seite keine eigene Wahl bekommen kann.
 */
function rememberPrefs(data, url, prefs) {
  const host = hostKey(url)
  if (!host) return ''
  if (!data.readerSites || typeof data.readerSites !== 'object') data.readerSites = {}
  data.readerSites[host] = { ...sanitizePrefs(prefs), updatedAt: Date.now() }
  const entries = Object.entries(data.readerSites)
  if (entries.length > MAX_SITES) {
    entries
      .sort((a, b) => (Number(b[1]?.updatedAt) || 0) - (Number(a[1]?.updatedAt) || 0))
      .slice(MAX_SITES)
      .forEach(([key]) => delete data.readerSites[key])
  }
  return host
}

/** Begrenzt gespeicherte Seiten beim Laden (kaputte oder fremde Daten). */
function sanitizeReaderSites(value) {
  const out = {}
  if (!value || typeof value !== 'object') return out
  for (const [host, prefs] of Object.entries(value).slice(0, MAX_SITES)) {
    if (!host || typeof host !== 'string') continue
    out[host] = { ...sanitizePrefs(prefs), updatedAt: Number(prefs?.updatedAt) || 0 }
  }
  return out
}

module.exports = {
  THEMES,
  FONTS,
  DEFAULT_READER_PREFS,
  clampSize,
  sanitizePrefs,
  sanitizeReaderSites,
  hostKey,
  prefsForHost,
  rememberPrefs
}
