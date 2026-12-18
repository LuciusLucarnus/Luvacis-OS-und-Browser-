/**
 * Adresszeile: Eingabe, Vorschläge, Tastaturbedienung.
 *
 * Während die Vorschläge offen sind, werden die Webansichten ausgeblendet
 * (sie liegen technisch über dieser Seite). Dadurch sieht man die Liste
 * vollständig – wie eine Suche im Vordergrund.
 */

import { $, el, escapeHtml, prettyUrl, faviconNode, clamp } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { onState, activeTab } from './state.js?v=1.15.0'
import { setOverlaySource } from './layout.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import { engineLabel } from './engines.js?v=1.15.0'

const KIND_ICON = {
  nav: icons.globe,
  search: icons.search,
  tab: icons.tabs,
  bookmark: icons.star,
  history: icons.clock
}

export function initOmnibox(ctx) {
  const api = ctx.api
  const input = $('#omniInput')
  const box = $('#suggestions')
  const surface = $('#searchSurface')
  const omnibox = $('#omnibox')

  let items = []
  let activeIndex = 0
  let isOpen = false
  let requestId = 0
  let blurTimer = null
  let engineName = 'DuckDuckGo'
  let customEngine = false

  onState((state) => {
    const settings = state.settings || {}
    engineName = engineLabel(settings.searchEngine)
    customEngine = settings.searchEngine === 'custom'
    if (document.activeElement !== input) updatePlaceholder()
  })

  function updatePlaceholder() {
    input.placeholder = customEngine ? 'Adresse eingeben oder suchen' : `Adresse eingeben oder mit ${engineName} suchen`
  }
  updatePlaceholder()

  function position() {
    const rect = omnibox.getBoundingClientRect()
    const width = clamp(Math.max(rect.width, 520), 320, window.innerWidth - 24)
    const left = clamp(rect.left, 12, Math.max(12, window.innerWidth - width - 12))
    box.style.width = `${width}px`
    box.style.left = `${left}px`
    box.style.top = `${rect.bottom + 8}px`
  }

  function open() {
    if (isOpen) {
      position()
      return
    }
    isOpen = true
    box.hidden = false
    surface.hidden = false
    requestAnimationFrame(() => surface.classList.add('visible'))
    setOverlaySource('omnibox', true)
    position()
  }

  function close() {
    if (!isOpen) return
    isOpen = false
    items = []
    activeIndex = 0
    box.hidden = true
    surface.classList.remove('visible')
    setTimeout(() => {
      if (!isOpen) surface.hidden = true
    }, 220)
    setOverlaySource('omnibox', false)
  }

  function highlight(text, query) {
    const value = String(text || '')
    if (!query) return escapeHtml(value)
    const index = value.toLowerCase().indexOf(query.toLowerCase())
    if (index === -1) return escapeHtml(value)
    return (
      escapeHtml(value.slice(0, index)) +
      '<mark>' +
      escapeHtml(value.slice(index, index + query.length)) +
      '</mark>' +
      escapeHtml(value.slice(index + query.length))
    )
  }

  function render() {
    const query = input.value.trim()
    box.textContent = ''
    if (!items.length) {
      close()
      return
    }
    items.forEach((item, index) => {
      const icon = KIND_ICON[item.kind] || icons.globe
      const row = el('div', {
        class: `suggestion${index === activeIndex ? ' active' : ''}`,
        dataset: { index: String(index) },
        role: 'option'
      })
      const iconWrap = el('span', { class: 's-icon' })
      if (item.kind === 'tab' || item.kind === 'bookmark' || item.kind === 'history') {
        iconWrap.appendChild(faviconNode(item.url, '', 16))
      } else {
        iconWrap.innerHTML = icon({ size: 15 })
      }
      row.appendChild(iconWrap)
      const main = el('div', { class: 's-main' })
      main.appendChild(el('div', { class: 's-title', html: highlight(item.title, query) }))
      main.appendChild(el('div', { class: 's-sub', text: item.subtitle || prettyUrl(item.url) }))
      row.appendChild(main)
      if (item.hint) row.appendChild(el('span', { class: 's-hint', text: item.hint }))

      row.addEventListener('mousedown', (event) => event.preventDefault())
      row.addEventListener('click', () => submit(index, false))
      row.addEventListener('mousemove', () => {
        if (activeIndex === index) return
        activeIndex = index
        for (const node of box.querySelectorAll('.suggestion')) {
          node.classList.toggle('active', Number(node.dataset.index) === activeIndex)
        }
      })
      row.addEventListener('contextmenu', (event) => {
        event.preventDefault()
        if (item.url) api.invoke('ui.copy', { text: item.url })
      })
      box.appendChild(row)
    })
    open()
  }

  async function fetchSuggestions() {
    const query = input.value.trim()
    if (!query) {
      close()
      return
    }
    const id = ++requestId
    const result = await call(api, 'nav.suggest', { query })
    if (id !== requestId) return
    items = Array.isArray(result) ? result : []
    activeIndex = 0
    render()
  }

  function submit(index = activeIndex) {
    const item = items[index]
    const value = input.value.trim()
    close()
    // Erst den Fokus abgeben: Sonst überschreibt die Adresszeile den neuen
    // Zustand nicht und zeigt weiter den Suchbegriff statt der Adresse.
    input.blur()
    if (item) {
      if (item.kind === 'tab' && item.id) {
        api.invoke('tabs.activate', { id: item.id })
        return
      }
      if (item.url) {
        api.invoke('nav.go', { input: item.url })
        return
      }
    }
    if (value) api.invoke('nav.go', { input: value })
  }

  function focus(selectAll = true) {
    input.focus()
    if (selectAll) input.select()
    if (input.value.trim()) fetchSuggestions()
  }

  ctx.focusOmnibox = focus

  input.addEventListener('focus', () => {
    clearTimeout(blurTimer)
    input.select()
  })

  input.addEventListener('blur', () => {
    clearTimeout(blurTimer)
    blurTimer = setTimeout(() => close(), 130)
  })

  input.addEventListener('input', () => {
    clearTimeout(blurTimer)
    if (!input.value.trim()) {
      close()
      return
    }
    fetchSuggestions()
  })

  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      if (!items.length) {
        fetchSuggestions()
        return
      }
      activeIndex = (activeIndex + 1) % items.length
      render()
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      if (!items.length) return
      activeIndex = (activeIndex - 1 + items.length) % items.length
      render()
    } else if (event.key === 'Enter') {
      event.preventDefault()
      submit()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      close()
      input.blur()
      const tab = activeTab()
      if (tab && !tab.internal) input.value = tab.url
    } else if (event.key === 'Tab' && items.length) {
      const item = items[activeIndex]
      if (item?.url) {
        event.preventDefault()
        input.value = item.url
        close()
      }
    }
  })

  input.addEventListener('paste', (event) => {
    const text = event.clipboardData?.getData('text') || ''
    if (text && /^https?:\/\//i.test(text.trim())) {
      // Adresse ohne Tracking-Parameter übernehmen.
      try {
        const url = new URL(text.trim())
        for (const key of [...url.searchParams.keys()]) {
          if (/^utm_|^fbclid$|^gclid$|^mc_cid$|^mc_eid$/i.test(key)) url.searchParams.delete(key)
        }
        event.preventDefault()
        input.value = url.toString()
        fetchSuggestions()
      } catch {
        /* normale Einfügung */
      }
    }
  })

  document.addEventListener('mousedown', (event) => {
    if (!isOpen) return
    if (box.contains(event.target) || omnibox.contains(event.target)) return
    close()
  })

  window.addEventListener('resize', () => {
    if (isOpen) position()
  })

  // Wenn der aktive Tab wechselt, Vorschläge schließen.
  onState((state) => {
    if (isOpen && state.activeTabId && document.activeElement !== input) close()
  })

  updatePlaceholder()
  return { focus, close }
}
