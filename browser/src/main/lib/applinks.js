'use strict'

/**
 * Seiten als App – reine Helfer.
 *
 * Eine „App“ ist eine gespeicherte Adresse mit eigenem Namen und Icon. Sie
 * öffnet sich in einem eigenen Fenster ohne Browserleiste. Zusätzlich kann
 * eine Verknüpfung im Startmenü (Windows) bzw. in der Anwendungsliste (Linux)
 * angelegt werden; gestartet wird sie über `--nova-app=<id>`.
 */

const path = require('node:path')

const APP_ARG = '--nova-app='
const MAX_APPS = 40
const MAX_NAME = 60

function appIdFromArgv(argv) {
  for (const value of Array.isArray(argv) ? argv : []) {
    if (typeof value !== 'string') continue
    if (!value.startsWith(APP_ARG)) continue
    const id = value.slice(APP_ARG.length).trim()
    if (id) return id
  }
  return ''
}

function safeName(value) {
  return (
    String(value || 'App')
      .replace(/[\\/:*?"<>|]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim()
      .slice(0, MAX_NAME) || 'App'
  )
}

/** Nur http(s), eindeutige Ids, begrenzte Zahl – fremde Daten bleiben draußen. */
function sanitizeApps(list, { max = MAX_APPS } = {}) {
  if (!Array.isArray(list)) return []
  const out = []
  const seen = new Set()
  for (const entry of list) {
    if (!entry || typeof entry !== 'object') continue
    const id = String(entry.id || '')
    if (!/^app-[a-z0-9-]{1,40}$/i.test(id) || seen.has(id)) continue
    if (!/^https?:\/\/[^\s]+$/i.test(String(entry.url || ''))) continue
    seen.add(id)
    out.push({
      id,
      name: safeName(entry.name),
      url: String(entry.url),
      icon: /^https?:\/\//i.test(String(entry.icon || '')) ? String(entry.icon) : '',
      createdAt: Number(entry.createdAt) || 0
    })
    if (out.length >= max) break
  }
  return out
}

function newAppId(existing = []) {
  const ids = new Set((Array.isArray(existing) ? existing : []).map((entry) => entry?.id))
  for (let index = 0; index < 200; index += 1) {
    const id = `app-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
    if (!ids.has(id)) return id
  }
  return `app-${Date.now().toString(36)}`
}

function appFromTab(tab, { name = '', existing = [] } = {}) {
  if (!tab || tab.internal) return null
  if (!/^https?:\/\//i.test(String(tab.url || ''))) return null
  const id = newAppId(existing)
  const title = String(name || tab.title || '').trim()
  return {
    id,
    name: safeName(title || tab.url.replace(/^https?:\/\//i, '')),
    url: String(tab.url),
    icon: /^https?:\/\//i.test(String(tab.favicon || '')) ? String(tab.favicon) : '',
    createdAt: Date.now()
  }
}

function quoteExec(value) {
  const text = String(value || '')
  if (!/[\s"']/.test(text)) return text
  return `"${text.replace(/(["\\$`])/g, '\\$1')}"`
}

/**
 * Wo die Verknüpfung liegt und was drinsteht. Reine Beschreibung – geschrieben
 * wird sie im Apps-Modul, damit dieser Teil ohne Electron testbar bleibt.
 */
function shortcutSpec({ platform = process.platform, registration, home = '', appData = '', app, iconPath = '' }) {
  if (!app || !registration || !registration.path) return { kind: 'unsupported' }
  const args = [...(registration.args || []), `${APP_ARG}${app.id}`]
  const name = safeName(app.name)
  if (platform === 'linux') {
    const dir = path.posix.join(String(home || '.').replace(/\\/g, '/'), '.local', 'share', 'applications')
    const exec = `${quoteExec(registration.path)} ${args.map(quoteExec).join(' ')}`
    const contents = [
      '[Desktop Entry]',
      'Type=Application',
      'Version=1.0',
      `Name=${name}`,
      ...(iconPath ? [`Icon=${String(iconPath).replace(/\n/g, ' ')}`] : []),
      `Comment=${app.url}`,
      `Exec=${exec}`,
      'Terminal=false',
      'Categories=Network;WebBrowser;',
      'StartupNotify=true',
      `X-Nova-App=${app.id}`,
      ''
    ].join('\n')
    return {       kind: 'desktop', path: path.posix.join(dir, `nova-app-${app.id}.desktop`), contents }
  }
  if (platform === 'win32') {
    // Windows-Pfade auch dann mit Backslashes, wenn der Test unter Linux läuft.
    const dir = path.win32.join(String(appData || '.'), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Lucavis Apps')
    return {
      kind: 'lnk',
      path: path.win32.join(dir, `${name}.lnk`),
      target: registration.path,
      args: args.join(' '),
      description: `${name} – ${app.url}`
    }
  }
  return { kind: 'unsupported' }
}

/** Einträge für die Sprungliste (Windows) – gleiche Argumente wie die Verknüpfung. */
function jumpListEntries(apps, registration, { max = 12 } = {}) {
  if (!registration || !registration.path) return []
  return (Array.isArray(apps) ? apps : [])
    .slice(0, max)
    .map((app) => ({
      type: 'task',
      title: safeName(app.name),
      program: registration.path,
      args: [...(registration.args || []), `${APP_ARG}${app.id}`].join(' '),
      description: app.url,
      iconPath: registration.path,
      iconIndex: 0
    }))
}

module.exports = {
  APP_ARG,
  MAX_APPS,
  appIdFromArgv,
  safeName,
  sanitizeApps,
  newAppId,
  appFromTab,
  shortcutSpec,
  jumpListEntries
}
