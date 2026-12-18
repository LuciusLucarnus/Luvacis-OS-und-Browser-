'use strict'

const { commandFor } = require('./lib/shortcuts')

/**
 * Kürzel greifen auch dann, wenn eine Website den Fokus hat – deshalb hängt
 * sich der Verteiler an die Oberfläche und an jeden Tab.
 */
class Shortcuts {
  constructor(app) {
    this.app = app
  }

  handleEvent(shellWindow, event, input) {
    // Eingaben in Formularen der Oberfläche (Adresszeile, Suche) nicht stören.
    const command = commandFor(input)
    if (!command) return
    try {
      event.preventDefault()
    } catch {
      /* egal */
    }
    this.app.runCommand(command, { shell: shellWindow })
  }
}

module.exports = { Shortcuts }
