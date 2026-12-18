'use strict'

/**
 * Adress- und Suchlogik.
 *
 * Reine Funktionen ohne Electron-Abhängigkeit, damit sie in Node testbar sind.
 */

const SEARCH_ENGINES = {
  duckduckgo: {
    id: 'duckduckgo',
    label: 'DuckDuckGo',
    home: 'https://duckduckgo.com/',
    template: 'https://duckduckgo.com/?q=%s',
    host: 'duckduckgo.com'
  },
  startpage: {
    id: 'startpage',
    label: 'Startpage',
    home: 'https://www.startpage.com/',
    template: 'https://www.startpage.com/sp/search?query=%s',
    host: 'startpage.com'
  },
  google: {
    id: 'google',
    label: 'Google',
    home: 'https://www.google.com/',
    template: 'https://www.google.com/search?q=%s',
    host: 'google.com'
  },
  brave: {
    id: 'brave',
    label: 'Brave Search',
    home: 'https://search.brave.com/',
    template: 'https://search.brave.com/search?q=%s',
    host: 'search.brave.com'
  },
  ecosia: {
    id: 'ecosia',
    label: 'Ecosia',
    home: 'https://www.ecosia.org/',
    template: 'https://www.ecosia.org/search?q=%s',
    host: 'ecosia.org'
  },
  bing: {
    id: 'bing',
    label: 'Bing',
    home: 'https://www.bing.com/',
    template: 'https://www.bing.com/search?q=%s',
    host: 'bing.com'
  },
  qwant: {
    id: 'qwant',
    label: 'Qwant',
    home: 'https://www.qwant.com/',
    template: 'https://www.qwant.com/?q=%s',
    host: 'qwant.com'
  }
}

const DEFAULT_ENGINE = 'duckduckgo'

/** Parameter, die nur Tracking sind – Brave entfernt sie ebenfalls. */
const TRACKING_PARAMS = [
  /^utm_/i,
  /^fbclid$/i,
  /^gclid$/i,
  /^dclid$/i,
  /^msclkid$/i,
  /^yclid$/i,
  /^igshid$/i,
  /^mc_cid$/i,
  /^mc_eid$/i,
  /^ref_src$/i,
  /^ref_url$/i,
  /^at_medium$/i,
  /^at_campaign$/i,
  /^_hsenc$/i,
  /^_hsmi$/i,
  /^vero_id$/i,
  /^wickedid$/i,
  /^oly_enc_id$/i,
  /^oly_anon_id$/i
]

