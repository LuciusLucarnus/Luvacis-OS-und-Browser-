/**
 * Suchmaschinen für die Oberfläche.
 *
 * Die Vorlagen sind mit `src/main/lib/url.js` deckungsgleich – dort entscheidet
 * der Hauptprozess, wohin eine Suche geht. Die Oberfläche braucht dieselben
 * Daten für Startseite, Adresszeile und die Vorschau.
 * `test/engines.test.js` prüft, dass beide Listen nicht auseinanderlaufen.
 */

export const ENGINES = [
  {
    id: 'duckduckgo',
    label: 'DuckDuckGo',
    home: 'https://duckduckgo.com/',
    template: 'https://duckduckgo.com/?q=%s'
  },
  {
    id: 'startpage',
    label: 'Startpage',
    home: 'https://www.startpage.com/',
    template: 'https://www.startpage.com/sp/search?query=%s'
  },
  {
    id: 'google',
    label: 'Google',
    home: 'https://www.google.com/',
    template: 'https://www.google.com/search?q=%s'
  },
  {
    id: 'brave',
    label: 'Brave Search',
    home: 'https://search.brave.com/',
    template: 'https://search.brave.com/search?q=%s'
  },
  {
    id: 'ecosia',
    label: 'Ecosia',
    home: 'https://www.ecosia.org/',
    template: 'https://www.ecosia.org/search?q=%s'
  },
  {
    id: 'bing',
    label: 'Bing',
    home: 'https://www.bing.com/',
    template: 'https://www.bing.com/search?q=%s'
  },
  {
    id: 'qwant',
    label: 'Qwant',
    home: 'https://www.qwant.com/',
    template: 'https://www.qwant.com/?q=%s'
  }
]

export const CUSTOM_ENGINE = { id: 'custom', label: 'Eigene Suchmaschine' }

/** Name einer Suchmaschine – unbekannte Kennungen fallen auf DuckDuckGo zurück. */
export function engineLabel(id) {
  if (id === 'custom') return CUSTOM_ENGINE.label
  const found = ENGINES.find((engine) => engine.id === id)
  return found ? found.label : ENGINES[0].label
}

/**
 * Dieselbe Prüfung wie im Hauptprozess (`normalizeTemplate` in url.js):
 * fehlendes https:// wird ergänzt, ohne %s ist die Vorlage unbrauchbar.
 */
export function normalizeTemplate(raw) {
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

/** Baut die Suchadresse wie der Hauptprozess – inklusive eigener Vorlage. */
export function searchUrl(engineId, term, custom = null) {
  const template = engineId === 'custom' ? normalizeTemplate(custom && custom.template) : null
  if (template) return template.replace('%s', encodeURIComponent(String(term ?? '')))
  const engine = ENGINES.find((entry) => entry.id === engineId) || ENGINES[0]
  return engine.template.replace('%s', encodeURIComponent(String(term ?? '')))
}

/** Beschriftung der Suchzeile in den Vorschlägen. */
export function searchActionLabel(engineId) {
  return engineId === 'custom' ? 'Suchen' : `Mit ${engineLabel(engineId)} suchen`
}
