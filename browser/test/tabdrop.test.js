'use strict'

/**
 * Tab-Ziehen: Welche Gruppe bekommt den Tab, wenn er hier losgelassen wird?
 * Die Entscheidung steckt in einer reinen Funktion, damit sie ohne Browser
 * prüfbar ist – der Tab-Streifen und die Seitenleiste nutzen dieselbe.
 *
 * Heraus kommt ein Tab nur noch über das sichtbare Feld »Aus Gruppe lösen«.
 * Auf einem anderen Tab losgelassen wird ausschließlich umsortiert.
 */

const test = require('node:test')
const assert = require('node:assert/strict')

let dropPlan
let clampIndexForGroups

test.before(async () => {
  ;({ dropPlan, clampIndexForGroups } = await import('../src/renderer/js/tabdrop.js'))
})

test('Chip: Tab landet in der Gruppe und wird angedockt', () => {
  assert.deepEqual(dropPlan(null, { kind: 'chip', groupId: 7 }), { groupId: 7, dock: true, changed: true })
  assert.deepEqual(dropPlan(7, { kind: 'chip', groupId: 7 }), { groupId: 7, dock: true, changed: false })
  assert.deepEqual(dropPlan(3, { kind: 'chip', groupId: 7 }), { groupId: 7, dock: true, changed: true })
})

test('Aus Gruppe lösen: nur das ausdrückliche Ziel nimmt den Tab heraus', () => {
  assert.deepEqual(dropPlan(7, { kind: 'detach' }), { groupId: null, dock: false, changed: true })
  // Ein Tab ohne Gruppe bleibt ohne Gruppe – das Feld ändert dann nichts.
  assert.deepEqual(dropPlan(null, { kind: 'detach' }), { groupId: null, dock: false, changed: false })
})

test('Umsortieren lässt die Gruppe stehen', () => {
  // Auf einem Tab ohne Gruppe: nur die Position ändert sich.
  assert.deepEqual(dropPlan(7, { kind: 'tab', groupId: null }), { groupId: 7, dock: false, changed: false })
  // Auf dem Tab einer fremden Gruppe: kein stiller Beitritt, kein Herauslösen.
  assert.deepEqual(dropPlan(7, { kind: 'tab', groupId: 3 }), { groupId: 7, dock: false, changed: false })
  // Ins Leere hinter dem letzten Tab ebenfalls nicht.
  assert.deepEqual(dropPlan(7, { kind: 'empty' }), { groupId: 7, dock: false, changed: false })
  // In der eigenen Gruppe bleibt alles, wie es ist.
  assert.deepEqual(dropPlan(7, { kind: 'tab', groupId: 7 }), { groupId: 7, dock: false, changed: false })
  // Ein ungruppierter Tab tritt beim Umsortieren nie still bei.
  assert.deepEqual(dropPlan(null, { kind: 'tab', groupId: 3 }), { groupId: null, dock: false, changed: false })
  assert.deepEqual(dropPlan(null, { kind: 'empty' }), { groupId: null, dock: false, changed: false })
})

test('Umsortieren reißt keine Gruppe auf', () => {
  const tabs = [
    { id: 1, groupId: 1 },
    { id: 2, groupId: 1 },
    { id: 3, groupId: null },
    { id: 4, groupId: 2 }
  ]
  // Mitten in Gruppe 1 → hinter ihren letzten Tab.
  assert.equal(clampIndexForGroups(tabs, 3, 1), 2)
  // Vor der Gruppe und nach der Gruppe bleibt die Stelle.
  assert.equal(clampIndexForGroups(tabs, 3, 0), 0)
  assert.equal(clampIndexForGroups(tabs, 3, 2), 2)
  // Längere Gruppe: auch hinter alle Mitglieder.
  const longer = [
    { id: 1, groupId: 1 },
    { id: 2, groupId: 1 },
    { id: 5, groupId: 1 },
    { id: 3, groupId: null }
  ]
  assert.equal(clampIndexForGroups(longer, 3, 1), 3)
  // Ein gruppierter Tab bleibt innerhalb seiner eigenen Gruppe frei.
  assert.equal(clampIndexForGroups(tabs, 1, 1), 1)
})
