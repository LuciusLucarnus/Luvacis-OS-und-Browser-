'use strict'

/**
 * Lesbarer Seitentext ohne Browser.
 *
 * Die Testseiten liegen unter test/fixtures/pages. Der Parser ist absichtlich
 * klein und verzeiht kaputtes HTML: Er baut einen Baum, entfernt Navigation,
 * Werbung und Kommentare und behält Überschriften, Listen, Zitate und Tabellen.
 * EVE bekommt daraus sauberen Text statt rohem HTML.
 */

const DROP_TAGS = new Set([
  'script',
  'style',
  'noscript',
  'template',
  'iframe',
  'svg',
  'canvas',
  'video',
  'audio',
  'object',
  'embed',
  'form',
  'button',
  'input',
  'select',
  'textarea',
  'nav',
  'aside',
  'footer',
  'header',
  'link',
  'meta'
])

const DROP_ROLES = new Set([
  'navigation',
  'banner',
  'complementary',
  'contentinfo',
  'search',
  'dialog',
  'alertdialog',
  'menu',
  'menubar'
])

const DROP_MARKER = /(?:^|[-_\s])(ad|ads|advert|sponsor|cookie|newsletter|share|social|related|recommend|paywall|comment|comments|sidebar|breadcrumb|menu|modal|popup|promo|banner)(?:[-_\s]|$)/i
const BLOCK_TAGS = new Set([
  'address',
  'article',
  'aside',
  'blockquote',
  'dd',
  'div',
  'dl',
  'dt',
  'fieldset',
  'figcaption',
  'figure',
  'footer',
  'form',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'header',
  'hr',
  'li',
  'main',
  'nav',
  'ol',
  'p',
  'pre',
  'section',
  'table',
  'ul'
])
const VOID_TAGS = new Set([
  'area',
  'base',
  'br',
  'col',
  'embed',
  'hr',
  'img',
  'input',
  'link',
  'meta',
  'param',
  'source',
  'track',
  'wbr'
])
const RAW_TAGS = new Set(['script', 'style', 'textarea', 'title'])

function decodeEntities(value) {
  return String(value == null ? '' : value)
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;|&apos;/gi, "'")
    .replace(/&#x([0-9a-f]+);/gi, (_, hex) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&#(\d+);/g, (_, number) => String.fromCodePoint(Number(number)))
}

