'use strict'

/**
 * EVE im Hauptprozess.
 *
 * Der Renderer sieht nur Chatliste, Nachrichten und den öffentlichen
 * Konfigurationsstand. Der optionale Key wird mit Electrons safeStorage
 * verschlüsselt und liegt nie in nova.json.
 */

const fs = require('node:fs')
const path = require('node:path')
const { safeStorage } = require('electron')
const {
  DEFAULT_ENDPOINT,
  DEFAULT_MODEL,
  sanitizeEndpoint,
  sanitizeModel,
  chatUrl,
  buildContext,
  buildMessages,
  parseReply,
  modelError,
  makeChat,
  clipBytes
} = require('./lib/eve')
const { PAGE_DATA_SCRIPT, highlightScript, scrollScript } = require('./lib/eve-page')
const { findHighlights, tableToCsv, describePageData } = require('./lib/readable')
const { chatToFile } = require('./lib/eve-export')

const ACTION_LABELS = {
  summarize: 'Seite zusammenfassen',
  explain: 'Markierten Text erklären',
  rewrite: 'Text umschreiben',
  translate: 'Text übersetzen',
  table: 'Tabelle aus der Seite',
  tabs: 'Offene Tabs zusammenfassen'
}

function now() {
  return Date.now()
}

class Eve {
  constructor({ app, store, fetchImpl = globalThis.fetch, safeStorageImpl = safeStorage } = {}) {
    this.app = app
    this.store = store
    this.fetchImpl = fetchImpl
    this.safeStorage = safeStorageImpl
    this.userData = path.dirname(store.file)
    this.keyFile = path.join(this.userData, 'eve-key.bin')
    this.apiKey = ''
    this.timeoutMs = 60000

    const data = store.data
    if (!data.eve || typeof data.eve !== 'object') {
      data.eve = { endpoint: DEFAULT_ENDPOINT, model: DEFAULT_MODEL }
    }
    data.eve.endpoint = sanitizeEndpoint(data.eve.endpoint, DEFAULT_ENDPOINT) || DEFAULT_ENDPOINT
    data.eve.model = sanitizeModel(data.eve.model, DEFAULT_MODEL)
    if (!Array.isArray(data.eveChats)) data.eveChats = []
    this.loadKey()
  }

  /* ------------------------------------------------------------------ Key */

  encryptionAvailable() {
    try {
      return !!this.safeStorage && this.safeStorage.isEncryptionAvailable() === true
    } catch {
      return false
    }
  }

  loadKey() {
    this.apiKey = ''
    if (!this.encryptionAvailable()) return
    try {
      if (!fs.existsSync(this.keyFile)) return
      const encrypted = fs.readFileSync(this.keyFile)
      const value = this.safeStorage.decryptString(encrypted)
      this.apiKey = typeof value === 'string' ? value : ''
    } catch {
      this.apiKey = ''
    }
  }

  saveKey(key) {
    const value = String(key == null ? '' : key).trim()
    if (!value) {
      this.apiKey = ''
      try {
        fs.rmSync(this.keyFile, { force: true })
      } catch {
        /* Datei war schon weg */
      }
      return { ok: true, stored: false }
    }
    if (!this.encryptionAvailable()) {
      this.apiKey = value
      return {
        ok: false,
        stored: false,
        error: 'Der OS-Schlüsselbund ist nicht verfügbar. Der Key bleibt nur für diese Sitzung im Speicher.'
      }
    }
    try {
      const encrypted = this.safeStorage.encryptString(value)
      fs.mkdirSync(this.userData, { recursive: true })
      fs.writeFileSync(this.keyFile, encrypted, { mode: 0o600 })
      this.apiKey = value
      return { ok: true, stored: true }
    } catch (err) {
      this.apiKey = value
      return { ok: false, stored: false, error: `Key konnte nicht im Schlüsselbund gespeichert werden: ${err.message}` }
    }
  }

  /* --------------------------------------------------------------- Einstellungen */

  config() {
    const data = this.store.data.eve || {}
    return {
      endpoint: data.endpoint || DEFAULT_ENDPOINT,
      model: data.model || DEFAULT_MODEL,
      hasKey: !!this.apiKey || (this.encryptionAvailable() && fs.existsSync(this.keyFile)),
      keyStored: this.encryptionAvailable() && fs.existsSync(this.keyFile),
      encryptionAvailable: this.encryptionAvailable(),
      defaultEndpoint: DEFAULT_ENDPOINT,
      defaultModel: DEFAULT_MODEL
    }
  }

