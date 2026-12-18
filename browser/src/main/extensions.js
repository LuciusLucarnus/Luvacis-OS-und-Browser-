'use strict'

/**
 * Erweiterungen: Electron kann entpackte Chrome-Erweiterungen laden
 * (Manifest V2/V3, Teilmenge der APIs). Der Chrome Web Store wird nicht
 * unterstützt – Erweiterungen werden als Ordner ausgewählt.
 */

const fs = require('node:fs')
const path = require('node:path')

class Extensions {
  constructor({ store, logger = console }) {
    this.store = store
    this.logger = logger
    this.loaded = new Map() // id -> {id, name, version, path}
    this.browserSession = null
  }

  get entries() {
    return this.store.data.settings.extensions || []
  }

  async loadAll(browserSession) {
    this.browserSession = browserSession
    const keep = []
    for (const entry of this.entries) {
      const result = await this.load(entry.path, { persist: false })
      if (result.ok) keep.push(result.extension)
      else this.logger.warn?.(`[extensions] ${entry.name || entry.path} konnte nicht geladen werden: ${result.error}`)
    }
    this.store.data.settings.extensions = keep
    this.store.save()
    return keep
  }

  async load(dir, { persist = true } = {}) {
    if (!this.browserSession) return { ok: false, error: 'Session noch nicht bereit' }
    const manifestPath = path.join(dir, 'manifest.json')
    if (!fs.existsSync(manifestPath)) return { ok: false, error: 'Kein manifest.json im Ordner gefunden' }
    try {
      const extension = await this.browserSession.loadExtension(dir, { allowFileAccess: true })
      const info = {
        id: extension.id,
        name: extension.name || path.basename(dir),
        version: extension.version || '',
        path: dir
      }
      this.loaded.set(extension.id, info)
      if (persist) {
        const entries = this.entries.filter((entry) => entry.id !== info.id && entry.path !== dir)
        entries.push(info)
        this.store.data.settings.extensions = entries
        this.store.save()
      }
      return { ok: true, extension: info }
    } catch (err) {
      return { ok: false, error: err.message }
    }
  }

  async remove(id) {
    const entry = this.entries.find((item) => item.id === id)
    if (!entry) return { ok: false, error: 'Erweiterung nicht gefunden' }
    if (this.browserSession && typeof this.browserSession.removeExtension === 'function') {
      try {
        this.browserSession.removeExtension(id)
      } catch {
        /* war nicht geladen */
      }
    }
    this.loaded.delete(id)
    this.store.data.settings.extensions = this.entries.filter((item) => item.id !== id)
    this.store.save()
    return { ok: true }
  }

  list() {
    return this.entries.map((entry) => ({
      ...entry,
      active: this.loaded.has(entry.id)
    }))
  }
}

module.exports = { Extensions }
