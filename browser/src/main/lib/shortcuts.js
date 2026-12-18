'use strict'

/**
 * Tastenkürzel: Electron-Input-Objekte werden auf Kommandos abgebildet.
 *
 * Wird sowohl für die Browser-Oberfläche als auch für jede Seite verwendet
 * (before-input-event), damit Kürzel auch wirken, während eine Website den
 * Fokus hat.
 */

const DEFAULT_BINDINGS = {
  'ctrl+t': 'tab.new',
  'ctrl+w': 'tab.close',
  'ctrl+shift+t': 'tab.reopen',
  'ctrl+tab': 'tab.next',
  'ctrl+shift+tab': 'tab.prev',
  'ctrl+1': 'tab.select1',
  'ctrl+2': 'tab.select2',
  'ctrl+3': 'tab.select3',
  'ctrl+4': 'tab.select4',
  'ctrl+5': 'tab.select5',
  'ctrl+6': 'tab.select6',
  'ctrl+7': 'tab.select7',
  'ctrl+8': 'tab.select8',
  'ctrl+9': 'tab.last',
  'ctrl+l': 'omnibox.focus',
  'alt+d': 'omnibox.focus',
  'f6': 'omnibox.focus',
  'ctrl+k': 'palette.open',
  'ctrl+shift+k': 'palette.open',
  'alt+e': 'eve.toggle',
  'ctrl+shift+p': 'palette.open',
  'ctrl+shift+a': 'palette.open',
  'ctrl+alt+m': 'ambient.open',
  'ctrl+shift+c': 'capture.open',
  'ctrl+d': 'bookmark.add',
  'ctrl+shift+o': 'bookmarks.open',
  'ctrl+shift+b': 'bookmarkbar.toggle',
  'ctrl+h': 'history.open',
  'ctrl+j': 'downloads.open',
  'ctrl+,': 'settings.open',
  'ctrl+r': 'page.reload',
  'f5': 'page.reload',
  'ctrl+shift+r': 'page.hardReload',
  'ctrl+n': 'window.new',
  'ctrl+shift+n': 'window.private',
  'f11': 'window.fullscreen',
  'ctrl+shift+i': 'page.devtools',
  'f12': 'page.devtools',
  'ctrl+f': 'find.open',
  'ctrl+g': 'find.next',
  'ctrl+shift+g': 'find.prev',
  'ctrl+=': 'zoom.in',
  'ctrl++': 'zoom.in',
  'ctrl+shift+=': 'zoom.in',
  'ctrl+-': 'zoom.out',
  'ctrl+0': 'zoom.reset',
  'ctrl+shift+m': 'tab.mute',
  'alt+arrowleft': 'nav.back',
  'alt+arrowright': 'nav.forward',
  'ctrl+shift+e': 'sidebar.toggle',
  'ctrl+shift+s': 'split.toggle',
  'f9': 'reader.toggle',
  'ctrl+alt+p': 'tab.preview',
  'ctrl+alt+a': 'page.app',
  'ctrl+alt+s': 'page.screenshot',
  'ctrl+u': 'page.viewSource',
  'ctrl+p': 'page.print',
  'ctrl+s': 'page.save',
  'ctrl+o': 'page.openFile',
  'ctrl+shift+delete': 'data.clear',
  // Ein Tastendruck: alle Tabs und Fenster schließen, Startseite zeigen.
  'alt+shift+x': 'panic.run',
  'ctrl+shift+grave': 'page.devtools'
}

const KEY_ALIASES = {
  plus: '+',
  '=': '=',
  escape: 'escape',
  arrowleft: 'arrowleft',
  arrowright: 'arrowright',
  arrowup: 'arrowup',
  arrowdown: 'arrowdown',
  ' ': 'space'
}

/** Baut aus einem Electron-Input eine normalisierte Kombination wie "ctrl+shift+t". */
function normalizeAccel(input) {
  if (!input) return ''
  const parts = []
  // Auf macOS ist Cmd der Befehlsschlüssel – dieselben Bindings gelten dort.
  if (input.control || (input.meta && process.platform === 'darwin')) parts.push('ctrl')
  if (input.alt) parts.push('alt')
  if (input.shift) parts.push('shift')
  let key = String(input.key || '').toLowerCase()
  if (key === ' ') key = 'space'
  if (key === '+' || key === 'add') key = '+'
  if (KEY_ALIASES[key]) key = KEY_ALIASES[key]
  parts.push(key)
  return parts.join('+')
}

function commandFor(input, bindings = DEFAULT_BINDINGS) {
  if (!input) return null
  if (input.type && input.type !== 'keyDown') return null
  const accel = normalizeAccel(input)
  if (!accel) return null
  if (bindings[accel]) return bindings[accel]
  // Ctrl+Plus kommt je nach Tastatur als "ctrl+=" oder "ctrl+shift+=" an.
  if (accel === 'ctrl+shift+=' ) return bindings['ctrl+='] || null
  return null
}

module.exports = { DEFAULT_BINDINGS, normalizeAccel, commandFor }