function parseAttributes(raw) {
  const attrs = {}
  const source = String(raw || '')
  const pattern = /([a-zA-Z_:][-a-zA-Z0-9_:.]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g
  let match
  while ((match = pattern.exec(source))) {
    attrs[match[1].toLowerCase()] = decodeEntities(match[2] ?? match[3] ?? match[4] ?? '')
  }
  return attrs
}

function makeNode(tag, attrs = {}) {
  return { type: 'element', tag: String(tag || '').toLowerCase(), attrs, children: [] }
}

function appendText(parent, text) {
  if (!text) return
  const value = decodeEntities(text)
  if (!value) return
  const last = parent.children[parent.children.length - 1]
  if (last && last.type === 'text') last.text += value
  else parent.children.push({ type: 'text', text: value })
}

/** Kleiner, fehlertoleranter HTML-Parser für Testseiten und Live-Auszüge. */
function parseHtml(html) {
  const root = makeNode('#root')
  const stack = [root]
  const source = String(html == null ? '' : html)
  const tagPattern = /<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<![^>]*>|<\/\s*([a-zA-Z][\w:-]*)\s*>|<([a-zA-Z][\w:-]*)([^>]*)>/g
  let cursor = 0
  let match

  const appendToCurrent = (text) => {
    appendText(stack[stack.length - 1], text)
  }

  while ((match = tagPattern.exec(source))) {
    if (match.index > cursor) appendToCurrent(source.slice(cursor, match.index))
    cursor = tagPattern.lastIndex
    if (!match[1] && !match[2]) continue // Kommentar oder Deklaration
    const closing = !!match[1]
    const tag = String(match[1] || match[2]).toLowerCase()
    if (closing) {
      for (let index = stack.length - 1; index > 0; index -= 1) {
        if (stack[index].tag === tag) {
          stack.length = index
          break
        }
      }
      continue
    }

    const raw = match[3] || ''
    const attrs = parseAttributes(raw)
    if (RAW_TAGS.has(tag)) {
      const endPattern = new RegExp(`</\\s*${tag}\\s*>`, 'ig')
      endPattern.lastIndex = tagPattern.lastIndex
      const end = endPattern.exec(source)
      const content = source.slice(tagPattern.lastIndex, end ? end.index : source.length)
      if (tag === 'title') {
        const titleNode = makeNode('title', attrs)
        appendText(titleNode, content)
        stack[0].children.push(titleNode)
      }
      if (!end) {
        cursor = source.length
        break
      }
      tagPattern.lastIndex = endPattern.lastIndex
      cursor = endPattern.lastIndex
      continue
    }

    // Unvollständige p/li/tr-Zellen beenden, bevor ein neuer Block beginnt.
    if (tag === 'p' && stack[stack.length - 1].tag === 'p') stack.pop()
    if (tag === 'li') {
      while (stack[stack.length - 1].tag === 'li') stack.pop()
    }
    if (tag === 'tr') {
      while (['tr', 'td', 'th'].includes(stack[stack.length - 1].tag)) stack.pop()
    }
    if (tag === 'td' || tag === 'th') {
      while (['td', 'th'].includes(stack[stack.length - 1].tag)) stack.pop()
    }
    if (BLOCK_TAGS.has(tag) && tag !== 'p' && stack[stack.length - 1].tag === 'p') stack.pop()
    if (BLOCK_TAGS.has(tag) && /^h[1-6]$/.test(stack[stack.length - 1].tag) && tag !== stack[stack.length - 1].tag) {
      stack.pop()
    }
    if (BLOCK_TAGS.has(tag) && stack[stack.length - 1].tag === 'li' && tag !== 'li') stack.pop()

    const node = makeNode(tag, attrs)
    stack[stack.length - 1].children.push(node)
    if (!VOID_TAGS.has(tag) && !/\/\s*$/.test(raw)) stack.push(node)
  }
  if (cursor < source.length) appendToCurrent(source.slice(cursor))
  return root
}

function attrsOf(node) {
  return node && node.type === 'element' ? node.attrs || {} : {}
}

function isDropped(node) {
  if (!node || node.type !== 'element') return false
  const tag = node.tag
  if (DROP_TAGS.has(tag)) return true
  const attrs = attrsOf(node)
  if (attrs.hidden !== undefined || attrs['aria-hidden'] === 'true') return true
  if (DROP_ROLES.has(String(attrs.role || '').toLowerCase())) return true
  const marker = `${attrs.class || ''} ${attrs.id || ''}`
  return DROP_MARKER.test(marker)
}

function textOf(node, { skipDrop = true } = {}) {
  if (!node) return ''
  if (node.type === 'text') return node.text || ''
  if (skipDrop && isDropped(node)) return ''
  return (node.children || []).map((child) => textOf(child, { skipDrop })).join(' ')
}

function collect(node, predicate, out = []) {
  if (!node) return out
  if (node.type === 'element' && predicate(node)) out.push(node)
  for (const child of node.children || []) collect(child, predicate, out)
  return out
}

function first(node, tag) {
  const found = collect(node, (entry) => entry.tag === tag)
  return found[0] || null
}

function metaMap(doc) {
  const out = {}
  for (const node of collect(doc, (entry) => entry.tag === 'meta')) {
    const attrs = attrsOf(node)
    const key = String(attrs.name || attrs.property || attrs['http-equiv'] || '').toLowerCase()
    if (key && attrs.content) out[key] = attrs.content
  }
  return out
}

function jsonLd(html) {
  const out = []
  const pattern = /<script\b[^>]*type\s*=\s*["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi
  let match
  while ((match = pattern.exec(String(html || '')))) {
    try {
      const value = JSON.parse(match[1])
      if (Array.isArray(value)) out.push(...value)
      else if (value && Array.isArray(value['@graph'])) out.push(...value['@graph'])
      else if (value) out.push(value)
    } catch {
      /* kaputtes JSON-LD ist kein Seitenfehler */
    }
  }
  return out
}

function candidateScore(node) {
  if (!node || node.type !== 'element') return 0
  const attrs = attrsOf(node)
  const text = textOf(node)
  const length = text.replace(/\s+/g, ' ').trim().length
  if (length < 160) return 0
  const paragraphs = collect(node, (entry) => entry.tag === 'p').length
  const listItems = collect(node, (entry) => entry.tag === 'li').length
  const tables = collect(node, (entry) => entry.tag === 'table').length
  if (!paragraphs && !listItems && !tables) return 0
  const links = collect(node, (entry) => entry.tag === 'a')
  const linkLength = links.reduce((sum, link) => sum + textOf(link).length, 0)
  const linkDensity = Math.min(linkLength / Math.max(length, 1), 0.95)
  const tagBonus = node.tag === 'article' ? 260 : node.tag === 'main' ? 140 : attrs.role === 'main' ? 120 : 0
  const marker = `${attrs.class || ''} ${attrs.id || ''}`
  const classBonus = /article|content|post|entry|story|markdown|thread|product|forum/i.test(marker) ? 70 : 0
  return length * (1 - linkDensity) + paragraphs * 50 + listItems * 5 + tables * 80 + tagBonus + classBonus
}

function pickCandidate(doc) {
  const candidates = collect(doc, (entry) => {
    const attrs = attrsOf(entry)
    return (
      entry.tag === 'article' ||
      entry.tag === 'main' ||
      attrs.role === 'main' ||
      /article|content|post|entry|story|markdown|thread|product|forum/i.test(`${attrs.class || ''} ${attrs.id || ''}`)
    )
  })
  let best = null
  let bestScore = 0
  for (const candidate of candidates) {
    // Ein innerer Treffer ist kein zweiter Artikel.
    if (best && collect(best, (entry) => entry === candidate).length) continue
    const score = candidateScore(candidate)
    if (score > bestScore) {
      best = candidate
      bestScore = score
    }
  }
  return bestScore >= 180 ? best : first(doc, 'body') || doc
}

function normalizeInline(value) {
  return String(value || '')
    .replace(/\u00a0/g, ' ')
    .replace(/[ \t\f\v]+/g, ' ')
    .replace(/\s*\n\s*/g, ' ')
    .trim()
}

function inlineText(node) {
  if (!node) return ''
  if (node.type === 'text') return node.text || ''
  if (isDropped(node)) return ''
  if (node.tag === 'br') return '\n'
  return (node.children || []).map(inlineText).join('')
}

function inlineShallow(node) {
  if (!node || node.type !== 'element') return ''
  return (node.children || [])
    .filter((child) => child.type === 'text' || !['ul', 'ol', 'table', 'pre', 'blockquote'].includes(child.tag))
    .map(inlineText)
    .join('')
}

function tableRows(table) {
  const rows = collect(table, (entry) => entry.tag === 'tr')
  return rows
    .map((row) => {
      const cells = (row.children || []).filter((child) => child.type === 'element' && ['td', 'th'].includes(child.tag))
      return cells.map((cell) => normalizeInline(textOf(cell)))
    })
    .filter((row) => row.length > 0)
}

function formatTable(table) {
  const rows = tableRows(table)
  if (!rows.length) return ''
  const captionNode = (table.children || []).find((child) => child.tag === 'caption')
  const caption = captionNode ? normalizeInline(textOf(captionNode)) : ''
  const lines = caption ? [caption] : []
  lines.push(...rows.map((row) => `| ${row.join(' | ')} |`))
  const firstRow = (table.children || []).find((child) => child.tag === 'tr')
  const header = firstRow && (firstRow.children || []).some((child) => child.tag === 'th')
  if (header && rows[0]) lines.splice(caption ? 2 : 1, 0, `| ${rows[0].map(() => '---').join(' | ')} |`)
  return lines.join('\n')
}

function renderContent(root) {
  const lines = []
  const add = (line) => {
    const value = String(line == null ? '' : line).trim()
    if (value) lines.push(value)
  }
  const pushLines = (value) => {
    for (const line of String(value || '').split('\n')) add(line)
  }

  function visit(node) {
    if (!node) return
    if (node.type === 'text') {
      const value = normalizeInline(node.text)
      if (value) add(value)
      return
    }
    if (isDropped(node)) return
    const tag = node.tag
    if (tag === 'br') {
      lines.push('')
      return
    }
    if (/^h[1-6]$/.test(tag)) {
      const level = Number(tag.slice(1))
      add(`${'#'.repeat(level)} ${normalizeInline(inlineText(node))}`)
      return
    }
    if (tag === 'p') {
      const value = normalizeInline(inlineText(node))
      if (value) add(value)
      return
    }
    if (tag === 'li') {
      const value = normalizeInline(inlineShallow(node))
      if (value) add(`- ${value}`)
      for (const child of node.children || []) {
        if (child.type === 'element' && ['ul', 'ol', 'table'].includes(child.tag)) visit(child)
      }
      return
    }
    if (tag === 'blockquote') {
      const value = normalizeInline(textOf(node))
      if (value) pushLines(value)
      // Zitate bleiben als eigene Zeilen erkennbar.
      const start = lines.length - String(value).split('\n').length
      for (let index = Math.max(0, start); index < lines.length; index += 1) {
        if (lines[index] && !lines[index].startsWith('>')) lines[index] = `> ${lines[index]}`
      }
      return
    }
    if (tag === 'pre') {
      add('```')
      pushLines(textOf(node))
      add('```')
      return
    }
    if (tag === 'table') {
      const table = formatTable(node)
      if (table) pushLines(table)
      return
    }
    if (tag === 'hr') {
      add('---')
      return
    }
    if (BLOCK_TAGS.has(tag) || !textOf(node, { skipDrop: true }).trim()) {
      for (const child of node.children || []) visit(child)
      return
    }
    add(normalizeInline(inlineText(node)))
  }

  for (const child of root.children || []) visit(child)
  // Leere Zeilen bleiben für Absätze, aber nie in Massen.
  return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim()
}

function hostOf(url) {
  try {
    const parsed = new URL(String(url || ''))
    return parsed.hostname.replace(/^www\./i, '').toLowerCase()
  } catch {
    return ''
  }
}

function isoDate(value) {
  const text = String(value || '').trim()
  if (!text) return ''
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return ''
  return date.toISOString().slice(0, 10)
}

function describePageData({ url = '', title = '', text = '', meta = {}, jsonLd: data = [] } = {}) {
  const host = hostOf(url)
  const source = meta && typeof meta === 'object' ? meta : {}
  const ld = Array.isArray(data) ? data : []
  const types = ld.flatMap((entry) => {
    const type = entry && entry['@type']
    return Array.isArray(type) ? type : type ? [type] : []
  })
  const typeText = types.join(' ').toLowerCase()
  const path = (() => {
    try {
      return new URL(String(url || '')).pathname.toLowerCase()
    } catch {
      return ''
    }
  })()
  const body = `${title} ${text}`.toLowerCase()
  let kind = 'Unbekannt'
  if (/product|offer|itempage/i.test(typeText) || source['og:type'] === 'product' || /warenkorb|in den korb|preis|€|shop/i.test(body) && /price|product/i.test(body)) {
    kind = 'Shop'
  } else if (/forum|discussionforumposting|thread/i.test(typeText) || /forum|community|thread|beitrag/i.test(`${path} ${body}`)) {
    kind = 'Forum'
  } else if (/techarticle|documentation|api/i.test(typeText) || /\/(docs?|documentation|wiki|handbuch)\b/i.test(path) || /dokumentation|handbuch/i.test(`${source['og:site_name'] || ''} ${title}`)) {
    kind = 'Doku'
  } else if (/newsarticle|blogposting|article/i.test(typeText) || source['article:published_time'] || /nachricht|artikel|news/i.test(body)) {
    kind = 'Nachricht'
  }
  const operator = String(source['og:site_name'] || source['application-name'] || source['twitter:site'] || source.author || host || 'Unbekannt')
  const date = isoDate(
    source['article:published_time'] ||
      source['datepublished'] ||
      source['date'] ||
      ld.find((entry) => entry && entry.datePublished)?.datePublished ||
      ''
  )
  const warnings = []
  if (kind === 'Nachricht' && !date) warnings.push('Kein Veröffentlichungsdatum gefunden.')
  if (kind === 'Shop') warnings.push('Preise und Verfügbarkeit können sich ändern. Nichts wird bestellt.')
  if (collectCount(text, /kommentar|comment|diskussion/gi)) warnings.push('Kommentare und Diskussionen sind nicht Teil des Seitentexts.')
  if (source.description && /cookie|paywall|anmeld/i.test(source.description)) warnings.push('Die Seite nennt Cookie-, Login- oder Paywall-Hinweise.')
  if (!text.trim()) warnings.push('Kein lesbarer Seitentext gefunden.')
  const summary = `${kind} · ${operator}${date ? ` · ${date}` : ''}`
  return {
    kind,
    operator,
    date,
    warnings,
    summary,
    source: host,
    hasDate: !!date
  }
}

function collectCount(text, pattern) {
  return (String(text || '').match(pattern) || []).length
}

function extractPage(html, { url = '' } = {}) {
  const doc = parseHtml(html)
  const meta = metaMap(doc)
  const titleNode = first(doc, 'title')
  const h1 = first(doc, 'h1')
  const title = normalizeInline(
    (titleNode && textOf(titleNode)) ||
      meta['og:title'] ||
      meta['twitter:title'] ||
      (h1 && textOf(h1)) ||
      hostOf(url)
  )
  const candidate = pickCandidate(doc)
  const text = renderContent(candidate)
  const sections = collect(candidate, (node) => /^h[1-6]$/.test(node.tag)).map((node, index) => ({
    index,
    level: Number(node.tag.slice(1)),
    text: normalizeInline(inlineText(node)) || `Abschnitt ${index + 1}`
  }))
  const tables = collect(candidate, (node) => node.tag === 'table').map((table, index) => {
    const rows = tableRows(table)
    return {
      index,
      caption: normalizeInline(textOf(first(table, 'caption'))),
      rows,
      headers: rows[0] || [],
      csv: tableToCsv(rows)
    }
  })
  const data = jsonLd(html)
  const info = describePageData({ url, title, text, meta, jsonLd: data })
  return {
    title,
    url,
    text,
    sections,
    tables,
    meta,
    jsonLd: data,
    ...info
  }
}

function tableToCsv(rows) {
  return (Array.isArray(rows) ? rows : [])
    .map((row) =>
      (Array.isArray(row) ? row : [])
        .map((cell) => {
          const value = normalizeInline(cell)
          return /[",\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value
        })
        .join(',')
    )
    .join('\n')
}

function findHighlights(text, question, { limit = 6 } = {}) {
  const source = String(text || '')
  const stop = new Set([
    'aber',
    'alle',
    'alles',
    'auch',
    'dann',
    'dass',
    'der',
    'die',
    'das',
    'dem',
    'den',
    'des',
    'ein',
    'eine',
    'einer',
    'eines',
    'für',
    'hat',
    'haben',
    'hier',
    'ist',
    'kann',
    'mit',
    'nicht',
    'oder',
    'sich',
    'sind',
    'über',
    'und',
    'von',
    'was',
    'welche',
    'wenn',
    'wie',
    'wird',
    'wo',
    'zu',
    'zum',
    'zur'
  ])
  const terms = [...new Set(
    String(question || '')
      .toLowerCase()
      .match(/[\p{L}\p{N}]{4,}/gu) || []
  )].filter((term) => !stop.has(term)).slice(0, 12)
  if (!terms.length) return { terms: [], hits: [], occurrences: 0 }
  const occurrences = terms.reduce((total, term) => {
    const pattern = new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi')
    return total + (source.match(pattern) || []).length
  }, 0)
  const sentences = []
  const pattern = /[^.!?\n]+[.!?]?/g
  let match
  while ((match = pattern.exec(source))) {
    const sentence = match[0].trim()
    if (sentence.length < 8) continue
    const lower = sentence.toLowerCase()
    const found = terms.filter((term) => lower.includes(term))
    if (found.length) {
      sentences.push({
        text: sentence,
        start: match.index,
        end: match.index + match[0].length,
        terms: found,
        score: found.length
      })
    }
  }
  sentences.sort((a, b) => b.score - a.score || a.start - b.start)
  return { terms, hits: sentences.slice(0, Math.max(1, Number(limit) || 6)), occurrences }
}

module.exports = {
  DROP_TAGS,
  parseHtml,
  metaMap,
  jsonLd,
  describePageData,
  describePage: (html, options = {}) => {
    const page = extractPage(html, options)
    return { kind: page.kind, operator: page.operator, date: page.date, warnings: page.warnings, summary: page.summary }
  },
  extractPage,
  tableToCsv,
  findHighlights,
  hostOf,
  isoDate,
  normalizeInline
}
