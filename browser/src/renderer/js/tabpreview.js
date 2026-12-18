/**
 * Vorschau beim Überfahren eines Tabs.
 *
 * Gezeigt wird ein gespeicherter Snapshot aus dem Hauptprozess – kein
 * laufender Renderer. Ein schlafender Tab wacht dadurch nicht auf. Nach
 * kurzem Verweilen erscheint die Karte; sie verschwindet beim Verlassen,
 * beim Ziehen, Scrollen oder sobald sich der Tab-Streifen neu aufbaut.
 */

import { el, prettyUrl } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { setOverlaySource } from './layout.js?v=1.15.0'

const HOVER_DELAY_MS = 420
const HIDE_DELAY_MS = 140

export function createTabPreview({ api, tabstrip, settingsOf }) {
  const card = el('div', { class: 'tab-preview', role: 'tooltip', hidden: true })
  const media = el('div', { class: 'tab-preview-media' })
  const headTitle = el('div', { class: 'tab-preview-title' })
  const headSub = el('div', { class: 'tab-preview-sub' })
  const foot = el('div', { class: 'tab-preview-foot' })
  const head = el('div', { class: 'tab-preview-head' }, [headTitle, headSub])
  card.append(head, media, foot)
  document.body.appendChild(card)

  let hoverTimer = null
  let hideTimer = null
  let shownFor = null
  let anchorNode = null
  let requestSeq = 0
  let lastPointer = null
  let pointerMoves = 0
  let movesAtOpen = 0

  function enabled() {
    const settings = typeof settingsOf === 'function' ? settingsOf() : null
    return settings?.tabPreviews !== false
  }

  function clearTimers() {
    if (hoverTimer) clearTimeout(hoverTimer)
    if (hideTimer) clearTimeout(hideTimer)
    hoverTimer = null
    hideTimer = null
  }

  function hide() {
    clearTimers()
    shownFor = null
    anchorNode = null
    card.hidden = true
    media.textContent = ''
    // Die Karte liegt in der Oberfläche, die Seite in einer eigenen Ansicht
    // darüber. Für die Dauer der Karte wird die Ansicht ausgeblendet.
    setOverlaySource('tab-preview', false)
  }

  function place() {
    const rect = anchorNode && anchorNode.getBoundingClientRect ? anchorNode.getBoundingClientRect() : null
    const width = card.offsetWidth || 300
    const height = card.offsetHeight || 200
    let left = rect ? rect.left + rect.width / 2 - width / 2 : window.innerWidth / 2 - width / 2
    // Nicht über Adresszeile und Lesezeichenleiste legen.
    const topbar = document.querySelector('#topbar')
    const belowChrome = topbar ? topbar.getBoundingClientRect().bottom + 8 : 92
    let top = Math.max(rect ? rect.bottom + 8 : 92, belowChrome)
    left = Math.max(12, Math.min(left, window.innerWidth - width - 12))
    if (rect && top + height > window.innerHeight - 12) top = Math.max(12, rect.top - height - 8)
    card.style.left = `${Math.round(left)}px`
    card.style.top = `${Math.round(top)}px`
  }

  function renderPlaceholder(title, text) {
    media.textContent = ''
    const box = el('div', { class: 'tab-preview-none' })
    box.innerHTML = icons.globe({ size: 20 })
    box.appendChild(el('span', { text }))
    media.appendChild(box)
    headTitle.textContent = title || 'Tab'
    headSub.textContent = ''
    foot.textContent = 'Snapshot statt Live-Ansicht · Strg+Alt+P oder Befehlspalette'
  }

  async function open(tabId, node, { immediate = false } = {}) {
    if (!enabled()) return
    const id = Number(tabId)
    if (!Number.isFinite(id)) return
    movesAtOpen = pointerMoves
    card.dataset.openedAt = String(Date.now())
    anchorNode = node || anchorNode
    if (shownFor === id && !card.hidden) return
    shownFor = id
    const seq = ++requestSeq
    const hovered = anchorNode?.querySelector?.('.tab-label')?.textContent || 'Tab'
    headTitle.textContent = hovered
    headSub.textContent = 'Vorschau wird geladen …'
    media.textContent = ''
    media.appendChild(el('div', { class: 'tab-preview-loading' }))
    foot.textContent = ''
    card.hidden = false
    setOverlaySource('tab-preview', true)
    if (immediate) place()
    const result = await api.invoke('tabs.preview', { id })
    if (seq !== requestSeq || shownFor !== id) return
    if (!result || result.ok === false) {
      renderPlaceholder(result?.title || hovered, result?.note || 'Keine Vorschau vorhanden.')
      place()
      return
    }
    media.textContent = ''
    const image = document.createElement('img')
    image.className = 'tab-preview-image'
    image.alt = `Vorschau von ${result.title || result.url || 'Tab'}`
    image.src = result.image
    media.appendChild(image)
    headTitle.textContent = result.title || hovered
    headSub.textContent = prettyUrl(result.url) || ''
    const parts = [result.note || 'Snapshot beim letzten Wechsel']
    if (result.stale) parts.push('älterer Stand')
    if (result.sleeping) parts.push('Tab schläft')
    foot.textContent = parts.filter(Boolean).join(' · ')
    place()
  }

  function schedule(tabId, node) {
    if (!enabled()) return
    clearTimers()
    anchorNode = node
    hoverTimer = setTimeout(() => {
      hoverTimer = null
      open(tabId, node)
    }, HOVER_DELAY_MS)
  }

  function scheduleHide() {
    if (card.hidden) return
    if (hideTimer) clearTimeout(hideTimer)
    hideTimer = setTimeout(() => {
      hideTimer = null
      hide()
    }, HIDE_DELAY_MS)
  }

  function showNow(tabId) {
    const node =
      tabstrip?.querySelector?.(`.tab[data-id="${Number(tabId)}"]`) ||
      tabstrip?.querySelector?.('.tab.active') ||
      tabstrip
    return open(tabId, node, { immediate: true })
  }

  // Beim Ziehen, Scrollen oder einer Größenänderung ist die Karte im Weg.
  // pointerdown greift schon beim Druck auf den Tab, bevor der Drag beginnt.
  tabstrip?.addEventListener('pointerdown', hide, true)
  tabstrip?.addEventListener('dragstart', hide)
  tabstrip?.addEventListener('drag', hide)
  tabstrip?.addEventListener('scroll', hide, { passive: true })
  window.addEventListener('resize', hide)
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !card.hidden) hide()
  })
  // Ein Klick irgendwo beendet die Karte – auch wenn die Seite verdeckt ist.
  document.addEventListener('pointerdown', () => {
    if (!card.hidden) hide()
  }, true)
  // Wer die Maus aus dem Tab-Streifen in die Seite bewegt, will die Karte
  // nicht mehr sehen – auch wenn sie per Palette geöffnet wurde. Ein
  // synthetisches Pointermove beim Ausblenden der Seite bewegt den Zeiger
  // nicht und zählt deshalb nicht als echtes Wegziehen.
  document.addEventListener('pointermove', (event) => {
    const next = { x: event.clientX, y: event.clientY }
    const moved = !lastPointer || Math.hypot(next.x - lastPointer.x, next.y - lastPointer.y) > 2
    lastPointer = next
    if (!moved) return
    pointerMoves += 1
    if (card.hidden) return
    const rect = tabstrip?.getBoundingClientRect?.()
    if (rect && event.clientX >= rect.left - 4 && event.clientX <= rect.right + 4 && event.clientY <= rect.bottom + 8) return
    hide()
  }, true)

  return {
    schedule,
    scheduleHide,
    hide,
    showNow,
    isOpen: () => !card.hidden,
    // Ein synthetisches Mouseleave beim Öffnen kommt ohne echte
    // Zeigerbewegung; nur dann darf der Rahmen es ignorieren.
    isUnmovedSinceOpen: () => pointerMoves === movesAtOpen
  }
}
