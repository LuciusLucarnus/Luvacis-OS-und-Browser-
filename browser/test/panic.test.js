'use strict'

/**
 * Panik-Knopf: Fenster, Tabs, 15-Minuten-Verlauf, Downloads und der optionale
 * Ruhebildschirm. Keine Electron-Abhängigkeit, damit die Grenzen direkt
 * geprüft werden können.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  PANIC_HISTORY_MS,
  PANIC_CALM_MS,
  clearRecentHistory,
  performPanic
} = require('../src/main/lib/panic')

function makeWindow() {
  return {
    destroyed: false,
    shown: 0,
    focused: 0,
    isDestroyed() {
      return this.destroyed
    },
    destroy() {
      this.destroyed = true
    },
    show() {
      this.shown += 1
    },
    focus() {
      this.focused += 1
    },
    isMinimized() {
      return false
    }
  }
}

function makeShell(name, { privateWindow = false, app = false, workspaceId = null } = {}) {
  return {
    name,
    isPrivate: privateWindow,
    isApp: app,
    workspaceId,
    win: makeWindow(),
    session: null,
    saved: false,
    sent: [],
    loadSession(session) {
      this.session = session
    },
    saveSession() {
      this.saved = true
    },
    send(type, payload) {
      this.sent.push({ type, payload })
    }
  }
}

function makeApp({ cleanup = true, calm = false } = {}) {
  const keep = makeShell('keep', { workspaceId: 'w1' })
  const other = makeShell('other', { workspaceId: 'w2' })
  const popup = makeWindow()
  const workspaces = {
    w1: { id: 'w1', session: { tabs: [{ url: 'https://old.example/' }] } },
    w2: { id: 'w2', session: { tabs: [{ url: 'https://old.example/' }] } }
  }
  const store = {
    data: {
      settings: { panicCleanup: cleanup, panicCalmScreen: calm },
      history: [
        { url: 'https://keep.example/', visitedAt: 2_000_000_000 - 900_001 },
        { url: 'https://recent.example/', visitedAt: 2_000_000_000 - 60_000 }
      ]
    },
    saves: 0,
    save() {
      this.saves += 1
    }
  }
  let cleared = false
  const app = {
    store,
    windows: [keep, other],
    activeShell: other,
    findWorkspace(id) {
      return workspaces[id] || null
    },
    createWindow() {
      throw new Error('keep window fehlt')
    },
    downloads: {
      panicClear() {
        cleared = true
      }
    }
  }
  return { app, keep, other, popup, workspaces, store, wasCleared: () => cleared }
}

test('Panik-Grenzen: 15 Minuten und 5 Minuten sind fest', () => {
  assert.equal(PANIC_HISTORY_MS, 15 * 60 * 1000)
  assert.equal(PANIC_CALM_MS, 5 * 60 * 1000)
})

test('Verlauf: genau die letzten 15 Minuten fliegen raus, ältere bleiben', () => {
  const now = 2_000_000_000
  const entries = [
    { id: 'old', visitedAt: now - PANIC_HISTORY_MS - 1 },
    { id: 'edge', visitedAt: now - PANIC_HISTORY_MS },
    { id: 'recent', visitedAt: now - 1000 },
    { id: 'now', visitedAt: now },
    { id: 'broken', visitedAt: 'kaputt' }
  ]
  const kept = clearRecentHistory(entries, now)
  assert.deepEqual(
    kept.map((entry) => entry.id),
    ['old', 'broken']
  )
})

test('Panik schließt alle Tabs und Fenster und zeigt die Startseite', () => {
  const { app, keep, other, popup, workspaces, store, wasCleared } = makeApp()
  const result = performPanic(app, {
    now: 2_000_000_000,
    allWindows: [keep.win, other.win, popup]
  })
  assert.equal(result.ok, true)
  assert.equal(keep.win.shown, 1)
  assert.equal(keep.win.focused, 1)
  assert.equal(other.win.destroyed, true)
  assert.equal(popup.destroyed, true)
  assert.deepEqual(app.windows, [keep])
  assert.equal(app.activeShell, keep)
  assert.deepEqual(keep.session.tabs.map((tab) => tab.url), ['about:newtab'])
  assert.equal(keep.saved, true)
  assert.deepEqual(workspaces.w2.session.tabs.map((tab) => tab.url), ['about:newtab'])
  assert.equal(store.data.history.length, 1)
  assert.equal(store.data.history[0].url, 'https://keep.example/')
  assert.equal(wasCleared(), true)
  assert.deepEqual(keep.sent.map((entry) => entry.type), ['panic:reset'])
})

test('Panik mit ausgeschalteter Löschung ändert Verlauf und Downloads nicht', () => {
  const { app, keep, popup, store, wasCleared } = makeApp({ cleanup: false, calm: true })
  const before = [...store.data.history]
  performPanic(app, { now: 2_000_000_000, allWindows: [keep.win, popup] })
  assert.deepEqual(store.data.history, before)
  assert.equal(wasCleared(), false)
  assert.equal(keep.session.tabs[0].url, 'about:newtab')
  assert.deepEqual(keep.sent.map((entry) => entry.type), ['panic:reset', 'panic:calm'])
  assert.equal(keep.sent[1].payload.ms, PANIC_CALM_MS)
})

test('Panik lässt den Ruhebildschirm standardmäßig aus', () => {
  const { app, keep } = makeApp({ cleanup: true, calm: false })
  performPanic(app, { now: 2_000_000_000, allWindows: [keep.win] })
  assert.deepEqual(keep.sent.map((entry) => entry.type), ['panic:reset'])
})
