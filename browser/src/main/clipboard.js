'use strict'

/**
 * Kopierverlauf im Hauptprozess.
 *
 * Electron 45 liest und schreibt die Zwischenablage asynchron (W3C-API). Text
 * kommt nur in den Verlauf, wenn die Seite kurz zuvor ein echtes Kopierereignis
 * gemeldet hat. Passwortfelder melden sich als vertraulich und werden nie
 * gespeichert. Bilder kommen nur über Novas Kontextmenü »Bild kopieren« mit
 * belegter Herkunft; fremde Bilder aus anderen Programmen bleiben außen vor.
 *
 * Nova schreibt beim Wiedereinfügen selbst in die Zwischenablage. Ein
 * Einmal-Schreibschutz verhindert, dass der eigene Eintrag ein zweites Mal
 * (und mit doppelter Meldung) im Verlauf landet.
 */

const { clipboard, nativeImage, ClipboardItem } = require('electron')
const {
  textEntry,
  imageEntry,
  insertEntry,
  searchEntries,
  forRenderer,
  summarize,
  normalizeText,
  normalizeHost,
  isBlockedHost,
  hash,
  TEXT_LIMIT
} = require('./lib/clipboard-history')

const POLL_MS = 900
const MARK_TTL_MS = 3000
const IMAGE_MARK_TTL_MS = 6000

class ClipboardHistory {
  constructor({ app }) {
    this.app = app
    this.timer = null
    this.started = false
    this.polling = false
    this.mark = null
    this.imageMark = null
    this.lastText = ''
    this.lastImageHash = ''
    this.ignoreText = ''
    this.ignoreImageHash = ''
  }

  get store() {
    return this.app.store
  }

  get settings() {
    return this.store.data.settings
  }

  get entries() {
    if (!Array.isArray(this.store.data.clipboardHistory)) this.store.data.clipboardHistory = []
    return this.store.data.clipboardHistory
  }

  async start() {
    if (this.started) return
    this.started = true
    // Erst den alten Stand merken, dann pollen: Ein Neustart soll nicht die
    // fremde, bereits vorhandene Zwischenablage in den Verlauf schreiben.
    this.lastText = await this.readText()
    const image = await this.readImage()
    this.lastImageHash = image ? image.hash : ''
    this.timer = setInterval(() => {
      this.poll().catch(() => {})
    }, POLL_MS)
    if (typeof this.timer.unref === 'function') this.timer.unref()
  }

  stop() {
    if (this.timer) clearInterval(this.timer)
    this.timer = null
    this.started = false
  }

  async readText() {
    try {
      return normalizeText(await clipboard.readText())
    } catch {
      return ''
    }
  }

  /** PNG aus der Zwischenablage als NativeImage und Hash. */
  async readImage() {
    try {
      const items = await clipboard.read()
      for (const item of items) {
        if (!item || !Array.isArray(item.types) || !item.types.includes('image/png')) continue
        const blob = await item.getType('image/png')
        if (!blob) continue
        const buffer = Buffer.from(await blob.arrayBuffer())
        if (!buffer.length) continue
        const image = nativeImage.createFromBuffer(buffer)
        if (!image || image.isEmpty()) continue
        return { image, png: buffer, hash: hash(buffer) }
      }
    } catch {
      /* keine Bilddaten */
    }
    return null
  }

  allowedHost(host) {
    if (this.settings.clipboardHistory === false) return false
    // Ohne belegte Domain gibt es keine Ausnahmeprüfung und keinen Eintrag.
    if (!normalizeHost(host)) return false
    return !isBlockedHost(host, this.settings.clipboardBlocklist)
  }

