'use strict'

/**
 * Website-Berechtigungen.
 *
 * Kamera, Mikrofon, Standort, Benachrichtigungen und Zwischenablage werden
 * gefragt – nie stillschweigend erlaubt. Unkritische Dinge (Vollbild,
 * Zeigersperre für Spiele) laufen direkt durch, wie in echten Browsern.
 */

const { hostOf, originOf } = require('./lib/url')

const LABELS = {
  media: 'Kamera und Mikrofon',
  geolocation: 'Standort',
  notifications: 'Benachrichtigungen',
  'clipboard-read': 'Zwischenablage lesen',
  'clipboard-sanitized-write': 'In die Zwischenablage schreiben',
  midi: 'MIDI-Geräte',
  midiSysex: 'MIDI-Geräte',
  'display-capture': 'Bildschirm aufnehmen',
  'idle-detection': 'Leerlauferkennung',
  'storage-access': 'Website-Daten teilen',
  'top-level-storage-access': 'Website-Daten teilen',
  openExternal: 'Externe App öffnen',
  fullscreen: 'Vollbild',
  pointerLock: 'Mauszeiger sperren',
  keyboardLock: 'Tastatur sperren',
  'window-placement': 'Fensterplatzierung',
  unknown: 'Unbekannte Berechtigung'
}

const AUTO_ALLOW = new Set(['fullscreen', 'pointerLock', 'keyboardLock', 'window-placement', 'openExternal'])
const SENSITIVE = new Set(['media', 'geolocation', 'notifications', 'clipboard-read', 'display-capture', 'midi', 'midiSysex', 'idle-detection'])

class Permissions {
  constructor({ app, store, logger = console }) {
    this.app = app
    this.store = store
    this.logger = logger
    this.pending = new Map()
    this.seq = 0
  }

  get decisions() {
    return this.store.data.settings.permissions || {}
  }

  /** Setzt die Handler an einer Session. */
  attach(browserSession) {
    browserSession.setPermissionRequestHandler((webContents, permission, callback, details) => {
      this.handleRequest(webContents, permission, callback, details)
    })

    browserSession.setPermissionCheckHandler((webContents, permission, requestingOrigin) => {
      if (AUTO_ALLOW.has(permission)) return true
      // Im privaten Fenster zählen Erinnerungen aus dem Normalprofil nicht.
      if (this.isPrivate(webContents)) return false
      const key = this.decisionKey(requestingOrigin || this.urlOf(webContents), permission)
      return this.decisions[key] === 'allow'
    })
  }

  urlOf(webContents) {
    try {
      return webContents && !webContents.isDestroyed() ? webContents.getURL() : ''
    } catch {
      return ''
    }
  }

  isPrivate(webContents) {
    const shellWindow = this.app.shellForWebContents(webContents)
    return !!(shellWindow && shellWindow.isPrivate)
  }

  decisionKey(rawUrl, permission) {
    const host = hostOf(rawUrl) || originOf(rawUrl) || 'unbekannt'
    return `${host}|${permission}`
  }

  handleRequest(webContents, permission, callback, details) {
    if (AUTO_ALLOW.has(permission)) {
      callback(true)
      return
    }
    if (!SENSITIVE.has(permission)) {
      // Unbekannte, unkritische Berechtigungen nicht blind erlauben.
      callback(false)
      return
    }

    const url = (details && (details.requestingUrl || details.requestingOrigin)) || this.urlOf(webContents)
    const shellWindow = this.app.shellForWebContents(webContents)
    const key = this.decisionKey(url, permission)
    const privateWindow = !!(shellWindow && shellWindow.isPrivate)
    const remembered = privateWindow ? null : this.decisions[key]
    if (remembered === 'allow') {
      callback(true)
      return
    }
    if (remembered === 'deny') {
      callback(false)
      return
    }

    if (!shellWindow) {
      callback(false)
      return
    }

    const id = `perm-${++this.seq}`
    let settled = false
    const finish = (allowed) => {
      if (settled) return
      settled = true
      this.pending.delete(id)
      clearTimeout(timer)
      callback(!!allowed)
    }
    const timer = setTimeout(() => finish(false), 45000)

    this.pending.set(id, { finish, key, shell: shellWindow, remember: !privateWindow })
    shellWindow.send('permission:request', {
      id,
      permission,
      label: LABELS[permission] || permission,
      host: hostOf(url) || url,
      url
    })
  }

  respond(id, allow, remember = false) {
    const entry = this.pending.get(id)
    if (!entry) return { ok: false }
    if (remember && entry.remember) {
      this.decisions[entry.key] = allow ? 'allow' : 'deny'
      this.store.data.settings.permissions = this.decisions
      this.store.save()
    }
    entry.finish(allow)
    return { ok: true }
  }

  /** Alle gespeicherten Entscheidungen verwerfen. */
  reset() {
    this.store.data.settings.permissions = {}
    this.store.save()
    return { ok: true }
  }

  list() {
    return Object.entries(this.decisions).map(([key, decision]) => {
      const [host, permission] = key.split('|')
      return { host, permission, label: LABELS[permission] || permission, decision }
    })
  }
}

module.exports = { Permissions, LABELS }
