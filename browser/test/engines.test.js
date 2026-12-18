'use strict'

/**
 * Tests für die Suchmaschinen.
 *
 * Zwei Dinge sollen nicht auseinanderlaufen: die Namen in der Oberfläche und
 * die Vorlagen im Hauptprozess – und jede Engine muss aus einem Suchbegriff
 * eine echte https-Adresse bauen.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { SEARCH_ENGINES, normalizeInput } = require('../src/main/lib/url')

async function uiEngines() {
  const file = pathToFileURL(path.join(__dirname, '..', 'src', 'renderer', 'js', 'engines.js'))
  return import(file.href)
}

test('Oberfläche und Hauptprozess kennen dieselben Suchmaschinen', async () => {
  const { ENGINES, CUSTOM_ENGINE, engineLabel } = await uiEngines()
  assert.deepEqual(
    ENGINES.map((engine) => engine.id),
    Object.keys(SEARCH_ENGINES)
  )
  for (const engine of ENGINES) {
    assert.ok(engine.label.trim(), `${engine.id} braucht einen Namen`)
    assert.equal(engine.label, SEARCH_ENGINES[engine.id].label, `${engine.id}: Name weicht ab`)
    assert.equal(engine.template, SEARCH_ENGINES[engine.id].template, `${engine.id}: Vorlage weicht ab`)
    assert.equal(engine.home, SEARCH_ENGINES[engine.id].home, `${engine.id}: Startseite weicht ab`)
  }
  assert.equal(CUSTOM_ENGINE.id, 'custom')

  assert.equal(engineLabel('google'), 'Google')
  assert.equal(engineLabel('gibtsnicht'), 'DuckDuckGo')
  assert.equal(engineLabel('custom'), 'Eigene Suchmaschine')
  assert.equal(CUSTOM_ENGINE.label, 'Eigene Suchmaschine')
})

test('Jede Suchmaschine baut eine echte Suchadresse', () => {
  for (const id of Object.keys(SEARCH_ENGINES)) {
    const result = normalizeInput('nordsee wetter', id)
    assert.equal(result.kind, 'search', id)
    assert.equal(result.engine, id)
    assert.match(result.url, /^https:\/\//, id)
    assert.ok(result.url.includes('nordsee%20wetter'), id)
    assert.ok(result.url.startsWith(SEARCH_ENGINES[id].template.split('%s')[0]), id)
  }
  const custom = normalizeInput('test', 'custom', { template: 'https://example.org/s?q=%s' })
  assert.equal(custom.url, 'https://example.org/s?q=test')
  assert.equal(custom.engine, 'custom')
})

test('Eigene Vorlage wird geprüft und normalisiert wie im Hauptprozess', async () => {
  const { normalizeTemplate } = await uiEngines()
  const { normalizeTemplate: mainNormalize } = require('../src/main/lib/url')
  const cases = [
    '',
    '   ',
    'example.org',
    'example.org/?q=%s',
    'https://example.org/s?q=%s',
    'http://example.org/?s=%s',
    'javascript:alert(%s)',
    'https://example.org/ohne-platzhalter',
    'https:///kaputt?q=%s'
  ]
  for (const value of cases) {
    assert.equal(normalizeTemplate(value), mainNormalize(value), `weicht ab bei: ${JSON.stringify(value)}`)
  }
  assert.equal(normalizeTemplate('example.org/?q=%s'), 'https://example.org/?q=%s')
  assert.equal(normalizeTemplate('javascript:alert(%s)'), null)
})

test('Die Vorschau baut dieselben Suchadressen wie die App', async () => {
  const { searchUrl, searchActionLabel } = await uiEngines()
  assert.equal(searchActionLabel('google'), 'Mit Google suchen')
  assert.equal(searchActionLabel('custom'), 'Suchen')
  assert.equal(searchUrl('google', 'a b'), 'https://www.google.com/search?q=a%20b')
  assert.equal(searchUrl('gibtsnicht', 'x'), 'https://duckduckgo.com/?q=x')
  assert.equal(searchUrl('custom', 'x', { template: 'https://example.org/?q=%s' }), 'https://example.org/?q=x')
  // Eine kaputte eigene Vorlage ohne %s darf keine leere Adresse erzeugen.
  assert.equal(searchUrl('custom', 'x', { template: 'https://example.org/suche' }), 'https://duckduckgo.com/?q=x')
})
