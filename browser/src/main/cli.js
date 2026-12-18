'use strict'

/**
 * Einstiegspunkt der App.
 *
 * `nova --version` antwortet ohne Fenster, ohne Sitzung und ohne Profil. Alle
 * anderen Starts gehen unverändert an main.js.
 */

const { app } = require('electron')
const { isVersionRequest, versionLine } = require('./lib/version')

if (isVersionRequest(process.argv)) {
  process.stdout.write(`${versionLine(app.getVersion())}\n`)
  app.exit(0)
} else {
  require('./main')
}
