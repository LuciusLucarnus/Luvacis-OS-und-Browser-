'use strict'

const { AdultLock } = require('./adultlock')

/** Einstellungen, die auch die Oberfläche zu sehen bekommt. */
const DEFAULT_SETTINGS = {
  theme: 'dark',
  accent: 'violet',
  searchEngine: 'duckduckgo',
  customEngine: { template: '', label: 'Eigene Suchmaschine' },
  shields: true,
  sendDnt: true,
  httpsFirst: true,
  stripTracking: true,
  suspendTabs: true,
  suspendAfterMinutes: 30,
  // Panik: Verlauf der letzten 15 Minuten und Downloadliste leeren.
  panicCleanup: true,
  // Optionaler Ruhebildschirm nach der Panik; standardmäßig aus.
  panicCalmScreen: false,
  // Erwachsenensperre: ab dem ersten Start an, nur lokal, PIN optional.
  adultLockEnabled: true,
  adultLockPin: '',
  bookmarkBar: true,
  sidebar: 'tabs',
  restoreSession: true,
  // Optionaler Snapshot beim Beenden; im Standard aus, damit nichts überrascht.
  autoSnapshotOnQuit: false,
  spellcheck: true,
  // Vorschau beim Überfahren: Snapshot statt laufendem Renderer.
  tabPreviews: true,
  // Reader-Vorgabe; je Website kann eine eigene Wahl gespeichert sein.
  reader: { theme: 'dark', size: 1.05, wide: false, font: 'serif' },
  // Kopierverlauf: standardmäßig an, lokal und abschaltbar. Ausnahmen sind
  // Domains, deren Text und Bilder nie gespeichert werden.
  clipboardHistory: true,
  clipboardBlocklist: [],
  // Ambient-Modus: Bewegung, Klang und die Ruhezeit vor dem Maus-Abbruch.
  ambient: { motion: true, sound: 'off', volume: 0.25, exitDelayMs: 4000 },
  downloadsFolder: '',
  panelUrl: '',
  customLists: [],
  disabledSites: [],
  permissions: {},
  zoom: {},
  httpOnlyHosts: [],
  extensions: []
}

function clone(value) {
  return JSON.parse(JSON.stringify(value))
}

const DEFAULT_DATA = {
  // Frische Kopie: Wer Einstellungen ändert, darf die Vorgaben nicht verändern.
  settings: clone(DEFAULT_SETTINGS),
  bookmarks: [],
  history: [],
  downloads: [],
  // Seiten-Apps und gemerkte Reader-Wahlen je Website.
  apps: [],
  readerSites: {},
  closedTabs: [],
  notes: '',
  // Quick Capture: nur lokal, neueste zuerst.
  captures: [],
  // Kopierverlauf: nur lokal, neueste zuerst, feste Obergrenze.
  clipboardHistory: [],
  // EVE: Endpoint und Modell sind lokal; der optionale Key liegt nur im OS-Schlüsselbund.
  eve: { endpoint: 'http://localhost:11434', model: 'llama3.1:8b' },
  eveChats: [],
  session: null,
  // Eingefrorene Arbeitsbereiche: lokal, ohne Konto, höchstens 12.
  snapshots: [],
  workspaces: [],
  activeWorkspaceId: null,
  stats: { blocked: 0 },
  window: { width: 1280, height: 840, x: null, y: null, maximized: false }
}

/** Einstellungen ohne interne Daten (Listentexte, Entscheidungen, Tresor). */
function publicSettings(settings) {
  return {
    theme: settings.theme,
    accent: settings.accent,
    searchEngine: settings.searchEngine,
    customEngine: settings.customEngine,
    shields: settings.shields,
    sendDnt: settings.sendDnt !== false,
    httpsFirst: settings.httpsFirst,
    stripTracking: settings.stripTracking,
    suspendTabs: settings.suspendTabs,
    suspendAfterMinutes: settings.suspendAfterMinutes,
    panicCleanup: settings.panicCleanup !== false,
    panicCalmScreen: settings.panicCalmScreen === true,
    adultLockEnabled: settings.adultLockEnabled !== false,
    adultLockHasPin: AdultLock.hasPin(settings.adultLockPin),
    bookmarkBar: settings.bookmarkBar,
    sidebar: settings.sidebar,
    restoreSession: settings.restoreSession,
    autoSnapshotOnQuit: settings.autoSnapshotOnQuit === true,
    spellcheck: settings.spellcheck,
    tabPreviews: settings.tabPreviews !== false,
    reader: settings.reader,
    ambient: settings.ambient,
    clipboardHistory: settings.clipboardHistory !== false,
    clipboardBlocklist: settings.clipboardBlocklist || [],
    downloadsFolder: settings.downloadsFolder,
    panelUrl: settings.panelUrl,
    lists: (settings.customLists || []).map((list) => ({
      id: list.id,
      name: list.name,
      url: list.url,
      enabled: list.enabled,
      updatedAt: list.updatedAt,
      rules: list.rules || 0
    })),
    disabledSites: settings.disabledSites || [],
    extensions: (settings.extensions || []).map((ext) => ({ id: ext.id, name: ext.name, path: ext.path, version: ext.version }))
  }
}

module.exports = { DEFAULT_SETTINGS, DEFAULT_DATA, clone, publicSettings }
