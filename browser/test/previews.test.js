'use strict'

/**
 * Tests für Tab-Vorschauen: wann ein Snapshot entstehen darf, wann nicht, und
 * was die Oberfläche zu sehen bekommt. Die eigentliche Aufnahme passiert im
 * Renderer; hier zählen die Regeln drumherum – vor allem, dass ein schlafender
 * oder interner Tab nie angefasst wird.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  previewsEnabled,
  thumbSize,
  canCapture,
  isPreviewStale,
  describe,
  PREVIEW_WIDTH,
  PREVIEW_MIN_INTERVAL,
  PREVIEW_STALE_MS
} = require('../src/main/lib/previews')

function liveTab(overrides = {}) {
  return {
    id: 1,
    url: 'https://beispiel.de/artikel',
    title: 'Artikel',
    internal: false,
    suspended: false,
    error: null,
    preview: null,
    previewAt: 0,
    previewUrl: '',
    view: { webContents: { isDestroyed: () => false, capturePage: async () => null } },
    ...overrides
  }
}

test('Vorschau: Einstellung und Bildmaße', () => {
  assert.equal(previewsEnabled({}), true)
  assert.equal(previewsEnabled({ tabPreviews: true }), true)
  assert.equal(previewsEnabled({ tabPreviews: false }), false)
  assert.deepEqual(thumbSize(), { width: PREVIEW_WIDTH, quality: 58 })
})

test('Vorschau: nur sichtbare, geladene Tabs werden aufgenommen', () => {
  assert.equal(canCapture(liveTab()), true)
  assert.equal(canCapture(null), false)
  assert.equal(canCapture(liveTab({ internal: true })), false, 'Neuer Tab')
  assert.equal(canCapture(liveTab({ suspended: true })), false, 'schlafender Tab')
  assert.equal(canCapture(liveTab({ error: { code: 1 } })), false, 'Fehlerseite')
  assert.equal(canCapture(liveTab({ private: true })), false, 'privates Fenster')
  assert.equal(
    canCapture(liveTab({ view: { getVisible: () => false, webContents: { isDestroyed: () => false, capturePage: async () => null } } })),
    false,
    'verdeckte Ansicht (Overlay)'
  )
  assert.equal(
    canCapture(
      liveTab({ view: { getVisible: () => false, webContents: { isDestroyed: () => false, capturePage: async () => null } } }),
      { force: true }
    ),
    false,
    'auch erzwungen keine Aufnahme der verdeckten Ansicht'
  )
  assert.equal(canCapture(liveTab({ view: null })), false, 'keine Ansicht')
  assert.equal(
    canCapture(liveTab({ view: { webContents: { isDestroyed: () => true, capturePage: async () => null } } })),
    false,
    'zerstörte Ansicht'
  )
  assert.equal(
    canCapture(liveTab({ view: { webContents: { isDestroyed: () => false } } })),
    false,
    'ohne capturePage'
  )

  const now = 1000000
  const fresh = liveTab({ previewAt: now - 1000 })
  assert.equal(canCapture(fresh, { now }), false, 'zu kurz nach der letzten Aufnahme')
  assert.equal(canCapture(fresh, { now, force: true }), true, 'erzwungen geht es')
  assert.equal(canCapture(liveTab({ previewAt: now - PREVIEW_MIN_INTERVAL }), { now }), true)
})

test('Vorschau: Alter und ehrliche Hinweise', () => {
  const now = Date.now()
  assert.equal(isPreviewStale(0, now), true)
  assert.equal(isPreviewStale(now - 1000, now), false)
  assert.equal(isPreviewStale(now - PREVIEW_STALE_MS - 1, now), true)

  const missing = describe(liveTab())
  assert.equal(missing.ok, false)
  assert.equal(missing.reason, 'none')
  assert.match(missing.note, /Noch keine Aufnahme/)

  const sleeping = describe(liveTab({ suspended: true, preview: 'data:image/jpeg;base64,AA' }))
  assert.equal(sleeping.ok, true)
  assert.equal(sleeping.sleeping, true)
  assert.match(sleeping.note, /nicht geweckt/)

  const sleepingWithout = describe(liveTab({ suspended: true }))
  assert.equal(sleepingWithout.ok, false)
  assert.equal(sleepingWithout.reason, 'sleeping')
  assert.match(sleepingWithout.note, /schläft/)

  const outdated = describe(
    liveTab({
      url: 'https://beispiel.de/neu',
      preview: 'data:image/jpeg;base64,AA',
      previewAt: now,
      previewUrl: 'https://beispiel.de/alt'
    })
  )
  assert.equal(outdated.ok, false, 'Snapshot gehört zu einer anderen Adresse')
  assert.equal(outdated.reason, 'outdated')
  assert.match(outdated.note, /geändert/)

  const ready = describe(liveTab({ preview: 'data:image/jpeg;base64,AA', previewAt: now }))
  assert.equal(ready.ok, true)
  assert.equal(ready.image, 'data:image/jpeg;base64,AA')
  assert.equal(ready.stale, false)
  assert.equal(ready.sleeping, false)
  assert.equal(describe(null).reason, 'missing')
})
