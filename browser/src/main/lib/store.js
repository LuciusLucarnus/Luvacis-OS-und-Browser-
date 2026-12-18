'use strict'

/**
 * Kleiner JSON-Speicher mit verzögertem, atomarem Schreiben.
 *
 * Alle Browserdaten (Einstellungen, Lesezeichen, Verlauf, Downloads, Sitzung)
 * liegen in einer Datei im Benutzerdaten-Ordner. Schreiben passiert über eine
 * temporäre Datei + rename, damit ein Absturz keine halbe Datei hinterlässt.
 */

const fs = require('node:fs')
const path = require('node:path')

function isPlainObject(value) {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

function deepMerge(base, override) {
  if (!isPlainObject(base) || !isPlainObject(override)) {
    return override === undefined ? base : override
  }
  const out = { ...base }
  for (const [key, value] of Object.entries(override)) {
    if (value === undefined) continue
    out[key] = isPlainObject(value) && isPlainObject(base[key]) ? deepMerge(base[key], value) : value
  }
  return out
}

function clone(value) {
  return typeof structuredClone === 'function' ? structuredClone(value) : JSON.parse(JSON.stringify(value))
}

class Store {
  /**
   * @param {{file:string, defaults?:object, debounceMs?:number, logger?:Console}} options
   */
  constructor({ file, defaults = {}, debounceMs = 500, logger = console }) {
    this.file = file
    this.defaults = defaults
    this.debounceMs = debounceMs
    this.logger = logger
    this.data = clone(defaults)
    this._timer = null
    this._dirty = false
    this._brokenNote = null
    this.load()
  }

  load() {
    let raw = null
    try {
      raw = fs.readFileSync(this.file, 'utf8')
    } catch (err) {
      if (err.code !== 'ENOENT') this.logger.warn?.('[store] Datei nicht lesbar:', err.message)
      this.data = clone(this.defaults)
      return this.data
    }
    try {
      const parsed = JSON.parse(raw)
      if (!isPlainObject(parsed)) throw new Error('kein Objekt')
      this.data = deepMerge(clone(this.defaults), parsed)
    } catch (err) {
      const broken = `${this.file}.broken-${Date.now()}`
      try {
        fs.renameSync(this.file, broken)
        this._brokenNote = broken
      } catch {
        /* egal */
      }
      this.logger.warn?.(`[store] Daten beschädigt, Sicherung liegt unter ${broken}`)
      this.data = clone(this.defaults)
    }
    return this.data
  }

  /** Als geändert markieren und verzögert schreiben. */
  save() {
    this._dirty = true
    if (this._timer) return
    this._timer = setTimeout(() => {
      this._timer = null
      this.flush()
    }, this.debounceMs)
    if (typeof this._timer.unref === 'function') this._timer.unref()
  }

  /** Sofort synchron schreiben (z. B. beim Beenden). */
  flush() {
    if (this._timer) {
      clearTimeout(this._timer)
      this._timer = null
    }
    const dir = path.dirname(this.file)
    const tmp = `${this.file}.tmp`
    try {
      fs.mkdirSync(dir, { recursive: true })
      fs.writeFileSync(tmp, JSON.stringify(this.data, null, 1))
      fs.renameSync(tmp, this.file)
      this._dirty = false
    } catch (err) {
      this.logger.error?.('[store] Speichern fehlgeschlagen:', err.message)
      try {
        fs.rmSync(tmp, { force: true })
      } catch {
        /* egal */
      }
    }
  }
}

module.exports = { Store, deepMerge }
