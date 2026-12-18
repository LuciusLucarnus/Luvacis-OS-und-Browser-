'use strict'

/**
 * Nova Shields – Werbe- und Tracking-Schutz.
 *
 * Ein Regelwerk pro Prozess, angewendet auf jede Browser-Session. Die
 * Basisliste liegt im Programm, eigene Listen lassen sich zuschalten.
 */

const fs = require('node:fs')
const path = require('node:path')
const { FilterEngine } = require('./lib/filter')
const { hostOf } = require('./lib/url')

const BASE_LIST = path.join(__dirname, 'assets', 'blocklist.txt')
const MAX_LIST_BYTES = 4 * 1024 * 1024

class Shield {
  constructor({ store, logger = console }) {
    this.store = store
    this.logger = logger
    this.engine = new FilterEngine()
    this.sessionCounts = new Map()
    this.sessionTotal = 0
    this._saveTimer = null
    this._listeners = new Set()
  }

  get settings() {
    return this.store.data.settings
  }

  init() {
    this.rebuild()
    return this
  }

  /** Baut das Regelwerk neu (Basisliste + eigene Listen). */
  rebuild() {
    const engine = new FilterEngine()
    try {
      engine.addList(fs.readFileSync(BASE_LIST, 'utf8'), { name: 'Lucavis Basisliste' })
    } catch (err) {
      this.logger.warn?.('[shield] Basisliste fehlt:', err.message)
    }
    for (const list of this.settings.customLists || []) {
      if (list.enabled === false) continue
      engine.addList(list.text || '', { name: list.name })
    }
    this.engine = engine
    return engine
  }

  get ruleCount() {
    return this.engine.ruleCount
  }

  /** Ist der Schutz für diese Seite aktiv? */
  isEnabledForUrl(rawUrl) {
    if (!this.settings.shields) return false
    const host = hostOf(rawUrl)
    if (!host) return true
    return !this.siteDisabled(host)
  }

  siteDisabled(host) {
    if (!host) return false
    const disabled = this.settings.disabledSites || []
    let current = host.toLowerCase()
    while (current) {
      if (disabled.includes(current)) return true
      const dot = current.indexOf('.')
      if (dot === -1) break
      current = current.slice(dot + 1)
    }
    return false
  }

  setGlobalEnabled(enabled) {
    this.settings.shields = !!enabled
    this.store.save()
    this.notify()
  }

  setSiteEnabled(host, enabled) {
    if (!host) return
    const clean = host.toLowerCase()
    const list = new Set(this.settings.disabledSites || [])
    if (enabled) list.delete(clean)
    else list.add(clean)
    this.settings.disabledSites = [...list]
    this.store.save()
    this.notify()
  }

  /** Zählt geblockte Anfragen pro Seite (und insgesamt). */
  countBlocked(siteHost, resourceHost) {
    const key = siteHost || resourceHost || 'unbekannt'
    this.sessionCounts.set(key, (this.sessionCounts.get(key) || 0) + 1)
    this.sessionTotal += 1
    this.store.data.stats.blocked = (this.store.data.stats.blocked || 0) + 1
    if (!this._saveTimer) {
      this._saveTimer = setTimeout(() => {
        this._saveTimer = null
        this.store.save()
        this.notify()
      }, 1500)
      if (typeof this._saveTimer.unref === 'function') this._saveTimer.unref()
    }
  }

  stats(siteHost) {
    const siteEnabled = siteHost ? !this.siteDisabled(siteHost) : true
    return {
      total: this.store.data.stats.blocked || 0,
      session: this.sessionTotal,
      site: siteHost ? this.sessionCounts.get(siteHost) || 0 : 0,
      // Wirksam ist der Schutz nur, wenn global UND für diese Seite an ist.
      enabled: !!this.settings.shields && siteEnabled,
      siteEnabled,
      global: this.settings.shields,
      rules: this.engine.ruleCount
    }
  }

