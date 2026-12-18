'use strict'

/**
 * Der Weg einer Reader-Meldung aus der Seite in den Tab-Zustand.
 *
 * Hier lag in 1.9.2 der Fehler `store is not defined`: Der Handler griff auf
 * eine freie Variable statt auf `app.store` zu. Diese Funktion ist bewusst
 * ohne Electron, damit genau dieser Pfad getestet werden kann.
 */

const { rememberPrefs } = require('./readerprefs')

function applyReaderState(app, shell, sender, data) {
  if (!app || !shell || !sender || !shell.tabs) return false
  const tab = shell.tabs.tabs.find((entry) => entry.view && entry.view.webContents.id === sender.id)
  if (!tab) return false
  if (data?.scrollOnly) {
    shell.tabs.setReaderScroll(tab.id, data.scrollTop)
    return true
  }
  shell.tabs.setReaderState(tab.id, { open: !!data?.open, scrollTop: data?.scrollTop })
  // Schrift, Größe, Breite und Farbe je Website merken – auch bei Esc.
  // Private Fenster hinterlassen keine Wahl im gemeinsamen Profil.
  if (!shell.isPrivate && data?.prefs && typeof data.prefs === 'object') {
    rememberPrefs(app.store.data, tab.url, data.prefs)
    app.store.save()
  }
  return true
}

module.exports = { applyReaderState }
