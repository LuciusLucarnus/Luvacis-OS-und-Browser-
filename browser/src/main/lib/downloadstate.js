'use strict'

/**
 * Download-Zustände.
 *
 * Nach einem Neustart läuft kein Download weiter – was beim Beenden noch lief,
 * wird ehrlich als unterbrochen geführt und darf erneut versucht werden.
 * Hier liegen die Regeln dafür, damit Oberfläche und Hauptprozess dieselbe
 * Sprache sprechen.
 */

const MAX_RECORDS = 300
const ACTIVE_STATES = new Set(['progress', 'paused'])
const RETRY_STATES = new Set(['failed', 'cancelled', 'interrupted'])

function percentOf(record) {
  const total = Number(record?.total) || 0
  const received = Number(record?.received) || 0
  if (!total) return record?.state === 'completed' ? 100 : 0
  return Math.max(0, Math.min(100, Math.round((received / total) * 100)))
}

/**
 * Bringt gespeicherte Einträge in Form. Laufende Downloads eines alten
 * Prozesses können nicht weiterlaufen und werden als unterbrochen geführt.
 */
function normalizeRecords(records, { max = MAX_RECORDS } = {}) {
  if (!Array.isArray(records)) return []
  const out = []
  for (const record of records.slice(0, max)) {
    if (!record || typeof record !== 'object') continue
    if (record.private) continue
    const state = String(record.state || '')
    const normalized = {
      id: String(record.id || `dl-old-${out.length}`),
      url: String(record.url || ''),
      filename: String(record.filename || 'download'),
      path: String(record.path || ''),
      mime: String(record.mime || ''),
      total: Math.max(0, Number(record.total) || 0),
      received: Math.max(0, Number(record.received) || 0),
      state: ACTIVE_STATES.has(state) ? 'interrupted' : state || 'failed',
      paused: false,
      startedAt: Number(record.startedAt) || 0,
      doneAt: Number(record.doneAt) || (ACTIVE_STATES.has(state) ? Number(record.startedAt) || Date.now() : 0),
      rate: 0,
      site: String(record.site || '')
    }
    if (normalized.state === 'completed') normalized.received = normalized.total || normalized.received
    out.push(normalized)
  }
  return out
}

/** Erneut versuchen geht nur mit einer echten Adresse – Screenshots haben keine. */
function canRetry(record) {
  if (!record) return false
  if (!RETRY_STATES.has(record.state)) return false
  return /^https?:\/\//i.test(String(record.url || ''))
}

function stateLabel(state) {
  switch (state) {
    case 'progress':
      return 'läuft'
    case 'paused':
      return 'pausiert'
    case 'completed':
      return 'fertig'
    case 'cancelled':
      return 'abgebrochen'
    case 'interrupted':
      return 'unterbrochen'
    case 'failed':
      return 'fehlgeschlagen'
    default:
      return String(state || 'unbekannt')
  }
}

/**
 * Kurztext für den Werkzeugleisten-Knopf: wie viele laufen, wie weit der
 * vorderste ist. Ohne laufende Downloads zählt der letzte fertige Eintrag.
 */
function toolbarHint(records) {
  const list = Array.isArray(records) ? records : []
  const active = list.filter((record) => ACTIVE_STATES.has(record.state))
  if (active.length) {
    const first = active[0]
    const percent = percentOf(first)
    return {
      active: active.length,
      percent,
      text:
        active.length === 1
          ? `${first.filename} · ${percent} %`
          : `${active.length} Downloads laufen · ${percent} % (${first.filename})`
    }
  }
  const last = list.find((record) => record.state === 'completed')
  if (last) return { active: 0, percent: 100, text: `${last.filename} · fertig` }
  const broken = list.find((record) => RETRY_STATES.has(record.state))
  if (broken) return { active: 0, percent: percentOf(broken), text: `${broken.filename} · ${stateLabel(broken.state)}` }
  return { active: 0, percent: 0, text: 'Keine Downloads' }
}

function sanitizeRate(bytesPerSecond) {
  const value = Number(bytesPerSecond)
  if (!Number.isFinite(value) || value <= 0) return 0
  return Math.round(value)
}

module.exports = {
  MAX_RECORDS,
  ACTIVE_STATES,
  RETRY_STATES,
  percentOf,
  normalizeRecords,
  canRetry,
  stateLabel,
  toolbarHint,
  sanitizeRate
}