  resetSession() {
    this.sessionCounts.clear()
    this.sessionTotal = 0
    this.notify()
  }

  onUpdate(listener) {
    this._listeners.add(listener)
    return () => this._listeners.delete(listener)
  }

  notify() {
    for (const listener of this._listeners) {
      try {
        listener()
      } catch {
        /* egal */
      }
    }
  }

  /** Hängt sich an eine Electron-Session. */
  attach(browserSession, { getSiteHost }) {
    browserSession.webRequest.onBeforeRequest({ urls: ['<all_urls>'] }, (details, callback) => {
      try {
        if (!this.settings.shields) return callback({})
        const isMainFrame = details.resourceType === 'mainFrame'
        if (isMainFrame) return callback({})

        const siteHost = getSiteHost(details.webContentsId) || hostOf(details.referrer || '')
        if (siteHost && this.siteDisabled(siteHost)) return callback({})

        const resourceHost = hostOf(details.url)
        if (this.engine.shouldBlock({ url: details.url, host: resourceHost, isMainFrame })) {
          this.countBlocked(siteHost || resourceHost, resourceHost)
          return callback({ cancel: true })
        }
      } catch (err) {
        this.logger.warn?.('[shield] Prüfung fehlgeschlagen:', err.message)
      }
      return callback({})
    })
  }

  /** Kosmetik-Regeln aus eigenen Listen (falls vorhanden). */
  cosmeticCss() {
    if (!this.engine.cosmetic.size) return ''
    return [...this.engine.cosmetic].map((selector) => `${selector}{display:none !important}`).join('\n')
  }

  /**
   * Fügt eine eigene Liste hinzu. Entweder als Text (Datei) oder als URL.
   * @param {{name?:string, url?:string, text?:string}} input
   */
  async addList({ name = '', url = '', text = '' }) {
    let content = text
    let listName = name
    if (!content && url) {
      const response = await fetch(url, { redirect: 'follow' })
      if (!response.ok) throw new Error(`Download fehlgeschlagen (${response.status})`)
      content = await response.text()
      if (!listName) listName = new URL(url).hostname
    }
    if (!content) throw new Error('Die Liste ist leer.')
    if (content.length > MAX_LIST_BYTES) throw new Error('Die Liste ist zu groß (max. 4 MB).')

    const engine = new FilterEngine()
    engine.addList(content)
    const entry = {
      id: `list-${Date.now().toString(36)}`,
      name: listName || 'Eigene Liste',
      url,
      enabled: true,
      text: content,
      rules: engine.ruleCount,
      updatedAt: Date.now()
    }
    const lists = (this.settings.customLists || []).filter((list) => list.url !== entry.url || !entry.url)
    lists.push(entry)
    this.settings.customLists = lists.slice(-12)
    this.store.save()
    this.rebuild()
    this.notify()
    return { id: entry.id, name: entry.name, rules: entry.rules }
  }

  removeList(id) {
    this.settings.customLists = (this.settings.customLists || []).filter((list) => list.id !== id)
    this.store.save()
    this.rebuild()
    this.notify()
  }

  toggleList(id, enabled) {
    for (const list of this.settings.customLists || []) {
      if (list.id === id) list.enabled = !!enabled
    }
    this.store.save()
    this.rebuild()
    this.notify()
  }

  async refreshLists() {
    const lists = this.settings.customLists || []
    let updated = 0
    for (const list of lists) {
      if (!list.url) continue
      try {
        const response = await fetch(list.url, { redirect: 'follow' })
        if (!response.ok) continue
        const text = await response.text()
        if (!text || text.length > MAX_LIST_BYTES) continue
        list.text = text
        list.updatedAt = Date.now()
        const engine = new FilterEngine()
        engine.addList(text)
        list.rules = engine.ruleCount
        updated += 1
      } catch {
        /* Liste bleibt wie sie ist */
      }
    }
    this.store.save()
    this.rebuild()
    this.notify()
    return updated
  }
}

module.exports = { Shield }
