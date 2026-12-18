'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const {
  addCapture,
  searchCaptures,
  removeCapture,
  capturesToMarkdown
} = require('../src/main/lib/captures')

test('Quick Capture: Notiz, Link und Auswahl lokal speichern', () => {
  let list = []
  const note = addCapture(list, { kind: 'note', text: '  Idee für den Herbst  ' }, 1000)
  assert.equal(note.ok, true)
  assert.equal(note.capture.kind, 'note')
  assert.equal(note.capture.text, 'Idee für den Herbst')
  list = note.list

  const link = addCapture(
    list,
    { kind: 'link', text: 'Küstenwache', title: 'Küstenwache', url: 'https://example.org/a' },
    2000
  )
  assert.equal(link.ok, true)
  assert.equal(link.capture.url, 'https://example.org/a')
  list = link.list

  const selection = addCapture(
    list,
    { kind: 'selection', text: 'Ein markierter Satz.', title: 'Artikel', url: 'https://example.org/a' },
    3000
  )
  assert.equal(selection.ok, true)
  list = selection.list

  assert.deepEqual(
    list.map((entry) => entry.kind),
    ['selection', 'link', 'note']
  )
  // Ungültige Links und leere Notizen kommen nicht in die Sammlung.
  assert.equal(addCapture(list, { kind: 'link', text: 'ohne Adresse' }, 4000).ok, false)
  assert.equal(addCapture(list, { kind: 'note', text: '   ' }, 4000).ok, false)

  assert.equal(removeCapture(list, link.capture.id, 5000).length, 2)
})

test('Quick Capture: Suche und Markdown-Export', () => {
  const first = addCapture([], { kind: 'note', text: 'Fischsuppe mit Dill' }, 1000)
  const second = addCapture(first.list, {
    kind: 'link',
    text: 'Küstenwache Magazin',
    title: 'Küstenwache Magazin',
    url: 'https://kuestenwache.example/artikel'
  }, 2000)
  const third = addCapture(second.list, {
    kind: 'selection',
    text: 'Die Nordsee ist im Herbst am ruhigsten.',
    title: 'Nordsee im Herbst',
    url: 'https://kuestenwache.example/artikel'
  }, 3000)

  assert.equal(searchCaptures(third.list, 'dill').length, 1)
  assert.equal(searchCaptures(third.list, 'KUESTENWACHE').length, 2)
  assert.equal(searchCaptures(third.list, 'herbst').length, 1)
  assert.equal(searchCaptures(third.list, 'nicht-da').length, 0)

  const markdown = capturesToMarkdown(third.list, 4000)
  assert.match(markdown, /^# Lucavis Quick Capture/m)
  assert.match(markdown, /## .* · Auswahl/)
  assert.match(markdown, /Die Nordsee ist im Herbst am ruhigsten\./)
  assert.match(markdown, /<https:\/\/kuestenwache\.example\/artikel>/)
  assert.match(markdown, /## .* · Link/)
  assert.match(markdown, /Küstenwache Magazin/)
  assert.match(markdown, /## .* · Notiz/)
  assert.match(markdown, /Fischsuppe mit Dill/)

  const empty = capturesToMarkdown([], 4000)
  assert.match(empty, /Keine Einträge/)
})
