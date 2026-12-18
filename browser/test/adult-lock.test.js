'use strict'

/**
 * Erwachsenensperre: Domain/Subdomain, PIN und die versteckte Oberfläche.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {
  parseBlocklist,
  loadBlocklist,
  isBlockedHost,
  isBlockedUrl,
  isValidPin,
  hashPin,
  verifyPin,
  AdultLock
} = require('../src/main/adultlock')
const { DEFAULT_SETTINGS, publicSettings } = require('../src/main/defaults')

const LIST = parseBlocklist('# lokal\npornhub.com\nxvideos.com\n')

function makeLock() {
  const store = {
    data: { settings: { adultLockEnabled: true, adultLockPin: '' } },
    saves: 0,
    save() {
      this.saves += 1
    }
  }
  return { lock: new AdultLock({ store, blocklist: LIST }), store }
}

test('Sperre: Domain und Subdomain, aber keine ähnliche Domain', () => {
  assert.equal(isBlockedHost('pornhub.com', LIST), true)
  assert.equal(isBlockedHost('www.pornhub.com', LIST), true)
  assert.equal(isBlockedHost('de.pornhub.com', LIST), true)
  assert.equal(isBlockedHost('notpornhub.com', LIST), false)
  assert.equal(isBlockedHost('pornhub.com.example.org', LIST), false)
  assert.equal(isBlockedUrl('https://www.pornhub.com/watch', LIST), true)
  assert.equal(isBlockedUrl('https://xvideos.com/', LIST), true)
  assert.equal(isBlockedUrl('https://example.org/', LIST), false)
  assert.equal(isBlockedUrl('file:///tmp/pornhub.com', LIST), false)
})

test('Sperre ist ab dem ersten Start an und die Liste ist mitgeliefert', () => {
  assert.equal(DEFAULT_SETTINGS.adultLockEnabled, true)
  assert.equal(publicSettings(DEFAULT_SETTINGS).adultLockEnabled, true)
  assert.equal(publicSettings(DEFAULT_SETTINGS).adultLockHasPin, false)
  const list = loadBlocklist()
  assert.ok(list.length >= 10)
  assert.ok(list.includes('pornhub.com'))
  assert.equal(isBlockedUrl('https://www.pornhub.com/', list), true)
})

test('PIN: nur Ziffern, gesalzener Hash und richtige Prüfung', () => {
  assert.equal(isValidPin('1234'), true)
  assert.equal(isValidPin('123'), false)
  assert.equal(isValidPin('1234567890123'), false)
  assert.equal(isValidPin('abcd'), false)
  const record = hashPin('1234', 'fixed-salt')
  assert.equal(record.hash.includes('1234'), false)
  assert.equal(verifyPin('1234', record), true)
  assert.equal(verifyPin('4321', record), false)
})

test('Ohne PIN ist der Schalter frei; mit PIN blockt eine falsche PIN', () => {
  const { lock } = makeLock()
  assert.equal(lock.hasPin, false)
  const off = lock.disable('')
  assert.equal(off.ok, true)
  assert.equal(lock.enabled, false)
  lock.enable()
  assert.equal(lock.enabled, true)

  assert.equal(lock.setPin('', '1234').ok, true)
  assert.equal(lock.hasPin, true)
  const wrong = lock.disable('9999')
  assert.equal(wrong.ok, false)
  assert.match(wrong.error, /PIN falsch/)
  assert.equal(lock.enabled, true)
  const right = lock.disable('1234')
  assert.equal(right.ok, true)
  assert.equal(lock.enabled, false)
})

test('PIN ändern braucht die alte PIN; Entfernen braucht sie auch', () => {
  const { lock } = makeLock()
  lock.setPin('', '1234')
  assert.equal(lock.setPin('0000', '5678').ok, false)
  assert.equal(verifyPin('1234', lock.settings.adultLockPin), true)
  assert.equal(lock.setPin('1234', '5678').ok, true)
  assert.equal(verifyPin('5678', lock.settings.adultLockPin), true)
  assert.equal(lock.setPin('1234', '').ok, false)
  assert.equal(lock.hasPin, true)
  assert.equal(lock.setPin('5678', '').ok, true)
  assert.equal(lock.hasPin, false)
})

test('PIN-Wahrheit: Legacy, Leerwert und AdultLock.hasPin stimmen überein', () => {
  const records = [
    undefined,
    '',
    'kaputt',
    '1234',
    JSON.stringify({ salt: 's', hash: 'h' }),
    { salt: 's', hash: 'h' }
  ]
  for (const record of records) {
    const { lock } = makeLock()
    lock.settings.adultLockPin = record
    const shown = publicSettings(lock.settings).adultLockHasPin
    assert.equal(shown, lock.hasPin, `publicSettings für ${String(record)}`)
    assert.equal(shown, AdultLock.hasPin(record), `AdultLock.hasPin für ${String(record)}`)
  }
})

test('Sperrseite und Hilfe nennen den ruhigen Weg', () => {
  const blocked = fs.readFileSync(path.join(__dirname, '..', 'src', 'renderer', 'blocked.html'), 'utf8')
  assert.match(blocked, /Diese Adresse steht auf der lokalen Sperrliste\./)
  assert.match(blocked, />Zurück</)
  assert.doesNotMatch(blocked, /Moral|Schande/)
  const ui = fs.readFileSync(path.join(__dirname, '..', 'src', 'renderer', 'js', 'overlays.js'), 'utf8')
  assert.match(ui, /Zum Ausschalten: Einstellungen → Erweitert → Schutz, ganz unten\./)
  assert.match(ui, /Sperre wirklich ausschalten/)
  assert.match(ui, /ein anderes Gerät oder ein VPN umgeht sie/i)
  assert.match(ui, /Eingaben in Passwortfeldern anderer Tabs gehen verloren/)
})

test('Erwachsenensperre ist nicht in Palette oder Leiste', () => {
  const root = path.join(__dirname, '..', 'src', 'renderer')
  const palette = fs.readFileSync(path.join(root, 'js', 'palette.js'), 'utf8')
  const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8')
  assert.doesNotMatch(palette, /adultLock|Erwachsenensperre|Sperre wirklich ausschalten/i)
  assert.doesNotMatch(html, /adultLock|Erwachsenensperre/i)
  assert.match(html, /id="panicBtn"/)
})
