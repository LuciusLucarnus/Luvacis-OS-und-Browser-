'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')

test('Ambient: Start, Stop und verzögerte Mausbewegung', async () => {
  const {
    createAmbientSession,
    formatAmbientClock,
    formatAmbientDate,
    normalizeAmbientPreferences
  } = await import('../src/renderer/js/ambient-core.js')

  let clock = 1000
  const session = createAmbientSession({ motion: true, exitDelayMs: 4000, now: () => clock })
  assert.equal(session.active, false)
  assert.deepEqual(session.start(1000), { active: true, reducedMotion: false, startedAt: 1000 })
  assert.equal(session.active, true)

  // Vor der Ruhezeit darf der Zeiger den Modus nicht schließen.
  assert.equal(session.pointer(3500), false)
  assert.equal(session.active, true)
  // Danach schon – genau das ist der Weg zurück.
  assert.equal(session.pointer(5000), true)
  assert.equal(session.active, false)
  assert.equal(session.pointer(6000), false)

  // Ein neuer Start nach Stop funktioniert; Stop beendet sofort.
  session.start(7000)
  assert.equal(session.active, true)
  session.stop()
  assert.equal(session.active, false)

  assert.equal(formatAmbientClock(new Date(2026, 11, 9, 7, 5)), '07:05')
  assert.match(formatAmbientDate(new Date(2026, 11, 9)), /9\. Dezember/)
  assert.deepEqual(normalizeAmbientPreferences({ motion: false, sound: 'fire', volume: 2, exitDelayMs: 10 }), {
    motion: false,
    sound: 'fire',
    volume: 1,
    exitDelayMs: 1200
  })
  assert.equal(normalizeAmbientPreferences({ sound: 'kaputt' }).sound, 'off')
})

test('Ambient: Bewegungsarm schaltet nur die Animation ab', async () => {
  const { createAmbientSession } = await import('../src/renderer/js/ambient-core.js')
  const session = createAmbientSession({ motion: true, exitDelayMs: 4000, now: () => 1000 })
  session.start(1000)
  assert.equal(session.reducedMotion, false)
  assert.equal(session.setReducedMotion(true), true)
  assert.equal(session.active, true)
  assert.equal(session.pointer(2000), false, 'Bewegungsarm ändert die Ruhezeit nicht')
  assert.equal(session.pointer(5000), true)
  assert.equal(session.active, false)

  const still = createAmbientSession({ motion: false, exitDelayMs: 4000, now: () => 0 })
  still.start(0)
  assert.equal(still.reducedMotion, true)
  assert.equal(still.active, true)
})
