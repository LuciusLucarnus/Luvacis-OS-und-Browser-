'use strict'

/**
 * Tests für Reader-Einstellungen und das injizierte Skript.
 *
 * Die Wahl (Schrift, Größe, Breite, Farbe) gehört je Website gemerkt – nicht
 * in localStorage der Seite, sondern im Hauptprozess. Hier wird geprüft, dass
 * kaputte Werte nie durchrutschen und dass das Skript mit der Wahl aufgebaut
 * wird, die die Seite erwartet.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const {
  DEFAULT_READER_PREFS,
  sanitizePrefs,
  sanitizeReaderSites,
  hostKey,
  prefsForHost,
  rememberPrefs
} = require('../src/main/lib/readerprefs')
const { readerScript, READER_SCRIPT } = require('../src/main/lib/reader')

test('Reader: Vorgaben und Grenzen', () => {
  assert.deepEqual(sanitizePrefs(null), DEFAULT_READER_PREFS)
  assert.deepEqual(sanitizePrefs({}), DEFAULT_READER_PREFS)

  const tooBig = sanitizePrefs({ size: 99, theme: 'neon', font: 'comic', wide: 1 })
  assert.equal(tooBig.size, 1.7)
  assert.equal(tooBig.theme, 'dark')
  assert.equal(tooBig.font, 'serif')
  assert.equal(tooBig.wide, true)

  const tooSmall = sanitizePrefs({ size: 0.1 })
  assert.equal(tooSmall.size, 0.85)

  // Eine gültige Basis bleibt erhalten, wenn nur ein Feld fehlt.
  const base = { theme: 'sepia', size: 1.3, wide: true, font: 'sans' }
  assert.deepEqual(sanitizePrefs({ theme: 'light' }, base), {
    theme: 'light',
    size: 1.3,
    wide: true,
    font: 'sans'
  })
  assert.deepEqual(sanitizePrefs({ size: 1.15 }, base), {
    theme: 'sepia',
    size: 1.15,
    wide: true,
    font: 'sans'
  })
  // Gerundet auf zwei Stellen, damit die Anzeige stabil bleibt.
  assert.equal(sanitizePrefs({ size: 1.234567 }).size, 1.23)
})

test('Reader: Wahl je Website, ohne fremde Adressen', () => {
  assert.equal(hostKey('https://www.Beispiel.de/artikel'), 'beispiel.de')
  assert.equal(hostKey('http://beispiel.de:8080/x'), 'beispiel.de')
  assert.equal(hostKey('file:///tmp/x.html'), '')
  assert.equal(hostKey('about:newtab'), '')
  assert.equal(hostKey('kaputt'), '')

  const data = {
    settings: { reader: { theme: 'sepia', size: 1.2, wide: false, font: 'serif' } },
    readerSites: {}
  }
  assert.deepEqual(prefsForHost(data, 'https://beispiel.de/a'), {
    theme: 'sepia',
    size: 1.2,
    wide: false,
    font: 'serif'
  })

  const host = rememberPrefs(data, 'https://www.beispiel.de/a', { theme: 'light', font: 'sans', size: 1.4 })
  assert.equal(host, 'beispiel.de')
  assert.deepEqual(prefsForHost(data, 'https://beispiel.de/b'), {
    theme: 'light',
    size: 1.4,
    wide: false,
    font: 'sans'
  })
  // Andere Seite: weiterhin die Vorgabe.
  assert.equal(prefsForHost(data, 'https://andere.de/a').theme, 'sepia')
  // Seiten ohne echte Adresse bekommen keine eigene Wahl.
  assert.equal(rememberPrefs(data, 'about:newtab', { theme: 'light' }), '')
  assert.equal(prefsForHost(data, 'about:newtab').theme, 'sepia')
})

test('Reader: gespeicherte Seiten werden begrenzt und bereinigt', () => {
  const sites = sanitizeReaderSites({
    'a.example': { theme: 'light', size: 50, font: 'sans' },
    'b.example': 'kaputt',
    '': { theme: 'dark' }
  })
  assert.deepEqual(Object.keys(sites), ['a.example', 'b.example'])
  assert.equal(sites['a.example'].size, 1.7)
  assert.equal(sites['a.example'].font, 'sans')
  assert.equal(sites['b.example'].theme, 'dark')

  const many = {}
  for (let index = 0; index < 260; index += 1) many[`s${index}.example`] = { theme: 'dark', updatedAt: index }
  assert.equal(Object.keys(sanitizeReaderSites(many)).length, 200)
  assert.deepEqual(sanitizeReaderSites(null), {})
})

test('Reader: Skript bekommt die gemerkte Wahl und parst', () => {
  const prefs = { theme: 'sepia', size: 1.25, wide: true, font: 'sans' }
  const script = readerScript(prefs)
  assert.ok(script.startsWith('('))
  assert.ok(script.includes('"theme":"sepia"'))
  assert.ok(script.includes('"font":"sans"'))
  assert.ok(script.includes('nova-reader-state'))
  assert.ok(script.includes('data-font'))
  // Gültiges JavaScript – die Seite würde sonst nichts anzeigen.
  assert.doesNotThrow(() => new vm.Script(script))
  assert.equal(typeof READER_SCRIPT, 'string')
  assert.doesNotThrow(() => new vm.Script(READER_SCRIPT))
  // Ohne Wahl bleibt die Vorgabe im Skript erkennbar.
  assert.ok(readerScript(null).includes('null'))
})
