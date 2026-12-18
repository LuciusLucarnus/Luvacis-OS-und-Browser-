'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')

let core

test.before(async () => {
  core = await import('../src/renderer/js/palette-core.js')
})

test('Fuzzy-Suche findet direkte und verstreute Treffer', () => {
  const { fuzzyScore } = core
  assert.ok(fuzzyScore('Example Domain', 'example') > 400)
  assert.ok(fuzzyScore('example.com', 'example') > fuzzyScore('Beispiel Example', 'example'))
  assert.ok(fuzzyScore('Neuer Tab', 'ntb') > 0)
  assert.ok(fuzzyScore('Neuer Tab', 'xyz') === 0)
  assert.ok(fuzzyScore('Umschalt', 'umsch') > 0)
  assert.equal(fuzzyScore('Arbeit', ''), 1)
})

test('Relevanz sortiert Titel vor verstreuten Nebentreffern', () => {
  const { rankEntries } = core
  const entries = [
    { kind: 'history', label: 'Irgendwas mit example irgendwo', sub: 'blog.example.net' },
    { kind: 'tab', label: 'Example Domain', sub: 'example.com' },
    { kind: 'action', label: 'Neuer Tab' }
  ]
  const ranked = rankEntries(entries, 'example', { kindBoost: { action: 15 } })
  assert.equal(ranked[0].label, 'Example Domain')
  assert.ok(ranked.every((entry) => entry.score > 0))
  assert.equal(rankEntries(entries, 'example', { limit: 1 }).length, 1)
  assert.equal(rankEntries(entries, '').length, 3)
})

test('Gewichtung erfindet keinen Treffer', () => {
  const { rankEntries } = core
  const entries = [
    { kind: 'clipboard', label: 'Bild · 320 × 180', sub: 'Kopier-Test – Start' },
    { kind: 'clipboard', label: 'Anderer Text', sub: 'andere.example' }
  ]
  assert.equal(rankEntries(entries, 'Nova', { kindBoost: { clipboard: 21 } }).length, 0)
  assert.equal(rankEntries(entries, 'Bild', { kindBoost: { clipboard: 21 } }).length, 1)
})

test('Befehle gewinnen bei leerer Suche über Tabs', () => {
  const { rankEntries } = core
  const entries = [
    { kind: 'tab', label: 'Tab', sub: '' },
    { kind: 'action', label: 'Befehl', sub: '' }
  ]
  const ranked = rankEntries(entries, '', { kindBoost: { action: 10 } })
  assert.equal(ranked.length, 2)
  assert.equal(ranked[0].kind, 'action')
})