  /** Meldung aus `page.js` direkt nach einem Kopierereignis. */
  noteCopy(shellWindow, tab, data = {}) {
    if (!shellWindow || !tab || shellWindow.isPrivate || shellWindow.isApp) return
    // Der Frame, in dem kopiert wurde, zählt – nicht nur der aktive Tab.
    // Sonst könnte ein blockierter iframe über die erlaubte Oberfläche laufen.
    const sourceUrl = String(data.url || '')
    const host = normalizeHost(sourceUrl) || normalizeHost(tab.url)
    const sensitive = data.sensitive === true
    this.mark = {
      shellId: shellWindow.id,
      tabId: tab.id,
      title: tab.title || data.title || '',
      url: sourceUrl || tab.url || '',
      host,
      at: Date.now(),
      sensitive,
      text: normalizeText(data.text)
    }
    if (sensitive || !this.allowedHost(host)) {
      // Vertraulich oder ausgenommen: den aktuellen Stand nur als gesehen
      // merken, damit er später nicht doch noch auftaucht. Kein globaler
      // Schreibschutz – die nächste fremde Kopie soll wieder ankommen.
      this.mark = null
      this.imageMark = null
      this.readText().then((text) => {
        this.lastText = text
      })
      this.readImage().then((image) => {
        this.lastImageHash = image ? image.hash : ''
      })
    }
  }

  /** Erst der Klick auf »Bild kopieren« belegt die Herkunft. */
  noteImageCopy(shellWindow, tab, params = {}) {
    if (!shellWindow || !tab || shellWindow.isPrivate || shellWindow.isApp) return
    if (!params.srcURL && params.mediaType !== 'image') return
    // pageURL ist der Frame, in dem das Bild liegt. Das ist die richtige
    // Domain für die Ausnahmeliste, auch bei einem eingebetteten iframe.
    const sourceUrl = params.pageURL || tab.url || ''
    const host = normalizeHost(sourceUrl)
    if (!this.allowedHost(host)) return
    this.imageMark = {
      shellId: shellWindow.id,
      tabId: tab.id,
      title: tab.title || '',
      url: sourceUrl,
      host,
      at: Date.now()
    }
  }

  originFor(mark) {
    if (!mark) return null
    const shellWindow = this.app.windows.find((entry) => entry.id === mark.shellId)
    const tab = shellWindow?.tabs?.find(mark.tabId)
    return {
      title: tab?.title || mark.title || '',
      url: mark.url || tab?.url || '',
      // Die Domain der Kopierquelle hat Vorrang vor dem aktiven Tab.
      host: normalizeHost(mark.url || mark.host || tab?.url)
    }
  }

  async poll() {
    if (this.polling) return
    this.polling = true
    try {
      await this.pollOnce()
    } finally {
      this.polling = false
    }
  }

  async pollOnce() {
    if (this.settings.clipboardHistory === false) {
      // Trotzdem mitlesen, damit ein alter Stand beim Einschalten nicht als
      // neue Kopie erscheint.
      this.lastText = await this.readText()
      const image = await this.readImage()
      this.lastImageHash = image ? image.hash : ''
      return
    }

    const now = Date.now()
    const image = await this.readImage()
    const imageChanged = !!image && image.hash !== this.lastImageHash
    const text = await this.readText()

    if (imageChanged) {
      // Eigene Bildkopie genau einmal überspringen, nicht pauschal 3 Sekunden.
      if (this.ignoreImageHash && image.hash === this.ignoreImageHash) {
        this.ignoreImageHash = ''
        this.lastImageHash = image.hash
        this.lastText = text
        return
      }
      this.captureImage(image, now)
      this.lastImageHash = image.hash
      this.lastText = text
      return
    }

    // Kein Bild mehr: Eine später erneut kopierte, gleiche Grafik zählt wieder.
    if (!image) this.lastImageHash = ''

    // Eigene Textkopie genau einmal überspringen.
    if (this.ignoreText && text === this.ignoreText) {
      this.ignoreText = ''
      this.lastText = text
      return
    }

    if (text && text !== this.lastText) {
      this.captureText(text, now)
      this.lastText = text
    }
  }

  captureText(text, now) {
    const mark = this.mark
    this.mark = null
    if (!mark || mark.sensitive || now - mark.at > MARK_TTL_MS) return
    if (!this.allowedHost(mark.host)) return
    // Nur Text aus der Seite, nicht irgendein alter Zwischenablageinhalt.
    // Eine leere Marke (z. B. Bildkopie) darf keinen fremden Text öffnen.
    // Zeilenenden dürfen sich zwischen Seite und System unterscheiden.
    const sameText = String(text).replace(/\r\n?/g, '\n') === String(mark.text).replace(/\r\n?/g, '\n')
    if (!mark.text || !sameText) return
    const origin = this.originFor(mark)
    if (!origin || !this.allowedHost(origin.host)) return
    const entry = textEntry({
      text: text.slice(0, TEXT_LIMIT),
      title: origin.title,
      url: origin.url,
      host: origin.host,
      at: now
    })
    this.add(entry)
  }

