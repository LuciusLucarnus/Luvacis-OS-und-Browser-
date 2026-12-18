/**
 * Vorschau-Modus.
 *
 * Wird nur geladen, wenn die Oberfläche in einem normalen Browser läuft
 * (also ohne Electron). Sie verhält sich wie der Hauptprozess, arbeitet aber
 * mit Beispieldaten – damit man das Design und die Bedienung ansehen kann.
 */

import { ENGINES, searchUrl, searchActionLabel, normalizeTemplate } from '../js/engines.js?v=1.15.0'

const DEMO_TABS = [
  {
    id: 1,
    url: 'https://kuestenwache.example/magazin/nordsee-im-herbst',
    title: 'Nordsee im Herbst – Küstenwache Magazin',
    demoScene: 'magazin',
    groupId: 1,
    favicon: ''
  },
  {
    id: 2,
    url: 'https://notizen.example/uebersicht',
    title: 'Übersicht – Lucavis Notizen',
    demoScene: 'app',
    groupId: 1,
    favicon: ''
  },
  {
    id: 3,
    url: 'https://werkstatt.example/kollektion/herbst',
    title: 'Herbstkollektion – Werkstatt',
    demoScene: 'shop',
    favicon: ''
  },
  { id: 4, url: 'about:newtab', title: 'Neuer Tab', internal: true, favicon: '' }
]

const DEMO_GROUPS = [{ id: 1, name: 'Recherche', color: '#14b8a6', collapsed: false }]

const DEMO_HISTORY = [
  { url: 'https://kuestenwache.example/magazin/nordsee-im-herbst', title: 'Nordsee im Herbst – Küstenwache Magazin', visitedAt: Date.now() - 1000 * 60 * 12, visits: 4 },
  { url: 'https://notizen.example/uebersicht', title: 'Übersicht – Lucavis Notizen', visitedAt: Date.now() - 1000 * 60 * 48, visits: 7 },
  { url: 'https://werkstatt.example/kollektion/herbst', title: 'Herbstkollektion – Werkstatt', visitedAt: Date.now() - 1000 * 60 * 90, visits: 2 },
  { url: 'https://wiki.example/reader-modus', title: 'Reader-Modus erklärt – Wiki', visitedAt: Date.now() - 1000 * 60 * 60 * 5, visits: 1 },
  { url: 'https://radio.example/live', title: 'Radio Nordsee – live', visitedAt: Date.now() - 1000 * 60 * 60 * 26, visits: 3 },
  { url: 'https://karten.example/nordsee', title: 'Karten der Nordseeküste', visitedAt: Date.now() - 1000 * 60 * 60 * 27, visits: 5 },
  { url: 'https://forum.example/thema/werkstatt', title: 'Werkstatt-Forum – Thema: Holz', visitedAt: Date.now() - 1000 * 60 * 60 * 50, visits: 2 },
  { url: 'https://rezepte.example/fischsuppe', title: 'Fischsuppe mit Dill – Rezepte', visitedAt: Date.now() - 1000 * 60 * 60 * 52, visits: 1 }
]

const DEMO_BOOKMARKS = [
  { id: 'bm1', url: 'https://kuestenwache.example/', title: 'Küstenwache Magazin', bar: true, folder: '', addedAt: Date.now() - 86400000 * 4 },
  { id: 'bm2', url: 'https://notizen.example/', title: 'Lucavis Notizen', bar: true, folder: 'Arbeit', addedAt: Date.now() - 86400000 * 9 },
  { id: 'bm3', url: 'https://forum.example/thema/werkstatt', title: 'Werkstatt-Forum', bar: true, folder: 'Hobby', addedAt: Date.now() - 86400000 * 12 },
  { id: 'bm4', url: 'https://radio.example/live', title: 'Radio Nordsee', bar: false, folder: 'Hobby', addedAt: Date.now() - 86400000 * 20 },
  { id: 'bm5', url: 'https://rezepte.example/fischsuppe', title: 'Fischsuppe mit Dill', bar: false, folder: 'Küche', addedAt: Date.now() - 86400000 * 30 }
]

const DEMO_DOWNLOADS = [
  {
    id: 'dl1',
    url: 'https://kuestenwache.example/magazin/nordsee-im-herbst',
    filename: 'Kuestenwache-Herbst.pdf',
    path: '/Downloads/Kuestenwache-Herbst.pdf',
    mime: 'application/pdf',
    total: 4_600_000,
    received: 4_600_000,
    state: 'completed',
    paused: false,
    startedAt: Date.now() - 1000 * 60 * 14,
    doneAt: Date.now() - 1000 * 60 * 13
  },
  {
    id: 'dl2',
    url: 'https://werkstatt.example/kollektion/herbst',
    filename: 'Kollektion-Herbst.zip',
    path: '/Downloads/Kollektion-Herbst.zip',
    mime: 'application/zip',
    total: 18_400_000,
    received: 6_900_000,
    state: 'progress',
    paused: false,
    startedAt: Date.now() - 1000 * 60 * 2
  }
]

const DEFAULT_SETTINGS = {
  theme: 'dark',
  accent: 'violet',
  searchEngine: 'duckduckgo',
  customEngine: { template: '', label: 'Eigene Suchmaschine' },
  shields: true,
  httpsFirst: true,
  stripTracking: true,
  suspendTabs: true,
  suspendAfterMinutes: 30,
  bookmarkBar: true,
  sidebar: 'tabs',
  restoreSession: true,
  spellcheck: true,
  tabPreviews: true,
  reader: { theme: 'dark', size: 1.05, wide: false, font: 'serif' },
  ambient: { motion: true, sound: 'off', volume: 0.25, exitDelayMs: 4000 },
  downloadsFolder: '',
  panelUrl: '',
  lists: [],
  disabledSites: [],
  extensions: []
}

