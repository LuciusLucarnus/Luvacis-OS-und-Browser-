'use strict'

/**
 * Anmelde-Dialoge für passwortgeschützte Seiten.
 *
 * Chromium kann HTTP-Basic- und Digest-Anmeldungen nicht selbst zeichnen –
 * ohne diesen Dialog bliebe die Seite einfach leer. Wie bei Berechtigungen
 * fragt Nova nach, statt Zugangsdaten stillschweigend zu wiederholen.
 */

const { hostOf } = require('./lib/url')

const TIMEOUT = 180000

class AuthRequests {
  constructor(app) {
    this.app = app
    this.pending = new Map()
    this.seq = 0
  }

  /** Hängt sich an die Login-Ereignisse der App. */
  attach() {
    this.app.electronApp.on('login', (event, webContents, details, authInfo, callback) => {
      event.preventDefault()
      const shellWindow = this.app.shellForWebContents(webContents)
      if (!shellWindow || !shellWindow.win || shellWindow.win.isDestroyed()) {
        callback()
        return
      }

      const id = `auth-${++this.seq}`
      let settled = false
      const finish = (credentials) => {
        if (settled) return
        settled = true
        this.pending.delete(id)
        clearTimeout(timer)
        if (credentials) callback(credentials.username, credentials.password)
        else callback()
      }
      const timer = setTimeout(() => finish(null), TIMEOUT)

      this.pending.set(id, { finish, shell: shellWindow })
      shellWindow.send('auth:request', {
        id,
        host: hostOf(details?.url || '') || authInfo?.host || 'Diese Seite',
        url: details?.url || '',
        realm: authInfo?.realm || '',
        scheme: authInfo?.scheme || '',
        isProxy: !!authInfo?.isProxy
      })
    })
  }

  respond(id, username, password) {
    const entry = this.pending.get(id)
    if (!entry) return { ok: false }
    entry.finish({ username: String(username ?? ''), password: String(password ?? '') })
    return { ok: true }
  }

  cancel(id) {
    const entry = this.pending.get(id)
    if (!entry) return { ok: false }
    entry.finish(null)
    return { ok: true }
  }

  /** Beim Schließen eines Fensters darf keine Anfrage offen bleiben. */
  cancelFor(shellWindow) {
    for (const [id, entry] of [...this.pending]) {
      if (entry.shell !== shellWindow) continue
      this.pending.delete(id)
      entry.finish(null)
    }
  }
}

module.exports = { AuthRequests }
