'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  MAX_SNAPSHOTS,
  createSnapshot,
  sanitizeSnapshots,
  renameSnapshot,
  removeSnapshot,
  prepareSession,
  summarize
} = require('../src/main/lib/snapshots')

function session(overrides = {}) {
  return {
    tabs: [
      {
        url: 'https://a.example/',
        title: 'A',
        pinned: true,
        groupId: null,
        muted: true,
        suspended: false,
        scrollX: 0,
        scrollY: 42,
        reader: false,
        readerScroll: 0
      },
      {
        url: 'https://b.example/artikel',
        title: 'B',
        pinned: false,
        groupId: 7,
        muted: false,
        suspended: false,
        reader: true,
        readerScroll: 320
      },
      {
        url: 'https://c.example/',
        title: 'C',
        pinned: false,
        groupId: 7,
        muted: false,
        suspended: false
      }
    ],
    groups: [
      { id: 7, name: 'Lesen', color: '#22c55e', collapsed: false },
      { id: 9, name: 'Leer', color: '#ef4444' }
    ],
    activeIndex: 1,
    splitIndex: 2,
    splitRatio: 0.4,
    activePane: 'split',
    ...overrides
  }
}

test('Snapshot sichert Reihenfolge, Gruppe, stumm, Reader und Fenster', () => {
  const result = createSnapshot([], {
    name: '  Arbeit   sichern ',
    session: session(),
    window: { x: 80, y: 30, width: 1280, height: 840, maximized: false },
    includeNotes: true,
    notes: 'Merken: B und C gehören zusammen.',
    includeReader: true
  })
  assert.ok(result)
  assert.equal(result.snapshot.name, 'Arbeit sichern')
  assert.equal(result.snapshot.session.tabs.length, 3)
  assert.deepEqual(
    result.snapshot.session.tabs.map((tab) => tab.url),
    ['https://a.example/', 'https://b.example/artikel', 'https://c.example/']
  )
  assert.equal(result.snapshot.session.tabs[0].muted, true)
  assert.equal(result.snapshot.session.tabs[1].groupId, 7)
  assert.equal(result.snapshot.session.tabs[1].reader, true)
  assert.equal(result.snapshot.session.tabs[1].readerScroll, 320)
  assert.equal(result.snapshot.session.activeIndex, 1)
  assert.equal(result.snapshot.session.splitIndex, 2)
  assert.deepEqual(result.snapshot.window, { x: 80, y: 30, width: 1280, height: 840, maximized: false })
  assert.equal(result.snapshot.notes, 'Merken: B und C gehören zusammen.')
  assert.equal(result.snapshot.includeNotes, true)
  const summary = summarize(result.snapshot)
  assert.equal(summary.tabCount, 3)
  assert.equal(summary.groupCount, 2)
  assert.equal(summary.readerCount, 1)
  assert.equal(summary.mutedCount, 1)
  assert.equal(summary.includeNotes, true)
})

test('Kein Split bleibt null – Index 0 ist trotzdem ein gültiger Split', () => {
  const noSplit = createSnapshot([], { session: session({ splitIndex: null, activePane: 'main' }) })
  assert.equal(noSplit.snapshot.session.splitIndex, null)
  assert.equal(noSplit.snapshot.session.activePane, 'main')
  assert.equal(prepareSession(noSplit.snapshot).splitIndex, null)

  const firstSplit = createSnapshot([], { session: session({ splitIndex: 0, activePane: 'split' }) })
  assert.equal(firstSplit.snapshot.session.splitIndex, 0)

  const legacy = sanitizeSnapshots([
    { id: 'alt', name: 'Alt', createdAt: 1, session: { tabs: [{ url: 'https://a.example/' }], splitIndex: null } }
  ])[0]
  assert.equal(legacy.session.splitIndex, null)
})

test('Ohne Notizen und Reader werden diese Zustände nicht mitgesichert', () => {
  const result = createSnapshot([], {
    session: session(),
    includeNotes: false,
    notes: 'darf nicht hinein',
    includeReader: false
  })
  assert.equal(result.snapshot.notes, null)
  assert.equal(result.snapshot.includeNotes, false)
  assert.equal(result.snapshot.includeReader, false)
  assert.equal(result.snapshot.session.tabs[1].reader, false)
  assert.equal(result.snapshot.session.tabs[1].readerScroll, 0)
})

test('Leere Snapshots und kaputte Tabs werden abgewiesen', () => {
  assert.equal(createSnapshot([], { session: { tabs: [] } }), null)
  assert.equal(createSnapshot([], { session: { tabs: [{ title: 'ohne Adresse' }] } }), null)
  const result = createSnapshot([], {
    session: {
      tabs: [{ url: 'https://a.example/', title: 'A' }, null, { title: 'kaputt' }]
    }
  })
  assert.equal(result.snapshot.session.tabs.length, 1)
})

test('Höchstens zwölf Snapshots, der älteste fliegt beim Anlegen raus', () => {
  const base = Date.now() - 60_000
  const list = Array.from({ length: MAX_SNAPSHOTS }, (_value, index) => ({
    id: `s${index}`,
    name: `Alt ${index}`,
    createdAt: base + index,
    session: {
      tabs: [{ url: `https://alt${index}.example/`, title: `Alt ${index}` }],
      groups: [],
      activeIndex: 0
    }
  }))
  const result = createSnapshot(list, {
    name: 'Neu',
    session: { tabs: [{ url: 'https://neu.example/', title: 'Neu' }] }
  })
  assert.equal(result.list.length, MAX_SNAPSHOTS)
  assert.equal(result.list[0].name, 'Neu')
  assert.equal(result.list.some((entry) => entry.name === 'Alt 0'), false)
  assert.equal(result.list.some((entry) => entry.name === 'Alt 11'), true)
})