function targetOf(query, engine = 'duckduckgo', customEngine = null) {
  const q = String(query || '').trim()
  if (/^https?:\/\//i.test(q)) return { kind: 'url', url: q }
  if (/^[a-z0-9-]+(\.[a-z0-9-]+)+([/?#].*)?$/i.test(q) && !/\s/.test(q)) return { kind: 'url', url: `https://${q}` }
  return { kind: 'search', url: searchUrl(engine, q, customEngine) }
}

export function createDemoApi() {
  const listeners = new Map()
  const settings = { ...DEFAULT_SETTINGS, lists: [], sendDnt: true }
  const bookmarks = DEMO_BOOKMARKS.map((entry) => ({ ...entry }))
  const history = DEMO_HISTORY.map((entry) => ({ ...entry }))
  const downloads = DEMO_DOWNLOADS.map((entry) => ({ ...entry }))
  const groups = DEMO_GROUPS.map((entry) => ({ ...entry }))
  const apps = []
  const captures = []
  /** Kleine Vorschau-Karte für den Vorschau-Modus (in der App: echter JPEG-Snapshot). */
  function demoScreenshot(tab) {
    const host = (() => {
      try {
        return new URL(tab.url).hostname.replace(/^www\./, '')
      } catch {
        return 'nova'
      }
    })()
    const label = String(tab.title || host).replace(/[<>&]/g, '').slice(0, 42)
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="420" height="264"><rect width="420" height="264" fill="#12161f"/><rect x="0" y="0" width="420" height="28" fill="#1b2230"/><circle cx="16" cy="14" r="4" fill="#ef4444"/><circle cx="30" cy="14" r="4" fill="#eab308"/><circle cx="44" cy="14" r="4" fill="#22c55e"/><text x="20" y="72" fill="#e9edf6" font-family="system-ui" font-size="18">${label}</text><text x="20" y="100" fill="#98a2b8" font-family="system-ui" font-size="13">${host}</text><rect x="20" y="124" width="380" height="10" rx="4" fill="#232b3b"/><rect x="20" y="146" width="330" height="10" rx="4" fill="#232b3b"/><rect x="20" y="168" width="360" height="10" rx="4" fill="#232b3b"/><rect x="20" y="196" width="120" height="26" rx="6" fill="#8b7bff"/><text x="20" y="243" fill="#6b7688" font-family="system-ui" font-size="11">Vorschau-Modus · Beispieldaten</text></svg>`
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
  }
  // Vorschau-Timer für kurz aufgeklappte Gruppen (wie im Hauptprozess).
  const groupPreviews = new Map()
  const tabs = DEMO_TABS.map((entry) => ({
    loading: false,
    muted: false,
    audible: false,
    pinned: false,
    suspended: false,
    internal: !!entry.internal,
    canGoBack: entry.id !== 1,
    canGoForward: false,
    zoom: 1,
    error: false,
    ...entry
  }))
  let activeTabId = 1
  let splitTabId = null

  /** Gruppen bleiben ein Block – dieselbe Regel wie keepGroupsTogether im Hauptprozess. */
  function keepGroupsTogether() {
    const result = []
    const placed = new Set()
    for (const tab of tabs) {
      if (!tab.groupId) {
        result.push(tab)
        continue
      }
      if (placed.has(tab.groupId)) continue
      placed.add(tab.groupId)
      for (const member of tabs) if (member.groupId === tab.groupId) result.push(member)
    }
    tabs.splice(0, tabs.length, ...result)
  }

  /*
   * Nur für die Vorschau: Tabs und Gruppen überleben einen Reload, solange die
   * Registerkarte offen bleibt (sessionStorage). In der Desktop-App übernimmt
   * das die Sitzungswiederherstellung im Hauptprozess.
   */
  const DEMO_KEY = 'nova-demo-state'

  function restoreDemoState() {
    let data = null
    try {
      data = JSON.parse(sessionStorage.getItem(DEMO_KEY) || 'null')
    } catch {
      return
    }
    if (!data || !Array.isArray(data.tabs) || !data.tabs.length || !Array.isArray(data.groups)) return
    const usable = data.tabs.every(
      (tab) => tab && Number.isFinite(tab.id) && typeof tab.url === 'string' && typeof tab.title === 'string'
    )
    if (!usable) return
    const restoredGroups = data.groups.filter((group) => group && Number.isFinite(group.id))
    const groupIds = new Set(restoredGroups.map((group) => group.id))
    // Verweise auf nicht mehr vorhandene Gruppen fallen auf „ohne Gruppe“ zurück.
    const restoredTabs = data.tabs.map((tab) => (groupIds.has(tab.groupId) ? tab : { ...tab, groupId: null }))
    tabs.splice(0, tabs.length, ...restoredTabs)
    groups.splice(0, groups.length, ...restoredGroups)
    activeTabId = data.tabs.some((tab) => tab.id === data.activeTabId) ? data.activeTabId : restoredTabs[0].id
    if (data.settings && typeof data.settings === 'object') Object.assign(settings, data.settings)
    if (!Array.isArray(settings.lists)) settings.lists = []
    if (!Array.isArray(settings.disabledSites)) settings.disabledSites = []
    if (!settings.customEngine || typeof settings.customEngine !== 'object') {
      settings.customEngine = { template: '', label: 'Eigene Suchmaschine' }
    }
    // Unbekannte oder unbrauchbare Suchmaschine fällt sichtbar auf DuckDuckGo zurück.
    const engineOk =
      settings.searchEngine === 'custom'
        ? !!normalizeTemplate(settings.customEngine.template)
        : ENGINES.some((entry) => entry.id === settings.searchEngine)
    if (!engineOk) settings.searchEngine = 'duckduckgo'
  }

  function saveDemoState() {
    try {
      sessionStorage.setItem(DEMO_KEY, JSON.stringify({ tabs, groups, activeTabId, settings }))
    } catch {
      /* Ohne Speicher läuft die Vorschau trotzdem. */
    }
  }

  restoreDemoState()
  let notes = 'Ideen für den Herbst:\n\n– Werkstatt aufräumen\n– Fischsuppe mit Dill kochen\n– Artikel über den Reader-Modus fertig schreiben'
  const ui = { sidebar: 'tabs', bookmarkBar: true, findOpen: false, findQuery: '', findMatches: 0, findActive: 0 }
  let blocked = 1247

  function emit(type, payload) {
    for (const listener of listeners.get(type) || []) {
      try {
        listener(payload)
      } catch (err) {
        console.error(`[demo] ${type}`, err)
      }
    }
  }

  function snapshot() {
    return {
      windowId: 1,
      isPrivate: false,
      platform: 'win32',
      maximized: false,
      fullscreen: false,
      chromeHidden: false,
      activeTabId,
      splitTabId,
      tabs: tabs.map((tab) => ({
        id: tab.id,
        title: tab.title,
        url: tab.url,
        favicon: tab.favicon || '',
        loading: tab.loading,
        muted: tab.muted,
        audible: tab.audible,
        pinned: tab.pinned,
        internal: tab.internal,
        suspended: tab.suspended,
        canGoBack: tab.canGoBack,
        canGoForward: tab.canGoForward,
        zoom: tab.zoom,
        error: tab.error,
        groupId: tab.groupId || null,
        demoScene: tab.demoScene || '',
        reader: !!tab.reader,
        hasPreview: !!tab.hasPreview
      })),
      groups: groups.map((group) => ({ ...group })),
      settings: { ...settings, lists: settings.lists },
      ui: { ...ui },
      stats: {
        total: blocked,
        session: 12,
        site: 12,
        enabled: settings.shields && !settings.disabledSites.includes('kuestenwache.example'),
        siteEnabled: !settings.disabledSites.includes('kuestenwache.example'),
        global: settings.shields,
        rules: 403
      },
      panel: { url: settings.panelUrl, title: '', loading: false },
      downloadCount: downloads.filter((entry) => entry.state === 'progress').length,
      downloadHint: downloads.some((entry) => entry.state === 'progress')
        ? {
            active: downloads.filter((entry) => entry.state === 'progress').length,
            percent: 38,
            text: `${downloads.find((entry) => entry.state === 'progress')?.filename || 'Download'} · 38 %`
          }
        : { active: 0, percent: 100, text: 'Keine Downloads' },
      apps: apps.map((entry) => ({ ...entry })),
      closedCount: 3,
      bookmarkCount: bookmarks.length,
      historyCount: history.length,
      version: '1.15.0 (Vorschau)'
    }
  }

  function refresh() {
    saveDemoState()
    emit('state', snapshot())
  }

  function notAvailable(text = 'Im Vorschau-Modus nicht verfügbar – in der Desktop-App schon.') {
    emit('toast', { text, tone: 'info' })
    return { ok: false, demo: true }
  }

  function activeTab() {
    return tabs.find((tab) => tab.id === activeTabId) || null
  }

  const DEMO_HOSTS = {
    'kuestenwache.example': 'magazin',
    'notizen.example': 'app',
    'werkstatt.example': 'shop'
  }

  /** Nur bekannte Beispielseiten zeigen ihre Szene, alles andere die Vorschau-Hinweisseite. */
  function sceneFor(url) {
    try {
      return DEMO_HOSTS[new URL(url).hostname] || 'extern'
    } catch {
      return 'extern'
    }
  }

  function openTab(url) {
    const target = targetOf(url, settings.searchEngine, settings.customEngine)
    const tab = activeTab()
    if (!tab) {
      const fresh = {
        id: Math.max(...tabs.map((entry) => entry.id)) + 1,
        url: target.url,
        title: target.kind === 'search' ? 'Suche' : target.url.replace(/^https?:\/\//, ''),
        internal: false,
        demoScene: sceneFor(target.url),
        canGoBack: false,
        canGoForward: false,
        zoom: 1,
        loading: false,
        muted: false,
        audible: false,
        pinned: false,
        suspended: false,
        error: false
      }
      tabs.push(fresh)
      activeTabId = fresh.id
      refresh()
      return
    }
    // Wie in der App: Die Adresszeile navigiert den aktiven Tab – auch vom
    // „Neuen Tab“ aus. Kein zusätzlicher Tab, keine zweite Startseite.
    if (target.kind === 'url' && target.url === 'about:newtab') {
      tab.url = 'about:newtab'
      tab.title = 'Neuer Tab'
      tab.internal = true
      tab.demoScene = ''
      tab.canGoBack = false
    } else {
      tab.url = target.url
      tab.title = target.kind === 'search' ? 'Suche' : target.url.replace(/^https?:\/\//, '')
      tab.internal = false
      tab.demoScene = sceneFor(target.url)
      tab.canGoBack = true
    }
    refresh()
  }

  function localSuggest(query) {
    const q = String(query || '').trim()
    if (!q) return []
    const items = []
    const seen = new Set()
    const push = (item) => {
      const key = (item.url || '').toLowerCase()
      if (key && seen.has(key)) return
      if (key) seen.add(key)
      items.push(item)
    }
    const target = targetOf(q, settings.searchEngine, settings.customEngine)
    if (target.kind === 'url') {
      push({ kind: 'nav', title: target.url.replace(/^https?:\/\//, ''), subtitle: target.url, url: target.url, hint: 'Öffnen' })
    } else {
      push({ kind: 'search', title: q, subtitle: searchActionLabel(settings.searchEngine), url: target.url, hint: 'Suchen' })
    }
    const lower = q.toLowerCase()
    for (const tab of tabs) {
      if (tab.internal) continue
      if (tab.title.toLowerCase().includes(lower) || tab.url.toLowerCase().includes(lower)) {
        push({ kind: 'tab', id: tab.id, title: tab.title, subtitle: tab.url, url: tab.url, hint: 'Tab' })
      }
    }
    for (const bookmark of bookmarks) {
      if (bookmark.title.toLowerCase().includes(lower)) {
        push({ kind: 'bookmark', title: bookmark.title, subtitle: bookmark.url, url: bookmark.url, hint: 'Lesezeichen' })
      }
    }
    for (const entry of history) {
      if (entry.title.toLowerCase().includes(lower)) {
        push({ kind: 'history', title: entry.title, subtitle: entry.url, url: entry.url, hint: 'Verlauf' })
      }
    }
    return items.slice(0, 9)
  }

  const handlers = {
    'state.get': () => snapshot(),

    'nav.suggest': ({ query }) => localSuggest(query),
    'nav.go': ({ input }) => {
      openTab(input)
      return { ok: true }
    },
    'nav.back': () => {
      const tab = activeTab()
      if (tab) tab.canGoBack = false
      refresh()
      return { ok: true }
    },
    'nav.forward': () => ({ ok: true }),
    'nav.reload': () => {
      const tab = activeTab()
      if (tab) {
        tab.loading = true
        refresh()
        setTimeout(() => {
          tab.loading = false
          refresh()
        }, 700)
      }
      return { ok: true }
    },
    'nav.stop': () => ({ ok: true }),
    'nav.home': () => {
      openTab('about:newtab')
      return { ok: true }
    },

    'tabs.create': ({ url = 'about:newtab', activate = true } = {}) => {
      const id = Math.max(0, ...tabs.map((entry) => entry.id)) + 1
      if (url === 'about:newtab') {
        tabs.push({
          id,
          url: 'about:newtab',
          title: 'Neuer Tab',
          internal: true,
          demoScene: '',
          canGoBack: false,
          canGoForward: false,
          zoom: 1,
          loading: false,
          muted: false,
          audible: false,
          pinned: false,
          suspended: false,
          error: false
        })
        if (activate) activeTabId = id
      } else {
        tabs.push({
          id,
          url,
          title: url.replace(/^https?:\/\//, ''),
          internal: false,
          demoScene: sceneFor(url),
          canGoBack: false,
          canGoForward: false,
          zoom: 1,
          loading: false,
          muted: false,
          audible: false,
          pinned: false,
          suspended: false,
          error: false
        })
        if (activate) activeTabId = id
      }
      refresh()
      return { id }
    },
    'tabs.close': ({ id }) => {
      const index = tabs.findIndex((tab) => tab.id === id)
      if (index === -1) return { ok: false }
      tabs.splice(index, 1)
      if (!tabs.length) {
        tabs.push({
          id: Math.max(0, ...tabs.map((entry) => entry.id)) + 1,
          url: 'about:newtab',
          title: 'Neuer Tab',
          internal: true,
          demoScene: '',
          canGoBack: false,
          canGoForward: false,
          zoom: 1,
          loading: false,
          muted: false,
          audible: false,
          pinned: false,
          suspended: false,
          error: false
        })
      }
      if (activeTabId === id) activeTabId = tabs[Math.min(index, tabs.length - 1)].id
      for (const group of [...groups]) {
        if (!tabs.some((tab) => tab.groupId === group.id)) groups.splice(groups.indexOf(group), 1)
      }
      refresh()
      return { ok: true }
    },
    'tabs.activate': ({ id }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (tab) {
        activeTabId = id
        // Wie in der App: Wer in die kurz geöffnete Gruppe wechselt, hält sie offen.
        if (tab.groupId && groupPreviews.has(tab.groupId)) {
          clearTimeout(groupPreviews.get(tab.groupId))
          groupPreviews.delete(tab.groupId)
        }
        refresh()
      }
      return { ok: true }
    },
    'tabs.duplicate': ({ id }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (!tab) return { ok: false }
      return handlers['tabs.create']({ url: tab.internal ? 'about:newtab' : tab.url })
    },
    'tabs.move': ({ id, index }) => {
      const from = tabs.findIndex((tab) => tab.id === id)
      if (from === -1) return { ok: false }
      const [tab] = tabs.splice(from, 1)
      tabs.splice(index, 0, tab)
      keepGroupsTogether()
      refresh()
      return { ok: true }
    },
    'tabs.reorder': ({ ids }) => {
      const ordered = ids.map((id) => tabs.find((tab) => tab.id === id)).filter(Boolean)
      tabs.length = 0
      tabs.push(...ordered)
      keepGroupsTogether()
      refresh()
      return { ok: true }
    },
    'tabs.mute': ({ id }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (tab) tab.muted = !tab.muted
      refresh()
      return { ok: true }
    },
    'tabs.pin': ({ id }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (!tab) return { ok: false }
      tab.pinned = !tab.pinned
      // Wie in der App: angeheftete Tabs stehen vorn und verlassen die Gruppe.
      if (tab.pinned) {
        tab.groupId = null
        tabs.splice(tabs.indexOf(tab), 1)
        tabs.unshift(tab)
        for (const group of [...groups]) {
          if (!tabs.some((other) => other.groupId === group.id)) groups.splice(groups.indexOf(group), 1)
        }
        keepGroupsTogether()
      }
      refresh()
      return { ok: true }
    },
    'tabs.sleep': ({ id }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (tab) tab.suspended = true
      refresh()
      return { ok: true }
    },
    'tabs.new': () => {
      openTab('about:newtab')
      return { ok: true }
    },
    'tabs.split': () => {
      if (splitTabId) {
        splitTabId = null
      } else {
        const candidate = tabs.find((tab) => tab.id !== activeTabId && !tab.internal)
        splitTabId = candidate ? candidate.id : null
      }
      refresh()
      return { ok: true }
    },
    'tabs.contextMenu': () => notAvailable('Kontextmenüs sind nativ – in der Vorschau nicht verfügbar.'),
    'tabs.newMenu': () => notAvailable('Das Plus-Menü ist in der Desktop-App ein natives Menü.'),
    'tabs.groupNew': ({ ids, name, color }) => {
      const members = (Array.isArray(ids) && ids.length ? ids : [activeTabId])
        .map((id) => tabs.find((tab) => tab.id === id))
        .filter(Boolean)
      if (!members.length) return { ok: false }
      const group = {
        id: Math.max(0, ...groups.map((entry) => entry.id)) + 1,
        name: name || `Gruppe ${groups.length + 1}`,
        color: color || '#3b82f6',
        collapsed: false
      }
      groups.push(group)
      for (const tab of members) tab.groupId = group.id
      keepGroupsTogether()
      refresh()
      return { ok: true, group }
    },
    'tabs.groupUpdate': ({ id, patch = {} }) => {
      const group = groups.find((entry) => entry.id === id)
      if (!group) return { ok: false }
      if (patch.name) group.name = patch.name
      if (patch.color) group.color = patch.color
      refresh()
      return { ok: true, group }
    },
    'tabs.groupSet': ({ id, groupId, dock, expand }) => {
      const tab = tabs.find((entry) => entry.id === id)
      if (!tab) return { ok: false }
      const group = groupId ? groups.find((entry) => entry.id === groupId) : null
      tab.groupId = group ? group.id : null
      if (group && dock) {
        const last = [...tabs].reverse().find((entry) => entry.groupId === group.id && entry.id !== tab.id)
        if (last) {
          tabs.splice(tabs.indexOf(tab), 1)
          tabs.splice(tabs.indexOf(last) + 1, 0, tab)
        }
      }
      // Gruppen bleiben ein Block – wie im Hauptprozess, auch beim Beitreten.
      keepGroupsTogether()
      for (const entry of [...groups]) {
        if (!tabs.some((other) => other.groupId === entry.id)) groups.splice(groups.indexOf(entry), 1)
      }
      // Zugeklappte Gruppe nach dem Ablegen kurz zeigen, dann wieder zuklappen.
      if (group && expand && (group.collapsed || groupPreviews.has(group.id))) {
        group.collapsed = false
        clearTimeout(groupPreviews.get(group.id))
        groupPreviews.set(
          group.id,
          setTimeout(() => {
            groupPreviews.delete(group.id)
            const current = groups.find((entry) => entry.id === group.id)
            if (!current) return
            current.collapsed = true
            refresh()
          }, 1800)
        )
      }
      refresh()
      return { ok: true, groupId: tab.groupId }
    },
    'tabs.groupCollapse': ({ id }) => {
      const group = groups.find((entry) => entry.id === id)
      if (!group) return { ok: false }
      // Eigener Klick beendet eine laufende Vorschau.
      const preview = groupPreviews.get(group.id)
      if (preview) clearTimeout(preview)
      groupPreviews.delete(group.id)
      group.collapsed = !group.collapsed
      refresh()
      return { ok: true }
    },
    'tabs.groupMenu': () => notAvailable('Das Gruppen-Menü ist nativ – in der App per Rechtsklick auf den Chip.'),

    'win.minimize': () => notAvailable('Fensterknöpfe gibt es nur in der App.'),
    'win.maximize': () => notAvailable('Fensterknöpfe gibt es nur in der App.'),
    'win.close': () => notAvailable('Schließen gibt es nur in der App.'),
    'win.new': () => notAvailable('Neue Fenster gibt es nur in der App.'),
    'win.menu': () => notAvailable('Das Hauptmenü ist in der App ein natives Menü.'),
    'win.sidebar': ({ kind }) => {
      ui.sidebar = kind || null
      settings.sidebar = ui.sidebar
      refresh()
      return { ok: true }
    },
    'win.bookmarkBar': ({ open }) => {
      ui.bookmarkBar = !!open
      settings.bookmarkBar = ui.bookmarkBar
      refresh()
      return { ok: true }
    },
    'win.panel': ({ url }) => {
      settings.panelUrl = url || ''
      ui.sidebar = url ? 'panel' : null
      refresh()
      return { ok: true }
    },
    'win.panelReload': () => notAvailable('Das Web-Panel braucht die echte Engine.'),
    'win.panelToTab': () => {
      if (settings.panelUrl) openTab(settings.panelUrl)
      return { ok: true }
    },

    'page.find': () => ({ ok: true }),
    'page.findStop': () => ({ ok: true }),
    'page.zoom': () => notAvailable('Zoom wirkt in der App auf echte Seiten.'),
    'page.reader': () => notAvailable('Der Reader arbeitet auf echten Artikeln.'),
    'page.screenshot': () => notAvailable('Screenshots schreibt die App in den Download-Ordner.'),
    'page.print': () => notAvailable('Drucken gibt es nur in der App.'),
    'page.save': () => notAvailable('Seiten speichern gibt es nur in der App.'),
    'page.viewSource': () => notAvailable('Quelltext gibt es nur in der App.'),
    'page.devtools': () => notAvailable('Entwicklerwerkzeuge gibt es nur in der App.'),
    'page.copyUrl': () => {
      const tab = activeTab()
      if (tab) navigator.clipboard?.writeText(tab.url).catch(() => {})
      return { ok: true }
    },

    'bookmarks.list': () => bookmarks.map((entry) => ({ ...entry })),
    'bookmarks.menu': () => notAvailable('Kontextmenüs sind nativ – in der Vorschau nicht verfügbar.'),
    'bookmarks.add': ({ url, title, bar }) => {
      if (!url) return { ok: false }
      const existing = bookmarks.find((entry) => entry.url === url)
      if (existing) return { ok: true, id: existing.id, existing: true }
      const entry = { id: `bm-${Date.now()}`, url, title: title || url, bar: !!bar, folder: '', addedAt: Date.now() }
      bookmarks.push(entry)
      refresh()
      return { ok: true, id: entry.id }
    },
    'bookmarks.remove': ({ id }) => {
      const index = bookmarks.findIndex((entry) => entry.id === id)
      if (index >= 0) bookmarks.splice(index, 1)
      refresh()
      return { ok: true }
    },
    'bookmarks.update': ({ id, patch }) => {
      const entry = bookmarks.find((bookmark) => bookmark.id === id)
      if (entry && patch) Object.assign(entry, patch)
      refresh()
      return { ok: true }
    },
    'bookmarks.toggleBar': () => ({ ok: true }),
    'bookmarks.import': () => notAvailable('Import braucht einen Dateidialog.'),
    'bookmarks.export': () => notAvailable('Export braucht einen Dateidialog.'),

    'history.list': ({ query = '', limit = 500 } = {}) => {
      const needle = String(query).toLowerCase()
      return history
        .filter((entry) => !needle || entry.url.toLowerCase().includes(needle) || entry.title.toLowerCase().includes(needle))
        .slice(0, limit)
        .map((entry) => ({ ...entry }))
    },
    'history.remove': ({ url, visitedAt }) => {
      const index = history.findIndex((entry) => entry.url === url && (!visitedAt || entry.visitedAt === visitedAt))
      if (index >= 0) history.splice(index, 1)
      return { ok: true }
    },
    'history.clear': () => {
      history.length = 0
      return { ok: true }
    },
    'history.topSites': () => {
      const map = new Map()
      for (const entry of history) {
        let host = ''
        try {
          host = new URL(entry.url).hostname.replace(/^www\./, '')
        } catch {
          host = entry.url
        }
        const current = map.get(host)
        if (current) current.visits += entry.visits || 1
        else map.set(host, { host, url: entry.url, title: entry.title, visits: entry.visits || 1 })
      }
      return [...map.values()].sort((a, b) => b.visits - a.visits).slice(0, 10)
    },

    'downloads.list': () => downloads.map((entry) => ({ ...entry })),
    'downloads.open': () => notAvailable('Dateien öffnet nur die App.'),
    'downloads.reveal': () => notAvailable('Ordner öffnet nur die App.'),
    'downloads.pause': ({ id }) => {
      const entry = downloads.find((item) => item.id === id)
      if (entry) entry.state = 'paused'
      return { ok: true }
    },
    'downloads.resume': ({ id }) => {
      const entry = downloads.find((item) => item.id === id)
      if (entry) entry.state = 'progress'
      return { ok: true }
    },
    'downloads.cancel': ({ id }) => {
      const index = downloads.findIndex((item) => item.id === id)
      if (index >= 0) downloads.splice(index, 1)
      return { ok: true }
    },
    'downloads.retry': ({ id }) => {
      const entry = downloads.find((item) => item.id === id)
      if (!entry) return { ok: false, error: 'Download nicht gefunden' }
      entry.state = 'progress'
      entry.received = 0
      refresh()
      return { ok: true }
    },
    'downloads.remove': ({ id }) => {
      const index = downloads.findIndex((item) => item.id === id)
      if (index >= 0) downloads.splice(index, 1)
      return { ok: true }
    },
    'downloads.hint': () => ({ active: 1, percent: 38, text: 'Kollektion-Herbst.zip · 38 %' }),
    'downloads.clear': () => {
      downloads.length = 0
      return { ok: true }
    },

    'tabs.preview': ({ id } = {}) => {
      const tab = tabs.find((entry) => entry.id === id) || activeTab()
      if (!tab) return { ok: false, reason: 'missing' }
      if (tab.internal) {
        return { ok: false, reason: 'none', id: tab.id, title: tab.title, url: tab.url, note: 'Interne Seiten haben keine Vorschau.' }
      }
      return {
        ok: true,
        id: tab.id,
        image: demoScreenshot(tab),
        title: tab.title,
        url: tab.url,
        capturedAt: Date.now() - 4000,
        stale: false,
        sleeping: !!tab.suspended,
        note: tab.suspended ? 'Stand vor dem Einschlafen – der Tab wird nicht geweckt.' : 'Snapshot beim letzten Wechsel'
      }
    },
    'tabs.previewEnabled': () => ({ ok: true, enabled: settings.tabPreviews !== false }),

    'apps.list': () => apps.map((entry) => ({ ...entry })),
    'apps.create': ({ tabId, name } = {}) => {
      const tab = tabs.find((entry) => entry.id === tabId) || activeTab()
      if (!tab || tab.internal) return { ok: false, error: 'Nur echte Webseiten lassen sich als App anlegen.' }
      const app = {
        id: `app-demo-${Date.now().toString(36)}`,
        name: String(name || tab.title || 'App').slice(0, 60),
        url: tab.url,
        icon: tab.favicon || '',
        createdAt: Date.now()
      }
      apps.push(app)
      refresh()
      return { ok: true, app }
    },
    'apps.open': ({ id } = {}) => {
      const app = apps.find((entry) => entry.id === id)
      if (!app) return { ok: false, error: 'Diese App gibt es nicht mehr.' }
      notAvailable('Ein eigenes App-Fenster öffnet nur die Desktop-App.')
      return { ok: true, focused: false, app }
    },
    'apps.remove': ({ id } = {}) => {
      const index = apps.findIndex((entry) => entry.id === id)
      if (index >= 0) apps.splice(index, 1)
      refresh()
      return { ok: true }
    },
    'apps.shortcut': () => notAvailable('Startmenü-Verknüpfungen legt nur die Desktop-App an.'),
    'apps.close': () => ({ ok: true, closed: 0 }),

    'settings.set': (patch) => {
      if (patch.theme) settings.theme = patch.theme
      if (patch.accent) settings.accent = patch.accent
      if (patch.searchEngine) {
        // Wie im Hauptprozess: unbekannte Kennungen werden nicht gespeichert.
        const known = patch.searchEngine === 'custom' || ENGINES.some((entry) => entry.id === patch.searchEngine)
        settings.searchEngine = known ? patch.searchEngine : 'duckduckgo'
      }
      if ('customEngine' in patch) {
        const raw = patch.customEngine || {}
        const template = normalizeTemplate(raw.template)
        if (template) settings.customEngine = { template, label: 'Eigene Suchmaschine' }
        else if (!String(raw.template || '').trim()) settings.customEngine = { template: '', label: 'Eigene Suchmaschine' }
      }
      if (settings.searchEngine === 'custom' && !normalizeTemplate(settings.customEngine?.template)) {
        settings.searchEngine = 'duckduckgo'
      }
      if ('shields' in patch) settings.shields = patch.shields
      if ('sendDnt' in patch) settings.sendDnt = patch.sendDnt
      if ('httpsFirst' in patch) settings.httpsFirst = patch.httpsFirst
      if ('stripTracking' in patch) settings.stripTracking = patch.stripTracking
      if ('suspendTabs' in patch) settings.suspendTabs = patch.suspendTabs
      if ('suspendAfterMinutes' in patch) settings.suspendAfterMinutes = patch.suspendAfterMinutes
      if ('bookmarkBar' in patch) {
        settings.bookmarkBar = patch.bookmarkBar
        ui.bookmarkBar = patch.bookmarkBar
      }
      if ('restoreSession' in patch) settings.restoreSession = patch.restoreSession
      if ('spellcheck' in patch) settings.spellcheck = patch.spellcheck
      if ('downloadsFolder' in patch) settings.downloadsFolder = patch.downloadsFolder
      if ('tabPreviews' in patch) settings.tabPreviews = !!patch.tabPreviews
      if ('reader' in patch && patch.reader && typeof patch.reader === 'object') {
        settings.reader = { ...settings.reader, ...patch.reader }
      }
      if ('ambient' in patch && patch.ambient && typeof patch.ambient === 'object') {
        settings.ambient = { ...settings.ambient, ...patch.ambient }
      }
      refresh()
      return { ok: true, settings }
    },
    'settings.pickFolder': () => notAvailable('Ordner wählen braucht den Dateidialog der App.'),
    'settings.reset': () => {
      const keep = { theme: settings.theme, accent: settings.accent }
      Object.assign(settings, DEFAULT_SETTINGS, keep, { lists: [], sendDnt: true })
      refresh()
      return { ok: true, settings }
    },

    'defaults.status': () => ({
      isDefault: false,
      platform: 'win32',
      packaged: false,
      hint: 'Vorschau-Modus: Die Registrierung als Standardbrowser gibt es nur in der echten App.'
    }),
    'defaults.set': () => notAvailable('Die Standardbrowser-Registrierung braucht die echte App.'),
    'workspaces.create': () => notAvailable('Arbeitsbereiche speichert nur die echte App.'),
    'workspaces.switch': () => notAvailable('Arbeitsbereiche speichert nur die echte App.'),
    'notes.savePage': () => notAvailable('Seiten sichern braucht die echte App.'),

    'ambient.start': () => ({ ok: true }),
    'ambient.stop': () => ({ ok: true }),

    'capture.context': () => {
      const tab = activeTab()
      if (!tab || tab.internal) return { ok: true, url: '', title: '', selection: '' }
      return {
        ok: true,
        url: tab.url,
        title: tab.title,
        selection: tab.demoScene === 'magazin' ? 'Die Nordsee ist im Herbst am ruhigsten.' : ''
      }
    },
    'capture.add': ({ kind = 'note', text = '', title = '', url = '' } = {}) => {
      if (kind === 'link' && !url) return { ok: false, error: 'Keine Adresse.' }
      if (!String(text).trim() && !url) return { ok: false, error: 'Leer.' }
      const entry = {
        id: `cap-demo-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 5)}`,
        kind,
        text: String(text || title || url),
        title,
        url,
        createdAt: Date.now()
      }
      captures.unshift(entry)
      refresh()
      return { ok: true, capture: entry }
    },
    'capture.list': ({ query = '' } = {}) => {
      const needle = String(query).trim().toLowerCase()
      return captures.filter((entry) =>
        !needle || [entry.text, entry.title, entry.url].some((value) => String(value || '').toLowerCase().includes(needle))
      )
    },
    'capture.remove': ({ id } = {}) => {
      const index = captures.findIndex((entry) => entry.id === id)
      if (index >= 0) captures.splice(index, 1)
      refresh()
      return { ok: true }
    },
    'capture.export': () => notAvailable('Markdown schreibt die Desktop-App in eine lokale Datei.'),

    'notes.get': () => notes,
    'notes.set': ({ text }) => {
      notes = text
      return { ok: true }
    },

    'shield.state': () => ({
      total: blocked,
      session: 12,
      site: 12,
      enabled: settings.shields && !settings.disabledSites.includes('kuestenwache.example'),
      siteEnabled: !settings.disabledSites.includes('kuestenwache.example'),
      global: settings.shields,
      host: 'kuestenwache.example',
      rules: 403,
      lists: settings.lists
    }),
    'shield.setGlobal': ({ enabled }) => {
      settings.shields = !!enabled
      refresh()
      return { ok: true }
    },
    'shield.setSite': ({ enabled }) => {
      settings.disabledSites = enabled ? [] : ['kuestenwache.example']
      refresh()
      return { ok: true }
    },
    'shield.addList': ({ url }) => {
      const entry = { id: `list-${Date.now()}`, name: url, url, enabled: true, rules: 421, updatedAt: Date.now() }
      settings.lists = [...settings.lists, entry]
      refresh()
      return { ok: true, id: entry.id, name: entry.name, rules: entry.rules }
    },
    'shield.addListFile': () => notAvailable('Dateien brauchen den Dialog der App.'),
    'shield.removeList': ({ id }) => {
      settings.lists = settings.lists.filter((entry) => entry.id !== id)
      refresh()
      return { ok: true }
    },
    'shield.toggleList': ({ id, enabled }) => {
      for (const entry of settings.lists) if (entry.id === id) entry.enabled = !!enabled
      refresh()
      return { ok: true }
    },
    'shield.refresh': () => ({ ok: true, updated: 0 }),
    'shield.resetSession': () => {
      blocked = 0
      refresh()
      return { ok: true }
    },

    'extensions.list': () => [],
    'extensions.add': () => notAvailable('Erweiterungen lädt nur die App.'),
    'extensions.remove': () => ({ ok: true }),

    'permissions.respond': () => ({ ok: true }),
    'auth.respond': () => ({ ok: true }),
    'auth.cancel': () => ({ ok: true }),
    'permissions.list': () => [],
    'permissions.reset': () => ({ ok: true }),

    'data.info': () => ({
      version: '1.15.0 (Vorschau)',
      electron: '—',
      chrome: navigator.userAgent.match(/Chrome\/([\d.]+)/)?.[1] || '—',
      node: '—',
      userData: '~/AppData/Roaming/Lucavis Browser',
      downloadFolder: '~/Downloads',
      rules: 403,
      sessions: 1
    }),
    'data.clear': () => {
      emit('toast', { text: 'In der Vorschau werden keine Daten gespeichert.', tone: 'info' })
      return { ok: true }
    },

    'ui.openExternal': ({ url }) => {
      window.open(url, '_blank', 'noopener')
      return { ok: true }
    },
    'ui.copy': ({ text }) => {
      navigator.clipboard?.writeText(String(text || '')).catch(() => {})
      return { ok: true }
    },
    'ui.revealPath': () => notAvailable(),
    'ui.openPath': () => notAvailable(),
    'ui.editMenu': () => notAvailable('Kontextmenüs sind in der Vorschau Sache des Browsers.')
  }

  const api = {
    demo: true,
    platform: 'win32',
    invoke(method, payload) {
      const handler = handlers[method]
      if (!handler) return Promise.resolve({ ok: false, error: `Unbekannte Aktion: ${method}` })
      try {
        return Promise.resolve(handler(payload || {}))
      } catch (err) {
        return Promise.resolve({ ok: false, error: err.message })
      }
    },
    send() {
      /* Layout-Meldungen braucht die Vorschau nicht */
    },
    on(type, listener) {
      if (!listeners.has(type)) listeners.set(type, new Set())
      listeners.get(type).add(listener)
      return () => listeners.get(type)?.delete(listener)
    },
    /** Nur für die Vorschau: Dialoge wie den Anmelde-Dialog auslösen. */
    demoEmit(type, payload) {
      emit(type, payload)
    }
  }

  // Damit auch die Vorschau-Seiten im iframe navigieren können (demo/extern.html).
  window.nova = api
  return api
}
