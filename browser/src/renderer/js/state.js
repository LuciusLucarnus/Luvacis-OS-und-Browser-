/** Ein Zustand, viele Ansichten: Der Hauptprozess schickt Schnappschüsse. */

let snapshot = null
const listeners = new Set()
let themeSetting = 'dark'
const systemLight = typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null

/** „system“ gibt es im CSS nicht – hier wird es zu hell oder dunkel. */
function resolvedTheme() {
  if (themeSetting === 'system') return systemLight && systemLight.matches ? 'light' : 'dark'
  return ['dark', 'light', 'amoled'].includes(themeSetting) ? themeSetting : 'dark'
}

systemLight?.addEventListener?.('change', () => {
  if (themeSetting === 'system') document.documentElement.dataset.theme = resolvedTheme()
})

export function getSnapshot() {
  return snapshot
}

export function applySnapshot(next) {
  if (!next) return
  snapshot = next
  const root = document.documentElement
  themeSetting = next.settings?.theme || 'dark'
  root.dataset.theme = resolvedTheme()
  root.dataset.themeSetting = themeSetting
  root.dataset.accent = next.settings?.accent || 'violet'
  document.body.dataset.platform = next.platform || 'win32'
  for (const listener of listeners) {
    try {
      listener(snapshot)
    } catch (err) {
      console.error('[state] Ansicht fehlgeschlagen:', err)
    }
  }
}

export function onState(listener) {
  listeners.add(listener)
  if (snapshot) listener(snapshot)
  return () => listeners.delete(listener)
}

export function activeTab() {
  if (!snapshot) return null
  const id = snapshot.focusedTabId || snapshot.activeTabId
  return snapshot.tabs.find((tab) => tab.id === id) || snapshot.tabs.find((tab) => tab.id === snapshot.activeTabId) || null
}

export function getSettings() {
  return snapshot?.settings || {}
}

export function isPrivateWindow() {
  return !!snapshot?.isPrivate
}
