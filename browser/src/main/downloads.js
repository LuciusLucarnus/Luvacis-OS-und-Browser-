'use strict'

/**
 * Downloads: Dateien werden ohne Nachfrage in den Download-Ordner gelegt
 * (wie in Chrome), mit Fortschritt, Pause/Fortsetzen und Verlauf.
 */

const fs = require('node:fs')
const path = require('node:path')
const { shell } = require('electron')
const {
  MAX_RECORDS,
  ACTIVE_STATES,
  normalizeRecords,
  canRetry,
  toolbarHint: hintFor,
  sanitizeRate
} = require('./lib/downloadstate')

function uniquePath(dir, filename) {
  const safeName = String(filename || 'download').replace(/[\\/:*?"<>|]/g, '_').slice(0, 180) || 'download'
  let candidate = path.join(dir, safeName)
  if (!fs.existsSync(candidate)) return candidate
  const ext = path.extname(safeName)
  const stem = path.basename(safeName, ext)
  for (let index = 1; index < 500; index += 1) {
    candidate = path.join(dir, `${stem} (${index})${ext}`)
    if (!fs.existsSync(candidate)) return candidate
  }
  return path.join(dir, `${stem}-${Date.now()}${ext}`)
}

class Downloads {
  constructor({ app, store, logger = console }) {
    this.app = app
    this.store = store
    this.logger = logger
    this.items = new Map()
    this.seq = 0
    this._broadcastTimer = null
    this._listeners = new Set()
    // Nach einem Neustart laufen keine Downloads weiter – ehrlich als unterbrochen führen.
    this.records = normalizeRecords(store.data.downloads, { max: MAX_RECORDS })
  }

  defaultFolder() {
    const configured = this.store.data.settings.downloadsFolder
    if (configured) {
      try {
        fs.mkdirSync(configured, { recursive: true })
        return configured
      } catch {
        /* fallback unten */
      }
    }
    try {
      const dir = this.app.electronApp.getPath('downloads')
      fs.mkdirSync(dir, { recursive: true })
      return dir
    } catch {
      const dir = path.join(this.app.electronApp.getPath('userData'), 'Downloads')
      fs.mkdirSync(dir, { recursive: true })
      return dir
    }
  }

  attach(browserSession) {
    browserSession.on('will-download', (event, item, webContents) => {
      const id = `dl-${Date.now().toString(36)}-${++this.seq}`
      // Downloads aus privaten Fenstern bleiben ungespeichert und unsichtbar.
      const owner = webContents ? this.app.shellForWebContents(webContents) : null
      const isPrivate = !!owner?.isPrivate
      const folder = this.defaultFolder()
      const target = uniquePath(folder, item.getFilename())
      item.setSavePath(target)

      const record = {
        id,
        url: item.getURL(),
        filename: path.basename(target),
        path: target,
        mime: item.getMimeType(),
        total: item.getTotalBytes(),
        received: item.getReceivedBytes(),
        state: 'progress',
        paused: false,
        private: isPrivate,
        startedAt: Date.now(),
        site: webContents ? webContents.getURL() : ''
      }
      this.items.set(id, item)
      if (!isPrivate) {
        this.records.unshift(record)
        this.records = this.records.slice(0, MAX_RECORDS)
        this.persist()
        this.broadcast()
      }

      let lastSample = { at: Date.now(), received: item.getReceivedBytes() }
      item.on('updated', () => {
        record.received = item.getReceivedBytes()
        record.total = item.getTotalBytes()
        record.paused = item.isPaused()
        record.state = item.isPaused() ? 'paused' : 'progress'
        // Echte Geschwindigkeit aus zwei Messpunkten; geglättet, damit die
        // Anzeige nicht bei jedem Ereignis springt.
        const now = Date.now()
        const elapsed = now - lastSample.at
        if (elapsed >= 400 && record.received >= lastSample.received) {
          const rate = ((record.received - lastSample.received) * 1000) / elapsed
          record.rate = sanitizeRate(record.rate ? record.rate * 0.55 + rate * 0.45 : rate)
          lastSample = { at: now, received: record.received }
        }
        this.broadcast()
      })

      item.on('done', (doneEvent, state) => {
        record.received = item.getReceivedBytes()
        record.total = item.getTotalBytes()
        record.paused = false
        record.rate = 0
        record.doneAt = Date.now()
        record.state = state === 'completed' ? 'completed' : state === 'cancelled' ? 'cancelled' : 'failed'
        this.items.delete(id)
        this.persist()
        this.broadcast()
        if (state === 'completed') {
          this.app.onDownloadFinished?.(record)
        }
      })
    })
  }

  persist() {
    this.store.data.downloads = this.records.filter((record) => !record.private)
    this.store.save()
  }

  broadcast() {
    if (this._broadcastTimer) return
    this._broadcastTimer = setTimeout(() => {
      this._broadcastTimer = null
      for (const listener of this._listeners) {
        try {
          listener(this.records)
        } catch {
          /* egal */
        }
      }
      this.app.broadcastAll?.()
    }, 400)
  }

  /** Trägt eine bereits geschriebene Datei ein (z. B. Screenshot). */
  addManualRecord({ path: filePath, filename, bytes, url }) {
    const record = {
      id: `dl-${Date.now().toString(36)}-${++this.seq}`,
      url: url || '',
      filename: filename || path.basename(filePath),
      path: filePath,
      mime: 'image/png',
      total: bytes || 0,
      received: bytes || 0,
      state: 'completed',
      paused: false,
      startedAt: Date.now(),
      doneAt: Date.now()
    }
    this.records.unshift(record)
    this.records = this.records.slice(0, MAX_RECORDS)
    this.persist()
    this.broadcast()
    return record
  }

  onChange(listener) {
    this._listeners.add(listener)
    return () => this._listeners.delete(listener)
  }

  list() {
    return this.records.filter((record) => !record.private).map((record) => ({ ...record }))
  }

  active() {
    return this.records.filter((record) => !record.private && ACTIVE_STATES.has(record.state))
  }

  /** Kurzhinweis für den Werkzeugleisten-Knopf (Anzahl, Prozent, Datei). */
  toolbarHint() {
    return hintFor(this.list())
  }

  /** Ändert sich mit jedem Fortschritt – die Seitenleiste zeichnet dann neu. */
  progressTick() {
    return this.active()
      .map((record) => `${record.id}:${record.received}:${record.state}`)
      .join('|')
  }

  async open(id) {
    const record = this.records.find((entry) => entry.id === id)
    if (!record) return { ok: false, error: 'Download nicht gefunden' }
    if (!fs.existsSync(record.path)) return { ok: false, error: 'Datei existiert nicht mehr' }
    const error = await shell.openPath(record.path)
    return error ? { ok: false, error } : { ok: true }
  }

  reveal(id) {
    const record = this.records.find((entry) => entry.id === id)
    if (!record) return { ok: false }
    shell.showItemInFolder(record.path)
    return { ok: true }
  }

  pause(id) {
    const item = this.items.get(id)
    if (!item) return { ok: false }
    item.pause()
    return { ok: true }
  }

  resume(id) {
    const item = this.items.get(id)
    if (!item) return { ok: false }
    if (typeof item.canResume === 'function' && !item.canResume()) return { ok: false, error: 'Fortsetzen nicht möglich' }
    item.resume()
    return { ok: true }
  }

  cancel(id) {
    const item = this.items.get(id)
    if (!item) return { ok: false, error: 'Dieser Download läuft nicht mehr.' }
    item.cancel()
    return { ok: true }
  }

  /**
   * Erneut versuchen: beginnt einen neuen Download derselben Adresse. Der alte
   * Eintrag verschwindet – er war nur der fehlgeschlagene Versuch.
   */
  retry(id) {
    const record = this.records.find((entry) => entry.id === id)
    if (!record) return { ok: false, error: 'Download nicht gefunden' }
    if (!canRetry(record)) {
      return {
        ok: false,
        error: /^https?:\/\//i.test(record.url || '')
          ? 'Erneut versuchen geht nur bei fehlgeschlagenen oder unterbrochenen Downloads.'
          : 'Zu diesem Eintrag gibt es keine Adresse zum erneuten Laden.'
      }
    }
    try {
      this.records = this.records.filter((entry) => entry.id !== record.id)
      this.persist()
      this.broadcast()
      this.app.browserSession.downloadURL(record.url)
      return { ok: true, url: record.url }
    } catch (err) {
      return { ok: false, error: `Erneut versuchen fehlgeschlagen: ${err.message}` }
    }
  }

  remove(id) {
    // Ein laufender Download bleibt in der Liste – erst abbrechen, dann weg.
    if (this.items.has(id)) return { ok: false, error: 'Erst abbrechen, dann entfernen.' }
    this.records = this.records.filter((record) => record.id !== id)
    this.persist()
    this.broadcast()
    return { ok: true }
  }

  clear() {
    // Laufende Downloads dieser Sitzung bleiben, alles andere fliegt raus.
    this.records = this.records.filter((record) => this.items.has(record.id))
    this.persist()
    this.broadcast()
    return { ok: true }
  }

  /**
   * Panik: alle laufenden Downloads abbrechen und die lokale Downloadliste
   * vollständig leeren. Bereits geschriebene Dateien werden nicht gelöscht.
   * Kein Protokoll und keine Meldung – der Aufruf kommt aus dem Panik-Pfad.
   */
  panicClear() {
    for (const item of this.items.values()) {
      try {
        item.cancel()
      } catch {
        /* Download war schon beendet */
      }
    }
    this.items.clear()
    this.records = []
    this.persist()
    this.broadcast()
    return { ok: true }
  }
}

module.exports = { Downloads, uniquePath }
