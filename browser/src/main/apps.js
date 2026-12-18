'use strict'

/**
 * Seiten als App.
 *
 * Verwaltet die gespeicherten Seiten-Apps, öffnet sie in eigenen Fenstern ohne
 * Browserleiste und legt auf Wunsch eine Verknüpfung für Startmenü bzw.
 * Anwendungsliste an. Fenster und Eintrag hängen nur über die Id zusammen.
 */

const fs = require('node:fs')
const path = require('node:path')
const { shell, net } = require('electron')
const { sanitizeApps, appFromTab, shortcutSpec, jumpListEntries } = require('./lib/applinks')

class Apps {
  constructor({ app, store, logger = console }) {
    this.app = app
    this.store = store
    this.logger = logger
    // Fremde oder kaputte Einträge kommen nicht in die Liste.
    this.store.data.apps = sanitizeApps(this.store.data.apps)
  }

  get data() {
    return this.store.data
  }

  list() {
    return this.data.apps.map((entry) => ({ ...entry }))
  }

  find(id) {
    return this.data.apps.find((entry) => entry.id === String(id)) || null
  }

  /** Legt aus einem Tab eine App an. */
  create(tab, { name = '' } = {}) {
    const app = appFromTab(tab, { name, existing: this.data.apps })
    if (!app) return { ok: false, error: 'Nur echte Webseiten lassen sich als App anlegen.' }
    this.data.apps.push(app)
    this.store.save()
    this.refreshJumpList()
    this.app.broadcastAll()
    return { ok: true, app: { ...app } }
  }

  /** Öffnet die App – ein schon offenes Fenster kommt nach vorn. */
  async open(id) {
    const app = this.find(id)
    if (!app) return { ok: false, error: 'Diese App gibt es nicht mehr.' }
    const existing = this.app.windows.find((shellWindow) => shellWindow.appId === app.id && shellWindow.win && !shellWindow.win.isDestroyed())
    if (existing) {
      if (existing.win.isMinimized()) existing.win.restore()
      existing.win.show()
      existing.win.focus()
      return { ok: true, focused: true, app: { ...app } }
    }
    // Auch ohne Startmenü-Verknüpfung bekommt das Fenster sein Seiten-Icon.
    const iconPath = this.iconFor(app.id) || (app.icon ? await this.cacheIcon(app) : '')
    this.app.createWindow({ appId: app.id, icon: iconPath || undefined })
    return { ok: true, focused: false, app: { ...app } }
  }

  /** Schließt nur die Fenster dieser App. */
  closeWindows(id) {
    let closed = 0
    for (const shellWindow of [...this.app.windows]) {
      if (shellWindow.appId !== String(id)) continue
      try {
        shellWindow.closeWindow()
        closed += 1
      } catch {
        /* egal */
      }
    }
    return closed
  }

  remove(id) {
    const app = this.find(id)
    if (!app) return { ok: false, error: 'Diese App gibt es nicht mehr.' }
    this.closeWindows(app.id)
    this.data.apps = this.data.apps.filter((entry) => entry.id !== app.id)
    this.store.save()
    // Eine angelegte Verknüpfung darf nicht als Leiche im Startmenü bleiben.
    const spec = this.shortcutFor(app)
    if (spec.path) {
      try {
        fs.rmSync(spec.path, { force: true })
      } catch {
        /* egal */
      }
    }
    this.removeIcon(app.id)
    this.refreshJumpList()
    this.app.broadcastAll()
    return { ok: true, app: { ...app } }
  }

  registration() {
    return this.app.protocolRegistration ? this.app.protocolRegistration() : null
  }

  /** Ordner für die lokal zwischengespeicherten Seiten-Icons. */
  iconDir() {
    let home = ''
    try {
      home = this.app.electronApp.getPath('home')
    } catch {
      home = ''
    }
    return home ? path.join(home, '.local', 'share', 'icons', 'nova-apps') : ''
  }

  /** Nur Dateien, die Nova selbst für diese App angelegt hat – nie ein Pfad aus der Konfiguration. */
  iconFor(id) {
    const dir = this.iconDir()
    if (!dir) return ''
    for (const ext of ['png', 'ico', 'svg']) {
      const file = path.join(dir, `${id}.${ext}`)
      try {
        if (fs.statSync(file).isFile()) return file
      } catch {
        /* nicht vorhanden */
      }
    }
    return ''
  }

