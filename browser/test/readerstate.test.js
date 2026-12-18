'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { applyReaderState } = require('../src/main/lib/readerstate')

test('Reader-Meldung nutzt app.store und merkt die Website-Wahl', () => {
  const calls = []
  const saves = []
  const sender = { id: 42 }
  const tab = { id: 7, url: 'https://beispiel.de/artikel', view: { webContents: sender } }
  const shell = {
    isPrivate: false,
    tabs: {
      tabs: [tab],
      setReaderState(id, state) {
        calls.push(['state', id, state])
      },
      setReaderScroll(id, value) {
        calls.push(['scroll', id, value])
      }
    }
  }
  const app = {
    store: {
      data: {
        settings: { reader: { theme: 'dark', size: 1.05, wide: false, font: 'serif' } },
        readerSites: {}
      },
      save() {
        saves.push('save')
      }
    }
  }

  // Der alte Fehler war `store is not defined`; dieser Aufruf muss ohne
  // ReferenceError durchlaufen und die Wahl über app.store sichern.
  assert.equal(
    applyReaderState(app, shell, sender, {
      open: true,
      scrollTop: 900,
      prefs: { theme: 'light', size: 1.2, wide: true, font: 'sans' }
    }),
    true
  )
  assert.deepEqual(calls, [['state', 7, { open: true, scrollTop: 900 }]])
  assert.equal(saves.length, 1)
  assert.equal(app.store.data.readerSites['beispiel.de'].theme, 'light')

  // Scrollen aktualisiert nur die Position – ohne erneutes Sichern.
  calls.length = 0
  assert.equal(applyReaderState(app, shell, sender, { scrollOnly: true, scrollTop: 640 }), true)
  assert.deepEqual(calls, [['scroll', 7, 640]])
  assert.equal(saves.length, 1)
})

test('Reader-Meldung ignoriert fremde Absender und private Fenster', () => {
  const tab = { id: 1, url: 'https://a.example/', view: { webContents: { id: 5 } } }
  const shell = {
    isPrivate: true,
    tabs: { tabs: [tab], setReaderState() {}, setReaderScroll() {} }
  }
  let saves = 0
  const app = { store: { data: { readerSites: {} }, save: () => (saves += 1) } }
  assert.equal(applyReaderState(app, shell, { id: 999 }, { open: true }), false)
  assert.equal(applyReaderState(app, shell, { id: 5 }, { open: true, prefs: { theme: 'light' } }), true)
  assert.equal(saves, 0, 'private Fenster schreiben keine Website-Wahl')
})
