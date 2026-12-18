'use strict'

/**
 * Vorschläge für die Adresszeile: offene Tabs, Lesezeichen, Verlauf,
 * dazu die direkte Navigation bzw. die Suche.
 */

const { normalizeInput, prettyUrl, engineById, hostOf } = require('./url')

function scoreText(text, query) {
  if (!text) return 0
  const haystack = String(text).toLowerCase()
  const needle = query.toLowerCase()
  if (!needle) return 0
  if (haystack === needle) return 120
  if (haystack.startsWith(needle)) return 100
  if (haystack.includes(' ' + needle)) return 70
  if (haystack.includes(needle)) return 40
  return 0
}

function scoreEntry(entry, query) {
  const titleScore = scoreText(entry.title, query)
  const urlScore = scoreText(entry.url, query)
  const hostScore = scoreText(hostOf(entry.url), query)
  return Math.max(titleScore, urlScore, hostScore && hostScore - 10)
}

function dedupeKey(url) {
  return String(url || '').toLowerCase().replace(/#.*$/, '').replace(/\/$/, '')
}

const KIND_WEIGHT = { tab: 60, bookmark: 30, history: 10 }

/**
 * @param {{
 *   query: string,
 *   engineId?: string,
 *   customEngine?: {template:string,label?:string}|null,
 *   tabs?: Array<{id:number,title:string,url:string}>,
 *   bookmarks?: Array<{id:string,title:string,url:string}>,
 *   history?: Array<{title:string,url:string,visitedAt:number}>,
 *   limit?: number
 * }} input
 */
function suggest({
  query,
  engineId = 'duckduckgo',
  customEngine = null,
  tabs = [],
  bookmarks = [],
  history = [],
  limit = 9
}) {
  const q = String(query ?? '').trim()
  if (!q) return []

  const engine = engineById(engineId, customEngine)
  const items = []
  const seen = new Set()

  const add = (item) => {
    const key = dedupeKey(item.url)
    if (key && seen.has(key)) return
    if (key) seen.add(key)
    items.push(item)
  }

  const target = normalizeInput(q, engineId, customEngine)
  if (target) {
    if (target.kind === 'url') {
      add({
        kind: 'nav',
        title: prettyUrl(target.url),
        subtitle: target.url,
        url: target.url,
        hint: 'Öffnen'
      })
    } else {
      add({
        kind: 'search',
        title: q,
        // Bei eigener Suchmaschine wäre „Mit Eigene Suchmaschine suchen“ falsch.
        subtitle: engine.id === 'custom' ? 'Suchen' : `Mit ${engine.label} suchen`,
        url: target.url,
        hint: 'Suchen'
      })
    }
  }

  const scored = []
  for (const tab of tabs) {
    const score = scoreEntry(tab, q)
    if (score > 0) scored.push({ score: score + KIND_WEIGHT.tab, item: { kind: 'tab', id: tab.id, title: tab.title || 'Neuer Tab', subtitle: tab.url, url: tab.url, hint: 'Tab' } })
  }
  for (const bookmark of bookmarks) {
    const score = scoreEntry(bookmark, q)
    if (score > 0) scored.push({ score: score + KIND_WEIGHT.bookmark, item: { kind: 'bookmark', id: bookmark.id, title: bookmark.title, subtitle: bookmark.url, url: bookmark.url, hint: 'Lesezeichen' } })
  }
  for (const entry of history) {
    const score = scoreEntry(entry, q)
    if (score > 0) scored.push({ score: score + KIND_WEIGHT.history, item: { kind: 'history', title: entry.title || prettyUrl(entry.url), subtitle: entry.url, url: entry.url, hint: 'Verlauf' } })
  }

  scored.sort((a, b) => b.score - a.score)
  for (const entry of scored) add(entry.item)

  return items.slice(0, Math.max(1, limit))
}

module.exports = { suggest, scoreText, scoreEntry }
