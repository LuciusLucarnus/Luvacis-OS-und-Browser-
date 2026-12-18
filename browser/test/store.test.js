'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { Store, deepMerge } = require('../src/main/lib/store')

function tempFile(name = 'data.json') {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'nova-store-'))
  return path.join(dir, name)
}

test('Standardwerte und Schreiben/Lesen', () => {
  const file = tempFile()
  const store = new Store({ file, defaults: { settings: { theme: 'dark' }, bookmarks: [] }, debounceMs: 1 })
  assert.equal(store.data.settings.theme, 'dark')
  store.data.settings.theme = 'light'
  store.data.bookmarks.push({ id: 'a', url: 'https://example.com' })
  store.flush()

  const second = new Store({ file, defaults: { settings: { theme: 'dark' } } })
  assert.equal(second.data.settings.theme, 'light')
  assert.equal(second.data.bookmarks.length, 1)
})

test('Neue Standardwerte werden in alte Dateien gemischt', () => {
  const file = tempFile()
  fs.writeFileSync(file, JSON.stringify({ settings: { theme: 'light' } }))
  const store = new Store({ file, defaults: { settings: { theme: 'dark', shields: true }, history: [] } })
  assert.equal(store.data.settings.theme, 'light')
  assert.equal(store.data.settings.shields, true)
  assert.deepEqual(store.data.history, [])
})

test('Kaputte Datei wird gesichert statt zu crashen', () => {
  const file = tempFile()
  fs.writeFileSync(file, '{ das ist kein json')
  const store = new Store({ file, defaults: { ok: true }, logger: { warn() {} } })
  assert.equal(store.data.ok, true)
  const backups = fs.readdirSync(path.dirname(file)).filter((name) => name.includes('.broken-'))
  assert.equal(backups.length, 1)
  assert.ok(store._brokenNote.includes('.broken-'))
})

test('flush schreibt sofort, save() schreibt verzögert', () => {
  const file = tempFile()
  const store = new Store({ file, defaults: { a: 1 } })
  store.flush()
  assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).a, 1)
  store.data.a = 2
  store.save()
  store.flush()
  assert.equal(JSON.parse(fs.readFileSync(file, 'utf8')).a, 2)
})

test('deepMerge mischt nur Objekte tief', () => {
  const merged = deepMerge({ a: 1, b: { c: 2, d: 3 }, list: [1] }, { b: { c: 9 }, list: [2, 3] })
  assert.deepEqual(merged, { a: 1, b: { c: 9, d: 3 }, list: [2, 3] })
  assert.deepEqual(deepMerge({ a: 1 }, { a: undefined }), { a: 1 })
})
