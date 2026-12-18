'use strict'

/**
 * Reader-Modus.
 *
 * Wird als Skript in die jeweilige Seite injiziert, extrahiert den Artikeltext
 * und legt eine eigene, saubere Leseansicht darüber. Beim erneuten Aufruf wird
 * die Ansicht geschlossen. Kein externes Paket, keine Netzverbindung.
 *
 * Wichtig: Der Code wird per toString() in die Seite geschickt und darf deshalb
 * nichts aus diesem Modul verwenden. Die Wahl der Darstellung kommt als
 * Argument mit (gemerkt je Website im Hauptprozess) und wird bei jedem
 * Umschalten zurückgegeben.
 */

function novaReaderInstaller(initialPrefs, initialScroll) {
  if (window.__novaReader && typeof window.__novaReader.toggle === 'function') {
    return window.__novaReader.toggle()
  }

  const PREF_KEY = 'nova-reader-prefs-v1'
  const REMOVE_SELECTOR = [
    'script',
    'style',
    'noscript',
    'template',
    'iframe',
    'form',
    'button',
    'input',
    'select',
    'textarea',
    'nav',
    'aside',
    'footer',
    'header',
    'svg',
    'canvas',
    'video',
    'audio',
    'object',
    'embed',
    'link',
    'meta',
    '[aria-hidden="true"]',
    '[hidden]',
    '[class*="advert"]',
    '[id*="advert"]',
    '[class*="sponsor"]',
    '[class*="cookie"]',
    '[class*="newsletter"]',
    '[class*="share-"]',
    '[class*="social-"]',
    '[class*="related"]',
    '[id*="related"]',
    '[class*="recommend"]',
    '[class*="paywall"]',
    '[class*="comment"]',
    '[role="navigation"]',
    '[role="banner"]',
    '[role="complementary"]',
    '[role="contentinfo"]',
    '[role="search"]'
  ].join(',')

  const KEEP_ATTRS = new Set(['href', 'src', 'alt', 'title', 'colspan', 'rowspan', 'scope', 'start'])

  const STYLE = `
#nova-reader, #nova-reader * { box-sizing: border-box; margin: 0; padding: 0; border: 0; background: none; color: inherit; font: inherit; text-transform: none; letter-spacing: normal; text-align: left; float: none; position: static; }
#nova-reader {
  --nv-bg: #0f1116; --nv-card: #161a23; --nv-fg: #e9edf6; --nv-muted: #98a2b8;
  --nv-line: rgba(255,255,255,.12); --nv-accent: #8b7bff; --nv-size: 1.05rem; --nv-width: 44rem;
  --nv-font: ui-serif, Georgia, "Iowan Old Style", "Palatino Linotype", "Times New Roman", serif;
  position: fixed; inset: 0; z-index: 2147483647; overflow-y: auto; overflow-x: hidden;
  background: var(--nv-bg); color: var(--nv-fg); -webkit-font-smoothing: antialiased;
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
#nova-reader[data-theme="sepia"] { --nv-bg: #f4ecd8; --nv-card: #efe4c9; --nv-fg: #33291c; --nv-muted: #7a6a52; --nv-line: rgba(60,45,20,.18); --nv-accent: #96601f; }
#nova-reader[data-theme="light"] { --nv-bg: #ffffff; --nv-card: #f4f5f8; --nv-fg: #16181d; --nv-muted: #616b7f; --nv-line: rgba(0,0,0,.12); --nv-accent: #5a43d6; }
#nova-reader .nv-progress { position: fixed; top: 0; left: 0; right: 0; height: 3px; z-index: 5; background: transparent; }
#nova-reader .nv-progress span { display: block; height: 100%; width: 0; background: var(--nv-accent); transition: width .1s linear; }
#nova-reader .nv-toolbar { position: sticky; top: 0; z-index: 4; display: flex; align-items: center; gap: 12px; padding: 10px 18px; background: color-mix(in srgb, var(--nv-bg) 88%, transparent); backdrop-filter: blur(14px); border-bottom: 1px solid var(--nv-line); }
#nova-reader .nv-brand { display: flex; align-items: center; gap: 8px; font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: var(--nv-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#nova-reader .nv-tools { margin-left: auto; display: flex; align-items: center; gap: 4px; flex-wrap: wrap; justify-content: flex-end; }
#nova-reader .nv-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; height: 32px; min-width: 32px; padding: 0 10px; border-radius: 9px; cursor: pointer; font-size: 13px; font-weight: 500; color: var(--nv-fg); opacity: .85; }
#nova-reader .nv-btn:hover { background: var(--nv-card); opacity: 1; }
#nova-reader .nv-btn[data-act="close"] { background: var(--nv-accent); color: #fff; opacity: 1; }
#nova-reader .nv-body { width: min(var(--nv-width), 100% - 40px); margin: 0 auto; padding: 48px 0 120px; }
#nova-reader .nv-kicker { font-size: 12px; letter-spacing: .14em; text-transform: uppercase; color: var(--nv-muted); margin-bottom: 14px; }
#nova-reader .nv-h1 { font-size: clamp(1.7rem, 4vw, 2.6rem); line-height: 1.15; font-weight: 700; letter-spacing: -.02em; margin-bottom: 16px; }
#nova-reader .nv-meta { display: flex; flex-wrap: wrap; gap: 8px 16px; padding-bottom: 26px; margin-bottom: 30px; border-bottom: 1px solid var(--nv-line); font-size: 13px; color: var(--nv-muted); }
#nova-reader .nv-content { font-family: var(--nv-font); font-size: var(--nv-size); line-height: 1.72; }
#nova-reader .nv-content > * + * { margin-top: 1.1em; }
#nova-reader .nv-content h1, #nova-reader .nv-content h2, #nova-reader .nv-content h3, #nova-reader .nv-content h4 { font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; line-height: 1.25; letter-spacing: -.01em; margin-top: 1.9em; }
#nova-reader .nv-content h1 { font-size: 1.7em; }
#nova-reader .nv-content h2 { font-size: 1.38em; }
#nova-reader .nv-content h3 { font-size: 1.16em; }
#nova-reader .nv-content p { margin-top: 1.05em; }
#nova-reader .nv-content a { color: var(--nv-accent); text-decoration: underline; text-underline-offset: 2px; }
#nova-reader .nv-content img { max-width: 100%; height: auto; display: block; margin: 1.6em auto; border-radius: 12px; }
#nova-reader .nv-content figure { margin: 1.6em 0; }
#nova-reader .nv-content figcaption { font-family: ui-sans-serif, system-ui, sans-serif; font-size: 13px; color: var(--nv-muted); margin-top: 8px; }
#nova-reader .nv-content ul, #nova-reader .nv-content ol { padding-left: 1.5em; margin-top: 1.05em; }
#nova-reader .nv-content li { margin-top: .45em; }
#nova-reader .nv-content ul li { list-style: disc; }
#nova-reader .nv-content ol li { list-style: decimal; }
#nova-reader .nv-content blockquote { padding: 4px 0 4px 20px; border-left: 3px solid var(--nv-accent); color: var(--nv-muted); font-style: italic; margin: 1.6em 0; }
#nova-reader .nv-content pre { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .86em; line-height: 1.5; background: var(--nv-card); padding: 16px; border-radius: 12px; overflow-x: auto; }
#nova-reader .nv-content code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: .88em; background: var(--nv-card); padding: .12em .35em; border-radius: 5px; }
#nova-reader .nv-content pre code { background: none; padding: 0; }
#nova-reader .nv-content table { width: 100%; border-collapse: collapse; font-family: ui-sans-serif, system-ui, sans-serif; font-size: .9em; }
#nova-reader .nv-content th, #nova-reader .nv-content td { border: 1px solid var(--nv-line); padding: 8px 10px; text-align: left; }
#nova-reader .nv-content hr { border-top: 1px solid var(--nv-line); margin: 2em 0; }
@media print {
  body > *:not(#nova-reader) { display: none !important; }
  #nova-reader { position: static; --nv-bg: #fff; --nv-fg: #000; }
  #nova-reader .nv-toolbar, #nova-reader .nv-progress { display: none !important; }
}
`

  // Ein erneutes Einspritzen (F9) darf keine zweite Leseansicht stapeln.
  if (window.__novaReader && document.getElementById('nova-reader')) {
    return window.__novaReader.close()
  }

  const state = {
    root: null,
    article: null,
    savedOverflow: '',
    prefs: loadPrefs(),
    // Beim Schließen gemerkte Leseposition – ein erneutes Öffnen setzt sie fort.
    scrollTop: Number(initialScroll) > 0 ? Number(initialScroll) : 0
  }

  function loadPrefs() {
    const fallback = { theme: 'dark', size: 1.05, wide: false, font: 'serif' }
    const fromMain = initialPrefs && typeof initialPrefs === 'object' ? initialPrefs : {}
    try {
      // Eine ältere Wahl in dieser Seite ergänzt nur, was von außen fehlt.
      const raw = localStorage.getItem(PREF_KEY)
      const parsed = raw ? JSON.parse(raw) : {}
      return {
        theme: ['dark', 'sepia', 'light'].includes(fromMain.theme)
          ? fromMain.theme
          : ['dark', 'sepia', 'light'].includes(parsed.theme)
            ? parsed.theme
            : fallback.theme,
        size:
          Number(fromMain.size) >= 0.85 && Number(fromMain.size) <= 1.7
            ? Number(fromMain.size)
            : Number(parsed.size) >= 0.85 && Number(parsed.size) <= 1.7
              ? Number(parsed.size)
              : fallback.size,
        wide: 'wide' in fromMain ? !!fromMain.wide : !!parsed.wide,
        font: ['serif', 'sans'].includes(fromMain.font)
          ? fromMain.font
          : ['serif', 'sans'].includes(parsed.font)
            ? parsed.font
            : fallback.font
      }
    } catch {
      return { ...fallback, ...fromMain }
    }
  }

  function savePrefs() {
    try {
      localStorage.setItem(PREF_KEY, JSON.stringify(state.prefs))
    } catch {
      /* Speicher voll oder blockiert – egal, der Hauptprozess merkt sich die Wahl */
    }
  }

  /**
   * Meldet der Nova-Oberfläche Zustand und Wahl (z. B. nach Esc). Nur so
   * überlebt die Schriftwahl den Tabwechsel und den Neustart.
   */
  function notify(open, withPrefs = true) {
    try {
      document.dispatchEvent(
        new CustomEvent('nova-reader-state', {
          detail: {
            open: !!open,
            scrollTop: state.root ? state.root.scrollTop : state.scrollTop,
            // Beim Scrollen reicht die Position; die Wahl ändert sich nicht.
            prefs: withPrefs ? { ...state.prefs } : undefined
          }
        })
      )
    } catch {
      /* ohne CustomEvent läuft der Reader trotzdem */
    }
  }

  function persistPrefs() {
    savePrefs()
    notify(true)
  }

  function applyPrefs() {
    if (!state.root) return
    state.root.setAttribute('data-theme', state.prefs.theme)
    state.root.setAttribute('data-font', state.prefs.font)
    state.root.style.setProperty('--nv-size', `${state.prefs.size}rem`)
    state.root.style.setProperty('--nv-width', state.prefs.wide ? '58rem' : '44rem')
    state.root.style.setProperty(
      '--nv-font',
      state.prefs.font === 'sans'
        ? 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
        : 'ui-serif, Georgia, "Iowan Old Style", "Palatino Linotype", "Times New Roman", serif'
    )
  }

  function textLength(node) {
    const text = node.textContent || ''
    return text.replace(/\s+/g, ' ').trim().length
  }

  function scoreCandidate(node) {
    const length = textLength(node)
    if (length < 320) return 0
    const paragraphs = node.querySelectorAll('p').length
    if (paragraphs < 2) return 0
    let linkLength = 0
    const links = node.querySelectorAll('a')
    for (let index = 0; index < links.length; index += 1) {
      linkLength += (links[index].textContent || '').length
    }
    const linkDensity = Math.min(linkLength / Math.max(length, 1), 0.95)
    const tag = node.tagName
    const tagBonus = tag === 'ARTICLE' ? 220 : tag === 'MAIN' ? 120 : tag === 'SECTION' ? 30 : 0
    const classBonus = /article|content|post|entry|story|text|body/i.test(node.className || '') ? 60 : 0
    return length * (1 - linkDensity) + paragraphs * 55 + tagBonus + classBonus
  }

  function pickCandidate() {
    const nodes = document.querySelectorAll(
      'article, main, [role="main"], [itemprop="articleBody"], .post, .entry-content, .article-body, .article__body, .content, #content, .markdown-body, .article, section, div'
    )
    let best = null
    let bestScore = 0
    const limit = Math.min(nodes.length, 900)
    for (let index = 0; index < limit; index += 1) {
      const node = nodes[index]
      const score = scoreCandidate(node)
      if (score > bestScore) {
        bestScore = score
        best = node
      }
    }
    return bestScore >= 400 ? best : null
  }

  function absolutise(value, base) {
    try {
      return new URL(value, base).href
    } catch {
      return ''
    }
  }

  function cleanClone(candidate) {
    const clone = candidate.cloneNode(true)
    const removable = clone.querySelectorAll(REMOVE_SELECTOR)
    for (let index = 0; index < removable.length; index += 1) removable[index].remove()

    const images = clone.querySelectorAll('img')
    for (let index = 0; index < images.length; index += 1) {
      const image = images[index]
      const source =
        image.getAttribute('src') ||
        image.getAttribute('data-src') ||
        image.getAttribute('data-original') ||
        image.getAttribute('data-lazy-src') ||
        (image.getAttribute('srcset') || '').split(',')[0].trim().split(' ')[0] ||
        ''
      const absolute = source ? absolutise(source, location.href) : ''
      // Alt-Text vor dem Aufräumen retten – removeAttribute löscht ihn sonst mit.
      const alt = image.getAttribute('alt') || ''
      for (const attribute of Array.from(image.attributes)) image.removeAttribute(attribute.name)
      if (absolute && !/^data:image\/svg/i.test(absolute)) {
        image.setAttribute('src', absolute)
      } else {
        image.remove()
        continue
      }
      image.setAttribute('loading', 'lazy')
      if (alt) image.setAttribute('alt', alt)
    }

    const all = clone.querySelectorAll('*')
    for (let index = 0; index < all.length; index += 1) {
      const element = all[index]
      for (const attribute of Array.from(element.attributes)) {
        if (!KEEP_ATTRS.has(attribute.name)) element.removeAttribute(attribute.name)
      }
      if (element.tagName === 'A' && element.getAttribute('href')) {
        const absolute = absolutise(element.getAttribute('href'), location.href)
        if (absolute && /^(https?|mailto):/i.test(absolute)) {
          element.setAttribute('href', absolute)
          element.setAttribute('target', '_blank')
          element.setAttribute('rel', 'noopener noreferrer')
        } else {
          element.removeAttribute('href')
        }
      }
      if (element.tagName === 'P' && !(element.textContent || '').trim() && !element.querySelector('img')) {
        element.remove()
      }
    }

    clone.querySelectorAll('div, span, section').forEach((element) => {
      if (!(element.textContent || '').trim() && !element.querySelector('img')) element.remove()
    })

    return clone
  }

  function estimateMinutes(text) {
    const words = text.trim().split(/\s+/).filter(Boolean).length
    return { words, minutes: Math.max(1, Math.round(words / 210)) }
  }

  function metaContent(names) {
    for (const name of names) {
      const element = document.querySelector(`meta[name="${name}"], meta[property="${name}"]`)
      if (element && element.getAttribute('content')) return element.getAttribute('content').trim()
    }
    return ''
  }

  function render(candidate) {
    const cleaned = cleanClone(candidate)
    const text = cleaned.textContent || ''
    if (text.replace(/\s+/g, ' ').trim().length < 250) return null
    const pageScrollY = window.scrollY || 0

    const host = location.hostname.replace(/^www\./, '')
    const title =
      (document.querySelector('h1') && document.querySelector('h1').textContent.trim()) ||
      metaContent(['og:title', 'twitter:title']) ||
      document.title ||
      host
    // Die Überschrift steht schon groß über dem Artikel – nicht doppelt im Text.
    const duplicateHeading = cleaned.querySelector('h1')
    if (duplicateHeading && (duplicateHeading.textContent || '').trim() === title) duplicateHeading.remove()

    const author = metaContent(['author', 'article:author', 'twitter:creator'])
    const published = metaContent(['article:published_time', 'datePublished', 'date'])
    const stats = estimateMinutes(text)

    const root = document.createElement('div')
    root.id = 'nova-reader'
    root.setAttribute('data-theme', state.prefs.theme)
    root.setAttribute('data-font', state.prefs.font)
    root.style.setProperty('--nv-size', `${state.prefs.size}rem`)
    root.style.setProperty('--nv-width', state.prefs.wide ? '58rem' : '44rem')
    root.style.setProperty(
      '--nv-font',
      state.prefs.font === 'sans'
        ? 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
        : 'ui-serif, Georgia, "Iowan Old Style", "Palatino Linotype", "Times New Roman", serif'
    )

    const style = document.createElement('style')
    style.textContent = STYLE
    root.appendChild(style)

    const progress = document.createElement('div')
    progress.className = 'nv-progress'
    const progressBar = document.createElement('span')
    progress.appendChild(progressBar)
    root.appendChild(progress)

    const toolbar = document.createElement('div')
    toolbar.className = 'nv-toolbar'
    const brand = document.createElement('div')
    brand.className = 'nv-brand'
    brand.textContent = 'Reader · ' + host
    toolbar.appendChild(brand)

    const tools = document.createElement('div')
    tools.className = 'nv-tools'
    const buttons = [
      ['smaller', 'A−', 'Schrift kleiner (−)'],
      ['bigger', 'A+', 'Schrift größer (+)'],
      ['width', 'Breite', 'Lesebreite umschalten (W)'],
      ['font', 'Schrift', 'Serif oder Sans (F)'],
      ['theme', 'Farbe', 'Lesefarbe wechseln (T)'],
      ['print', 'Drucken', 'Artikel drucken (P)'],
      ['close', 'Schließen (Esc)', 'Reader schließen']
    ]
    for (const [action, label, titleText] of buttons) {
      const button = document.createElement('button')
      button.className = 'nv-btn'
      button.type = 'button'
      button.dataset.act = action
      button.textContent = label
      button.title = titleText
      tools.appendChild(button)
    }
    toolbar.appendChild(tools)
    root.appendChild(toolbar)

    const body = document.createElement('div')
    body.className = 'nv-body'
    const kicker = document.createElement('div')
    kicker.className = 'nv-kicker'
    kicker.textContent = host || 'Artikel'
    body.appendChild(kicker)
    const heading = document.createElement('h1')
    heading.className = 'nv-h1'
    heading.textContent = title
    body.appendChild(heading)
    const meta = document.createElement('div')
    meta.className = 'nv-meta'
    const metaParts = [author, published ? formatDate(published) : '', `${stats.minutes} Min. Lesezeit`]
    for (const part of metaParts.filter(Boolean)) {
      const span = document.createElement('span')
      span.textContent = part
      meta.appendChild(span)
    }
    body.appendChild(meta)
    const article = document.createElement('article')
    article.className = 'nv-content'
    article.innerHTML = cleaned.innerHTML
    body.appendChild(article)
    root.appendChild(body)

    document.body.appendChild(root)

    state.savedOverflow = document.documentElement.style.overflow
    document.documentElement.style.overflow = 'hidden'
    state.root = root
    state.article = article

    root.addEventListener('click', onToolbarClick)
    root.addEventListener('scroll', onScroll, { passive: true })
    document.addEventListener('keydown', onKeyDown, true)
    // Fortsetzen, wo zuletzt gelesen wurde – ohne die Seite darunter zu bewegen.
    if (state.scrollTop > 0) root.scrollTop = state.scrollTop
    updateProgress()
    if ((window.scrollY || 0) !== pageScrollY) window.scrollTo(0, pageScrollY)
    notify(true)

    return {
      ok: true,
      open: true,
      title,
      minutes: stats.minutes,
      words: stats.words,
      prefs: { ...state.prefs },
      scrollTop: root.scrollTop,
      pageScrollY
    }
  }

  function formatDate(value) {
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) return ''
    return date.toLocaleDateString('de-DE', { day: '2-digit', month: 'long', year: 'numeric' })
  }

  function onToolbarClick(event) {
    const button = event.target.closest('[data-act]')
    if (!button) return
    const action = button.dataset.act
    if (action === 'close') return close()
    if (action === 'smaller') {
      state.prefs.size = Math.max(0.85, Math.round((state.prefs.size - 0.05) * 100) / 100)
      applyPrefs()
      persistPrefs()
      return
    }
    if (action === 'bigger') {
      state.prefs.size = Math.min(1.7, Math.round((state.prefs.size + 0.05) * 100) / 100)
      applyPrefs()
      persistPrefs()
      return
    }
    if (action === 'width') {
      state.prefs.wide = !state.prefs.wide
      applyPrefs()
      persistPrefs()
      return
    }
    if (action === 'font') {
      state.prefs.font = state.prefs.font === 'serif' ? 'sans' : 'serif'
      applyPrefs()
      persistPrefs()
      return
    }
    if (action === 'theme') {
      const order = ['dark', 'sepia', 'light']
      const next = order[(order.indexOf(state.prefs.theme) + 1) % order.length]
      state.prefs.theme = next
      applyPrefs()
      persistPrefs()
      return
    }
    if (action === 'print') {
      window.print()
    }
  }

  function onKeyDown(event) {
    // Die Leseansicht hat keine Eingabefelder: einzelne Tasten sind frei.
    if (event.ctrlKey || event.metaKey || event.altKey) return
    const key = String(event.key || '').toLowerCase()
    const press = (act) => onToolbarClick({ target: { closest: () => ({ dataset: { act } }) } })
    if (key === 'escape') {
      event.preventDefault()
      event.stopPropagation()
      close()
    } else if (key === '+' || key === '=') {
      event.preventDefault()
      press('bigger')
    } else if (key === '-') {
      event.preventDefault()
      press('smaller')
    } else if (key === 'w') {
      event.preventDefault()
      press('width')
    } else if (key === 't') {
      event.preventDefault()
      press('theme')
    } else if (key === 'f') {
      event.preventDefault()
      press('font')
    } else if (key === 'p') {
      event.preventDefault()
      press('print')
    }
  }

  function onScroll() {
    updateProgress()
    if (state.root) state.scrollTop = state.root.scrollTop || 0
    // Die Sitzung soll den aktuellen Stand kennen, nicht nur den beim Öffnen.
    // Bereits das Scroll-Ereignis meldet ihn; der Hauptprozess entprellt das
    // Sichern selbst.
    notify(true, false)
  }

  function updateProgress() {
    if (!state.root) return
    const max = state.root.scrollHeight - state.root.clientHeight
    const ratio = max > 0 ? Math.min(1, state.root.scrollTop / max) : 0
    const bar = state.root.querySelector('.nv-progress span')
    if (bar) bar.style.width = `${(ratio * 100).toFixed(1)}%`
  }

  function close() {
    if (!state.root) return { ok: true, open: false, prefs: { ...state.prefs }, scrollTop: state.scrollTop }
    const root = state.root
    state.scrollTop = root.scrollTop || 0
    document.removeEventListener('keydown', onKeyDown, true)
    root.removeEventListener('click', onToolbarClick)
    root.removeEventListener('scroll', onScroll)
    document.documentElement.style.overflow = state.savedOverflow
    root.remove()
    state.root = null
    state.article = null
    notify(false)
    return { ok: true, open: false, prefs: { ...state.prefs }, scrollTop: state.scrollTop }
  }

  function toggle() {
    if (state.root) return close()
    const candidate = pickCandidate()
    if (!candidate) {
      // Ehrlich sagen, woran es lag – statt eine leere Ansicht zu zeigen.
      const best = bestAttempt()
      return {
        ok: false,
        open: false,
        reason: 'no-article',
        detail: {
          textLength: best.length,
          required: best.required,
          paragraphs: best.paragraphs
        }
      }
    }
    const result = render(candidate)
    if (!result) {
      return {
        ok: false,
        open: false,
        reason: 'no-article',
        detail: { textLength: 0, required: 250, paragraphs: 0 }
      }
    }
    return result
  }

  /** Längster Textkandidat – nur für die Begründung, warum es nicht reicht. */
  function bestAttempt() {
    const nodes = document.querySelectorAll('article, main, section, div')
    let length = 0
    let paragraphs = 0
    const limit = Math.min(nodes.length, 400)
    for (let index = 0; index < limit; index += 1) {
      const node = nodes[index]
      const text = (node.textContent || '').replace(/\s+/g, ' ').trim().length
      if (text > length) {
        length = text
        paragraphs = node.querySelectorAll('p').length
      }
    }
    return { length, paragraphs, required: 400 }
  }

  window.__novaReader = {
    toggle,
    close,
    // EVE liest bei offenem Reader nur diese saubere Fassung, nie die Seite dahinter.
    text: () => (state.article ? String(state.article.innerText || state.article.textContent || '') : '')
  }

  return toggle()
}

function readerScript(prefs = null, scrollTop = 0) {
  const payload = JSON.stringify(prefs && typeof prefs === 'object' ? prefs : null)
  const scroll = Number(scrollTop) > 0 ? Math.round(Number(scrollTop)) : 0
  return `(${novaReaderInstaller.toString()})(${payload}, ${scroll})`
}

const READER_SCRIPT = readerScript()

module.exports = { READER_SCRIPT, readerScript }
