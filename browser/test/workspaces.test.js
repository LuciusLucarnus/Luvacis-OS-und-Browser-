'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  cleanName,
  uniqueName,
  nextName,
  sanitizeWorkspaces,
  createWorkspace,
  ensureScratchWorkspace,
  renameWorkspace,
  deleteWorkspace
} = require('../src/main/lib/workspaces')

test('Namen werden bereinigt und einzigartig gehalten', () => {
  assert.equal(cleanName('  Arbeit   und   Ruhe '), 'Arbeit und Ruhe')
  assert.equal(cleanName('   ', 'Standard'), 'Standard')
  assert.equal(uniqueName([{ id: 'a', name: 'Arbeit' }], 'arbeit'), 'arbeit 2')
  assert.equal(uniqueName([{ id: 'a', name: 'Arbeit' }], 'Arbeit', 'a'), 'Arbeit')
  assert.equal(nextName([{ name: 'Arbeitsbereich 1' }]), 'Arbeitsbereich 2')
})

test('Gespeicherte Arbeitsbereiche werden geprüft', () => {
  const list = sanitizeWorkspaces([
    { id: 'a', name: 'Arbeit', session: { tabs: [] } },
    { id: 'a', name: 'Doppelt' },
    { id: 'b', name: '  ' },
    null,
    'kaputt'
  ])
  assert.equal(list.length, 3)
  assert.notEqual(list[0].id, list[1].id)
  assert.equal(list[2].name, 'Arbeitsbereich 3')
  assert.deepEqual(sanitizeWorkspaces(null), [])
})

test('Arbeitsbereich anlegen, umbenennen, löschen', () => {
  const list = []
  const first = createWorkspace(list)
  list.push(first)
  assert.equal(first.name, 'Arbeitsbereich 1')
  const second = createWorkspace(list, 'Arbeit')
  list.push(second)
  assert.equal(second.name, 'Arbeit')
  const third = createWorkspace(list, 'Arbeit')
  list.push(third)
  assert.equal(third.name, 'Arbeit 2')
  renameWorkspace(list, first.id, 'Standard')
  assert.equal(list[0].name, 'Standard')
  assert.equal(renameWorkspace(list, 'fehlt', 'X'), null)
  const next = deleteWorkspace(list, first.id)
  assert.equal(list.length, 2)
  assert.equal(next.id, list[0].id)
  assert.equal(deleteWorkspace([first], first.id), null)
})

test('Frischer Bereich für ausgeschaltete Sitzungswiederherstellung', () => {
  const list = [{ id: 'a', name: 'Standard', session: { tabs: [{ url: 'https://a.example/' }] } }]
  const scratch = ensureScratchWorkspace(list, 'Neu')
  assert.equal(scratch.name, 'Neu')
  assert.equal(list.length, 2)
  // Ein leerer »Neu« wird wiederverwendet, damit nicht jeder Start einen Eintrag anlegt.
  assert.equal(ensureScratchWorkspace(list, 'Neu'), scratch)
  assert.equal(list.length, 2)
  // Sobald er Tabs hat, entsteht ein eigener frischer Bereich.
  scratch.session = { tabs: [{ url: 'https://b.example/' }] }
  const next = ensureScratchWorkspace(list, 'Neu')
  assert.notEqual(next, scratch)
  assert.equal(next.name, 'Neu 2')
  assert.equal(list[0].session.tabs.length, 1)
})

test('Mehr als zwanzig Arbeitsbereiche werden nicht angelegt', () => {
  const list = Array.from({ length: 20 }, (_, index) => ({ id: `w${index}`, name: `W${index}` }))
  assert.equal(createWorkspace(list, 'Zu viel'), null)
  // Kein Platz für »Neu«: der Aufrufer muss flüchtig starten, nicht überschreiben.
  assert.equal(ensureScratchWorkspace(list, 'Neu'), null)
})
