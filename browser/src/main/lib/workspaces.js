'use strict'

/**
 * Arbeitsbereiche: benannte Sätze aus Tabs und Gruppen.
 *
 * Reine Regeln ohne Electron – der Shell-Code speichert und lädt nur. Ein
 * Arbeitsbereich ist die Einheit, die Nova beim Start wiederherstellt.
 */

const MAX_WORKSPACES = 20
const NAME_MAX = 40

function cleanName(name, fallback = 'Arbeitsbereich') {
  const cleaned = String(name || '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, NAME_MAX)
  return cleaned || fallback
}

function uniqueName(list, wanted, ignoreId = null) {
  const base = cleanName(wanted)
  const taken = new Set(
    (Array.isArray(list) ? list : [])
      .filter((entry) => entry && entry.id !== ignoreId)
      .map((entry) => String(entry.name || '').toLowerCase())
  )
  if (!taken.has(base.toLowerCase())) return base
  let index = 2
  while (taken.has(`${base} ${index}`.toLowerCase())) index += 1
  return `${base} ${index}`
}

function nextName(list) {
  return uniqueName(list, `Arbeitsbereich ${(Array.isArray(list) ? list.length : 0) + 1}`)
}

/** Gespeicherte Arbeitsbereiche prüfen und begrenzen. */
function sanitizeWorkspaces(raw) {
  const list = []
  const ids = new Set()
  for (const entry of Array.isArray(raw) ? raw : []) {
    if (!entry || typeof entry !== 'object') continue
    let id = String(entry.id || '').trim()
    if (!id || ids.has(id)) id = `ws-${list.length + 1}-${Date.now().toString(36)}`
    ids.add(id)
    const session = entry.session && typeof entry.session === 'object' ? entry.session : null
    list.push({
      id,
      name: cleanName(entry.name, `Arbeitsbereich ${list.length + 1}`),
      session,
      updatedAt: Number(entry.updatedAt) || 0
    })
    if (list.length >= MAX_WORKSPACES) break
  }
  return list
}

function makeId() {
  return `ws-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
}

function createWorkspace(list, name = '') {
  const workspaces = Array.isArray(list) ? list : []
  if (workspaces.length >= MAX_WORKSPACES) return null
  return {
    id: makeId(),
    name: uniqueName(workspaces, name || nextName(workspaces)),
    session: null,
    updatedAt: Date.now()
  }
}

function hasTabs(workspace) {
  return Array.isArray(workspace?.session?.tabs) && workspace.session.tabs.length > 0
}

/**
 * Frischer Bereich für »Sitzung nicht wiederherstellen«: Ein leerer »Neu« wird
 * wiederverwendet, damit nicht bei jedem Start ein weiterer Eintrag entsteht.
 */
function ensureScratchWorkspace(list, name = 'Neu') {
  const workspaces = Array.isArray(list) ? list : []
  const existing = workspaces.find((entry) => entry && entry.name === name && !hasTabs(entry))
  if (existing) return existing
  const workspace = createWorkspace(workspaces, name)
  if (workspace) workspaces.push(workspace)
  return workspace
}

function renameWorkspace(list, id, name) {
  const workspace = (Array.isArray(list) ? list : []).find((entry) => entry.id === id)
  if (!workspace) return null
  workspace.name = uniqueName(list, name, id)
  workspace.updatedAt = Date.now()
  return workspace
}

/**
 * Löschen: Der letzte Arbeitsbereich bleibt. Zurück kommt der Bereich, der
 * danach aktiv sein soll.
 */
function deleteWorkspace(list, id) {
  const workspaces = Array.isArray(list) ? list : []
  if (workspaces.length <= 1) return null
  const index = workspaces.findIndex((entry) => entry.id === id)
  if (index === -1) return null
  workspaces.splice(index, 1)
  return workspaces[Math.min(index, workspaces.length - 1)]
}

module.exports = {
  MAX_WORKSPACES,
  NAME_MAX,
  cleanName,
  uniqueName,
  nextName,
  sanitizeWorkspaces,
  createWorkspace,
  ensureScratchWorkspace,
  renameWorkspace,
  deleteWorkspace
}