  configure(payload = {}) {
    const data = this.store.data
    if (!data.eve || typeof data.eve !== 'object') data.eve = {}
    if (payload.endpoint !== undefined) {
      const endpoint = sanitizeEndpoint(payload.endpoint, data.eve.endpoint || DEFAULT_ENDPOINT)
      if (!endpoint) return { ok: false, error: 'Der Endpoint muss eine gültige http- oder https-Adresse sein.' }
      data.eve.endpoint = endpoint
    }
    if (payload.model !== undefined) data.eve.model = sanitizeModel(payload.model, data.eve.model || DEFAULT_MODEL)
    let keyResult = null
    if (Object.prototype.hasOwnProperty.call(payload, 'key')) {
      keyResult = this.saveKey(payload.key)
    }
    this.store.save()
    this.app?.broadcastAll?.()
    return {
      ok: true,
      config: this.config(),
      keyStored: keyResult ? keyResult.stored : undefined,
      warning: keyResult && !keyResult.ok ? keyResult.error : undefined
    }
  }

  /* -------------------------------------------------------------------- Chats */

  listChats() {
    return [...(this.store.data.eveChats || [])]
      .sort((a, b) => (b.updatedAt || 0) - (a.updatedAt || 0))
      .map((chat) => ({
        id: chat.id,
        title: chat.title || 'Neuer Chat',
        updatedAt: chat.updatedAt || chat.createdAt || 0,
        messageCount: Array.isArray(chat.messages) ? chat.messages.length : 0
      }))
  }

  findChat(id) {
    return (this.store.data.eveChats || []).find((chat) => chat.id === String(id || '')) || null
  }

  newChat() {
    const chat = makeChat({ title: 'Neuer Chat' })
    this.store.data.eveChats.unshift(chat)
    this.store.data.eveChats = this.store.data.eveChats.slice(0, 100)
    this.store.save()
    this.app?.broadcastAll?.()
    return chat
  }

  getChat(id) {
    const chat = this.findChat(id)
    return chat ? { ...chat, messages: chat.messages.map((message) => ({ ...message })) } : null
  }

  deleteChat(id) {
    const list = this.store.data.eveChats || []
    const index = list.findIndex((chat) => chat.id === String(id || ''))
    if (index < 0) return { ok: false, error: 'Chat nicht gefunden.' }
    list.splice(index, 1)
    this.store.save()
    this.app?.broadcastAll?.()
    return { ok: true }
  }

  ensureChat(id, title) {
    let chat = this.findChat(id)
    if (!chat) {
      chat = makeChat({ title })
      this.store.data.eveChats.unshift(chat)
      this.store.data.eveChats = this.store.data.eveChats.slice(0, 100)
    }
    if (title && (!chat.title || chat.title === 'Neuer Chat')) chat.title = String(title).slice(0, 80)
    return chat
  }

  /* ------------------------------------------------------------------ Kontext */

  activeTab(shellWindow) {
    const tabs = shellWindow?.tabs
    if (!tabs) return null
    return tabs.focusedTab ? tabs.focusedTab() : tabs.active
  }

  /**
   * Liest die Seite einmal als sauberen Text. Ist der Reader offen, ist sein
   * Inhalt die Quelle; sonst wählt das Skript den Artikelbereich der Seite.
   * Roh-HTML verlässt die Seite nie.
   */
  async pageDataFor(shellWindow) {
    const tab = this.activeTab(shellWindow)
    if (!tab || tab.internal || !tab.view || tab.view.webContents.isDestroyed()) {
      return { ok: false, error: 'Öffne zuerst eine normale Webseite.' }
    }
    try {
      const data = await tab.view.webContents.executeJavaScript(PAGE_DATA_SCRIPT, true)
      if (!data || typeof data !== 'object') return { ok: false, error: 'Die Seite liefert keinen lesbaren Inhalt.' }
      return { ok: true, tab, data }
    } catch (err) {
      return { ok: false, error: `Die Seite konnte nicht gelesen werden: ${err.message}` }
    }
  }

