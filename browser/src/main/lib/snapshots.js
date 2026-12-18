'use strict'

/**
 * Eingefrorene Arbeitsbereiche (Snapshots).
 *
 * Reine Regeln ohne Electron: prüfen, begrenzen, auswählen und für das
 * Wiederherstellen vorbereiten. Der Hauptprozess speichert nur und öffnet das
 * Fenster; die Oberfläche entscheidet, welche Tabs mitkommen.
 */

const MAX_SNAPSHOTS = 12
const NAME_MAX = 60
const MAX_TABS = 200
const MAX_GROUPS = 40
const NOTES_MAX = 500_000

function cleanName(name, fallback = 'Snapshot') {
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

function defaultName(list) {
  return uniqueName(list, `Snapshot ${(Array.isArray(list) ? list.length : 0) + 1}`)
}

function makeId() {
  return `snap-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`
}

function cleanText(value, max) {
  return String(value == null ? '' : value)
    .replace(/\u0000/g, '')
    .slice(0, max)
}

function cleanWindow(raw) {
  if (!raw || typeof raw !== 'object') return null
  const width = Math.round(Number(raw.width))
  const height = Math.round(Number(raw.height))
  if (!Number.isFinite(width) || !Number.isFinite(height) || width < 300 || height < 200) return null
  const window = {
    width: Math.min(10_000, Math.max(300, width)),
    height: Math.min(10_000, Math.max(200, height)),
    x: Number.isFinite(Number(raw.x)) ? Math.round(Number(raw.x)) : null,
    y: Number.isFinite(Number(raw.y)) ? Math.round(Number(raw.y)) : null,
    maximized: !!raw.maximized
  }
  return window
}

function cleanGroups(raw) {
  const groups = []
  const ids = new Set()
  for (const entry of Array.isArray(raw) ? raw : []) {
    if (!entry || typeof entry !== 'object') continue
    const id = Number(entry.id)
    if (!Number.isInteger(id) || ids.has(id)) continue
    ids.add(id)
    groups.push({
      id,
      name: cleanText(entry.name, 40) || `Gruppe ${id}`,
      color: /^#[0-9a-f]{6}$/i.test(entry.color || '') ? entry.color : '#3b82f6',
      collapsed: !!entry.collapsed
    })
    if (groups.length >= MAX_GROUPS) break
  }
  return groups
}

function cleanTabs(raw, groups, includeReader) {
  const groupIds = new Set(groups.map((group) => group.id))
  const tabs = []
  for (const entry of Array.isArray(raw) ? raw : []) {
    if (!entry || typeof entry !== 'object') continue
    const url = cleanText(entry.url, 20_000).trim()
    if (!url) continue
    const groupId = Number(entry.groupId)
    const tab = {
      url,
      title: cleanText(entry.title, 500) || url,
      pinned: !!entry.pinned,
      groupId: groupIds.has(groupId) ? groupId : null,
      suspended: !!entry.suspended,
      muted: !!entry.muted,
      scrollX: Math.max(0, Number(entry.scrollX) || 0),
      scrollY: Math.max(0, Number(entry.scrollY) || 0),
      reader: !!entry.reader,
      readerScroll: includeReader ? Math.max(0, Number(entry.readerScroll) || 0) : 0
    }
    if (!includeReader) tab.reader = false
    tabs.push(tab)
    if (tabs.length >= MAX_TABS) break
  }
  return tabs
}

function cleanIndex(value, length, fallback = 0) {
  const number = Number(value)
  if (!Number.isInteger(number) || number < 0 || number >= length) return fallback
  return number
}

/** Optionaler Index: null/undefined bleiben null, 0 ist ein gültiger Wert. */
function cleanOptionalIndex(value, length) {
  if (value === null || value === undefined || value === '') return null
  return cleanIndex(value, length, null)
}

/** Gespeicherte Snapshots prüfen, neueste zuerst, höchstens MAX_SNAPSHOTS. */
function sanitizeSnapshots(raw) {
  const list = []
  const ids = new Set()
  for (const entry of Array.isArray(raw) ? raw : []) {
    if (!entry || typeof entry !== 'object') continue
    let id = String(entry.id || '').trim()
    if (!id || ids.has(id)) id = makeId()
    ids.add(id)
    const includeReader = entry.includeReader !== false
    const groups = cleanGroups(entry.session?.groups)
    const tabs = cleanTabs(entry.session?.tabs, groups, includeReader)
    if (!tabs.length) continue
    const activeIndex = cleanIndex(entry.session?.activeIndex, tabs.length)
    const splitIndex = cleanOptionalIndex(entry.session?.splitIndex, tabs.length)
    const createdAt = Number(entry.createdAt) || Date.now()
    list.push({
      id,
      name: cleanName(entry.name, 'Snapshot'),
      source: entry.source === 'auto' ? 'auto' : 'manual',
      createdAt,
      updatedAt: Number(entry.updatedAt) || createdAt,
      includeNotes: entry.includeNotes === true || typeof entry.notes === 'string',
      notes: entry.includeNotes === true || typeof entry.notes === 'string' ? cleanText(entry.notes, NOTES_MAX) : null,
      includeReader,
      window: cleanWindow(entry.window),
      session: {
        tabs,
        groups,
        activeIndex,
        splitIndex: splitIndex === null || splitIndex === activeIndex ? null : splitIndex,
        splitRatio: Math.min(0.75, Math.max(0.25, Number(entry.session?.splitRatio) || 0.5)),
        activePane: entry.session?.activePane === 'split' ? 'split' : 'main',
        savedAt: Number(entry.session?.savedAt) || createdAt
      }
    })
  }
  list.sort((a, b) => b.createdAt - a.createdAt)
  return list.slice(0, MAX_SNAPSHOTS)
}

/**
 * Einen Snapshot anlegen. `replaceId` ersetzt einen vorhandenen Eintrag – so
 * bleibt der automatische Beenden-Snapshot ein einzelner Eintrag und
 * verdrängt keine manuellen Snapshots.
 */
function createSnapshot(list, input = {}) {
  const snapshots = Array.isArray(list) ? list : []
  const sessionRaw = input.session && typeof input.session === 'object' ? input.session : {}
  const includeReader = input.includeReader !== false
  const groups = cleanGroups(sessionRaw.groups)
  const tabs = cleanTabs(sessionRaw.tabs, groups, includeReader)
  if (!tabs.length) return null
  const activeIndex = cleanIndex(sessionRaw.activeIndex, tabs.length)
  const splitCandidate = cleanOptionalIndex(sessionRaw.splitIndex, tabs.length)
  const splitIndex = splitCandidate === null || splitCandidate === activeIndex ? null : splitCandidate
  const includeNotes = input.includeNotes === true
  const now = Date.now()
  const snapshot = {
    id: makeId(),
    name: uniqueName(
      snapshots.filter((entry) => entry.id !== input.replaceId),
      input.name || defaultName(snapshots),
      input.replaceId
    ),
    source: input.source === 'auto' ? 'auto' : 'manual',
    createdAt: now,
    updatedAt: now,
    includeNotes,
    notes: includeNotes ? cleanText(input.notes, NOTES_MAX) : null,
    includeReader,
    window: cleanWindow(input.window),
    session: {
      tabs,
      groups,
      activeIndex,
      splitIndex,
      splitRatio: Math.min(0.75, Math.max(0.25, Number(sessionRaw.splitRatio) || 0.5)),
      activePane: sessionRaw.activePane === 'split' && splitIndex !== null ? 'split' : 'main',
      savedAt: now
    }
  }
  const kept = snapshots.filter((entry) => entry.id !== input.replaceId)
  const next = [snapshot, ...kept]
    .sort((a, b) => b.createdAt - a.createdAt)
    .slice(0, MAX_SNAPSHOTS)
  return { snapshot, list: next }
}

function renameSnapshot(list, id, name) {
  const snapshots = Array.isArray(list) ? list : []
  const snapshot = snapshots.find((entry) => entry.id === id)
  if (!snapshot) return null
  snapshot.name = uniqueName(snapshots, name, id)
  snapshot.updatedAt = Date.now()
  return snapshot
}

function removeSnapshot(list, id) {
  const snapshots = Array.isArray(list) ? list : []
  const index = snapshots.findIndex((entry) => entry.id === id)
  if (index < 0) return null
  const [removed] = snapshots.splice(index, 1)
  return removed
}

/**
 * Auswahl fürs Wiederherstellen: Reihenfolge, Gruppen und aktiver Tab bleiben,
 * nicht gewählte Tabs fallen samt ihrer unbenutzten Gruppe weg. Nicht aktive
 * Tabs werden schlafend angelegt – geladen wird erst beim Klick.
 */
function prepareSession(snapshot, selectedIndexes = null) {
  if (!snapshot || !snapshot.session || !Array.isArray(snapshot.session.tabs) || !snapshot.session.tabs.length) return null
  const all = snapshot.session.tabs
  let chosen
  if (Array.isArray(selectedIndexes)) {
    const wanted = new Set()
    for (const value of selectedIndexes) {
      const index = Number(value)
      if (Number.isInteger(index) && index >= 0 && index < all.length) wanted.add(index)
    }
    chosen = [...wanted].sort((a, b) => a - b)
  } else {
    chosen = all.map((_tab, index) => index)
  }
  if (!chosen.length) return null

  const remap = new Map(chosen.map((oldIndex, newIndex) => [oldIndex, newIndex]))
  const oldActive = Number.isInteger(snapshot.session.activeIndex) ? snapshot.session.activeIndex : 0
  const oldSplit = Number.isInteger(snapshot.session.splitIndex) ? snapshot.session.splitIndex : null
  const nextActive = remap.has(oldActive) ? remap.get(oldActive) : 0
  const nextSplit = oldSplit !== null && remap.has(oldSplit) ? remap.get(oldSplit) : null
  const groupIds = new Set()
  const tabs = chosen.map((oldIndex, newIndex) => {
    const tab = all[oldIndex]
    if (tab.groupId) groupIds.add(tab.groupId)
    return {
      ...tab,
      groupId: tab.groupId || null,
      // Nur die beiden sofort sichtbaren Tabs laden; der Rest wartet.
      suspended: newIndex !== nextActive && newIndex !== nextSplit
    }
  })
  const groups = (snapshot.session.groups || []).filter((group) => groupIds.has(group.id))
  return {
    tabs,
    groups,
    activeIndex: nextActive,
    splitIndex: nextSplit === nextActive ? null : nextSplit,
    splitRatio: Math.min(0.75, Math.max(0.25, Number(snapshot.session.splitRatio) || 0.5)),
    activePane: nextSplit !== null && snapshot.session.activePane === 'split' ? 'split' : 'main',
    savedAt: Date.now()
  }
}

/** Leichte Zusammenfassung für Zustand, Seitenleiste und Befehlspalette. */
function summarize(snapshot) {
  if (!snapshot) return null
  const tabs = Array.isArray(snapshot.session?.tabs) ? snapshot.session.tabs : []
  const groups = Array.isArray(snapshot.session?.groups) ? snapshot.session.groups : []
  return {
    id: snapshot.id,
    name: snapshot.name,
    source: snapshot.source || 'manual',
    createdAt: snapshot.createdAt,
    updatedAt: snapshot.updatedAt || snapshot.createdAt,
    tabCount: tabs.length,
    groupCount: groups.length,
    readerCount: tabs.filter((tab) => tab.reader).length,
    mutedCount: tabs.filter((tab) => tab.muted).length,
    includeNotes: !!snapshot.includeNotes,
    includeReader: snapshot.includeReader !== false,
    window: snapshot.window || null
  }
}

module.exports = {
  MAX_SNAPSHOTS,
  NAME_MAX,
  MAX_TABS,
  NOTES_MAX,
  cleanName,
  uniqueName,
  defaultName,
  sanitizeSnapshots,
  createSnapshot,
  renameSnapshot,
  removeSnapshot,
  prepareSession,
  summarize
}
