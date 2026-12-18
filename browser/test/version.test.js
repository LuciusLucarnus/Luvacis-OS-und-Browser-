'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { isVersionRequest, versionLine } = require('../src/main/lib/version')

test('--version und -v werden erkannt', () => {
  assert.equal(isVersionRequest(['/opt/Nova/nova', '--version']), true)
  assert.equal(isVersionRequest(['/opt/Nova/nova', '-v']), true)
  assert.equal(isVersionRequest(['electron', '.', '--version']), true)
})

test('normale Starts und Adressen lösen keinen Versionstext aus', () => {
  assert.equal(isVersionRequest(['/opt/Nova/nova']), false)
  assert.equal(isVersionRequest(['electron', '.']), false)
  assert.equal(isVersionRequest(['/opt/Nova/nova', 'https://example.com/-v']), false)
  assert.equal(isVersionRequest(null), false)
})

test('Versionstext nennt Produkt und Version', () => {
  assert.equal(versionLine('1.15.0'), 'Lucavis Browser 1.15.0')
})