  async contextFor(shellWindow, { includeTabs = false } = {}) {
    const tabs = shellWindow?.tabs
    const tab = this.activeTab(shellWindow)
    const data = await this.pageDataFor(shellWindow)
    const openTabs = includeTabs && tabs
      ? (tabs.serialize ? tabs.serialize() : []).filter((entry) => !entry.internal).map((entry) => ({
          id: entry.id,
          title: entry.title || '',
          url: entry.url || ''
        }))
      : []
    return buildContext({
      title: tab?.title || data?.data?.title || '',
      url: tab?.url || data?.data?.url || '',
      selection: data.ok ? data.data.selection : '',
      text: data.ok ? data.data.text : '',
      tabs: openTabs,
      reader: !!(data.ok && data.data.readerOpen)
    })
  }

  /* -------------------------------------------------------------- Seitenwerkzeuge */

  async outline(shellWindow) {
    const page = await this.pageDataFor(shellWindow)
    if (!page.ok) return { ok: false, error: page.error }
    return {
      ok: true,
      url: page.data.url,
      title: page.data.title,
      readerOpen: !!page.data.readerOpen,
      sections: page.data.sections || []
    }
  }

  async pageInfo(shellWindow) {
    const page = await this.pageDataFor(shellWindow)
    if (!page.ok) return { ok: false, error: page.error }
    const clipped = clipBytes(page.data.text, 1000000)
    const info = describePageData({
      url: page.data.url,
      title: page.data.title,
      text: clipped.text,
      meta: page.data.meta,
      jsonLd: page.data.jsonLd
    })
    return {
      ok: true,
      url: page.data.url,
      title: page.data.title,
      readerOpen: !!page.data.readerOpen,
      textTruncated: clipped.truncated,
      info
    }
  }

  async tables(shellWindow) {
    const page = await this.pageDataFor(shellWindow)
    if (!page.ok) return { ok: false, error: page.error }
    const tables = (page.data.tables || []).map((table, index) => {
      const csv = tableToCsv(table.rows)
      const clipped = clipBytes(csv, 1000000)
      return {
        index,
        name: table.caption || `Tabelle ${index + 1}`,
        rows: table.rows,
        rowCount: table.rows.length,
        csv: clipped.text,
        bytes: clipped.bytes,
        truncated: clipped.truncated
      }
    })
    return { ok: true, url: page.data.url, title: page.data.title, readerOpen: !!page.data.readerOpen, tables }
  }

  async highlights(shellWindow, { question = '' } = {}) {
    const page = await this.pageDataFor(shellWindow)
    if (!page.ok) return { ok: false, error: page.error }
    const clipped = clipBytes(page.data.text, 1000000)
    const found = findHighlights(clipped.text, question)
    return {
      ok: true,
      url: page.data.url,
      title: page.data.title,
      readerOpen: !!page.data.readerOpen,
      question: String(question || ''),
      terms: found.terms,
      hits: found.hits,
      occurrences: found.occurrences || 0,
      textTruncated: clipped.truncated
    }
  }

  async applyHighlights(shellWindow, { terms = [] } = {}) {
    const tab = this.activeTab(shellWindow)
    if (!tab || !tab.view || tab.view.webContents.isDestroyed()) return { ok: false, error: 'Keine Seite aktiv.' }
    try {
      const result = await tab.view.webContents.executeJavaScript(highlightScript(terms), true)
      return { ok: true, ...(result || { count: 0, active: false }) }
    } catch (err) {
      return { ok: false, error: `Markierungen konnten nicht gesetzt werden: ${err.message}` }
    }
  }

  async clearHighlights(shellWindow) {
    const tab = this.activeTab(shellWindow)
    if (!tab || !tab.view || tab.view.webContents.isDestroyed()) return { ok: false, error: 'Keine Seite aktiv.' }
    try {
      const result = await tab.view.webContents.executeJavaScript(highlightScript([], { clear: true }), true)
      return { ok: true, ...(result || { count: 0, active: false }) }
    } catch (err) {
      return { ok: false, error: `Markierungen konnten nicht entfernt werden: ${err.message}` }
    }
  }

  async scrollToSection(shellWindow, index) {
    const tab = this.activeTab(shellWindow)
    if (!tab || !tab.view || tab.view.webContents.isDestroyed()) return { ok: false, error: 'Keine Seite aktiv.' }
    try {
      const result = await tab.view.webContents.executeJavaScript(scrollScript(index), true)
      return { ok: true, ...(result || {}) }
    } catch (err) {
      return { ok: false, error: `Sprung zur Stelle fehlgeschlagen: ${err.message}` }
    }
  }

  /* --------------------------------------------------------------- Chat-Export */

