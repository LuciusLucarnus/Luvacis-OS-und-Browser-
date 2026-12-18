'use strict'

/**
 * Einstellungen: Die eigene Suchmaschine darf niemals still kaputtgehen.
 * Geprüft wird die reine Funktion, die der Hauptprozess vor dem Speichern nutzt.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const { sanitizeSettingsPatch } = require('../src/main/lib/settings')
const { DEFAULT_SETTINGS, publicSettings } = require('../src/main/defaults')

const base = { searchEngine: 'duckduckgo', customEngine: { template: '', label: 'Eigene Suchmaschine' } }
const valid = 'https://example.org/?q=%s'

test('Panik ist standardmäßig aufgeräumt, der Ruhebildschirm aus', () => {
  assert.equal(DEFAULT_SETTINGS.panicCleanup, true)
  assert.equal(DEFAULT_SETTINGS.panicCalmScreen, false)
  assert.equal(publicSettings(DEFAULT_SETTINGS).panicCleanup, true)
  assert.equal(publicSettings(DEFAULT_SETTINGS).panicCalmScreen, false)
  assert.equal(sanitizeSettingsPatch({}, { panicCleanup: false }).panicCleanup, false)
  assert.equal(sanitizeSettingsPatch({}, { panicCalmScreen: true }).panicCalmScreen, true)
  assert.equal(sanitizeSettingsPatch({}, { panicCalmScreen: 'true' }).panicCalmScreen, false)
})

test('Automatischer Beenden-Snapshot ist standardmäßig aus und nur echt true', () => {
  assert.equal(DEFAULT_SETTINGS.autoSnapshotOnQuit, false)
  assert.equal(publicSettings(DEFAULT_SETTINGS).autoSnapshotOnQuit, false)
  assert.equal(sanitizeSettingsPatch({}, { autoSnapshotOnQuit: true }).autoSnapshotOnQuit, true)
  assert.equal(sanitizeSettingsPatch({}, { autoSnapshotOnQuit: false }).autoSnapshotOnQuit, false)
  assert.equal(sanitizeSettingsPatch({}, { autoSnapshotOnQuit: 'true' }).autoSnapshotOnQuit, false)
  assert.equal(sanitizeSettingsPatch({}, { autoSnapshotOnQuit: 1 }).autoSnapshotOnQuit, false)
})

test('Eigene Suchmaschine: Vorlagen werden geprüft und nicht mit Müll überschrieben', () => {
  // Fehlendes https:// wird ergänzt.
  const saved = sanitizeSettingsPatch(base, { customEngine: { template: 'example.org/?q=%s' } })
  assert.deepEqual(saved.customEngine, { template: valid, label: 'Eigene Suchmaschine' })

  // Eine kaputte Vorlage ersetzt die bisherige nicht.
  const current = { searchEngine: 'custom', customEngine: { template: valid, label: 'Eigene Suchmaschine' } }
  const broken = sanitizeSettingsPatch(current, { customEngine: { template: 'kaputt' } })
  assert.deepEqual(broken.customEngine, current.customEngine)
  assert.equal('searchEngine' in broken, false)

  // Leeren löscht die Vorlage – und die Wahl fällt sichtbar auf DuckDuckGo zurück.
  const cleared = sanitizeSettingsPatch(current, { customEngine: { template: '' }, searchEngine: 'custom' })
  assert.deepEqual(cleared.customEngine, { template: '', label: 'Eigene Suchmaschine' })
  assert.equal(cleared.searchEngine, 'duckduckgo')

  // Mit gültiger Vorlage ist die Wahl erlaubt.
  const chosen = sanitizeSettingsPatch(base, { customEngine: { template: valid }, searchEngine: 'custom' })
  assert.equal(chosen.searchEngine, 'custom')

  // Wahl „eigene Suche“ ohne Vorlage wird gar nicht erst gespeichert.
  const invalidChoice = sanitizeSettingsPatch(base, { searchEngine: 'custom' })
  assert.equal(invalidChoice.searchEngine, 'duckduckgo')

  // Unbekannte Kennungen (z. B. „yandex“) fallen nicht still durch.
  assert.equal(sanitizeSettingsPatch(base, { searchEngine: 'yandex' }).searchEngine, 'duckduckgo')
  assert.equal(sanitizeSettingsPatch(base, { searchEngine: 'google' }).searchEngine, 'google')
})
