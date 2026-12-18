'use strict'

/**
 * Panik-Knopf: keine Rückfrage, keine Meldung, keine Zählung.
 *
 * Die Funktionen hier sind absichtlich ohne Electron, damit die Grenzen
 * (15 Minuten Verlauf, 5-Minuten-Bildschirm) einzeln prüfbar bleiben.
 */

const PANIC_HISTORY_MS = 15 * 60 * 1000
const PANIC_CALM_MS = 5 * 60 * 1000

function emptySession() {
  return {
    tabs: [{ url: 'about:newtab' }],
    groups: [],
    activeIndex: 0,
    splitIndex: null,
    activePane: 'main'
  }
}

/**
 * Entfernt genau die Einträge der letzten 15 Minuten. Ältere Einträge bleiben.
 * Ein Eintrag exakt an der Grenze zählt noch als „letzte 15 Minuten“.
 */
function clearRecentHistory(entries, now = Date.now(), windowMs = PANIC_HISTORY_MS) {
  const list = Array.isArray(entries) ? entries : []
  const cutoff = Number(now) - Math.max(0, Number(windowMs) || 0)
  return list.filter((entry) => {
    const visitedAt = Number(entry && entry.visitedAt)
    // Ohne brauchbaren Zeitstempel wird nichts gelöscht – nicht raten.
    return !Number.isFinite(visitedAt) || visitedAt < cutoff
  })
}

/**
 * Schließt alle Tabs in allen Fenstern, behält genau ein normales Fenster und
 * setzt es auf die Startseite. Andere Fenster und nicht verwaltete Fenster
 * (etwa Pop-ups) werden sofort zerstört.
 *
 * @param {object} app Nova-Instanz
 * @param {{now?: number, allWindows?: Array<object>}} options
 */
function performPanic(app, { now = Date.now(), allWindows = [] } = {}) {
  if (!app || !app.store || !app.store.data) return { ok: false }
  const settings = app.store.data.settings || {}
  const windows = Array.isArray(app.windows) ? [...app.windows] : []

  let keep = windows.find(
    (entry) => entry && !entry.isApp && !entry.isPrivate && entry.win && !entry.win.isDestroyed()
  )
  if (!keep && typeof app.createWindow === 'function') {
    keep = app.createWindow({})
  }
  if (!keep) return { ok: false }

  // Andere normale Fenster würden ihren alten Arbeitsbereich behalten, wenn
  // sie ohne Speichern zerstört werden. Darum zuerst auf die Startseite setzen.
  for (const shellWindow of windows) {
    if (!shellWindow || shellWindow === keep) continue
    if (!shellWindow.isPrivate && !shellWindow.isApp && shellWindow.workspaceId && typeof app.findWorkspace === 'function') {
      const workspace = app.findWorkspace(shellWindow.workspaceId)
      if (workspace) workspace.session = emptySession()
    }
    try {
      if (shellWindow.win && !shellWindow.win.isDestroyed()) shellWindow.win.destroy()
    } catch {
      /* Fenster ist schon weg */
    }
  }

  // Nova führt nach der Panik nur noch das behaltene Fenster.
  if (Array.isArray(app.windows)) app.windows = [keep]
  if (app.activeShell !== undefined) app.activeShell = keep

  // Pop-ups und andere nicht von Nova verwaltete Fenster gehören auch dazu.
  for (const win of Array.isArray(allWindows) ? allWindows : []) {
    if (!win || (keep.win && win === keep.win)) continue
    try {
      if (!win.isDestroyed()) win.destroy()
    } catch {
      /* Fenster ist schon weg */
    }
  }

  // Die Startseite ersetzt alle Tabs im behaltenen Fenster.
  if (typeof keep.loadSession === 'function') keep.loadSession(emptySession())
  try {
    if (keep.win && !keep.win.isDestroyed()) {
      if (keep.win.isMinimized && keep.win.isMinimized()) keep.win.restore()
      keep.win.show()
      keep.win.focus()
    }
  } catch {
    /* Fenster ist schon weg */
  }
  if (typeof keep.saveSession === 'function') {
    try {
      keep.saveSession()
    } catch {
      /* Der Startseitenzustand wird beim nächsten Speichern erneut geschrieben. */
    }
  }

  if (settings.panicCleanup !== false) {
    app.store.data.history = clearRecentHistory(app.store.data.history, now)
    if (app.downloads && typeof app.downloads.panicClear === 'function') app.downloads.panicClear()
    app.store.save()
  }

  // Auch offene Overlays, Suche und Ambient-Modus gehören zur alten Ansicht.
  if (typeof keep.send === 'function') keep.send('panic:reset', {})
  if (settings.panicCalmScreen === true && typeof keep.send === 'function') {
    keep.send('panic:calm', { ms: PANIC_CALM_MS })
  }

  return { ok: true }
}

module.exports = {
  PANIC_HISTORY_MS,
  PANIC_CALM_MS,
  emptySession,
  clearRecentHistory,
  performPanic
}