const SCHEME_RE = /^(https?|file|view-source|about|data|chrome|ftp|ws|wss|mailto|tel|sms|callto|webcal):/i
const LOCALHOST_RE = /^(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(:\d{1,5})?([/?#].*)?$/i
const EXTERNAL_SCHEME_RE = /^(mailto|tel|sms|callto|webcal):/i
const IPV4_RE = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(:\d{1,5})?([/?#].*)?$/
const DOMAIN_RE = /^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$/i

/**
 * Prüft eine eigene Such-Vorlage und ergänzt ein fehlendes https://.
 * Ohne %s (oder ohne gültige Adresse) ist die Vorlage unbrauchbar.
 * @returns {string|null} die benutzbare Vorlage oder null
 */
function normalizeTemplate(raw) {
  let text = String(raw ?? '').trim()
  if (!text || !text.includes('%s')) return null
  if (!/^[a-z][a-z0-9+.-]*:/i.test(text)) text = 'https://' + text
  if (!/^https?:\/\//i.test(text)) return null
  try {
    const probe = new URL(text.replace('%s', 'test'))
    if (!probe.hostname) return null
  } catch {
    return null
  }
  return text
}

function engineById(id, custom = null) {
  if (id === 'custom' && custom) {
    const template = normalizeTemplate(custom.template)
    if (template) {
      return {
        id: 'custom',
        label: 'Eigene Suchmaschine',
        home: template.replace('%s', ''),
        template,
        host: ''
      }
    }
  }
  return SEARCH_ENGINES[id] || SEARCH_ENGINES[DEFAULT_ENGINE]
}

/** Entfernt reine Tracking-Parameter aus einer Adresse. */
function stripTracking(rawUrl) {
  try {
    const url = new URL(rawUrl)
    let changed = false
    for (const key of [...url.searchParams.keys()]) {
      if (TRACKING_PARAMS.some((re) => re.test(key))) {
        url.searchParams.delete(key)
        changed = true
      }
    }
    return changed ? url.toString() : rawUrl
  } catch {
    return rawUrl
  }
}

function hasScheme(text) {
  return SCHEME_RE.test(text)
}

function looksLikeDomain(text) {
  if (!text || /\s/.test(text)) return false
  const host = text.split(/[/?#]/)[0]
  if (!host || host.includes('@')) return false
  if (host.startsWith('.') || host.endsWith('.')) return false
  if (!DOMAIN_RE.test(host)) return false
  const labels = host.split('.')
  if (labels.length < 2) return false
  const tld = labels[labels.length - 1]
  if (/^\d+$/.test(tld)) return false
  if (!/^[a-z]{2,24}$/i.test(tld) && !/^xn--[a-z0-9-]+$/i.test(tld)) return false
  return true
}

function isIpv4(text) {
  const m = IPV4_RE.exec(text)
  if (!m) return false
  return [m[1], m[2], m[3], m[4]].every((part) => Number(part) >= 0 && Number(part) <= 255)
}

/**
 * Macht aus einer Eingabe in der Adresszeile ein Ziel.
 * @returns {{kind:'url'|'search', url:string, term?:string, engine?:string}|null}
 */
function normalizeInput(raw, engineId = DEFAULT_ENGINE, custom = null, options = {}) {
  const text = String(raw ?? '').trim()
  if (!text) return null
  const clean = (url) => (options.strip === false ? url : stripTracking(url))

  const engine = engineById(engineId, custom)

  if (hasScheme(text)) {
    const external = EXTERNAL_SCHEME_RE.test(text)
    return external ? { kind: 'url', url: text, external: true } : { kind: 'url', url: clean(text) }
  }
  if (LOCALHOST_RE.test(text)) {
    return { kind: 'url', url: 'http://' + text }
  }
  if (isIpv4(text)) {
    return { kind: 'url', url: 'http://' + text }
  }
  if (looksLikeDomain(text)) {
    return { kind: 'url', url: 'https://' + clean(text) }
  }
  return {
    kind: 'search',
    url: engine.template.replace('%s', encodeURIComponent(text)),
    term: text,
    engine: engine.id
  }
}

function parseUrl(raw) {
  try {
    return new URL(raw)
  } catch {
    return null
  }
}

function hostOf(rawUrl) {
  const url = parseUrl(rawUrl)
  if (url) return url.hostname
  return ''
}

function originOf(rawUrl) {
  const url = parseUrl(rawUrl)
  if (!url) return ''
  if (url.protocol === 'file:') return 'file://'
  return `${url.protocol}//${url.host}`
}

function isHttpUrl(rawUrl) {
  return /^https?:\/\//i.test(String(rawUrl || ''))
}

function isInternalUrl(rawUrl) {
  const text = String(rawUrl || '')
  return text === 'about:newtab' || text === 'nova://newtab'
}

function safeDecode(text) {
  try {
    return decodeURIComponent(text)
  } catch {
    return text
  }
}

/** Kurze, lesbare Form einer Adresse (ohne Protokoll, ohne www). */
function prettyUrl(rawUrl) {
  const text = String(rawUrl || '')
  if (!text) return ''
  if (isInternalUrl(text)) return 'Neuer Tab'
  const url = parseUrl(text)
  if (!url) return text
  if (url.protocol === 'file:') return 'Datei'
  if (url.protocol === 'data:') return 'Datenseite'
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return text
  let out = url.hostname.replace(/^www\./i, '')
  if (url.port && url.port !== '80' && url.port !== '443') out += ':' + url.port
  const path = safeDecode(url.pathname)
  const search = safeDecode(url.search)
  if (path && path !== '/') out += path
  if (search) out += search
  if (out.length > 90) out = out.slice(0, 88) + '…'
  return out
}

/** Für Listen/Verlauf: Domain inklusive Subdomain. */
function displayHost(rawUrl) {
  const host = hostOf(rawUrl)
  return host.replace(/^www\./i, '')
}

function sameSite(a, b) {
  const hostA = hostOf(a)
  const hostB = hostOf(b)
  if (!hostA || !hostB) return false
  return hostA === hostB || hostA.endsWith('.' + hostB) || hostB.endsWith('.' + hostA)
}

module.exports = {
  SEARCH_ENGINES,
  DEFAULT_ENGINE,
  TRACKING_PARAMS,
  engineById,
  normalizeTemplate,
  stripTracking,
  looksLikeDomain,
  normalizeInput,
  parseUrl,
  hostOf,
  originOf,
  isHttpUrl,
  isInternalUrl,
  prettyUrl,
  displayHost,
  sameSite
}
