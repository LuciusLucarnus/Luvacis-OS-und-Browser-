'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { FilterEngine } = require('../src/main/lib/filter')

const LIST = [
  '! Kommentar',
  '[Adblock Plus 2.0]',
  '# hosts-Kommentar',
  '||ads.example.com^',
  '0.0.0.0 tracker.test',
  '127.0.0.1 metrics.test',
  '/ads/banner',
  '/pagead/',
  '@@||good.example.com^',
  'doubleclick.net',
  '||pixel.example.org/pixel.gif',
  '! fertig'
].join('\n')

test('Domain-, Hosts- und Pfadregeln greifen', () => {
  const engine = new FilterEngine()
  engine.addList(LIST, { name: 'test' })

  assert.equal(engine.shouldBlock({ url: 'https://ads.example.com/x.js' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://cdn.ads.example.com/x.js' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://tracker.test/pixel' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://metrics.test/a' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://example.com/ads/banner.png' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://example.com/pagead/js/ads.js' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://doubleclick.net/pixel' }), true)
  assert.equal(engine.shouldBlock({ url: 'https://pixel.example.org/pixel.gif?x=1' }), true)
})

test('Normale Inhalte bleiben unberührt', () => {
  const engine = new FilterEngine()
  engine.addList(LIST)
  assert.equal(engine.shouldBlock({ url: 'https://example.com/app.js' }), false)
  assert.equal(engine.shouldBlock({ url: 'https://cdn.jsdelivr.net/npm/x.js' }), false)
  assert.equal(engine.shouldBlock({ url: 'https://example.com/content/banner.jpg' }), false)
})

test('Ausnahmen schlagen Blockregeln', () => {
  const engine = new FilterEngine()
  engine.addList(LIST)
  assert.equal(engine.shouldBlock({ url: 'https://good.example.com/ads/banner.png' }), false)
})

test('Die Hauptseite wird nie geblockt', () => {
  const engine = new FilterEngine()
  engine.addList(LIST)
  assert.equal(engine.shouldBlock({ url: 'https://ads.example.com/', isMainFrame: true }), false)
})

test('Keine falschen Treffer auf Teilstrings von Domains', () => {
  const engine = new FilterEngine()
  engine.addList('ads.example.com')
  // "notads.example.com" endet nicht auf ".ads.example.com", darf also nicht greifen
  assert.equal(engine.shouldBlock({ url: 'https://notads.example.com/x' }), false)
  assert.equal(engine.shouldBlock({ url: 'https://ads.example.com/x' }), true)
})

test('Regeln zählen und Reset funktioniert', () => {
  const engine = new FilterEngine()
  engine.addList(LIST)
  assert.ok(engine.size > 5)
  engine.reset()
  assert.equal(engine.size, 0)
  assert.equal(engine.shouldBlock({ url: 'https://ads.example.com/x.js' }), false)
})

test('Ungültige Regexe werden ignoriert', () => {
  const engine = new FilterEngine()
  engine.addList('/[kaputt/')
  assert.equal(engine.shouldBlock({ url: 'https://example.com/x' }), false)
})

test('Nicht-HTTP-Adressen werden nicht geprüft', () => {
  const engine = new FilterEngine()
  engine.addList('example.com')
  assert.equal(engine.shouldBlock({ url: 'file:///tmp/x' }), false)
  assert.equal(engine.shouldBlock({ url: '' }), false)
})