test('Automatischer Snapshot ersetzt den alten Auto-Eintrag', () => {
  const manual = createSnapshot([], {
    name: 'Handarbeit',
    session: { tabs: [{ url: 'https://manual.example/' }] }
  })
  const first = createSnapshot(manual.list, {
    name: 'Beim Beenden',
    source: 'auto',
    session: { tabs: [{ url: 'https://alt.example/' }] }
  })
  const second = createSnapshot(first.list, {
    name: 'Beim Beenden',
    source: 'auto',
    replaceId: first.snapshot.id,
    session: { tabs: [{ url: 'https://neu.example/' }] }
  })
  assert.equal(second.list.filter((entry) => entry.source === 'auto').length, 1)
  assert.equal(second.list.find((entry) => entry.source === 'auto').session.tabs[0].url, 'https://neu.example/')
  assert.equal(second.list.some((entry) => entry.name === 'Handarbeit'), true)
})

test('Snapshots werden geprüft, begrenzt und neu sortiert', () => {
  const list = sanitizeSnapshots([
    {
      id: 'a',
      name: 'Alt',
      createdAt: 1,
      includeNotes: true,
      notes: 'Notiz',
      window: { width: 1200, height: 800, x: 10, y: 20 },
      session: {
        tabs: [
          { url: 'https://a.example/', title: 'A', groupId: 7, muted: true },
          { url: 'https://b.example/', title: 'B', groupId: 99 }
        ],
        groups: [{ id: 7, name: 'Gruppe', color: '#22c55e' }],
        activeIndex: 9,
        splitIndex: 1
      }
    },
    { id: 'a', name: 'Doppelt', createdAt: 5, session: { tabs: [{ url: 'https://c.example/' }] } },
    { id: 'leer', name: 'Leer', session: { tabs: [] } },
    null,
    'kaputt'
  ])
  assert.equal(list.length, 2)
  assert.equal(list[0].name, 'Doppelt')
  assert.notEqual(list[0].id, list[1].id)
  assert.equal(list[1].session.tabs[1].groupId, null)
  assert.equal(list[1].session.activeIndex, 0)
  assert.equal(list[1].session.splitIndex, 1)
  assert.equal(list[1].window.width, 1200)
  assert.equal(list[1].notes, 'Notiz')
  assert.deepEqual(sanitizeSnapshots(null), [])
})

test('Umbenennen und Löschen greifen auf die Liste zu', () => {
  const result = createSnapshot([], {
    name: 'Eins',
    session: { tabs: [{ url: 'https://a.example/' }] }
  })
  const second = createSnapshot(result.list, {
    name: 'Zwei',
    session: { tabs: [{ url: 'https://b.example/' }] }
  })
  const renamed = renameSnapshot(second.list, second.snapshot.id, 'Arbeit')
  assert.equal(renamed.name, 'Arbeit')
  assert.equal(renameSnapshot(second.list, 'fehlt', 'X'), null)
  assert.ok(removeSnapshot(second.list, second.snapshot.id))
  assert.equal(second.list.length, 1)
  assert.equal(removeSnapshot(second.list, 'fehlt'), null)
})

test('Auswahl behält Reihenfolge und Gruppen und lädt nur sichtbare Tabs', () => {
  const snapshot = createSnapshot([], { session: session() }).snapshot
  const selected = prepareSession(snapshot, [2, 0, 1])
  assert.deepEqual(
    selected.tabs.map((tab) => tab.url),
    ['https://a.example/', 'https://b.example/artikel', 'https://c.example/']
  )
  assert.deepEqual(selected.tabs.map((tab) => tab.suspended), [true, false, false])
  assert.equal(selected.activeIndex, 1)
  assert.equal(selected.splitIndex, 2)
  assert.equal(selected.activePane, 'split')
  assert.deepEqual(selected.groups.map((group) => group.id), [7])

  const onlyLast = prepareSession(snapshot, [2])
  assert.equal(onlyLast.tabs.length, 1)
  assert.equal(onlyLast.tabs[0].url, 'https://c.example/')
  assert.equal(onlyLast.tabs[0].suspended, false)
  assert.equal(onlyLast.activeIndex, 0)
  assert.equal(onlyLast.splitIndex, null)
  assert.deepEqual(onlyLast.groups.map((group) => group.id), [7])
  const onlyFirst = prepareSession(snapshot, [0])
  assert.deepEqual(onlyFirst.groups, [], 'unbenutzte Gruppe fällt weg')
  assert.equal(prepareSession(snapshot, []), null)
  assert.equal(prepareSession(snapshot, [99]), null)
})

test('Aktiver Tab außerhalb der Auswahl wird der erste gewählte', () => {
  const snapshot = createSnapshot([], { session: session() }).snapshot
  const selected = prepareSession(snapshot, [0])
  assert.equal(selected.activeIndex, 0)
  assert.equal(selected.splitIndex, null)
  assert.equal(selected.activePane, 'main')
  assert.equal(selected.tabs[0].suspended, false)
})
