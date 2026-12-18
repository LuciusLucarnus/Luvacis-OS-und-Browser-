'use strict'

/**
 * Regelwerk für Nova Shields (Werbung & Tracking blocken).
 *
 * Bewusst klein und nachvollziehbar: Domain-Regeln, Pfad-/Teilstring-Regeln,
 * wenige Regexe, Ausnahmen mit @@ und Kosmetik-Regeln (##) für spätere Nutzung.
 * Unterstützt wird der übliche Teil von EasyList-/Hosts-Listen.
 */

const HOSTS_LINE_RE = /^(?:0\.0\.0\.0|127\.0\.0\.1|::1|::)\s+(\S+)/

class FilterEngine {
  constructor() {
    this.hosts = new Set()
    this.allowHosts = new Set()
    this.patterns = []
    this.allowPatterns = []
    this.regexes = []
    this.allowRegexes = []
    this.cosmetic = new Set()
    this.ruleCount = 0
    this.listNames = []
  }

  reset() {
    this.hosts.clear()
    this.allowHosts.clear()
    this.patterns = []
    this.allowPatterns = []
    this.regexes = []
    this.allowRegexes = []
    this.cosmetic.clear()
    this.ruleCount = 0
    this.listNames = []
  }

  /** @param {string} text @param {{name?:string}} [meta] */
  addList(text, meta = {}) {
    if (!text) return
    if (meta.name) this.listNames.push(meta.name)
    for (const line of String(text).split(/\r?\n/)) this.addRule(line)
  }

  addRule(rawLine) {
    let line = String(rawLine || '').trim()
    if (!line) return
    const first = line[0]
    if (first === '!' || first === '[' || first === '#' || first === ';') return

    // Kosmetik: domain##selector oder ##selector
    const cosmeticIdx = line.indexOf('##')
    if (cosmeticIdx > -1 && !line.includes('#@#')) {
      const selector = line.slice(cosmeticIdx + 2).trim()
      if (selector && !selector.includes('##')) this.cosmetic.add(selector)
      return
    }
    if (line.includes('#@#')) return

    let isException = false
    if (line.startsWith('@@')) {
      isException = true
      line = line.slice(2).trim()
      if (!line) return
    }

    // Options wie $script,third-party abschneiden (wir ignorieren die Bedingungen)
    const optionIdx = line.lastIndexOf('$')
    if (optionIdx > 0 && /^[a-z0-9_~,=-]+$/i.test(line.slice(optionIdx + 1))) {
      line = line.slice(0, optionIdx)
    }
    if (!line) return

    const hostsLine = HOSTS_LINE_RE.exec(line)
    if (hostsLine) {
      this.#addHost(hostsLine[1], isException)
      return
    }

    if (line.startsWith('||')) {
      const body = line.slice(2)
      const domainMatch = /^[^/^*$|]+/.exec(body)
      if (!domainMatch) return
      const domain = domainMatch[0].replace(/^\*\.?/, '').toLowerCase()
      const rest = body.slice(domainMatch[0].length).split('^')[0]
      const pathPart = rest.split('|')[0]
      if (!domain) return
      this.#addHost(domain, isException)
      const combined = (domain + pathPart).toLowerCase()
      if (pathPart && /[a-z0-9]/i.test(pathPart) && combined.length > 6) {
        this.#addPattern(combined, isException)
      }
      this.ruleCount++
      return
    }

    if (line.startsWith('|')) {
      const body = line.slice(1).replace(/\|+$/, '')
      if (body.length > 3) this.#addPattern(body.toLowerCase(), isException)
      return
    }

    // Regex in /.../ – nur wenn es wie ein Ausdruck aussieht
    if (line.length > 4 && line.startsWith('/') && line.endsWith('/')) {
      this.#addRegex(line.slice(1, -1), isException)
      return
    }

    if (line.startsWith('/')) {
      this.#addPattern(line.toLowerCase(), isException)
      return
    }

    if (line.includes('/') || line.includes('*') || line.includes('^')) {
      const cleaned = line.replace(/\^/g, '').replace(/\*/g, '')
      if (cleaned.length > 3) this.#addPattern(cleaned.toLowerCase(), isException)
      return
    }

    if (/^[a-z0-9.:-]+\.[a-z0-9-]+$/i.test(line)) {
      this.#addHost(line, isException)
    }
  }

  #addHost(host, isException) {
    const clean = String(host).trim().toLowerCase().replace(/^\*\.?/, '').replace(/^\.+/, '').replace(/\.+$/, '')
    if (!clean || clean.length < 3 || clean.includes(' ')) return
    if (isException) this.allowHosts.add(clean)
    else this.hosts.add(clean)
    this.ruleCount++
  }

  #addPattern(pattern, isException) {
    const clean = String(pattern).trim().toLowerCase()
    if (clean.length < 4) return
    if (isException) {
      if (!this.allowPatterns.includes(clean)) this.allowPatterns.push(clean)
    } else if (!this.patterns.includes(clean)) {
      this.patterns.push(clean)
    }
    this.ruleCount++
  }

  #addRegex(source, isException) {
    let re
    try {
      re = new RegExp(source, 'i')
    } catch {
      return
    }
    const bucket = isException ? this.allowRegexes : this.regexes
    if (bucket.length < 2000) bucket.push(re)
    this.ruleCount++
  }

  /** Prüft einen Hostname gegen die Domain-Listen (inklusive Eltern-Domains). */
  hostListed(host, set) {
    let current = String(host || '').toLowerCase().replace(/\.$/, '')
    if (!current) return false
    while (current) {
      if (set.has(current)) return true
      const dot = current.indexOf('.')
      if (dot === -1) break
      current = current.slice(dot + 1)
    }
    return false
  }

  /**
   * @param {{url:string, host?:string, resourceType?:string, isMainFrame?:boolean}} request
   * @returns {boolean} true = blocken
   */
  shouldBlock({ url, host, isMainFrame = false }) {
    if (!url) return false
    if (isMainFrame) return false
    if (!/^https?:/i.test(url)) return false
    const hostname = host || hostFromUrl(url)
    if (!hostname) return false
    if (this.allowHosts.size && this.hostListed(hostname, this.allowHosts)) return false
    const lower = url.toLowerCase()
    if (this.allowPatterns.length && this.allowPatterns.some((pattern) => lower.includes(pattern))) return false
    if (this.allowRegexes.length && this.allowRegexes.some((re) => re.test(url))) return false
    if (this.hosts.size && this.hostListed(hostname, this.hosts)) return true
    if (this.patterns.length && this.patterns.some((pattern) => lower.includes(pattern))) return true
    if (this.regexes.length && this.regexes.some((re) => re.test(url))) return true
    return false
  }

  get size() {
    return this.hosts.size + this.allowHosts.size + this.patterns.length + this.regexes.length
  }
}

function hostFromUrl(url) {
  try {
    return new URL(url).hostname
  } catch {
    return ''
  }
}

module.exports = { FilterEngine, hostFromUrl }
