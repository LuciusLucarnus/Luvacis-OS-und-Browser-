'use strict'

/**
 * Kopierverlauf: Grenzen, Dedupe, Suche und Domain-Ausnahmen.
 * Die Regeln liegen im reinen Modul und werden ohne Electron geprüft.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  TEXT_LIMIT,
  IMAGE_MAX_BYTES,
  insertEntry,
  textEntry,
  imageEntry,
  searchEntries,
  sanitizeBlocklist,
  isBlockedHost,
  normalizeHost,
  forRenderer
} = require('../src/main/lib/clipboard-history')
const { sanitizeSettingsPatch } = require('../src/main/lib/settings')
const { DEFAULT_SETTINGS, publicSettings } = require('../src/main/defaults')

function image(bytes = 64) {
  return `data:image/png;base64,${Buffer.alloc(bytes, 1).toString('base64')}`
}

test('Kopierverlauf ist standardmäßig an und abschaltbar', () => {
  assert.equal(DEFAULT_SETTINGS.clipboardHistory, true)
  assert.equal(publicSettings(DEFAULT_SETTINGS).clipboardHistory, true)
  assert.equal(sanitizeSettingsPatch({}, { clipboardHistory: false }).clipboardHistory, false)
  assert.equal(sanitizeSettingsPatch({}, { clipboardHistory: 'false' }).clipboardHistory, true)
  assert.deepEqual(publicSettings(DEFAULT_SETTINGS).clipboardBlocklist, [])
})

test('Text bleibt exakt erhalten, wird begrenzt und ohne Inhalt verworfen', () => {
  const entry = textEntry({ text: '  Hallo\r\nWelt\u0000  ', title: 'Seite A', url: 'https://seite.example/a' })
  assert.equal(entry.text, '  Hallo\r\nWelt  ')
  assert.equal(entry.host, 'seite.example')
  assert.equal(entry.kind, 'text')
  assert.equal(textEntry({ text: '   ' }), null)
  const long = textEntry({ text: 'x'.repeat(TEXT_LIMIT + 50) })
  assert.equal(long.text.length, TEXT_LIMIT)
})

test('Doppelte Kopien wandern nach oben und die Liste bleibt bei 200', () => {
  let list = []
  for (let index = 0; index < 205; index += 1) {
    list = insertEntry(list, textEntry({ text: `Eintrag ${index}`, at: 1000 + index }))
  }
  assert.equal(list.length, 200)
  assert.equal(list[0].text, 'Eintrag 204')
  assert.equal(list.at(-1).text, 'Eintrag 5')

  list = insertEntry(list, textEntry({ text: 'Eintrag 100', at: 9999 }))
  assert.equal(list.length, 200)
  assert.equal(list[0].text, 'Eintrag 100')
  assert.equal(list.filter((entry) => entry.text === 'Eintrag 100').length, 1)
})

test('Bilder nur bis 4 MiB und höchstens 32 MiB zusammen', () => {
  assert.equal(imageEntry({ dataUrl: 'data:text/html;base64,AAAA' }), null)
  assert.equal(imageEntry({ dataUrl: image(IMAGE_MAX_BYTES + 4) }), null)
  assert.ok(imageEntry({ dataUrl: image(64), width: 8, height: 8 }))

  let list = []
  // 10 Bilder à 3,5 MiB: das Budget muss ältere Bilder entfernen.
  for (let index = 0; index < 10; index += 1) {
    list = insertEntry(list, imageEntry({ dataUrl: image(3.5 * 1024 * 1024), at: 2000 + index }))
  }
  const bytes = list.reduce((sum, item) => sum + (item.kind === 'image' ? item.bytes : 0), 0)
  assert.ok(bytes <= 32 * 1024 * 1024)
  assert.equal(list[0].kind, 'image')
})

test('Suche findet Text, Titel und Bild-Einträge', () => {
  const text = textEntry({ text: 'Rechnung März', title: 'Bank', host: 'bank.example' })
  const img = imageEntry({ dataUrl: image(32), title: 'Screenshot', host: 'bild.example' })
  const list = [text, img]
  assert.deepEqual(searchEntries(list, 'rechnung').map((entry) => entry.kind), ['text'])
  assert.deepEqual(searchEntries(list, 'screenshot').map((entry) => entry.kind), ['image'])
  assert.deepEqual(searchEntries(list, 'bild.example').map((entry) => entry.kind), ['image'])
  assert.equal(searchEntries(list, '').length, 2)
})

test('Domain-Ausnahmen normalisieren und sperren Subdomains mit', () => {
  assert.equal(normalizeHost('https://www.bank.de/konto'), 'bank.de')
  assert.equal(normalizeHost('*.bank.de'), 'bank.de')
  assert.equal(normalizeHost('localhost'), 'localhost')
  assert.equal(normalizeHost('keine domain'), '')
  assert.deepEqual(sanitizeBlocklist(['Bank.de', 'https://online.bank.de/x', 'bank.de', 'kaputt!']), [
    'bank.de',
    'online.bank.de'
  ])
  assert.equal(isBlockedHost('www.bank.de', ['bank.de']), true)
  assert.equal(isBlockedHost('online.bank.de', ['bank.de']), true)
  assert.equal(isBlockedHost('bank.de.example', ['bank.de']), false)
  assert.equal(isBlockedHost('bank.de', ['example.com']), false)
  assert.equal(isBlockedHost('localhost', ['localhost']), true)
})

test('Gespeicherte Bilder gehen nie vollständig an die Oberfläche', () => {
  const img = imageEntry({ dataUrl: image(64), thumb: image(8), title: 'T', host: 'a.example' })
  const safe = forRenderer(img)
  assert.equal('dataUrl' in safe, false)
  assert.ok(safe.thumb.startsWith('data:image/png;base64,'))
  assert.equal(safe.kind, 'image')

  // Ohne echtes Thumbnail darf auch keine Vollkopie als Vorschau durchrutschen.
  const bare = forRenderer(imageEntry({ dataUrl: image(64), title: 'ohne Vorschau' }))
  assert.equal('dataUrl' in bare, false)
  assert.equal(bare.thumb, '')
})

test('Suche berücksichtigt auch die Quell-URL', () => {
  const entry = textEntry({ text: 'Notiz', title: 'Titel', url: 'https://seite.example/pfad' })
  assert.equal(searchEntries([entry], 'pfad').length, 1)
})