  exportChat(id, { format = 'markdown', url = '', date = new Date() } = {}) {
    const chat = this.findChat(id)
    if (!chat) return { ok: false, error: 'Chat nicht gefunden.' }
    const exported = chatToFile(chat, { format, url: url || chat.url || '', date })
    return { ok: true, ...exported, title: chat.title || 'EVE-Chat' }
  }

  /* ------------------------------------------------------------------ Anfrage */

  async request(messages) {
    const config = this.config()
    const url = chatUrl(config.endpoint)
    if (!url) return { ok: false, error: 'Der Endpoint ist ungültig. Prüfe EVE → Einstellungen.' }
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), this.timeoutMs)
    try {
      const headers = { 'Content-Type': 'application/json' }
      if (this.apiKey) headers.Authorization = `Bearer ${this.apiKey}`
      const response = await this.fetchImpl(url, {
        method: 'POST',
        headers,
        body: JSON.stringify({ model: config.model, messages, stream: false }),
        signal: controller.signal
      })
      if (!response || !response.ok) {
        let detail = response ? `HTTP ${response.status}` : 'Keine Antwort'
        try {
          if (response && typeof response.text === 'function') {
            const raw = String(await response.text()).slice(0, 300)
            if (raw) detail += `: ${raw}`
          }
        } catch {
          /* egal */
        }
        if (response && response.status === 401) detail = 'Der Endpoint hat den API-Key abgelehnt.'
        return { ok: false, error: modelError(config.endpoint, detail) }
      }
      let payload
      try {
        payload = await response.json()
      } catch {
        return { ok: false, error: modelError(config.endpoint, 'Die Antwort war kein JSON.') }
      }
      const content = parseReply(payload)
      if (!content) return { ok: false, error: modelError(config.endpoint, 'Die Antwort war leer.') }
      return { ok: true, content }
    } catch (err) {
      const detail = err?.name === 'AbortError' ? 'Die Anfrage hat zu lange gedauert.' : err?.message || 'Verbindung fehlgeschlagen.'
      return { ok: false, error: modelError(config.endpoint, detail) }
    } finally {
      clearTimeout(timer)
    }
  }

  async ask({ chatId = '', prompt = '', action = '', context = {}, language = 'Deutsch' } = {}) {
    const text = String(prompt || '').trim()
    if (!text && !action) return { ok: false, error: 'Schreibe eine Frage oder wähle eine Schnellaktion.' }
    const label = ACTION_LABELS[action] || text.slice(0, 60) || 'Neuer Chat'
    const chat = this.ensureChat(chatId, label)
    const userText = text || ACTION_LABELS[action] || action
    const messages = buildMessages({ context, chat, prompt: text, action, language })
    if (!messages.some((message) => message.role === 'user')) {
      return { ok: false, error: 'Für diese Aktion fehlt ein Text. Markiere zuerst Text oder öffne eine Seite.' }
    }
    if (context && context.url) chat.url = String(context.url)
    if (context && context.title) chat.pageTitle = String(context.title)
    const at = now()
    chat.messages.push({ role: 'user', content: userText, at, action: action || undefined })
    chat.updatedAt = at
    if (!chat.title || chat.title === 'Neuer Chat') chat.title = label
    this.store.data.eve.lastChatId = chat.id
    this.store.save()
    this.app?.broadcastAll?.()
    const reply = await this.request(messages)
    if (!reply.ok) {
      return { ok: false, error: reply.error, chatId: chat.id, chat: this.getChat(chat.id) }
    }
    chat.messages.push({ role: 'assistant', content: reply.content, at: now() })
    chat.updatedAt = now()
    this.store.save()
    this.app?.broadcastAll?.()
    return { ok: true, chatId: chat.id, chat: this.getChat(chat.id) }
  }

  saveNote({ text = '', title = '', url = '' } = {}) {
    const body = String(text || '').trim()
    if (!body) return { ok: false, error: 'Die Antwort ist leer.' }
    const heading = String(title || 'EVE').trim() || 'EVE'
    const date = new Date().toLocaleString('de-DE')
    const entry = `## EVE · ${heading}\n${url ? `${url}\n` : ''}\n${body}\n\n_${date}_\n\n`
    this.store.data.notes = entry + (this.store.data.notes || '')
    this.store.save()
    this.app?.broadcastAll?.()
    return { ok: true }
  }
}

module.exports = { Eve, ACTION_LABELS }
