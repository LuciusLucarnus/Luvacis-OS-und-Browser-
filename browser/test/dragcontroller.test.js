'use strict'

/**
 * DOM-/Event-Tests für die gemeinsame Drag-Verdrahtung.
 *
 * Geprüft wird der echte Controller aus `src/renderer/js/dragcontroller.js` mit
 * einer kleinen DOM-Attrappe: Tab-Streifen (Chip als Ziel, Umsortieren) und
 * Seitenleiste (Gruppenzeile als einziges Ziel) laufen durch dieselben Schritte
 * und räumen in jedem Ausgang gleich auf. Damit hängt die Verdrahtung nicht
 * mehr allein an den Xvfb-Beweisen.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const { createDocument, DomEvent, fakeDataTransfer } = require('./helpers/dom')

async function loadController() {
  return import('../src/renderer/js/dragcontroller.js')
}

function makeStrip() {
  const { document, window } = createDocument()
  const strip = document.createElement('div')
  strip.className = 'tabstrip'
  document.body.appendChild(strip)

  const tabA = document.createElement('div')
  tabA.className = 'tab'
  tabA.dataset.id = '1'
  tabA.textContent = 'Seite A'
  tabA.setRect({ x: 0, y: 0, width: 100, height: 30 })
  strip.appendChild(tabA)

  const chip = document.createElement('div')
  chip.className = 'tab-group'
  chip.dataset.group = '7'
  chip.setRect({ x: 100, y: 0, width: 90, height: 30 })
  strip.appendChild(chip)

  const tabB = document.createElement('div')
  tabB.className = 'tab'
  tabB.dataset.id = '2'
  tabB.textContent = 'Seite B'
  tabB.setRect({ x: 190, y: 0, width: 100, height: 30 })
  strip.appendChild(tabB)

  const detach = document.createElement('div')
  detach.className = 'detach-zone'
  detach.hidden = true
  document.body.appendChild(detach)

  return { document, window, strip, tabA, tabB, chip, detach }
}

/** Wie der Tab-Streifen in chrome.js – nur ohne API. */
function stripController(modules, dom, onDrop = {}) {
  return modules.createDragController({
    root: dom.strip,
    itemSelector: '.tab',
    detachZone: dom.detach,
    items: () => onDrop.items || [],
    groupTargetOf: (event) => event.target.closest('.tab-group'),
    markItemTarget({ event, dragId }) {
      const node = event.target.closest?.('.tab')
      if (!node || Number(node.dataset.id) === dragId) return false
      const rect = node.getBoundingClientRect()
      node.classList.add(event.clientX < rect.x + rect.width / 2 ? 'drop-before' : 'drop-after')
      return true
    },
    resolveItemDrop({ event, dragId }) {
      const node = event.target.closest?.('.tab')
      if (!node || Number(node.dataset.id) === dragId) return null
      const targetTab = (onDrop.items || []).find((tab) => tab.id === Number(node.dataset.id))
      return targetTab ? { targetTab, node } : null
    },
    dropItem: (payload) => onDrop.dropItem?.(payload),
    dropGroup: (payload) => onDrop.dropGroup?.(payload),
    dropDetach: (payload) => onDrop.dropDetach?.(payload),
    wantsDetach: (item) => !!item?.groupId
  })
}

function start(node, dataTransfer = fakeDataTransfer()) {
  const event = new DomEvent('dragstart', { dataTransfer })
  node.dispatchEvent(event)
  return { event, dataTransfer }
}

function dragOver(node, dataTransfer, clientX = 0) {
  const event = new DomEvent('dragover', { dataTransfer, clientX })
  node.dispatchEvent(event)
  return event
}

function drop(node, dataTransfer, clientX = 0) {
  const event = new DomEvent('drop', { dataTransfer, clientX })
  node.dispatchEvent(event)
  return event
}

test('Tab-Streifen: Drop auf den Gruppen-Chip meldet die Gruppe und räumt auf', async () => {
  const modules = await loadController()
  const dom = makeStrip()
  const calls = { group: [], item: [], detach: [] }
  const items = [
    { id: 1, title: 'Seite A', groupId: null },
    { id: 2, title: 'Seite B', groupId: null }
  ]
  const controller = stripController(modules, dom, {
    items,
    dropGroup: (payload) => calls.group.push(payload),
    dropItem: (payload) => calls.item.push(payload),
    dropDetach: (payload) => calls.detach.push(payload)
  })

  const { dataTransfer } = start(dom.tabA)
  assert.equal(controller.isDragging(), true)
  assert.equal(dataTransfer.data['text/plain'], '1')
  assert.equal(dom.document.querySelectorAll('.drag-ghost').length, 1)
  // Ohne Gruppe kein Lösefeld.
  assert.equal(dom.detach.hidden, true)

  const over = dragOver(dom.chip, dataTransfer, 120)
  assert.equal(over.defaultPrevented, true)
  assert.equal(dom.chip.classList.contains('drop-into'), true)

  const dropped = drop(dom.chip, dataTransfer, 120)
  assert.equal(dropped.defaultPrevented, true)
  assert.deepEqual(
    calls.group.map((call) => [call.id, call.groupId]),
    [[1, 7]]
  )
  assert.equal(calls.item.length, 0)
  assert.equal(dom.chip.classList.contains('drop-into'), false)
  assert.equal(controller.isDragging(), false)
  assert.equal(dom.document.querySelectorAll('.drag-ghost').length, 0)
  assert.equal(dom.strip.classList.contains('is-dragging'), false)
})

