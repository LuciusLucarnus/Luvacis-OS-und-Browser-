'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { suggest } = require('../src/main/lib/suggest')

const tabs = [{ id: 3, title: 'GitHub – Pull Requests', url: 'https://github.com/pulls' }]
const bookmarks = [{ id: 'b1', title: 'GitHub', url: 'https://github.com/' }]
const history = [
  { title: 'Git – Dokumentation', url: 'https://git-scm.com/docs', visitedAt: 2 },
  { title: 'Wetter Aurich', url: 'https://www.wetter.de/aurich', visitedAt: 1 }
]

test('Direkte Adresse steht oben', () => {
  const items = suggest({ query: 'example.com', tabs, bookmarks, history })
  assert.equal(items[0].kind, 'nav')
  assert.equal(items[0].url, 'https://example.com')
})

test('Suchbegriff ergibt Suchvorschlag mit Engine-Label', () => {
  const items = suggest({ query: 'beste pizza nordsee', engineId: 'ecosia', tabs, bookmarks, history })
  assert.equal(items[0].kind, 'search')
  assert.match(items[0].subtitle, /Ecosia/)
  assert.match(items[0].url, /ecosia\.org/)
})

test('Eigene Suchmaschine heißt im Vorschlag nur „Suchen“', () => {
  const items = suggest({
    query: 'wetter morgen',
    engineId: 'custom',
    customEngine: { template: 'https://example.org/?q=%s' },
    tabs,
    bookmarks,
    history
  })
  assert.equal(items[0].kind, 'search')
  assert.equal(items[0].subtitle, 'Suchen')
  assert.match(items[0].url, /example\.org/)
})

test('Offene Tabs schlagen Lesezeichen und Verlauf', () => {
  const items = suggest({ query: 'github', tabs, bookmarks, history })
  const kinds = items.map((item) => item.kind)
  assert.deepEqual(kinds, ['search', 'tab', 'bookmark'])
})

test('Treffer werden nicht doppelt geliefert', () => {
  const items = suggest({
    query: 'github',
    tabs: [{ id: 1, title: 'GitHub', url: 'https://github.com/' }],
    bookmarks: [{ id: 'x', title: 'GitHub', url: 'https://github.com' }],
    history: []
  })
  const urls = items.map((item) => item.url.replace(/\/$/, ''))
  assert.equal(new Set(urls).size, urls.length)
})

test('Leere Eingabe liefert nichts', () => {
  assert.deepEqual(suggest({ query: '', tabs, bookmarks, history }), [])
  assert.deepEqual(suggest({ query: '   ' }), [])
})

test('Limit wird eingehalten', () => {
  const many = Array.from({ length: 40 }, (_, index) => ({
    title: `Testseite ${index}`,
    url: `https://test${index}.example.com/`,
    visitedAt: index
  }))
  const items = suggest({ query: 'testseite', history: many, limit: 5 })
  assert.equal(items.length, 5)
})

test('Nicht passende Einträge tauchen nicht auf', () => {
  const items = suggest({ query: 'schmetterling', tabs, bookmarks, history })
  assert.equal(items.length, 1, 'nur der Suchvorschlag')
  assert.equal(items[0].kind, 'search')
})