  captureImage(image, now) {
    // Nur ein Bild aus Novas eigenem Kontextmenü hat eine belegte Herkunft.
    // Bilder aus anderen Programmen werden nicht übernommen und bekommen
    // auch keine falsche Tab-Herkunft.
    const mark = this.imageMark && now - this.imageMark.at <= IMAGE_MARK_TTL_MS ? this.imageMark : null
    this.imageMark = null
    if (!mark) return
    const origin = this.originFor(mark)
    if (!origin || !this.allowedHost(origin.host)) return
    const size = image.image.getSize()
    if (!image.png || !image.png.length) return
    const full = `data:image/png;base64,${image.png.toString('base64')}`
    const thumb = image.image.resize({ width: 96, quality: 'good' }).toDataURL()
    const entry = imageEntry({
      dataUrl: full,
      thumb,
      width: size.width,
      height: size.height,
      title: origin.title,
      url: origin.url,
      host: origin.host,
      at: now
    })
    this.add(entry)
  }

  add(entry) {
    if (!entry) return false
    this.store.data.clipboardHistory = insertEntry(this.entries, entry)
    this.store.save()
    // Offenes Panel und Zähler sofort nachziehen.
    this.app.broadcastAll()
    return true
  }

  list(query = '') {
    return searchEntries(this.entries, query).map(forRenderer)
  }

  stats() {
    return summarize(this.entries)
  }

  find(id) {
    return this.entries.find((entry) => entry.id === id) || null
  }

  async copy(id) {
    const entry = this.find(id)
    if (!entry) return { ok: false, error: 'Eintrag nicht gefunden.' }
    // Eigene Schreibvorgänge genau einmal nicht wieder erfassen.
    this.ignoreText = entry.kind === 'text' ? entry.text : ''
    this.ignoreImageHash = entry.kind === 'image' ? entry.hash : ''
    this.mark = null
    this.imageMark = null
    if (entry.kind === 'image') {
      try {
        const png = Buffer.from(String(entry.dataUrl).split(',')[1] || '', 'base64')
        const image = nativeImage.createFromDataURL(entry.dataUrl)
        if (!png.length || !image || image.isEmpty()) return { ok: false, error: 'Bild lässt sich nicht wiederherstellen.' }
        await clipboard.write([new ClipboardItem({ 'image/png': new Blob([png], { type: 'image/png' }) })])
        this.lastImageHash = entry.hash || hash(png)
        this.lastText = await this.readText()
      } catch (err) {
        this.ignoreImageHash = ''
        return { ok: false, error: err.message || 'Bild lässt sich nicht kopieren.' }
      }
    } else {
      try {
        await clipboard.writeText(entry.text)
        this.lastText = entry.text
        const image = await this.readImage()
        this.lastImageHash = image ? image.hash : ''
      } catch (err) {
        this.ignoreText = ''
        return { ok: false, error: err.message || 'Text lässt sich nicht kopieren.' }
      }
    }
    return { ok: true, kind: entry.kind }
  }

  async clear() {
    this.store.data.clipboardHistory = []
    this.mark = null
    this.imageMark = null
    this.ignoreText = ''
    this.ignoreImageHash = ''
    this.lastText = await this.readText()
    const image = await this.readImage()
    this.lastImageHash = image ? image.hash : ''
    this.store.save()
    this.app.broadcastAll()
    return { ok: true }
  }

  remove(id) {
    const before = this.entries.length
    this.store.data.clipboardHistory = this.entries.filter((entry) => entry.id !== id)
    if (this.entries.length === before) return { ok: false }
    this.store.save()
    this.app.broadcastAll()
    return { ok: true }
  }
}

module.exports = { ClipboardHistory, POLL_MS, MARK_TTL_MS }
