'use strict'

/**
 * Linkübergabe an Nova.
 *
 * Andere Programme starten den Browser mit einer Adresse als Argument oder
 * schicken sie an die laufende Instanz. Hier wird aus rohen Argumenten die
 * Liste der öffnbaren http/https-Adressen – ohne Schalter, Pfade oder Dubletten.
 */

function isHttpLink(value) {
  return /^https?:\/\/[^\s]+$/i.test(String(value || ''))
}

function linksFromArgv(argv) {
  const out = []
  const seen = new Set()
  for (const value of Array.isArray(argv) ? argv : []) {
    if (typeof value !== 'string') continue
    if (!isHttpLink(value)) continue
    if (seen.has(value)) continue
    seen.add(value)
    out.push(value)
  }
  return out
}

/**
 * Argumente für setAsDefaultProtocolClient: In der Entwicklung läuft Nova über
 * die Electron-Binary, die den Projektordner als erstes Argument braucht.
 * Gepackt genügt der Pfad zur Exe.
 */
function protocolRegistration({ packaged, execPath, appPath, portablePath = '' }) {
  // Die portable Exe entpackt sich in einen temporären Ordner. Für http/https
  // muss die bleibende Datei eingetragen werden, nicht die temporäre Nova.exe.
  if (packaged) return { path: portablePath || execPath, args: [] }
  return { path: execPath, args: [appPath] }
}

function defaultBrowserHint({ isDefault, registered = null, platform = process.platform }) {
  if (isDefault) return 'Lucavis Browser öffnet Links aus anderen Programmen.'
  if (registered === false) {
    return 'Das System hat die Registrierung nicht bestätigt. Unter Linux entscheidet die Desktop-Umgebung (xdg-settings), unter Windows die Systemeinstellung.'
  }
  if (registered === true) {
    return 'Lucavis Browser ist für http und https eingetragen; das System öffnet Links noch mit einem anderen Browser.'
  }
  if (platform === 'linux') {
    return 'Unter Linux setzt das System den Standardbrowser (xdg-settings). Der aktuelle Status steht oben.'
  }
  return 'Über „Als Standard festlegen“ trägt sich Lucavis Browser für http und https ein.'
}

/**
 * Status für die Einstellungen. Bekommt immer einen aufgelösten
 * Registrierungspfad – so prüft auch der reine Lesepfad die richtige Exe.
 */
function buildDefaultBrowserStatus({ registration, isDefaultProtocolClient, platform, packaged, registered = null }) {
  let isDefault = false
  try {
    isDefault = ['http', 'https'].every((protocol) =>
      isDefaultProtocolClient(protocol, registration.path, registration.args)
    )
  } catch {
    isDefault = false
  }
  return {
    isDefault,
    platform,
    packaged,
    registered,
    hint: defaultBrowserHint({ isDefault, registered, platform })
  }
}

module.exports = {
  isHttpLink,
  linksFromArgv,
  protocolRegistration,
  defaultBrowserHint,
  buildDefaultBrowserStatus
}
