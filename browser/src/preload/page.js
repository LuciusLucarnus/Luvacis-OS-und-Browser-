'use strict'

/**
 * Läuft in jeder Webseite (und im Web-Panel).
 *
 * Aufgaben:
 *  - Link-Ziel an die Oberfläche melden (Statusanzeige)
 *  - Strg/⌘-Klick und Mittelklick als neuen Tab öffnen
 *  - Auf der internen Fehlerseite die Schaltflächen bedienen
 *
 * Es werden bewusst keine Daten der Seite gespeichert oder weitergegeben.
 */

const { ipcRenderer, contextBridge } = require('electron')

let hoverTimer = null
let lastHover = ''

/** Passwortfelder und vertrauliche Eingaben werden nie an den Verlauf gemeldet. */
function isSecretField(node) {
  let current = node
  while (current && current.nodeType === 1) {
    const tag = String(current.tagName || '').toLowerCase()
    const autocomplete = String(current.getAttribute ? current.getAttribute('autocomplete') || '' : '').toLowerCase()
    if (tag === 'input') {
      const type = String(current.type || '').toLowerCase()
      // Auch ein Textfeld kann ein Passwort sein (manche Login-Formulare).
      if (type === 'password' || autocomplete === 'current-password') return true
    }
    if (current.isContentEditable && autocomplete === 'current-password') return true
    // In offenen Shadow-Roots weiter nach oben suchen.
    const root = current.getRootNode ? current.getRootNode() : null
    current = current.parentElement || (root && root.host) || null
  }
  return false
}

/** Auch Felder in einem offenen Shadow-Root erfassen. */
function pathTouchesSecret(path) {
  return (Array.isArray(path) ? path : []).some((node) => isSecretField(node))
}

function selectedFromField(node) {
  if (!node || typeof node.selectionStart !== 'number' || typeof node.selectionEnd !== 'number') return ''
  try {
    return String(node.value || '').slice(node.selectionStart, node.selectionEnd)
  } catch {
    return ''
  }
}

// Ein echtes Kopierereignis in der Seite ist die Erlaubnis für den Verlauf.
// Ohne diese Meldung wird kein Text aus der Zwischenablage übernommen.
document.addEventListener(
  'copy',
  (event) => {
    const target = event.target
    const active = document.activeElement
    const path = event.composedPath ? event.composedPath() : []
    const sensitive = pathTouchesSecret(path) || isSecretField(target) || isSecretField(active)
    const selection = window.getSelection ? String(window.getSelection() || '') : ''
    const fieldText = selectedFromField(target) || selectedFromField(active)
    ipcRenderer.send('page:copy', {
      url: location.href,
      title: document.title,
      // Vertraulichen Feldtext gar nicht erst über IPC schicken.
      text: sensitive ? '' : selection || fieldText,
      sensitive
    })
  },
  true
)

function reportHover(url) {
  if (url === lastHover) return
  lastHover = url
  if (hoverTimer) clearTimeout(hoverTimer)
  hoverTimer = setTimeout(() => {
    ipcRenderer.send('page:hover', { url })
  }, 70)
}

document.addEventListener(
  'mouseover',
  (event) => {
    const target = event.target
    const anchor = target && target.closest ? target.closest('a[href]') : null
    if (!anchor) {
      if (lastHover) reportHover('')
      return
    }
    const href = anchor.getAttribute('href') || ''
    if (!href || href.startsWith('javascript:')) return
    reportHover(anchor.href)
  },
  true
)

document.addEventListener(
  'mouseout',
  (event) => {
    if (event.relatedTarget) return
    if (lastHover) reportHover('')
  },
  true
)

document.addEventListener(
  'click',
  (event) => {
    if (event.button !== 0) return
    if (!event.ctrlKey && !event.metaKey) return
    const target = event.target
    const anchor = target && target.closest ? target.closest('a[href]') : null
    if (!anchor) return
    const href = anchor.getAttribute('href') || ''
    if (!href || href.startsWith('javascript:')) return
    event.preventDefault()
    event.stopPropagation()
    ipcRenderer.send('page:open-tab', { url: anchor.href, background: true })
  },
  true
)

document.addEventListener(
  'auxclick',
  (event) => {
    if (event.button !== 1) return
    const target = event.target
    const anchor = target && target.closest ? target.closest('a[href]') : null
    if (!anchor) return
    event.preventDefault()
    ipcRenderer.send('page:open-tab', { url: anchor.href, background: true })
  },
  true
)

// Der Reader meldet offen/zu über ein DOM-Ereignis – auch wenn er per Esc
// geschlossen wurde. So stimmt der Knopf in der Oberfläche immer.
document.addEventListener(
  'nova-reader-state',
  (event) => {
    const detail = event && event.detail ? event.detail : {}
    ipcRenderer.send('page:reader-state', {
      open: !!detail.open,
      scrollTop: Number(detail.scrollTop) || 0,
      // Die Darstellungswahl kommt nur bei echten Änderungen mit; beim
      // Scrollen bleibt sie weg und wird nicht neu geschrieben.
      prefs: detail.prefs && typeof detail.prefs === 'object' ? detail.prefs : undefined,
      scrollOnly: !detail.prefs
    })
  },
  true
)

// Scrollposition für Schlafen/Wiederherstellen und den Workspace-Wechsel.
let scrollTimer = null
const reportScroll = () => {
  if (scrollTimer) return
  scrollTimer = setTimeout(() => {
    scrollTimer = null
    ipcRenderer.send('page:scroll', { x: window.scrollX || 0, y: window.scrollY || 0 })
  }, 350)
}
window.addEventListener('scroll', reportScroll, { passive: true })

// Nur die interne Fehlerseite bekommt eine kleine API – Websites nicht.
if (location.protocol === 'file:') {
  try {
    contextBridge.exposeInMainWorld('novaPage', {
      retry(url) {
        ipcRenderer.send('page:retry', { url })
      },
      newTab() {
        ipcRenderer.send('page:newtab')
      },
      backFromBlocked() {
        ipcRenderer.send('page:blocked-back')
      }
    })
  } catch {
    /* schon vorhanden */
  }
}
