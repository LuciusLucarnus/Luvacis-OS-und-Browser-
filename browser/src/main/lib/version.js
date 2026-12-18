'use strict'

/**
 * Kommandozeilen-Version.
 *
 * `nova --version` soll ohne Fenster und ohne Startseite die Version ausgeben.
 * Das Argument kann hinter dem Electron-Startpfad stehen (`electron . --version`)
 * oder direkt hinter der installierten Binary (`nova --version`).
 */

function isVersionRequest(argv) {
  const args = Array.isArray(argv) ? argv.slice(1) : []
  return args.includes('--version') || args.includes('-v')
}

function versionLine(version) {
  return `Lucavis Browser ${version}`
}

module.exports = { isVersionRequest, versionLine }
