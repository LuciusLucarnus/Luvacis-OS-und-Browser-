'use strict'

/**
 * Quick Capture: eine kleine, lokale Sammlung.
 *
 * Kein Netz, kein Konto, keine externe Bibliothek. Die Funktionen sind rein,
 * damit Speichern, Suchen und Export ohne Electron geprüft werden können.
 */

const KINDS = new Set(['note', 'link', 'selection'])
const MAX_CAPTURES = 500
const MAX_TEXT = 20_000
const MAX_TITLE = 300
const MAX_URL = 4_000

function clean(value, max) {
  return String(value == null ? '' : value).trim().slice(0, max)
}

function makeId(now = Date.now()) {
  return `cap-${now.toString(36)}-${Math.random().toString(36).slice(2, 7)}`
}

function sanitizeCapture(input, now = Date.now()) {
  if (!input || typeof input !== 'object') return null
  const kind = KINDS.has(input.kind) ? input.kind : 'note'
  const text = clean(input.text, MAX_TEXT)
  const title = clean(input.title, MAX_TITLE)
  const url = clean(input.url, MAX_URL)
  if (kind === 'link' && !/^https?:\/\//i.test(url)) return null
  if (!text && !url) return null
  return {
    id: clean(input.id, 80) || makeId(now),
    kind,
    text: text || title || url,
    title,
    url,
    createdAt: Number.isFinite(Number(input.createdAt)) ? Number(input.createdAt) : now
  }
}

function sanitizeCaptures(list, now = Date.now()) {
  if (!Array.isArray(list)) return []
  const seen = new Set()
  const out = []
  for (const entry of list) {
    const cleanEntry = sanitizeCapture(entry, now)
    if (!cleanEntry || seen.has(cleanEntry.id)) continue
    seen.add(cleanEntry.id)
    out.push(cleanEntry)
    if (out.length >= MAX_CAPTURES) break
  }
  return out.sort((a, b) => b.createdAt - a.createdAt)
}

/** Legt einen Eintrag an und gibt die neue Liste zurück (neueste zuerst). */
function addCapture(list, input, now = Date.now()) {
  const capture = sanitizeCapture(input, now)
  if (!capture) return { ok: false, list: sanitizeCaptures(list, now), capture: null }
  const next = sanitizeCaptures([capture, ...(Array.isArray(list) ? list : [])], now)
  return { ok: true, list: next, capture: next.find((entry) => entry.id === capture.id) || next[0] }
}

function searchCaptures(list, query, now = Date.now()) {
  const needle = String(query || '').trim().toLowerCase()
  const entries = sanitizeCaptures(list, now)
  if (!needle) return entries
  return entries.filter((entry) =>
    [entry.text, entry.title, entry.url, entry.kind].some((value) => String(value || '').toLowerCase().includes(needle))
  )
}

function removeCapture(list, id, now = Date.now()) {
  return sanitizeCaptures(list, now).filter((entry) => entry.id !== String(id || ''))
}

function formatDate(timestamp) {
  try {
    return new Date(timestamp).toLocaleString('de-DE', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  } catch {
    return ''
  }
}

const KIND_LABELS = { note: 'Notiz', link: 'Link', selection: 'Auswahl' }

/** Markdown für den Export – lesbar ohne Nova, ohne fremde Dienste. */
function capturesToMarkdown(list, now = Date.now()) {
  const entries = sanitizeCaptures(list, now)
  const lines = ['# Lucavis Quick Capture', '', `Export: ${formatDate(now)}`, '']
  if (!entries.length) {
    lines.push('_Keine Einträge._', '')
    return lines.join('\n')
  }
  for (const entry of entries) {
    lines.push(`## ${formatDate(entry.createdAt)} · ${KIND_LABELS[entry.kind] || 'Notiz'}`)
    if (entry.title && entry.title !== entry.text) lines.push('', entry.title)
    lines.push('', entry.text)
    if (entry.url) lines.push('', `<${entry.url}>`)
    lines.push('')
  }
  return lines.join('\n')
}

module.exports = {
  KINDS,
  MAX_CAPTURES,
  KIND_LABELS,
  sanitizeCapture,
  sanitizeCaptures,
  addCapture,
  searchCaptures,
  removeCapture,
  capturesToMarkdown
}
