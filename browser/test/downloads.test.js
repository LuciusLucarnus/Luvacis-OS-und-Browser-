'use strict'

/**
 * Tests für Downloads: Neustart, Fortschritt, erneut versuchen.
 *
 * `normalizeRecords` räumt gespeicherte Einträge auf, `canRetry` sagt, was
 * überhaupt noch einmal geladen werden kann, und `toolbarHint` versorgt den
 * Knopf in der Werkzeugleiste. Der Klassen-Test prüft den echten Retry-Pfad
 * gegen eine stehende Browser-Session.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const Module = require('node:module')
const {
  normalizeRecords,
  canRetry,
  percentOf,
  stateLabel,
  toolbarHint,
  sanitizeRate,
  MAX_RECORDS
} = require('../src/main/lib/downloadstate')

test('Downloads: laufende Einträge werden nach Neustart ehrlich unterbrochen', () => {
  const records = normalizeRecords([
    { id: 'dl-1', url: 'https://a.example/x', filename: 'x.zip', state: 'progress', total: 100, received: 40, startedAt: 5 },
    { id: 'dl-2', url: 'https://a.example/y', filename: 'y.zip', state: 'paused', total: 100, received: 60, startedAt: 6 },
    { id: 'dl-3', url: 'https://a.example/z', filename: 'z.zip', state: 'completed', total: 100, received: 98, startedAt: 7, doneAt: 9 },
    { id: 'dl-4', filename: 'privat.zip', state: 'progress', private: true },
    null,
    { id: 'dl-5', filename: 'alt.zip', state: 'failed', total: -5, received: -3, startedAt: 8 },
    { id: 'dl-6', filename: 'kaputt.zip', state: 'quatsch' }
  ])
  assert.deepEqual(
    records.map((record) => record.state),
    ['interrupted', 'interrupted', 'completed', 'failed', 'quatsch']
  )
  assert.equal(records[0].received, 40)
  assert.equal(records[0].paused, false)
  assert.ok(records[0].doneAt > 0)
  // Fertig heißt: die volle Größe.
  assert.equal(records[2].received, 100)
  // Negative Zahlen werden nicht übernommen.
  assert.equal(records[3].total, 0)
  assert.equal(records[3].received, 0)
  assert.equal(normalizeRecords(null).length, 0)
  assert.ok(normalizeRecords(Array.from({ length: 500 }, (_v, index) => ({ id: `d${index}` }))).length === MAX_RECORDS)
})

test('Downloads: erneut versuchen nur mit Adresse und passendem Zustand', () => {
  assert.equal(canRetry({ state: 'failed', url: 'https://a.example/x.zip' }), true)
  assert.equal(canRetry({ state: 'interrupted', url: 'http://a.example/x.zip' }), true)
  assert.equal(canRetry({ state: 'cancelled', url: 'https://a.example/x.zip' }), true)
  assert.equal(canRetry({ state: 'completed', url: 'https://a.example/x.zip' }), false)
  assert.equal(canRetry({ state: 'progress', url: 'https://a.example/x.zip' }), false)
  // Screenshots haben keine Download-Adresse.
  assert.equal(canRetry({ state: 'failed', url: '' }), false)
  assert.equal(canRetry(null), false)
})

test('Downloads: Prozent, Zustandstext und Werkzeugleisten-Hinweis', () => {
  assert.equal(percentOf({ received: 25, total: 100 }), 25)
  assert.equal(percentOf({ received: 25, total: 0, state: 'completed' }), 100)
  assert.equal(percentOf({ received: 500, total: 100 }), 100)
  assert.equal(stateLabel('interrupted'), 'unterbrochen')
  assert.equal(stateLabel('was-auch-immer'), 'was-auch-immer')
  assert.equal(sanitizeRate(1234.6), 1235)
  assert.equal(sanitizeRate(-1), 0)
  assert.equal(sanitizeRate('viel'), 0)

  const active = toolbarHint([
    { filename: 'a.zip', state: 'progress', received: 30, total: 60 },
    { filename: 'b.zip', state: 'paused', received: 1, total: 2 }
  ])
  assert.equal(active.active, 2)
  assert.equal(active.percent, 50)
  assert.match(active.text, /2 Downloads laufen/)
  assert.match(active.text, /a\.zip/)

  const one = toolbarHint([{ filename: 'a.zip', state: 'progress', received: 30, total: 60 }])
  assert.equal(one.text, 'a.zip · 50 %')

  const finished = toolbarHint([{ filename: 'fertig.zip', state: 'completed', received: 9, total: 9 }])
  assert.equal(finished.active, 0)
  assert.match(finished.text, /fertig\.zip · fertig/)

  const broken = toolbarHint([{ filename: 'kaputt.zip', state: 'interrupted', received: 1, total: 4 }])
  assert.match(broken.text, /kaputt\.zip · unterbrochen/)
  assert.match(toolbarHint([]).text, /Keine Downloads/)
})

/* ------------------------------------------------------------ Klasse (Electron-Attrappe) */