test('Tab-Streifen: Ablegen daneben sortiert um und markiert die Einfügemarke', async () => {
  const modules = await loadController()
  const dom = makeStrip()
  const calls = { item: [] }
  const items = [
    { id: 1, title: 'Seite A', groupId: null },
    { id: 2, title: 'Seite B', groupId: null }
  ]
  const controller = stripController(modules, dom, { items, dropItem: (payload) => calls.item.push(payload) })

  const { dataTransfer } = start(dom.tabA)
  // Rechte Hälfte von B: dahinter einsortieren.
  const over = dragOver(dom.tabB, dataTransfer, 260)
  assert.equal(over.defaultPrevented, true)
  assert.equal(dom.tabB.classList.contains('drop-after'), true)
  assert.equal(dom.tabB.classList.contains('drop-before'), false)

  drop(dom.tabB, dataTransfer, 260)
  assert.equal(calls.item.length, 1)
  assert.equal(calls.item[0].id, 1)
  assert.equal(calls.item[0].targetTab.id, 2)
  assert.equal(dom.tabB.classList.contains('drop-after'), false)
  assert.equal(controller.isDragging(), false)
})

test('Tab-Streifen: Drop außerhalb ändert nichts und lässt den Zustand sauber', async () => {
  const modules = await loadController()
  const dom = makeStrip()
  const calls = { item: [], group: [], detach: [] }
  const controller = stripController(modules, dom, {
    items: [{ id: 1, title: 'Seite A', groupId: null }],
    dropItem: (payload) => calls.item.push(payload),
    dropGroup: (payload) => calls.group.push(payload),
    dropDetach: (payload) => calls.detach.push(payload)
  })

  const { dataTransfer } = start(dom.tabA)
  const over = dragOver(dom.strip, dataTransfer, 500)
  assert.equal(over.defaultPrevented, false)
  const dropped = drop(dom.strip, dataTransfer, 500)
  assert.equal(dropped.defaultPrevented, false)
  assert.equal(calls.item.length + calls.group.length + calls.detach.length, 0)
  // Erst dragend beendet die Geste.
  assert.equal(controller.isDragging(), true)
  dom.tabA.dispatchEvent(new DomEvent('dragend'))
  assert.equal(controller.isDragging(), false)
  assert.equal(dom.document.querySelectorAll('.drag-ghost').length, 0)
})

test('Tab-Streifen: gruppierter Tab geht nur über »Aus Gruppe lösen« heraus', async () => {
  const modules = await loadController()
  const dom = makeStrip()
  const calls = { detach: [], group: [] }
  const controller = stripController(modules, dom, {
    items: [{ id: 1, title: 'Seite A', groupId: 7 }],
    dropDetach: (payload) => calls.detach.push(payload),
    dropGroup: (payload) => calls.group.push(payload)
  })

  const { dataTransfer } = start(dom.tabA)
  assert.equal(dom.detach.hidden, false)

  // Chip der eigenen Gruppe: kein erneutes Beitreten.
  drop(dom.chip, dataTransfer, 120)
  assert.equal(calls.group.length, 0)

  const { dataTransfer: second } = start(dom.tabA)
  drop(dom.detach, second)
  assert.deepEqual(
    calls.detach.map((call) => [call.id, call.groupId]),
    [[1, null]]
  )
  assert.equal(dom.detach.hidden, true)
})

test('Tab-Streifen: angeheftete Tabs lassen sich nicht ziehen', async () => {
  const modules = await loadController()
  const dom = makeStrip()
  const controller = stripController(modules, dom, { items: [{ id: 1, title: 'A', groupId: null }] })
  dom.tabA.classList.add('pinned')
  const { event } = start(dom.tabA)
  assert.equal(event.defaultPrevented, true)
  assert.equal(controller.isDragging(), false)
})

