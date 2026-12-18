'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  normalizeInput,
  stripTracking,
  prettyUrl,
  hostOf,
  originOf,
  looksLikeDomain,
  engineById,
  normalizeTemplate
} = require('../src/main/lib/url')

test('Domain ohne Protokoll wird zu https', () => {
  assert.deepEqual(normalizeInput('example.com'), { kind: 'url', url: 'https://example.com' })
  assert.deepEqual(normalizeInput('  sub.example.co.uk/pfad?x=1  '), {
    kind: 'url',
    url: 'https://sub.example.co.uk/pfad?x=1'
  })
})

test('Vollständige URLs bleiben erhalten, Tracking-Parameter fliegen raus', () => {
  const result = normalizeInput('https://shop.example/?utm_source=news&utm_medium=mail&id=42')
  assert.equal(result.kind, 'url')
  assert.equal(result.url, 'https://shop.example/?id=42')
})

test('Lokale Adressen bekommen http', () => {
  assert.deepEqual(normalizeInput('localhost:3000/app'), { kind: 'url', url: 'http://localhost:3000/app' })
  assert.deepEqual(normalizeInput('127.0.0.1:8080'), { kind: 'url', url: 'http://127.0.0.1:8080' })
  assert.deepEqual(normalizeInput('192.168.1.20'), { kind: 'url', url: 'http://192.168.1.20' })
})

test('Freitext wird zur Suche', () => {
  const result = normalizeInput('wie wird das Wetter morgen', 'google')
  assert.equal(result.kind, 'search')
  assert.equal(result.term, 'wie wird das Wetter morgen')
  assert.match(result.url, /^https:\/\/www\.google\.com\/search\?q=/)
  assert.ok(result.url.includes('wie%20wird%20das%20Wetter%20morgen'))
})

test('Zahlen, Dateinamen und Einzelwörter werden nicht als Domain gedeutet', () => {
  assert.equal(normalizeInput('3.14').kind, 'search')
  assert.equal(normalizeInput('notizen.txt').kind, 'url', 'txt gilt als TLD – bewusst wie im Browser')
  assert.equal(normalizeInput('hallo').kind, 'search')
  assert.equal(looksLikeDomain('nur-ein-wort'), false)
  assert.equal(looksLikeDomain('a.b'), false)
  assert.equal(looksLikeDomain('example.com'), true)
  assert.equal(looksLikeDomain('example.technology'), true)
})

test('Interne Seiten und Sonderprotokolle', () => {
  assert.deepEqual(normalizeInput('about:newtab'), { kind: 'url', url: 'about:newtab' })
  assert.equal(normalizeInput('file:///tmp/seite.html').kind, 'url')
  assert.equal(normalizeInput('mailto:test@example.com').kind, 'url')
})

test('stripTracking lässt andere Parameter unangetastet', () => {
  assert.equal(stripTracking('https://a.de/x?q=1&fbclid=abc'), 'https://a.de/x?q=1')
  assert.equal(stripTracking('https://a.de/x?q=1'), 'https://a.de/x?q=1')
  assert.equal(stripTracking('kaputt'), 'kaputt')
})

test('prettyUrl zeigt lesbare Adresse', () => {
  assert.equal(prettyUrl('https://www.example.com/'), 'example.com')
  assert.equal(prettyUrl('https://www.example.com/pfad/seite.html'), 'example.com/pfad/seite.html')
  assert.equal(prettyUrl('about:newtab'), 'Neuer Tab')
  assert.equal(prettyUrl(''), '')
  assert.equal(hostOf('https://sub.example.com/a'), 'sub.example.com')
  assert.equal(originOf('https://sub.example.com/a?b=1'), 'https://sub.example.com')
})

test('Suchmaschinen sind wählbar und eigene Templates funktionieren', () => {
  assert.equal(engineById('google').label, 'Google')
  assert.equal(engineById('gibtsnicht').id, 'duckduckgo')
  const custom = engineById('custom', { template: 'https://example.org/s?q=%s', label: 'Egal' })
  assert.equal(custom.label, 'Eigene Suchmaschine')
  const result = normalizeInput('suchbegriff', 'custom', { template: 'https://example.org/s?q=%s' })
  assert.equal(result.url, 'https://example.org/s?q=suchbegriff')

  // Eigene Vorlagen werden geprüft: https ergänzt, %s verlangt, kein Sonderprotokoll.
  assert.equal(normalizeTemplate('example.org/?q=%s'), 'https://example.org/?q=%s')
  assert.equal(normalizeTemplate('https://example.org/ohne'), null)
  assert.equal(normalizeTemplate('javascript:alert(%s)'), null)
  assert.equal(normalizeTemplate(''), null)
  // Ohne brauchbare Vorlage fällt die Wahl auf DuckDuckGo zurück.
  const broken = normalizeInput('test', 'custom', { template: 'kaputt' })
  assert.equal(broken.engine, 'duckduckgo')
})

test('Leere Eingabe ergibt kein Ziel', () => {
  assert.equal(normalizeInput(''), null)
  assert.equal(normalizeInput('   '), null)
  assert.equal(normalizeInput(null), null)
})
