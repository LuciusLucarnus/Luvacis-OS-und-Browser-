'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { commandFor, normalizeAccel, DEFAULT_BINDINGS } = require('../src/main/lib/shortcuts')

function down(key, modifiers = {}) {
  return { type: 'keyDown', key, control: false, shift: false, alt: false, meta: false, ...modifiers }
}

test('Grundkürzel werden erkannt', () => {
  assert.equal(commandFor(down('t', { control: true })), 'tab.new')
  assert.equal(commandFor(down('T', { control: true })), 'tab.new')
  assert.equal(commandFor(down('w', { control: true })), 'tab.close')
  assert.equal(commandFor(down('T', { control: true, shift: true })), 'tab.reopen')
  assert.equal(commandFor(down('l', { control: true })), 'omnibox.focus')
  assert.equal(commandFor(down('x', { alt: true, shift: true })), 'panic.run')
})

test('Panik-Kürzel ist Alt+Umschalt+X, nicht eine andere Kombination', () => {
  assert.equal(commandFor(down('x', { alt: true })), null)
  assert.equal(commandFor(down('x', { control: true, shift: true })), null)
  assert.equal(DEFAULT_BINDINGS['alt+shift+x'], 'panic.run')
})

test('F-Tasten und Sondertasten', () => {
  assert.equal(commandFor(down('F5')), 'page.reload')
  assert.equal(commandFor(down('F11')), 'window.fullscreen')
  assert.equal(commandFor(down('ArrowLeft', { alt: true })), 'nav.back')
  assert.equal(commandFor(down('Tab', { control: true })), 'tab.next')
})

test('KeyUp löst nichts aus', () => {
  assert.equal(commandFor({ type: 'keyUp', key: 't', control: true }), null)
})

test('Unbekannte Kürzel bleiben frei', () => {
  assert.equal(commandFor(down('c', { control: true })), null)
  assert.equal(commandFor(down('a', { control: true })), null)
  assert.equal(commandFor(down('v', { control: true })), null)
  assert.equal(commandFor(down('t')), null)
})

test('Zoom-Kürzel funktionieren auf allen Tastaturen', () => {
  assert.equal(commandFor(down('+', { control: true })), 'zoom.in')
  assert.equal(commandFor(down('=', { control: true })), 'zoom.in')
  assert.equal(commandFor(down('=', { control: true, shift: true })), 'zoom.in')
  assert.equal(commandFor(down('-', { control: true })), 'zoom.out')
  assert.equal(commandFor(down('0', { control: true })), 'zoom.reset')
})

test('normalizeAccel baut stabile Namen', () => {
  assert.equal(normalizeAccel(down('t', { control: true, shift: true })), 'ctrl+shift+t')
  assert.equal(normalizeAccel(down(' ')), 'space')
})

test('Alle Bindings zeigen auf bekannte Kommandos', () => {
  for (const [accel, command] of Object.entries(DEFAULT_BINDINGS)) {
    assert.match(command, /^[a-z]+\.[a-zA-Z0-9]+$/, `${accel} -> ${command}`)
    assert.ok(!accel.includes(' '), `${accel} enthält keine Leerzeichen`)
  }
})
