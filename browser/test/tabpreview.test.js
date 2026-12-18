'use strict'

/**
 * Tests für die Vorschau-Karte der Oberfläche (DOM, ohne Electron).
 *
 * Wichtig ist nicht das Aussehen, sondern das Verhalten: abschaltbar in den
 * Einstellungen, fragt den Hauptprozess nach einem gespeicherten Snapshot und
 * zeigt bei fehlender Aufnahme einen ehrlichen Hinweis statt eines leeren
 * Bildes.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const { createDocument } = require('./helpers/dom')

async function withPreview(config) {
  const { document, window } = createDocument()
  const previous = { document: global.document, window: global.window }
  global.document = document
  global.window = window
  try {
    const { createTabPreview } = await import('../src/renderer/js/tabpreview.js')
    const tabstrip = document.createElement('div')
    tabstrip.className = 'tabstrip'
    document.body.appendChild(tabstrip)
    const tab = document.createElement('div')
    tab.className = 'tab active'
    tab.dataset.id = '1'
    const label = document.createElement('span')
    label.className = 'tab-label'
    label.textContent = 'Beispielartikel'
    tab.appendChild(label)
    tabstrip.appendChild(tab)

    const calls = []
    const api = {
      invoke(method, payload) {
        calls.push({ method, payload })
        return Promise.resolve(config.response ? config.response(method, payload) : { ok: false, reason: 'none' })
      }
    }
    const settings = { tabPreviews: true }
    if (config.settings) Object.assign(settings, config.settings)
    const preview = createTabPreview({ api, tabstrip, settingsOf: () => settings })
    const card = document.querySelector('.tab-preview')
    await config.run({ preview, card, calls, document, settings })
  } finally {
    global.document = previous.document
    global.window = previous.window
    if (previous.document === undefined) delete global.document
    if (previous.window === undefined) delete global.window
  }
}

test('Vorschau-Karte zeigt den gespeicherten Snapshot samt Hinweis', async () => {
  await withPreview({
    response: () => ({
      ok: true,
      id: 1,
      image: 'data:image/jpeg;base64,AAAA',
      title: 'Beispielartikel',
      url: 'https://beispiel.de/artikel',
      capturedAt: Date.now() - 5000,
      stale: false,
      sleeping: false,
      note: 'Snapshot beim letzten Wechsel'
    }),
    async run({ preview, card, calls }) {
      await preview.showNow(1)
      assert.equal(calls.length, 1)
      assert.equal(calls[0].method, 'tabs.preview')
      assert.equal(calls[0].payload.id, 1)
      assert.equal(card.hidden, false)
      const image = card.querySelector('.tab-preview-image')
      assert.ok(image)
      assert.equal(image.src, 'data:image/jpeg;base64,AAAA')
      assert.match(card.textContent, /Beispielartikel/)
      assert.match(card.textContent, /Snapshot beim letzten Wechsel/)
      preview.hide()
      assert.equal(card.hidden, true)
    }
  })
})

test('Vorschau-Karte sagt ehrlich, wenn es noch keine Aufnahme gibt', async () => {
  await withPreview({
    response: () => ({ ok: false, reason: 'none', note: 'Noch keine Aufnahme. Wechsle kurz auf einen anderen Tab.' }),
    async run({ preview, card }) {
      await preview.showNow(1)
      assert.equal(card.hidden, false)
      assert.equal(card.querySelector('.tab-preview-image'), null)
      assert.match(card.textContent, /Noch keine Aufnahme/)
    }
  })
})

test('Vorschau ist in den Einstellungen abschaltbar', async () => {
  await withPreview({
    settings: { tabPreviews: false },
    response: () => ({ ok: true, image: 'data:image/jpeg;base64,AAAA' }),
    async run({ preview, card, calls }) {
      await preview.showNow(1)
      assert.equal(calls.length, 0, 'kein Aufruf, also auch kein Wecken')
      assert.equal(card.hidden, true)
    }
  })
})