  removeIcon(id) {
    const dir = this.iconDir()
    if (!dir) return
    for (const ext of ['png', 'ico', 'svg']) {
      try {
        fs.rmSync(path.join(dir, `${id}.${ext}`), { force: true })
      } catch {
        /* egal */
      }
    }
  }

  /** Lädt das Seiten-Icon einmal herunter, damit Fenster und Startmenü es zeigen. */
  async cacheIcon(app) {
    const url = String(app?.icon || '')
    if (!/^https?:\/\//i.test(url) || typeof net?.fetch !== 'function') return ''
    try {
      const response = await net.fetch(url, { signal: AbortSignal.timeout(4000) })
      if (!response.ok) return ''
      const type = String(response.headers.get('content-type') || '').toLowerCase()
      const ext = type.includes('svg') ? 'svg' : type.includes('png') ? 'png' : type.includes('icon') || type.includes('ico') ? 'ico' : ''
      if (!ext) return ''
      const buffer = Buffer.from(await response.arrayBuffer())
      if (!buffer.length || buffer.length > 512 * 1024) return ''
      const dir = this.iconDir()
      if (!dir) return ''
      fs.mkdirSync(dir, { recursive: true })
      const file = path.join(dir, `${app.id}.${ext}`)
      fs.writeFileSync(file, buffer)
      return file
    } catch {
      return ''
    }
  }

  shortcutFor(app, iconPath = '') {
    let home = ''
    let appData = ''
    try {
      home = this.app.electronApp.getPath('home')
    } catch {
      home = ''
    }
    try {
      appData = this.app.electronApp.getPath('appData')
    } catch {
      appData = ''
    }
    return shortcutSpec({ platform: process.platform, registration: this.registration(), home, appData, app, iconPath })
  }

  /** Legt die Verknüpfung an und sagt ehrlich, was passiert ist. */
  async createShortcut(id) {
    const app = this.find(id)
    if (!app) return { ok: false, error: 'Diese App gibt es nicht mehr.' }
    const iconPath = this.iconFor(app.id) || (await this.cacheIcon(app))
    const spec = this.shortcutFor(app, iconPath)
    if (!spec.path) {
      return {
        ok: false,
        error: `Für ${process.platform} gibt es hier keine Startmenü-Verknüpfung – die App startet weiter aus Lucavis Browser.`
      }
    }
    try {
      fs.mkdirSync(path.dirname(spec.path), { recursive: true })
      if (spec.kind === 'desktop') {
        fs.writeFileSync(spec.path, spec.contents, 'utf8')
      } else if (spec.kind === 'lnk') {
        const written = shell.writeShortcutLink(spec.path, 'create', {
          target: spec.target,
          args: spec.args,
          description: spec.description,
          icon: spec.target,
          iconIndex: 0
        })
        if (!written) return { ok: false, error: 'Windows hat die Verknüpfung nicht angenommen.' }
      } else {
        return { ok: false, error: 'Dieses System kennt keine Startmenü-Verknüpfungen für Lucavis Browser.' }
      }
      this.refreshJumpList()
      return { ok: true, kind: spec.kind, path: spec.path }
    } catch (err) {
      return { ok: false, error: `Verknüpfung fehlgeschlagen: ${err.message}` }
    }
  }

  /** Sprungliste unter Windows – Fehler dürfen den Start nie stören. */
  refreshJumpList() {
    if (process.platform !== 'win32') return false
    try {
      const registration = this.registration()
      const items = jumpListEntries(this.data.apps, registration)
      if (!items.length) {
        this.app.electronApp.setJumpList(null)
        return true
      }
      this.app.electronApp.setJumpList([
        {
          name: 'Lucavis Apps',
          items: [
            ...items,
            { type: 'separator' },
            { type: 'task', title: 'Neues Fenster', program: registration.path, args: (registration.args || []).join(' ') }
          ]
        }
      ])
      return true
    } catch (err) {
      this.logger.warn?.('[apps] Sprungliste nicht gesetzt:', err.message)
      return false
    }
  }
}

module.exports = { Apps }
