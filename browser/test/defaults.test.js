'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { DEFAULT_SETTINGS, DEFAULT_DATA, clone } = require('../src/main/defaults')

test('DEFAULT_DATA teilt keine Objekte mit DEFAULT_SETTINGS', () => {
  assert.notEqual(DEFAULT_DATA.settings, DEFAULT_SETTINGS)
  assert.notEqual(DEFAULT_DATA.settings.permissions, DEFAULT_SETTINGS.permissions)
  assert.notEqual(DEFAULT_DATA.settings.zoom, DEFAULT_SETTINGS.zoom)
  assert.notEqual(DEFAULT_DATA.settings.customEngine, DEFAULT_SETTINGS.customEngine)
})

test('Änderungen an den Vorgaben bleiben in der Kopie', () => {
  const copy = clone(DEFAULT_SETTINGS)
  copy.permissions['example.com|media'] = 'allow'
  copy.zoom['example.com'] = 1.5
  assert.deepEqual(DEFAULT_SETTINGS.permissions, {})
  assert.deepEqual(DEFAULT_SETTINGS.zoom, {})
  assert.equal(DEFAULT_DATA.settings.permissions['example.com|media'], undefined)
})

test('Zurücksetzen behält nur Theme und Akzent', () => {
  const keep = { theme: 'light', accent: 'mint' }
  const fresh = { ...clone(DEFAULT_SETTINGS), ...keep }
  assert.equal(fresh.theme, 'light')
  assert.equal(fresh.accent, 'mint')
  assert.equal(fresh.suspendAfterMinutes, DEFAULT_SETTINGS.suspendAfterMinutes)
  assert.deepEqual(fresh.permissions, {})
})
