/** Kleine Helfer für die Oberfläche. */

export const $ = (selector, root = document) => root.querySelector(selector)
export const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector))

export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag)
  for (const [key, value] of Object.entries(props)) {
    if (key === 'class') node.className = value
    else if (key === 'text') node.textContent = value
    else if (key === 'html') node.innerHTML = value
    else if (key === 'dataset') Object.assign(node.dataset, value)
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2).toLowerCase(), value)
    else if (value === true) node.setAttribute(key, '')
    else if (value !== false && value != null) node.setAttribute(key, value)
  }
  for (const child of Array.isArray(children) ? children : [children]) {
    if (child == null || child === false) continue
    node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child)
  }
  return node
}

export function debounce(fn, delay = 120) {
  let timer = null
  return (...args) => {
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      timer = null
      fn(...args)
    }, delay)
  }
}

export function escapeHtml(text) {
  return String(text ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

export function hostOf(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}

export function prettyUrl(url) {
  if (!url) return ''
  if (url === 'about:newtab') return 'Neuer Tab'
  try {
    const parsed = new URL(url)
    if (parsed.protocol === 'file:') return 'Datei'
    if (parsed.protocol === 'data:') return 'Datenseite'
    let out = parsed.hostname.replace(/^www\./, '')
    if (parsed.port && parsed.port !== '80' && parsed.port !== '443') out += ':' + parsed.port
    let path = parsed.pathname
    try {
      path = decodeURIComponent(path)
    } catch {
      /* so lassen */
    }
    if (path && path !== '/') out += path
    if (parsed.search) out += parsed.search
    if (out.length > 90) out = out.slice(0, 88) + '…'
    return out
  } catch {
    return url
  }
}

export function letterOf(text) {
  const clean = String(text || '').replace(/^www\./, '').trim()
  return (clean[0] || '?').toUpperCase()
}

/** Farbe aus einem Text ableiten – für Buchstaben-Avatare. */
export function hueOf(text) {
  let hash = 0
  const value = String(text || '')
  for (let index = 0; index < value.length; index += 1) hash = (hash * 31 + value.charCodeAt(index)) % 360
  return hash
}

export function formatBytes(bytes) {
  const value = Number(bytes) || 0
  if (value < 1024) return `${value} B`
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(0)} KB`
  if (value < 1024 * 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(1)} MB`
  return `${(value / (1024 * 1024 * 1024)).toFixed(2)} GB`
}

export function formatTime(timestamp) {
  try {
    return new Date(timestamp).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

export function formatDate(timestamp) {
  try {
    return new Date(timestamp).toLocaleDateString('de-DE', { day: '2-digit', month: 'long', year: 'numeric' })
  } catch {
    return ''
  }
}

export function dayLabel(timestamp) {
  const date = new Date(timestamp)
  const today = new Date()
  const yesterday = new Date()
  yesterday.setDate(today.getDate() - 1)
  const same = (a, b) => a.toDateString() === b.toDateString()
  if (same(date, today)) return 'Heute'
  if (same(date, yesterday)) return 'Gestern'
  return date.toLocaleDateString('de-DE', { weekday: 'long', day: '2-digit', month: 'long', year: 'numeric' })
}

export function relativeTime(timestamp) {
  const diff = Date.now() - Number(timestamp || 0)
  if (diff < 60_000) return 'gerade eben'
  if (diff < 3_600_000) return `vor ${Math.round(diff / 60_000)} Min.`
  if (diff < 86_400_000) return `vor ${Math.round(diff / 3_600_000)} Std.`
  const days = Math.round(diff / 86_400_000)
  if (days === 1) return 'gestern'
  if (days < 30) return `vor ${days} Tagen`
  return formatDate(timestamp)
}

export function greeting() {
  const hour = new Date().getHours()
  if (hour < 5) return 'Gute Nacht'
  if (hour < 11) return 'Guten Morgen'
  if (hour < 14) return 'Mahlzeit'
  if (hour < 18) return 'Guten Tag'
  if (hour < 22) return 'Guten Abend'
  return 'Guten Abend'
}

export function faviconNode(url, favicon, size = 16) {
  if (favicon) {
    const image = document.createElement('img')
    image.className = 'favicon-image'
    image.width = size
    image.height = size
    image.alt = ''
    image.loading = 'lazy'
    image.referrerPolicy = 'no-referrer'
    image.src = favicon
    image.addEventListener('error', () => {
      image.replaceWith(faviconFallback(url, size))
    })
    return image
  }
  return faviconFallback(url, size)
}

export function faviconFallback(url, size = 16) {
  const host = hostOf(url) || (url === 'about:newtab' ? 'nova' : url) || '?'
  const node = document.createElement('span')
  node.className = 'favicon letter'
  node.style.width = `${size}px`
  node.style.height = `${size}px`
  node.style.fontSize = `${Math.max(9, Math.round(size * 0.62))}px`
  node.style.setProperty('--letter-hue', String(hueOf(host)))
  node.textContent = letterOf(host)
  return node
}

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}
