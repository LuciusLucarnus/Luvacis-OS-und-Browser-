/**
 * Start der Oberfläche.
 *
 * Reihenfolge: Schnittstelle holen, Layout-Brücke, Zustand, dann die einzelnen
 * Ansichten (Rahmen, Adresszeile, Seitenleiste, Overlays, Neuer Tab).
 */

import { getApi, call } from './api.js?v=1.15.0'
import { applySnapshot, onState } from './state.js?v=1.15.0'
import { initLayout, scheduleLayout } from './layout.js?v=1.15.0'
import { initChrome } from './chrome.js?v=1.15.0'
import { initOmnibox } from './omnibox.js?v=1.15.0'
import { initPanels } from './panels.js?v=1.15.0'
import { initOverlays } from './overlays.js?v=1.15.0'
import { initPanic } from './panic.js?v=1.15.0'
import { initAmbient } from './ambient.js?v=1.15.0'
import { initNewtab } from './newtab.js?v=1.15.0'

/** Setzt (oder entfernt) die Vorschau-Seite eines Bereichs. */
function demoFrameFor(slot, tab) {
  if (!slot) return
  let frame = slot.querySelector(':scope > .demo-frame')
  if (!tab || tab.internal) {
    if (frame) frame.remove()
    return
  }
  if (!frame) {
    frame = document.createElement('iframe')
    frame.className = 'demo-frame'
    frame.title = tab.title || 'Vorschau'
    slot.insertBefore(frame, slot.firstChild)
  }
  const scene = tab.demoScene || 'magazin'
  const src =
    scene === 'extern'
      ? `demo/extern.html?url=${encodeURIComponent(tab.url || '')}`
      : `demo/site.html?scene=${encodeURIComponent(scene)}`
  if (!frame.getAttribute('src') || !frame.getAttribute('src').endsWith(src)) frame.src = src
}

function demoFrame(state) {
  const active = state.tabs.find((entry) => entry.id === state.activeTabId)
  demoFrameFor(document.querySelector('#pageSlot'), active)
  const split =
    state.splitTabId && state.splitTabId !== state.activeTabId
      ? state.tabs.find((entry) => entry.id === state.splitTabId)
      : null
  demoFrameFor(document.querySelector('#splitSlot'), split)
}

async function boot() {
  const api = await getApi()
  document.body.dataset.platform = api.platform || 'win32'

  const ctx = {
    api,
    demo: !!api.demo,
    scheduleLayout,
    setStatus: () => {},
    openOverlay: () => {},
    closeOverlay: () => {},
    openPalette: () => {},
    toggleEve: () => {},
    focusOmnibox: () => {},
    setSidebar: () => {},
    toggleBookmark: () => {},
    refreshBookmarks: () => {}
  }

  initLayout(api)

  api.on('state', (state) => applySnapshot(state))
  const initial = await call(api, 'state.get')
  if (initial && Array.isArray(initial.tabs)) applySnapshot(initial)

  if (api.demo) {
    const pill = document.createElement('div')
    pill.className = 'demo-pill'
    pill.title = 'Vorschau der Oberfläche mit Beispieldaten – die echten Seiten laufen in der Desktop-App.'
    pill.textContent = 'Vorschau'
    document.querySelector('.titlebar')?.insertBefore(pill, document.querySelector('.titlebar-drag'))
    onState(demoFrame)
  }

  initChrome(ctx)
  const omnibox = initOmnibox(ctx)
  const panels = initPanels(ctx)
  const overlays = initOverlays(ctx)
  const panic = initPanic({ api })
  const ambient = initAmbient(ctx)
  initNewtab(ctx)

  ctx.openOverlay = overlays.open
  ctx.closeOverlay = overlays.close
  ctx.openPalette = overlays.openPalette
  ctx.openAmbient = ambient.open
  ctx.closeAmbient = ambient.close
  ctx.showPanicCalm = panic.show

  api.on('panic:reset', () => {
    overlays.close()
    ambient.close()
    ctx.closeFind?.()
    ctx.setSidebar?.(null)
  })

  ctx.setSidebar = panels.setSidebar
  ctx.focusOmnibox = omnibox.focus

  scheduleLayout()
  document.body.classList.add('ready')
}

boot().catch((err) => {
  console.error('[nova] Start fehlgeschlagen:', err)
  document.body.innerHTML =
    '<div style="padding:40px;font:14px system-ui;color:#e9edf6;background:#0b0d12;height:100%">' +
    '<h1 style="font-size:20px">Die Oberfläche konnte nicht starten</h1>' +
    `<p style="color:#98a2b8">${String(err?.message || err)}</p>` +
    '</div>'
})
