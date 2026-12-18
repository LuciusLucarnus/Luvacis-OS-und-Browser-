'use strict'

/**
 * Skripte, die EVE im aktiven Tab ausführen darf.
 *
 * Sie lesen und markieren nur. Sie klicken nichts an, füllen keine Formulare
 * und senden nichts ab. Die Entscheidung über das Ausführen trifft immer die
 * Vorschau im EVE-Panel im Hauptprozess.
 */

/* Diese Funktion wird als Text in die Seite geschickt. Nichts außerhalb
 * dieser Funktion ist dort verfügbar. */
function pageData() {
  const DROP_TAGS = new Set([
    'SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'IFRAME', 'SVG', 'CANVAS', 'VIDEO', 'AUDIO',
    'OBJECT', 'EMBED', 'FORM', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'NAV', 'ASIDE',
    'FOOTER', 'HEADER', 'LINK', 'META'
  ])
  const DROP_ROLES = new Set(['navigation', 'banner', 'complementary', 'contentinfo', 'search', 'dialog', 'alertdialog', 'menu', 'menubar'])
  const DROP_MARKER = /(?:^|[-_\s])(ad|ads|advert|sponsor|cookie|newsletter|share|social|related|recommend|paywall|comment|comments|sidebar|breadcrumb|menu|modal|popup|promo|banner)(?:[-_\s]|$)/i
  const BLOCK = new Set(['ADDRESS', 'ARTICLE', 'BLOCKQUOTE', 'DD', 'DIV', 'DL', 'DT', 'FIELDSET', 'FIGCAPTION', 'FIGURE', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'HR', 'LI', 'MAIN', 'OL', 'P', 'PRE', 'SECTION', 'TABLE', 'UL'])

  function dropped(node) {
    if (!node || node.nodeType !== 1) return false
    if (DROP_TAGS.has(node.tagName)) return true
    if (node.hidden || node.getAttribute('aria-hidden') === 'true') return true
    if (DROP_ROLES.has(String(node.getAttribute('role') || '').toLowerCase())) return true
    return DROP_MARKER.test(`${node.className || ''} ${node.id || ''}`)
  }

  function textOf(node, skipDrop) {
    if (!node) return ''
    if (node.nodeType === 3) return node.nodeValue || ''
    if (skipDrop && dropped(node)) return ''
    return Array.from(node.childNodes || []).map((child) => textOf(child, skipDrop)).join(' ')
  }

  function inline(node) {
    if (!node) return ''
    if (node.nodeType === 3) return node.nodeValue || ''
    if (dropped(node)) return ''
    if (node.tagName === 'BR') return '\n'
    return Array.from(node.childNodes || []).map(inline).join('')
  }

  function inlineDirect(node) {
    if (!node) return ''
    return Array.from(node.childNodes || [])
      .filter((child) => child.nodeType === 3 || !['UL', 'OL', 'TABLE', 'PRE', 'BLOCKQUOTE'].includes(child.tagName))
      .map(inline)
      .join('')
  }

  function closest(node, test) {
    let current = node
    while (current && current !== document.body) {
      if (test(current)) return current
      current = current.parentElement
    }
    return null
  }

  function score(element) {
    if (!element || dropped(element)) return 0
    const text = textOf(element, true).replace(/\s+/g, ' ').trim()
    if (text.length < 160) return 0
    const paragraphs = element.querySelectorAll('p').length
    const lists = element.querySelectorAll('li').length
    const tables = element.querySelectorAll('table').length
    if (!paragraphs && !lists && !tables) return 0
    const links = Array.from(element.querySelectorAll('a')).reduce((sum, link) => sum + textOf(link, true).length, 0)
    const density = Math.min(links / Math.max(text.length, 1), 0.95)
    const className = `${element.className || ''} ${element.id || ''}`
    const bonus = element.tagName === 'ARTICLE' ? 260 : element.tagName === 'MAIN' ? 140 : element.getAttribute('role') === 'main' ? 120 : 0
    const classBonus = /article|content|post|entry|story|markdown|thread|product|forum/i.test(className) ? 70 : 0
    return text.length * (1 - density) + paragraphs * 50 + lists * 5 + tables * 80 + bonus + classBonus
  }

  function readableRoot() {
    const reader = document.querySelector('#nova-reader .nv-content')
    if (reader) return { root: reader, reader: true }
    const candidates = Array.from(document.querySelectorAll('article, main, [role="main"], [class*="article"], [class*="content"], [class*="post"], [class*="entry"], [class*="story"], [class*="markdown"], [class*="thread"], [class*="product"], [class*="forum"]'))
    let best = null
    let bestScore = 0
    for (const candidate of candidates) {
      if (best && best.contains(candidate)) continue
      const value = score(candidate)
      if (value > bestScore) {
        best = candidate
        bestScore = value
      }
    }
    return { root: bestScore >= 180 && best ? best : document.body, reader: false }
  }

  function rowsOf(table) {
    return Array.from(table.querySelectorAll('tr')).map((row) =>
      Array.from(row.children || [])
        .filter((cell) => cell.tagName === 'TD' || cell.tagName === 'TH')
        .map((cell) => textOf(cell, true).replace(/\s+/g, ' ').trim())
    ).filter((row) => row.length > 0)
  }

  function tableText(table) {
    const rows = rowsOf(table)
    if (!rows.length) return ''
    const header = Array.from(table.querySelectorAll('tr')).find((row) => row.querySelector('th'))
    const caption = (table.caption && table.caption.textContent || '').replace(/\s+/g, ' ').trim()
    const lines = caption ? [caption] : []
    lines.push(...rows.map((row) => `| ${row.join(' | ')} |`))
    if (header && rows[0]) lines.splice(caption ? 2 : 1, 0, `| ${rows[0].map(() => '---').join(' | ')} |`)
    return lines.join('\n')
  }

  function cleanText(root) {
    const lines = []
    const add = (value) => {
      const text = String(value == null ? '' : value).trim()
      if (text) lines.push(text)
    }
    const addMany = (value) => {
      String(value || '').split('\n').forEach(add)
    }
    function visit(node) {
      if (!node) return
      if (node.nodeType === 3) {
        const value = String(node.nodeValue || '').replace(/\s+/g, ' ').trim()
        if (value) add(value)
        return
      }
      if (node.nodeType !== 1 || dropped(node)) return
      const tag = node.tagName
      if (tag === 'BR') return
      if (/^H[1-6]$/.test(tag)) {
        const headingText = Array.from(node.childNodes || [])
          .filter((child) => child.nodeType === 3 || !(child.nodeType === 1 && BLOCK.has(child.tagName)))
          .map(inline)
          .join('')
        add(`${'#'.repeat(Number(tag.slice(1)))} ${headingText.replace(/\s+/g, ' ').trim()}`)
        // Kaputtes HTML kann Absätze in die Überschrift schieben. Sie bleiben erhalten.
        Array.from(node.children || []).filter((child) => BLOCK.has(child.tagName)).forEach(visit)
        return
      }
      if (tag === 'P') {
        add(inline(node).replace(/\s+/g, ' ').trim())
        return
      }
      if (tag === 'LI') {
        add(`- ${inlineDirect(node).replace(/\s+/g, ' ').trim()}`)
        Array.from(node.children || []).filter((child) => child.tagName === 'UL' || child.tagName === 'OL' || child.tagName === 'TABLE').forEach(visit)
        return
      }
      if (tag === 'BLOCKQUOTE') {
        const value = textOf(node, true).replace(/\s+/g, ' ').trim()
        if (value) add(`> ${value}`)
        return
      }
      if (tag === 'PRE') {
        add('```')
        addMany(textOf(node, true))
        add('```')
        return
      }
      if (tag === 'TABLE') {
        addMany(tableText(node))
        return
      }
      if (tag === 'HR') {
        add('---')
        return
      }
      if (BLOCK.has(tag) || !textOf(node, true).trim()) {
        Array.from(node.childNodes || []).forEach(visit)
        return
      }
      add(inline(node).replace(/\s+/g, ' ').trim())
    }
    Array.from(root.childNodes || []).forEach(visit)
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim()
  }

  const picked = readableRoot()
  const root = picked.root
  const headings = Array.from(root.querySelectorAll('h1, h2, h3, h4, h5, h6'))
  const sections = headings.map((heading, index) => ({
    index,
    level: Number(heading.tagName.slice(1)),
    text: (heading.textContent || '').replace(/\s+/g, ' ').trim() || `Abschnitt ${index + 1}`
  }))
  const tables = Array.from(root.querySelectorAll('table')).slice(0, 20).map((table, index) => ({
    index,
    caption: (table.caption && table.caption.textContent || '').replace(/\s+/g, ' ').trim(),
    rows: rowsOf(table)
  }))
  const meta = {}
  for (const node of Array.from(document.querySelectorAll('meta'))) {
    const key = String(node.getAttribute('name') || node.getAttribute('property') || '').toLowerCase()
    const value = node.getAttribute('content')
    if (key && value) meta[key] = value
  }
  const jsonLd = []
  for (const node of Array.from(document.querySelectorAll('script[type="application/ld+json"]'))) {
    try {
      const value = JSON.parse(node.textContent || '')
      if (Array.isArray(value)) jsonLd.push(...value)
      else if (value && Array.isArray(value['@graph'])) jsonLd.push(...value['@graph'])
      else if (value) jsonLd.push(value)
    } catch {
      // Ungültiges JSON-LD ignoriert.
    }
  }
  const selection = window.getSelection ? String(window.getSelection() || '').trim() : ''
  return {
    title: document.title || '',
    url: location.href,
    text: cleanText(root),
    selection,
    sections,
    tables,
    meta,
    jsonLd,
    readerOpen: picked.reader,
    hasForms: document.querySelectorAll('form').length > 0,
    hasPrice: /(?:€|\bEUR\b|preis|warenkorb|in den korb)/i.test(`${document.body ? document.body.textContent : ''}`)
  }
}