test('Seitenleiste: nur Gruppenzeilen nehmen Tabs auf, Ablegen auf Tab tut nichts', async () => {
  const modules = await loadController()
  const { document } = createDocument()
  const body = document.createElement('div')
  body.className = 'sidebar-body'
  document.body.appendChild(body)

  const rowA = document.createElement('div')
  rowA.className = 'list-item'
  rowA.dataset.tab = '1'
  rowA.setRect({ x: 0, y: 40, width: 240, height: 40 })
  body.appendChild(rowA)
  const rowB = document.createElement('div')
  rowB.className = 'list-item'
  rowB.dataset.tab = '2'
  rowB.setRect({ x: 0, y: 90, width: 240, height: 40 })
  body.appendChild(rowB)
  const groupRow = document.createElement('div')
  groupRow.className = 'list-item group-row'
  groupRow.dataset.group = '4'
  groupRow.setRect({ x: 0, y: 140, width: 240, height: 40 })
  body.appendChild(groupRow)

  const detach = document.createElement('div')
  detach.hidden = true
  document.body.appendChild(detach)

  const calls = { group: [], item: [], detach: [] }
  const items = [
    { id: 1, title: 'Seite A', groupId: null },
    { id: 2, title: 'Seite B', groupId: null }
  ]
  const controller = modules.createDragController({
    root: body,
    itemSelector: '.list-item[data-tab]',
    detachZone: detach,
    items: () => items,
    itemId: (node) => Number(node.dataset.tab),
    itemFor: (id) => items.find((tab) => tab.id === id) || null,
    groupTargetOf: (event) => event.target.closest('.group-row'),
    markItemTarget: () => false,
    resolveItemDrop: () => null,
    dropGroup: (payload) => calls.group.push(payload),
    dropItem: (payload) => calls.item.push(payload),
    dropDetach: (payload) => calls.detach.push(payload)
  })

  const { dataTransfer } = start(rowA)
  assert.equal(controller.isDragging(), true)
  // Ein anderer Tab ist kein Ziel.
  const onRow = dragOver(rowB, dataTransfer, 100)
  assert.equal(onRow.defaultPrevented, false)
  const droppedOnRow = drop(rowB, dataTransfer, 100)
  assert.equal(droppedOnRow.defaultPrevented, false)
  assert.equal(calls.item.length + calls.group.length, 0)

  // Die Gruppenzeile ist das Ziel.
  const onGroup = dragOver(groupRow, dataTransfer, 100)
  assert.equal(onGroup.defaultPrevented, true)
  assert.equal(groupRow.classList.contains('drop-into'), true)
  drop(groupRow, dataTransfer, 100)
  assert.deepEqual(
    calls.group.map((call) => [call.id, call.groupId]),
    [[1, 4]]
  )
  assert.equal(groupRow.classList.contains('drop-into'), false)
  assert.equal(controller.isDragging(), false)
})

test('Seitenleiste: Druck auf Zeilenaktionen startet kein Ziehen', async () => {
  const modules = await loadController()
  const { document } = createDocument()
  const body = document.createElement('div')
  document.body.appendChild(body)
  const row = document.createElement('div')
  row.className = 'list-item'
  row.dataset.tab = '1'
  const actions = document.createElement('div')
  actions.className = 'row-actions'
  row.appendChild(actions)
  body.appendChild(row)

  let fromActions = false
  body.addEventListener('mousedown', (event) => {
    fromActions = !!event.target.closest('.row-actions')
  })
  const controller = modules.createDragController({
    root: body,
    itemSelector: '.list-item[data-tab]',
    items: () => [{ id: 1, title: 'A', groupId: null }],
    itemId: (node) => Number(node.dataset.tab),
    ignoreStart: () => fromActions
  })

  actions.dispatchEvent(new DomEvent('mousedown', { bubbles: true }))
  const { event } = start(row)
  assert.equal(event.defaultPrevented, true)
  assert.equal(controller.isDragging(), false)
})

test('Seitenleiste: Verlassen der Liste räumt die Gruppenmarke ab', async () => {
  const modules = await loadController()
  const { document } = createDocument()
  const body = document.createElement('div')
  document.body.appendChild(body)
  const row = document.createElement('div')
  row.className = 'list-item'
  row.dataset.tab = '1'
  row.setRect({ x: 0, y: 0, width: 240, height: 40 })
  body.appendChild(row)
  const groupRow = document.createElement('div')
  groupRow.className = 'group-row'
  groupRow.dataset.group = '2'
  groupRow.setRect({ x: 0, y: 60, width: 240, height: 40 })
  body.appendChild(groupRow)

  const controller = modules.createDragController({
    root: body,
    itemSelector: '.list-item[data-tab]',
    items: () => [{ id: 1, title: 'A', groupId: null }],
    itemId: (node) => Number(node.dataset.tab),
    groupTargetOf: (event) => event.target.closest('.group-row')
  })
  body.setRect({ x: 0, y: 0, width: 240, height: 400 })

  const { dataTransfer } = start(row)
  dragOver(groupRow, dataTransfer, 100)
  assert.equal(groupRow.classList.contains('drop-into'), true)

  body.dispatchEvent(new DomEvent('dragleave', { dataTransfer, clientX: 900, clientY: 900 }))
  assert.equal(groupRow.classList.contains('drop-into'), false)
  assert.equal(controller.isDragging(), true)
  row.dispatchEvent(new DomEvent('dragend'))
})