const originalLoad = Module._load
Module._load = function (request, parent, isMain) {
  if (request === 'electron') return { shell: { openPath: async () => '', showItemInFolder() {} } }
  return originalLoad.call(this, request, parent, isMain)
}
const { Downloads } = require('../src/main/downloads')

function makeDownloads(records = []) {
  const store = {
    data: { settings: { downloadsFolder: '' }, downloads: records },
    saved: 0,
    save() {
      this.saved += 1
    }
  }
  const app = {
    electronApp: { getPath: () => '/tmp/nova-downloads-test' },
    store,
    shellForWebContents: () => null,
    broadcastAll() {},
    browserSession: {
      started: [],
      downloadURL(url) {
        this.started.push(url)
      }
    }
  }
  return { downloads: new Downloads({ app, store }), app, store }
}

test('Downloads: Retry startet die Adresse neu und ersetzt den alten Eintrag', () => {
  const { downloads, app } = makeDownloads([
    { id: 'dl-1', url: 'https://a.example/x.zip', filename: 'x.zip', state: 'interrupted', total: 10, received: 2 }
  ])
  assert.equal(downloads.list()[0].state, 'interrupted')
  const result = downloads.retry('dl-1')
  assert.equal(result.ok, true)
  assert.deepEqual(app.browserSession.started, ['https://a.example/x.zip'])
  assert.equal(downloads.list().length, 0, 'der alte, fehlgeschlagene Eintrag verschwindet')

  const again = downloads.retry('dl-1')
  assert.equal(again.ok, false)
  assert.match(again.error, /nicht gefunden/)
})

test('Downloads: Panik bricht laufende ab und leert die Liste', () => {
  const { downloads, store } = makeDownloads([
    { id: 'dl-1', url: 'https://a.example/x.zip', filename: 'x.zip', state: 'progress', total: 10, received: 2 },
    { id: 'dl-2', url: 'https://a.example/y.zip', filename: 'y.zip', state: 'completed', total: 3, received: 3 }
  ])
  let cancelled = 0
  downloads.items.set('dl-1', {
    cancel() {
      cancelled += 1
    }
  })
  const result = downloads.panicClear()
  assert.equal(result.ok, true)
  assert.equal(cancelled, 1)
  assert.equal(downloads.list().length, 0)
  assert.deepEqual(store.data.downloads, [])
})

test('Downloads: Retry verweigert fertige und adresslose Einträge', () => {
  const { downloads, app } = makeDownloads([
    { id: 'dl-1', url: 'https://a.example/x.zip', filename: 'x.zip', state: 'completed' },
    { id: 'dl-2', url: '', filename: 'Screenshot.png', state: 'failed' }
  ])
  const completed = downloads.retry('dl-1')
  assert.equal(completed.ok, false)
  assert.match(completed.error, /fehlgeschlagenen oder unterbrochenen/)
  const noUrl = downloads.retry('dl-2')
  assert.equal(noUrl.ok, false)
  assert.match(noUrl.error, /keine Adresse/)
  assert.equal(app.browserSession.started.length, 0)
  // Liste bleibt unangetastet.
  assert.equal(downloads.list().length, 2)
})
