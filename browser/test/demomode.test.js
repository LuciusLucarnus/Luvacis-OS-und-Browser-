'use strict'

/**
 * Demo-Modus: Beispieldaten gibt es nur auf ausdrücklichen Wunsch (`?demo=1`),
 * nicht schon dann, wenn die Electron-Brücke fehlt.
 */

const test = require('node:test')
const assert = require('node:assert/strict')

let demoRequested

test.before(async () => {
  ;({ demoRequested } = await import('../src/renderer/js/demomode.js'))
})

test('Demo nur mit ?demo=1', () => {
  assert.equal(demoRequested('?demo=1'), true)
  assert.equal(demoRequested('?foo=bar&demo=1'), true)
  assert.equal(demoRequested('?demo=0'), false)
  assert.equal(demoRequested('?demo'), false)
  assert.equal(demoRequested('?demomode=1'), false)
  assert.equal(demoRequested(''), false)
  assert.equal(demoRequested('?'), false)
  assert.equal(demoRequested('kaputt'), false)
})
