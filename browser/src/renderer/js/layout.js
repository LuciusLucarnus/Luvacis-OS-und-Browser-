/**
 * Layout-Brücke.
 *
 * Die Webinhalte liegen als eigene Views über dieser Seite. Damit sie genau
 * dort sitzen, wo die Oberfläche Platz lässt, misst diese Datei die leeren
 * Flächen und meldet sie nach oben. Zusätzlich sagt sie, ob gerade ein
 * Overlay (Einstellungen, Palette, Vorschläge) den Inhalt verdeckt.
 */

import { $ } from './util.js?v=1.15.0'

const overlaySources = new Set()
let api = null
let scheduled = false
let observer = null

function rectOf(element) {
  if (!element || element.hidden) return null
  const rect = element.getBoundingClientRect()
  if (rect.width < 2 || rect.height < 2) return null
  return { x: rect.x, y: rect.y, width: rect.width, height: rect.height }
}

export function reportLayout() {
  if (!api) return
  const splitActive = !$('#splitSlot').hidden
  const panelActive = !$('#panelSlot').hidden
  // Die Titelzeile des Splitscreens bleibt Oberfläche, darunter liegt die Seite.
  const split = splitActive ? rectOf($('#splitSlot')) : null
  if (split) {
    const header = $('#splitSlot .split-label')?.getBoundingClientRect().height || 30
    split.y += header
    split.height = Math.max(1, split.height - header)
  }
  const main = rectOf($('#pageSlot'))
  if (main && splitActive) {
    // Die Titelzeile der Hauptansicht bleibt Oberfläche, darunter liegt die Seite.
    const header = $('#mainPaneBar')?.getBoundingClientRect().height || 30
    main.y += header
    main.height = Math.max(1, main.height - header)
  }
  const payload = {
    main,
    split,
    panel: panelActive ? rectOf($('#panelSlot')) : null
  }
  api.send('layout', payload)
  api.send('overlay', { open: overlaySources.size > 0 })
}

export function scheduleLayout() {
  if (scheduled) return
  scheduled = true
  requestAnimationFrame(() => {
    scheduled = false
    reportLayout()
  })
}

export function setOverlaySource(name, open) {
  if (open) overlaySources.add(name)
  else overlaySources.delete(name)
  // In der DOM-Attrappe der Tests gibt es kein Layout; dort zählt nur die Menge.
  if (api) scheduleLayout()
}

export function hasOverlay() {
  return overlaySources.size > 0
}

export function initLayout(bridge) {
  api = bridge
  const targets = ['#content', '#pageSlot', '#topbar', '#sidebar', '#findbar', '#splitSlot', '#panelSlot']
  if (typeof ResizeObserver === 'function') {
    observer = new ResizeObserver(() => scheduleLayout())
    for (const selector of targets) {
      const element = $(selector)
      if (element) observer.observe(element)
    }
  }
  window.addEventListener('resize', scheduleLayout)
  window.addEventListener('orientationchange', scheduleLayout)
  // Die Lesezeichenleiste erscheint/verschwindet ohne Größenänderung der Seite.
  const bookmarkBar = $('#bookmarkBar')
  if (bookmarkBar) {
    new MutationObserver(() => scheduleLayout()).observe(bookmarkBar, {
      attributes: true,
      attributeFilter: ['hidden']
    })
  }
  const findbar = $('#findbar')
  if (findbar) {
    new MutationObserver(() => scheduleLayout()).observe(findbar, {
      attributes: true,
      attributeFilter: ['hidden']
    })
  }
  document.fonts?.ready?.then(() => scheduleLayout()).catch(() => {})
  scheduleLayout()
}
