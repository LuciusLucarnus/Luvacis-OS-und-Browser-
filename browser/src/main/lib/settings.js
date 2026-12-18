'use strict'

/**
 * Einstellungen: Patch prüfen, bevor er gespeichert wird.
 *
 * Ohne Electron, damit die Regeln testbar sind. Wichtig ist vor allem die
 * eigene Suchmaschine: Eine unbrauchbare Vorlage darf die bisherige nicht
 * ersetzen, und „eigene Suche“ ohne Vorlage darf nicht still auf DuckDuckGo
 * zeigen, ohne dass die Einstellung das sagt.
 */

const { SEARCH_ENGINES, normalizeTemplate } = require('./url')
const { sanitizePrefs } = require('./readerprefs')
const { sanitizeAmbient } = require('./ambientprefs')
const { sanitizeBlocklist } = require('./clipboard-history')

const CUSTOM_LABEL = 'Eigene Suchmaschine'
const KNOWN_ENGINES = new Set([...Object.keys(SEARCH_ENGINES), 'custom'])

/**
 * @param {object} current die gespeicherten Einstellungen
 * @param {object} patch die gewünschten Änderungen
 * @returns {object} der bereinigte Patch (nur die übergebenen Schlüssel)
 */
function sanitizeSettingsPatch(current, patch) {
  const source = patch && typeof patch === 'object' ? patch : {}
  const out = { ...source }

  if ('customEngine' in source) {
    const raw = source.customEngine || {}
    const template = normalizeTemplate(raw.template)
    const previous = current && current.customEngine
    if (template) out.customEngine = { template, label: CUSTOM_LABEL }
    else if (!String(raw.template || '').trim()) out.customEngine = { template: '', label: CUSTOM_LABEL }
    else if (previous && typeof previous === 'object') out.customEngine = { ...previous }
    else out.customEngine = { template: '', label: CUSTOM_LABEL }
  }

  if ('tabPreviews' in source) out.tabPreviews = !!source.tabPreviews
  if ('autoSnapshotOnQuit' in source) out.autoSnapshotOnQuit = source.autoSnapshotOnQuit === true
  if ('panicCleanup' in source) out.panicCleanup = source.panicCleanup !== false
  if ('panicCalmScreen' in source) out.panicCalmScreen = source.panicCalmScreen === true
  if ('reader' in source) out.reader = sanitizePrefs(source.reader, current && current.reader)
  if ('ambient' in source) out.ambient = sanitizeAmbient(source.ambient, current && current.ambient)
  if ('clipboardHistory' in source) out.clipboardHistory = source.clipboardHistory !== false
  if ('clipboardBlocklist' in source) out.clipboardBlocklist = sanitizeBlocklist(source.clipboardBlocklist)

  // Unbekannte Kennungen würden sonst still auf DuckDuckGo zeigen.
  if ('searchEngine' in out && !KNOWN_ENGINES.has(out.searchEngine)) out.searchEngine = 'duckduckgo'

  const engine = 'searchEngine' in out ? out.searchEngine : current && current.searchEngine
  const custom = 'customEngine' in out ? out.customEngine : current && current.customEngine
  if (engine === 'custom' && !normalizeTemplate(custom && custom.template)) {
    out.searchEngine = 'duckduckgo'
  }

  return out
}

module.exports = { sanitizeSettingsPatch }
