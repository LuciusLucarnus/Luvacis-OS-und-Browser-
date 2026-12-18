'use strict'

/**
 * Lokale Sperre für Erwachsenenseiten.
 *
 * Nur Domains und Subdomains. Keine Inhaltsfilter, keine Cloud, keine
 * Telemetrie. Der PIN wird als gesalzener scrypt-Hash gespeichert.
 */

const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')

const BLOCKLIST_FILE = path.join(__dirname, 'assets', 'adult-blocklist.txt')
const PIN_MIN = 4
const PIN_MAX = 12
const PIN_PATTERN = /^\d{4,12}$/

function normalizeHost(input) {
  let raw = String(input || '').trim().toLowerCase()
  if (!raw) return ''
  try {
    const candidate = /^[a-z][a-z0-9+.-]*:\/\//i.test(raw) ? raw : `https://${raw}`
    raw = new URL(candidate).hostname
  } catch {
    return ''
  }
  return raw.replace(/\.$/, '')
}

function parseBlocklist(text) {
  const seen = new Set()
  for (const line of String(text || '').split(/\r?\n/)) {
    const value = line.trim().toLowerCase().replace(/^\./, '')
    if (!value || value.startsWith('#')) continue
    // Hosts-Dateien mit 0.0.0.0 sind nicht nötig; nur reine Domains.
    if (!/^[a-z0-9.-]+$/.test(value)) continue
    if (!value.includes('.')) continue
    seen.add(value)
  }
  return [...seen].sort()
}

function loadBlocklist(file = BLOCKLIST_FILE) {
  try {
    return parseBlocklist(fs.readFileSync(file, 'utf8'))
  } catch {
    return []
  }
}

function isBlockedHost(host, blocklist) {
  const target = normalizeHost(host)
  if (!target) return false
  for (const domain of Array.isArray(blocklist) ? blocklist : []) {
    const banned = normalizeHost(domain)
    if (!banned) continue
    if (target === banned || target.endsWith(`.${banned}`)) return true
  }
  return false
}

function isBlockedUrl(input, blocklist) {
  let parsed
  try {
    parsed = new URL(String(input || ''))
  } catch {
    return false
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return false
  return isBlockedHost(parsed.hostname, blocklist)
}

function isValidPin(pin) {
  return PIN_PATTERN.test(String(pin == null ? '' : pin))
}

function hashPin(pin, salt = crypto.randomBytes(16).toString('hex')) {
  if (!isValidPin(pin)) return null
  const hash = crypto.scryptSync(String(pin), String(salt), 32).toString('hex')
  return { version: 1, salt: String(salt), hash }
}

function parsePinRecord(record) {
  if (!record) return null
  if (typeof record === 'object') return record
  try {
    const parsed = JSON.parse(String(record))
    return parsed && typeof parsed === 'object' ? parsed : null
  } catch {
    return null
  }
}

function hasPinRecord(record) {
  const saved = parsePinRecord(record)
  return !!(saved && saved.salt && saved.hash)
}

function verifyPin(pin, record) {
  if (!isValidPin(pin)) return false
  const saved = parsePinRecord(record)
  if (!saved || !saved.salt || !saved.hash) return false
  try {
    const actual = crypto.scryptSync(String(pin), String(saved.salt), 32)
    const expected = Buffer.from(String(saved.hash), 'hex')
    return expected.length === actual.length && crypto.timingSafeEqual(expected, actual)
  } catch {
    return false
  }
}

class AdultLock {
  /** Einzige Wahrheit für „PIN gesetzt“ – auch für default/publicSettings. */
  static hasPin(record) {
    return hasPinRecord(record)
  }
  constructor({ store, blocklist = loadBlocklist() } = {}) {
    this.store = store
    this.blocklist = Array.isArray(blocklist) ? blocklist : []
  }

  get settings() {
    return this.store?.data?.settings || {}
  }

  get enabled() {
    // Fehlender Wert bedeutet: ab dem ersten Start AN.
    return this.settings.adultLockEnabled !== false
  }

  get hasPin() {
    return AdultLock.hasPin(this.settings.adultLockPin)
  }

  isBlocked(url) {
    return this.enabled && isBlockedUrl(url, this.blocklist)
  }

  enable() {
    this.settings.adultLockEnabled = true
    return { ok: true, changed: true }
  }

  disable(pin = '') {
    if (!this.enabled) return { ok: true, changed: false }
    if (this.hasPin && !verifyPin(pin, this.settings.adultLockPin)) {
      return { ok: false, error: 'PIN falsch. Die Sperre bleibt an.' }
    }
    this.settings.adultLockEnabled = false
    return { ok: true, changed: true }
  }

  setPin(oldPin, newPin) {
    if (this.hasPin && !verifyPin(oldPin, this.settings.adultLockPin)) {
      return { ok: false, error: 'Alte PIN falsch. Die PIN bleibt unverändert.' }
    }
    if (newPin == null || String(newPin) === '') {
      this.settings.adultLockPin = ''
      return { ok: true, removed: true }
    }
    if (!isValidPin(newPin)) {
      return { ok: false, error: 'Die PIN muss 4 bis 12 Ziffern haben.' }
    }
    this.settings.adultLockPin = hashPin(newPin)
    return { ok: true, removed: false }
  }
}

module.exports = {
  BLOCKLIST_FILE,
  PIN_MIN,
  PIN_MAX,
  normalizeHost,
  parseBlocklist,
  loadBlocklist,
  isBlockedHost,
  isBlockedUrl,
  isValidPin,
  hashPin,
  verifyPin,
  hasPinRecord,
  AdultLock
}