const PAGE_DATA_SCRIPT = `(${pageData.toString()})()`

function highlightScript(terms, { clear = false } = {}) {
  const source = function highlight({ terms: inputTerms, clear: shouldClear }) {
    const DROP_TAGS = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'IFRAME', 'SVG', 'CANVAS', 'VIDEO', 'AUDIO', 'OBJECT', 'EMBED', 'FORM', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'NAV', 'ASIDE', 'FOOTER', 'HEADER'])
    const DROP_ROLES = new Set(['navigation', 'banner', 'complementary', 'contentinfo', 'search', 'dialog', 'alertdialog', 'menu', 'menubar'])
    const DROP_MARKER = /(?:^|[-_\s])(ad|ads|advert|sponsor|cookie|newsletter|share|social|related|recommend|paywall|comment|comments|sidebar|breadcrumb|menu|modal|popup|promo|banner)(?:[-_\s]|$)/i
    function dropped(node) {
      if (!node || node.nodeType !== 1) return false
      if (DROP_TAGS.has(node.tagName)) return true
      if (node.hidden || node.getAttribute('aria-hidden') === 'true') return true
      if (DROP_ROLES.has(String(node.getAttribute('role') || '').toLowerCase())) return true
      return DROP_MARKER.test(`${node.className || ''} ${node.id || ''}`)
    }
    function root() {
      const reader = document.querySelector('#nova-reader .nv-content')
      if (reader) return reader
      const candidates = Array.from(document.querySelectorAll('article, main, [role="main"], [class*="article"], [class*="content"], [class*="post"], [class*="entry"], [class*="story"], [class*="markdown"], [class*="thread"], [class*="product"], [class*="forum"]'))
      let best = null
      let bestLength = 0
      for (const candidate of candidates) {
        if (best && best.contains(candidate)) continue
        const length = (candidate.textContent || '').trim().length
        if (length > bestLength) {
          best = candidate
          bestLength = length
        }
      }
      return bestLength >= 160 && best ? best : document.body
    }
    const scope = root()
    let style = document.getElementById('nova-eve-mark-style')
    if (!style) {
      style = document.createElement('style')
      style.id = 'nova-eve-mark-style'
      style.textContent = 'mark.nova-eve-mark{background:#ffd76a !important;color:#15171c !important;border-radius:2px;padding:0 1px;box-decoration-break:clone;-webkit-box-decoration-break:clone;}'
      ;(document.head || document.documentElement).appendChild(style)
    }
    const marks = Array.from(scope.querySelectorAll('mark.nova-eve-mark'))
    if (shouldClear) {
      for (const mark of marks) {
        const parent = mark.parentNode
        if (!parent) continue
        while (mark.firstChild) parent.insertBefore(mark.firstChild, mark)
        parent.removeChild(mark)
        parent.normalize()
      }
      return { count: 0, active: false }
    }
    const words = Array.from(new Set((inputTerms || []).map((term) => String(term || '').trim()).filter((term) => term.length >= 3)))
    if (!words.length) return { count: 0, active: marks.length > 0 }
    const pattern = new RegExp(`(${words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi')
    let count = 0
    const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, {
      acceptNode(node) {
        if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT
        const parent = node.parentElement
        if (!parent || dropped(parent)) return NodeFilter.FILTER_REJECT
        if (parent.closest('mark.nova-eve-mark, script, style, input, textarea, select, form, button')) return NodeFilter.FILTER_REJECT
        pattern.lastIndex = 0
        return pattern.test(node.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT
      }
    })
    const nodes = []
    while (walker.nextNode()) nodes.push(walker.currentNode)
    for (const node of nodes) {
      const text = node.nodeValue
      const fragment = document.createDocumentFragment()
      let cursor = 0
      let nodeCount = 0
      let match
      pattern.lastIndex = 0
      while ((match = pattern.exec(text))) {
        if (match.index > cursor) fragment.appendChild(document.createTextNode(text.slice(cursor, match.index)))
        const mark = document.createElement('mark')
        mark.className = 'nova-eve-mark'
        mark.textContent = match[0]
        fragment.appendChild(mark)
        nodeCount += 1
        count += 1
        cursor = match.index + match[0].length
      }
      if (!nodeCount) continue
      if (cursor < text.length) fragment.appendChild(document.createTextNode(text.slice(cursor)))
      node.parentNode.replaceChild(fragment, node)
    }
    return { count, active: count > 0 || marks.length > 0 }
  }
  return `(${source.toString()})(${JSON.stringify({ terms: Array.isArray(terms) ? terms : [], clear: !!clear })})`
}

function scrollScript(index) {
  const source = function scrollToSection(sectionIndex) {
    const reader = document.querySelector('#nova-reader .nv-content')
    let root = reader
    if (!root) {
      const candidates = Array.from(document.querySelectorAll('article, main, [role="main"], [class*="article"], [class*="content"], [class*="post"], [class*="entry"], [class*="story"], [class*="markdown"], [class*="thread"], [class*="product"], [class*="forum"]'))
      let best = null
      let bestLength = 0
      for (const candidate of candidates) {
        if (best && best.contains(candidate)) continue
        const length = (candidate.textContent || '').trim().length
        if (length > bestLength) {
          best = candidate
          bestLength = length
        }
      }
      root = bestLength >= 160 && best ? best : document.body
    }
    const heading = root.querySelectorAll('h1, h2, h3, h4, h5, h6')[sectionIndex]
    if (!heading) return { ok: false }
    heading.scrollIntoView({ behavior: 'smooth', block: 'center' })
    return { ok: true, text: (heading.textContent || '').trim() }
  }
  return `(${source.toString()})(${JSON.stringify(Number(index) || 0)})`
}

module.exports = { PAGE_DATA_SCRIPT, highlightScript, scrollScript }
