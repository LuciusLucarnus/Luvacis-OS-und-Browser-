/**
 * Der Rahmen: Tabs, Navigationsknöpfe, Adresszeile, Lesezeichenleiste,
 * Suchleiste, Fensterknöpfe und die Statusanzeige.
 */

import { $, el, escapeHtml, prettyUrl, faviconNode, debounce } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { onState, activeTab, getSettings } from './state.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import { clampIndexForGroups } from './tabdrop.js?v=1.15.0'
import { createDragController } from './dragcontroller.js?v=1.15.0'
import { createTabPreview } from './tabpreview.js?v=1.15.0'

export function initChrome(ctx) {
  const api = ctx.api
  const tabstrip = $('#tabstrip')
  const els = {
    back: $('#btnBack'),
    forward: $('#btnForward'),
    reload: $('#btnReload'),
    omnibox: $('#omnibox'),
    omniInput: $('#omniInput'),
    omniLock: $('#omniLock'),
    shieldBtn: $('#shieldBtn'),
    shieldCount: $('#shieldCount'),
    star: $('#starBtn'),
    reader: $('#readerBtn'),
    split: $('#splitBtn'),
    zoom: $('#zoomBadge'),
    palette: $('#btnPalette'),
    panic: $('#panicBtn'),
    downloads: $('#btnDownloads'),
    downloadDot: $('#downloadDot'),
    menu: $('#btnMenu'),
    newTab: $('#newTab'),
    bookmarkBar: $('#bookmarkBar'),
    findbar: $('#findbar'),
    findInput: $('#findInput'),
    findCount: $('#findCount'),
    findPrev: $('#findPrev'),
    findNext: $('#findNext'),
    findClose: $('#findClose'),
    sidebarToggle: $('#sidebarToggle'),
    statusPill: $('#statusPill'),
    windowControls: $('#windowControls'),
    splitSlot: $('#splitSlot'),
    splitLabel: $('#splitLabel'),
    splitFocus: $('#splitFocus'),
    splitDivider: $('#splitDivider'),
    splitEmpty: $('#splitEmpty'),
    mainPaneBar: $('#mainPaneBar'),
    mainPaneTitle: $('#mainPaneTitle'),
    content: $('#content')
  }

  let snapshot = null
  let bookmarks = []
  let tabSignature = ''
  let lockedStatus = false
  let statusTimer = null

  /* ------------------------------------------------------------- Statuszeile */

  function setStatus(text, tone = 'info', options = {}) {
    if (!text) {
      els.statusPill.hidden = true
      els.statusPill.textContent = ''
      els.statusPill.title = ''
      return
    }
    els.statusPill.hidden = false
    els.statusPill.dataset.tone = tone
    // Bei schmalem Fenster kürzt die Pille den Text – der Titel zeigt ihn ganz.
    els.statusPill.title = text
    els.statusPill.innerHTML = `<span class="status-dot"></span><span>${escapeHtml(text)}</span>`
    if (options.lock) {
      lockedStatus = true
      clearTimeout(statusTimer)
      statusTimer = setTimeout(() => {
        lockedStatus = false
        els.statusPill.hidden = true
      }, options.timeout || 3200)
    }
  }

  ctx.setStatus = setStatus

  /* ---------------------------------------------------------------- Icons */

  function hydrateIcons(root = document) {
    for (const node of root.querySelectorAll('[data-icon]')) {
      if (node.dataset.hydrated === '1') continue
      const name = node.dataset.icon
      const factory = icons[name]
      if (!factory) continue
      node.innerHTML = factory({ size: Number(node.dataset.size) || 18 })
      node.dataset.hydrated = '1'
    }
  }
  hydrateIcons()

  /* --------------------------------------------------------------- Funktionen */

  async function refreshBookmarks() {
    const result = await call(api, 'bookmarks.list')
    bookmarks = Array.isArray(result) ? result : []
    renderBookmarkBar()
    updateStar()
  }
  ctx.refreshBookmarks = refreshBookmarks

  ctx.toggleBookmark = async () => {
    const tab = activeTab()
    if (!tab || tab.internal) return
    const existing = bookmarks.find((bookmark) => bookmark.url === tab.url)
    if (existing) await call(api, 'bookmarks.remove', { id: existing.id })
    else await call(api, 'bookmarks.add', { url: tab.url, title: tab.title, bar: !!snapshot?.ui?.bookmarkBar })
    await refreshBookmarks()
    setStatus(existing ? 'Lesezeichen entfernt.' : 'Lesezeichen gesetzt.', existing ? 'info' : 'ok', { lock: true })
  }

  function updateStar() {
    const tab = activeTab()
    const url = tab && !tab.internal ? tab.url : ''
    const saved = !!url && bookmarks.some((bookmark) => bookmark.url === url)
    els.star.classList.toggle('is-saved', saved)
    els.star.innerHTML = saved ? icons.starFilled({ size: 16 }) : icons.star({ size: 16 })
    els.star.title = saved ? 'Lesezeichen entfernen (Strg+D)' : 'Lesezeichen setzen (Strg+D)'
  }

  function renderBookmarkBar() {
    const bar = bookmarks.filter((bookmark) => bookmark.bar)
    els.bookmarkBar.textContent = ''
    els.bookmarkBar.hidden = !snapshot?.ui?.bookmarkBar
    if (!snapshot?.ui?.bookmarkBar) return
    if (!bar.length) {
      els.bookmarkBar.appendChild(
        el('span', { class: 'bookmark-empty', html: `${icons.star({ size: 13 })}<span>Mit Strg+D Lesezeichen anheften</span>` })
      )
      return
    }
    for (const bookmark of bar) {
      const button = el('button', { class: 'bookmark-item', title: `${bookmark.title}\n${bookmark.url}` }, [
        faviconNode(bookmark.url, '', 14),
        el('span', { class: 'label', text: bookmark.title || prettyUrl(bookmark.url) })
      ])
      button.addEventListener('click', () => api.invoke('nav.go', { input: bookmark.url }))
      button.addEventListener('auxclick', (event) => {
        if (event.button === 1) api.invoke('tabs.create', { url: bookmark.url, activate: false })
      })
      button.addEventListener('contextmenu', (event) => {
        event.preventDefault()
        api.invoke('bookmarks.menu', { id: bookmark.id, x: event.clientX, y: event.clientY })
      })
      els.bookmarkBar.appendChild(button)
    }
  }

  /* -------------------------------------------------------------------- Tabs */

  function tabNode(tab, state, group = null) {
    const node = el('div', {
      class: `tab${tab.id === state.activeTabId ? ' active' : ''}${tab.pinned ? ' pinned' : ''}${tab.suspended ? ' suspended' : ''}${group ? ' grouped' : ''}`,
      role: 'tab',
      dataset: { id: String(tab.id) },
      style: group ? `--group:${group.color}` : '',
      title: group ? `${tab.title || 'Neuer Tab'} · ${group.name}` : tab.title || 'Neuer Tab'
    })
    node.draggable = !tab.pinned

    if (tab.loading) {
      node.appendChild(el('span', { class: 'tab-loading' }))
    } else {
      const favicon = tab.internal ? null : faviconNode(tab.url, tab.favicon, 15)
      if (favicon) node.appendChild(favicon)
      else node.appendChild(el('span', { class: 'favicon letter', style: 'width:15px;height:15px;font-size:10px', text: 'L' }))
    }

    if (!tab.pinned) {
      node.appendChild(el('span', { class: 'tab-label', text: tab.title || prettyUrl(tab.url) || 'Neuer Tab' }))
    }
    if (tab.audible && !tab.muted) {
      node.appendChild(el('span', { class: 'tab-audio', html: icons.headphones({ size: 13 }) }))
    }
    if (tab.muted) {
      node.appendChild(el('span', { class: 'tab-audio muted', html: icons.headphones({ size: 13 }), title: 'Stummgeschaltet' }))
    }
    if (tab.suspended && !tab.internal) {
      node.appendChild(
        el('span', {
          class: 'tab-sleep',
          html: icons.moon({ size: 12 }),
          title: 'Schläft – Speicher freigegeben. Klick lädt die Seite an ihrer Stelle wieder.'
        })
      )
    }
    if (!tab.pinned) {
      const close = el('button', { class: 'tab-close', title: 'Tab schließen', 'aria-label': 'Tab schließen' })
      close.innerHTML = icons.close({ size: 13 })
      close.addEventListener('click', (event) => {
        event.stopPropagation()
        api.invoke('tabs.close', { id: tab.id })
      })
      node.appendChild(close)
    }

    node.addEventListener('click', () => {
      // Die Vorschau ist dann im Weg und zeigt den alten Tab.
      preview.hide()
      api.invoke('tabs.activate', { id: tab.id })
    })
    node.addEventListener('auxclick', (event) => {
      if (event.button === 1) {
        event.preventDefault()
        api.invoke('tabs.close', { id: tab.id })
      }
    })
    node.addEventListener('contextmenu', (event) => {
      event.preventDefault()
      api.invoke('tabs.contextMenu', { id: tab.id, x: event.clientX, y: event.clientY })
    })
    return node
  }

  /** Chip einer Tab-Gruppe: Klick klappt sie zu, Rechtsklick öffnet das Menü. */
  function groupChip(group, members) {
    const chip = el('button', {
      class: `tab-group${group.collapsed ? ' is-collapsed' : ''}`,
      style: `--group:${group.color}`,
      dataset: { group: String(group.id) },
      title: `${group.name} · ${members.length} Tab${members.length === 1 ? '' : 's'} – Klick zum ${group.collapsed ? 'Aufklappen' : 'Zuklappen'}`
    })
    chip.appendChild(el('span', { class: 'tab-group-chevron', html: icons.chevronDown({ size: 12 }) }))
    chip.appendChild(el('span', { class: 'tab-group-dot' }))
    chip.appendChild(el('span', { class: 'tab-group-name', text: group.name }))
    chip.appendChild(el('span', { class: 'tab-group-count', text: String(members.length) }))
    chip.addEventListener('click', () => api.invoke('tabs.groupCollapse', { id: group.id }))
    chip.title += ' · Tab hierher ziehen, um ihn in die Gruppe zu legen'
    chip.addEventListener('contextmenu', (event) => {
      event.preventDefault()
      api.invoke('tabs.groupMenu', { id: group.id, x: event.clientX, y: event.clientY })
    })
    return chip
  }

  function renderTabs(state) {
    const groups = Array.isArray(state.groups) ? state.groups : []
    const groupSignature =
      groups.map((group) => [group.id, group.name, group.color, group.collapsed ? 1 : 0].join('|')).join('~') +
      '#' +
      state.tabs.map((tab) => tab.groupId || 0).join(',')
    const signature =
      state.tabs
        .map((tab) => [tab.id, tab.title, tab.favicon, tab.loading ? 1 : 0, tab.pinned ? 1 : 0, tab.muted ? 1 : 0, tab.audible ? 1 : 0, tab.suspended ? 1 : 0, tab.groupId || 0].join('|'))
        .join('~') + `#${state.activeTabId}#${state.isPrivate ? 1 : 0}#${groupSignature}`
    if (signature === tabSignature) return
    tabSignature = signature
    tabstrip.textContent = ''

    if (state.isPrivate) {
      tabstrip.appendChild(
        el('div', { class: 'private-pill', title: 'Privates Fenster – Verlauf wird nicht gespeichert' }, [
          el('span', { html: icons.private({ size: 12 }) }),
          el('span', { text: 'Privat' })
        ])
      )
    }

    const groupMap = new Map(groups.map((group) => [group.id, group]))
    const placedGroups = new Set()
    for (const tab of state.tabs) {
      const group = tab.groupId ? groupMap.get(tab.groupId) : null
      if (!group) {
        tabstrip.appendChild(tabNode(tab, state, null))
        continue
      }
      if (!placedGroups.has(group.id)) {
        placedGroups.add(group.id)
        const members = state.tabs.filter((entry) => entry.groupId === group.id)
        tabstrip.appendChild(groupChip(group, members))
        if (group.collapsed) {
          // Zugeklappt bleibt nur der aktive Tab der Gruppe sichtbar.
          const activeMember = members.find((entry) => entry.id === state.activeTabId)
          if (activeMember) tabstrip.appendChild(tabNode(activeMember, state, group))
        }
      }
      if (group.collapsed) continue
      tabstrip.appendChild(tabNode(tab, state, group))
    }
    const activeNode = tabstrip.querySelector('.tab.active')
    // Bei einer Gruppe zuerst den Chip zeigen: sonst schiebt der aktive Tab
    // den Gruppennamen aus dem sichtbaren Bereich, sobald es eng wird.
    const activeTab = state.tabs.find((tab) => tab.id === state.activeTabId)
    const chipForActive = activeTab && activeTab.groupId
      ? tabstrip.querySelector(`.tab-group[data-group="${activeTab.groupId}"]`)
      : null
    if (chipForActive) chipForActive.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    else if (activeNode) activeNode.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }

  /* --------------------------------------------------------------- Adresszeile */

  function renderOmnibox(state) {
    const tab = activeTab()
    if (!tab) return
    const focused = document.activeElement === els.omniInput
    if (!focused) {
      let value = ''
      if (!tab.internal) value = tab.url
      if (els.omniInput.value !== value) els.omniInput.value = value
      els.omniInput.classList.toggle('is-internal', !!tab.internal)
      els.omniInput.placeholder = 'Adresse eingeben oder suchen'
    }
    const secure = !tab.internal && /^https:/i.test(tab.url)
    const insecure = !tab.internal && /^http:/i.test(tab.url)
    els.omniLock.className = `omni-lock${tab.internal ? ' hidden' : secure ? ' secure' : insecure ? ' insecure' : ''}`
    els.omniLock.innerHTML = tab.internal
      ? ''
      : secure
        ? icons.lock({ size: 13 })
        : insecure
          ? icons.warning({ size: 13 })
          : icons.globe({ size: 13 })
    els.omniLock.title = tab.internal ? '' : insecure ? 'Keine verschlüsselte Verbindung' : secure ? 'Verschlüsselt (HTTPS)' : ''

    els.back.disabled = !tab.canGoBack
    els.forward.disabled = !tab.canGoForward
    els.reload.innerHTML = tab.loading ? icons.stop({ size: 17 }) : icons.reload({ size: 17 })
    els.reload.title = tab.loading ? 'Laden stoppen' : 'Neu laden (Strg+R)'

    els.star.classList.toggle('is-saved', !!tab && !tab.internal && bookmarks.some((bookmark) => bookmark.url === tab.url))
    els.zoom.hidden = !(tab.zoom && Math.abs(tab.zoom - 1) > 0.01)
    if (!els.zoom.hidden) els.zoom.textContent = `${Math.round(tab.zoom * 100)} %`

    // Reader gehört zum Tab: Knopf zeigt, ob die Leseansicht offen ist.
    const readerAvailable = !tab.internal && !tab.error
    els.reader.disabled = !readerAvailable
    els.reader.classList.toggle('is-active', !!tab.reader)
    els.reader.title = tab.reader
      ? 'Reader schließen (F9) – Leseposition bleibt erhalten'
      : readerAvailable
        ? 'Reader-Modus (F9)'
        : 'Der Reader braucht eine echte Webseite mit Artikel'

    const stats = state.stats || {}
    const blocked = stats.site || 0
    els.shieldCount.textContent = blocked > 0 ? String(blocked) : ''
    els.shieldBtn.classList.toggle('is-off', stats.enabled === false)
    els.shieldBtn.classList.toggle('is-private', !!state.isPrivate)
    els.shieldBtn.title = stats.enabled === false ? 'Schutz für diese Seite aus' : 'Lucavis Schutz – Schutz aktiv'
    els.split.classList.toggle('is-active', !!state.splitTabId)

    // Downloads: Zahl laufender Übertragungen und Kurzhinweis im Titel.
    const hint = state.downloadHint || {}
    els.downloadDot.hidden = !state.downloadCount
    els.downloadDot.textContent = state.downloadCount ? String(state.downloadCount) : ''
    els.downloads.title = state.downloadCount
      ? `Downloads (Strg+J) – ${hint.text || `${state.downloadCount} laufen`}`
      : `Downloads (Strg+J)${hint.text ? ` – ${hint.text}` : ''}`
    els.downloads.setAttribute('aria-label', state.downloadCount ? `Downloads, ${state.downloadCount} laufen` : 'Downloads')
    els.sidebarToggle.classList.toggle('is-active', !!state.ui?.sidebar)
  }

  /* ------------------------------------------------------------------ Suchleiste */

  function openFind() {
    els.findbar.hidden = false
    els.findInput.focus()
    els.findInput.select()
    if (els.findInput.value) runFind(false)
    ctx.scheduleLayout?.()
  }

  function closeFind() {
    els.findbar.hidden = true
    api.invoke('page.findStop')
    ctx.scheduleLayout?.()
  }

  const runFind = debounce((next) => {
    api.invoke('page.find', { text: els.findInput.value, findNext: !!next })
  }, 90)

  function wireFind() {
    els.findInput.addEventListener('input', () => {
      els.findCount.textContent = '0/0'
      runFind(false)
    })
    els.findInput.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault()
        api.invoke('page.find', { text: els.findInput.value, findNext: true, forward: !event.shiftKey })
      } else if (event.key === 'Escape') {
        event.preventDefault()
        closeFind()
      }
    })
    els.findPrev.addEventListener('click', () => api.invoke('page.find', { text: els.findInput.value, findNext: true, forward: false }))
    els.findNext.addEventListener('click', () => api.invoke('page.find', { text: els.findInput.value, findNext: true, forward: true }))
    els.findClose.addEventListener('click', closeFind)
  }

  ctx.openFind = openFind
  ctx.closeFind = closeFind

  /* ------------------------------------------------------------------ Ereignisse */

  function wireControls() {
    els.back.addEventListener('click', () => api.invoke('nav.back'))
    els.forward.addEventListener('click', () => api.invoke('nav.forward'))
    els.reload.addEventListener('click', () => {
      const tab = activeTab()
      if (tab?.loading) api.invoke('nav.stop')
      else api.invoke('nav.reload')
    })
    els.star.addEventListener('click', () => ctx.toggleBookmark())
    els.reader.addEventListener('click', () => api.invoke('page.reader'))
    els.split.addEventListener('click', () => api.invoke('tabs.split', { action: 'toggle' }))
    els.zoom.addEventListener('click', () => api.invoke('page.zoom', { direction: 'reset' }))
    els.shieldBtn.addEventListener('click', () => ctx.setSidebar('shield'))
    els.sidebarToggle.addEventListener('click', () => ctx.setSidebar(snapshot?.ui?.sidebar ? null : 'tabs'))
    els.palette.addEventListener('click', () => ctx.openPalette())
    els.panic.addEventListener('click', () => api.invoke('panic.run'))
    els.downloads.addEventListener('click', () => ctx.openOverlay('downloads'))
    els.menu.addEventListener('click', (event) => {
      const rect = event.currentTarget.getBoundingClientRect()
      api.invoke('win.menu', { x: rect.right - 210, y: rect.bottom })
    })
    els.newTab.addEventListener('click', () => api.invoke('tabs.new', {}))
    els.newTab.addEventListener('contextmenu', (event) => {
      event.preventDefault()
      api.invoke('tabs.newMenu', { x: event.clientX, y: event.clientY })
    })
    for (const button of els.windowControls.querySelectorAll('[data-win]')) {
      button.addEventListener('click', () => {
        const action = button.dataset.win
        if (action === 'minimize') api.invoke('win.minimize')
        else if (action === 'maximize') api.invoke('win.maximize')
        else api.invoke('win.close')
      })
    }
    const splitClose = $('#splitClose')
    if (splitClose) {
      splitClose.addEventListener('click', (event) => {
        event.stopPropagation()
        api.invoke('tabs.split', { action: 'close' })
      })
    }

    els.mainPaneBar.addEventListener('click', () => api.invoke('tabs.focusPane', { pane: 'main' }))
    els.splitLabel.addEventListener('click', (event) => {
      if (event.target.closest('button')) return
      api.invoke('tabs.focusPane', { pane: 'split' })
    })

    let ratioDrag = false
    const clampRatio = (ratio) => Math.min(0.75, Math.max(0.25, ratio))
    const applyRatio = (ratio) => {
      els.content.style.setProperty('--split-ratio', `${(clampRatio(ratio) * 100).toFixed(2)}%`)
      ctx.scheduleLayout?.()
    }
    const ratioFromPointer = (event) => {
      const rect = els.content.getBoundingClientRect()
      if (!rect.width) return 0.5
      return clampRatio((event.clientX - rect.left) / rect.width)
    }
    els.splitDivider.addEventListener('pointerdown', (event) => {
      if (!snapshot?.splitTabId) return
      event.preventDefault()
      ratioDrag = true
      document.body.classList.add('resizing-split')
      els.splitDivider.setPointerCapture?.(event.pointerId)
      applyRatio(ratioFromPointer(event))
    })
    els.splitDivider.addEventListener('pointermove', (event) => {
      if (!ratioDrag) return
      applyRatio(ratioFromPointer(event))
    })
    const endRatioDrag = (event) => {
      if (!ratioDrag) return
      ratioDrag = false
      document.body.classList.remove('resizing-split')
      try {
        els.splitDivider.releasePointerCapture?.(event.pointerId)
      } catch {
        /* Zeiger schon frei */
      }
      const value = parseFloat(els.content.style.getPropertyValue('--split-ratio')) || 50
      api.invoke('win.splitRatio', { ratio: value / 100 })
    }
    els.splitDivider.addEventListener('pointerup', endRatioDrag)
    els.splitDivider.addEventListener('pointercancel', endRatioDrag)
    els.splitDivider.addEventListener('dblclick', () => {
      applyRatio(0.5)
      api.invoke('win.splitRatio', { ratio: 0.5 })
    })

    // Esc schließt die Suche auch dann, wenn der Fokus gerade woanders liegt.
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && !els.findbar.hidden) {
        event.preventDefault()
        closeFind()
      }
    })

    // Rechtsklick in eigenen Textfeldern: Ausschneiden/Kopieren/Einfügen.
    // In der Vorschau übernimmt das der Browser selbst.
    if (!ctx.demo) {
      document.addEventListener('contextmenu', (event) => {
        const target = event.target
        if (!(target instanceof Element)) return
        if (!target.closest('input, textarea, [contenteditable="true"]')) return
        event.preventDefault()
        api.invoke('ui.editMenu', { x: event.clientX, y: event.clientY })
      })
    }

    wireFind()
  }

  /* ------------------------------------------------------------- Drag and Drop */

  const detachZone = $('#detachZone')

  /** Gruppen-Chip unter dem Mauszeiger – Ziel für „Tab in die Gruppe legen“. */
  function groupUnder(event) {
    return event.target instanceof Element ? event.target.closest('.tab-group') : null
  }

  /**
   * Ein gruppierter Tab bleibt beim Ziehen in seiner Gruppe: Umsortiert wird
   * nur innerhalb seines Gruppenblocks. Heraus kommt er ausschließlich über
   * das Feld »Aus Gruppe lösen«.
   */
  function dragTargets(draggedTab) {
    const nodes = [...tabstrip.querySelectorAll('.tab')]
    if (!draggedTab?.groupId) return nodes
    return nodes.filter((node) => {
      const tab = snapshot?.tabs.find((entry) => entry.id === Number(node.dataset.id))
      return tab?.groupId === draggedTab.groupId
    })
  }

  /**
   * Nächster erlaubter Tab zur Mausposition. Beim nativen Ziehen trifft
   * Chromium nicht immer genau den Tab unter dem Zeiger – ohne diesen Rückfall
   * bliebe die Einfügemarke unsichtbar.
   */
  function nearestNode(nodes, x, ignoreId) {
    let best = null
    let bestDistance = Infinity
    const stripRect = tabstrip.getBoundingClientRect()
    for (const node of nodes) {
      if (Number(node.dataset.id) === ignoreId) continue
      const rect = node.getBoundingClientRect()
      if (!rect.width) continue
      // Nur sichtbare Tabs – ein Drop am Rand soll nicht in den off-screen-Bereich zielen.
      if (rect.right < stripRect.left || rect.left > stripRect.right) continue
      const distance = Math.abs(x - (rect.x + rect.width / 2))
      if (distance < bestDistance) {
        bestDistance = distance
        best = node
      }
    }
    return best
  }

  function dropNodeFor(event, draggedId) {
    const current = snapshot
    if (!current) return null
    const draggedTab = current.tabs.find((tab) => tab.id === draggedId)
    const targets = dragTargets(draggedTab)
    let node = event.target instanceof Element ? event.target.closest('.tab') : null
    if (!node || !targets.includes(node) || Number(node.dataset.id) === draggedId) {
      node = nearestNode(targets, event.clientX, draggedId)
    }
    return node
  }

  // Beide Lebenszyklen – Tab-Streifen und Seitenleiste – laufen über denselben
  // Controller. Hier stehen nur die Unterschiede dieses Streifens.
  // Nach einem Drop soll die Vorschau nicht sofort wieder aufgehen, nur weil
  // der Zeiger zufällig auf dem Ziel-Tab landet.
  let dragEndedAt = 0

  const drag = createDragController({
    root: tabstrip,
    itemSelector: '.tab',
    detachZone,
    items: () => snapshot?.tabs || [],
    itemId: (node) => Number(node.dataset.id),
    itemFor: (id) => (snapshot?.tabs || []).find((tab) => tab.id === id) || null,
    ignoreStart: (node) => node.classList.contains('pinned'),
    groupTargetOf: groupUnder,
    markItemTarget({ event, dragId: dragged }) {
      const node = dropNodeFor(event, dragged)
      if (!node) return false
      const rect = node.getBoundingClientRect()
      node.classList.add(event.clientX < rect.x + rect.width / 2 ? 'drop-before' : 'drop-after')
      return true
    },
    resolveItemDrop({ event, dragId: dragged }) {
      const current = snapshot
      if (!current) return null
      const node = dropNodeFor(event, dragged)
      if (!node) return null
      const targetTab = current.tabs.find((tab) => tab.id === Number(node.dataset.id))
      if (!targetTab || targetTab.id === dragged) return null
      return { targetTab, node }
    },
    dropItem({ id: dragged, targetTab, node, event }) {
      const current = snapshot
      if (!current) return
      const ids = current.tabs.map((tab) => tab.id).filter((id) => id !== dragged)
      let index = ids.indexOf(targetTab.id)
      if (index < 0) index = ids.length
      const rect = node.getBoundingClientRect()
      if (event.clientX >= rect.x + rect.width / 2) index += 1
      ids.splice(clampIndexForGroups(current.tabs, dragged, index), 0, dragged)
      api.invoke('tabs.reorder', { ids })
    },
    dropGroup({ id: dragged, groupId }) {
      api.invoke('tabs.groupSet', { id: dragged, groupId, dock: true, expand: true })
      const group = (snapshot?.groups || []).find((entry) => entry.id === groupId)
      ctx.setStatus?.(`In Gruppe »${group?.name || 'Gruppe'}« gelegt.`, 'ok', { lock: true })
    },
    dropDetach({ id: dragged }) {
      api.invoke('tabs.groupSet', { id: dragged, groupId: null })
      ctx.setStatus?.('Aus der Gruppe gelöst.', 'ok', { lock: true })
    },
    wantsDetach: (item) => !!item?.groupId,
    ghostLabel: (item) => item?.title,
    // Beim Ziehen ist die Vorschau im Weg – sie zeigt den alten Tab.
    onStart: () => preview.hide(),
    onFinish: () => {
      preview.hide()
      dragEndedAt = Date.now()
    }
  })

  /* ------------------------------------------------------------------ Vorschau */

  const preview = createTabPreview({ api, tabstrip, getSettings })
  ctx.showTabPreview = preview.showNow

  tabstrip.addEventListener('mouseover', (event) => {
    if (drag.isDragging() || Date.now() - dragEndedAt < 600) return
    const node = event.target instanceof Element ? event.target.closest('.tab') : null
    if (!node) return
    preview.schedule(Number(node.dataset.id), node)
  })
  tabstrip.addEventListener('mouseout', (event) => {
    const node = event.target instanceof Element ? event.target.closest('.tab') : null
    if (!node) return
    if (event.relatedTarget instanceof Node && node.contains(event.relatedTarget)) return
    preview.scheduleHide()
  })
  tabstrip.addEventListener('mouseleave', () => {
    // Blendet das Öffnen der Karte die Seite aus, meldet Chromium ein
    // synthetisches Mouseleave. Es kommt ohne echte Zeigerbewegung; nur dann
    // bleibt die Karte stehen. Ein echtes Wegziehen hat den Zeiger bewegt und
    // schließt sofort – ohne 300-ms-Fenster.
    if (preview.isOpen() && preview.isUnmovedSinceOpen()) return
    preview.hide()
  })

  /* ------------------------------------------------------------------- Render */

  function renderSplit(state) {
    const splitTab = state.splitTabId ? state.tabs.find((tab) => tab.id === state.splitTabId) : null
    const showSplit = !!splitTab && splitTab.id !== state.activeTabId
    els.content.classList.toggle('split', showSplit)
    els.splitSlot.hidden = !showSplit
    els.splitDivider.hidden = !showSplit
    els.mainPaneBar.hidden = !showSplit
    const focusedSide = showSplit && state.activePane === 'split'
    els.content.classList.toggle('focus-split', focusedSide)
    els.content.classList.toggle('focus-main', showSplit && !focusedSide)
    if (showSplit) {
      els.content.style.setProperty('--split-ratio', `${(Number(state.splitRatio) || 0.5) * 100}%`)
      const main = state.tabs.find((tab) => tab.id === state.activeTabId)
      els.mainPaneTitle.textContent = main ? main.title || prettyUrl(main.url) : ''
      els.splitFocus.textContent = focusedSide ? 'Tastatur hier' : 'Klick für Fokus'
    }
    els.splitEmpty.hidden = !(showSplit && splitTab?.internal)
    const titleNode = $('#splitTitle')
    if (titleNode) titleNode.textContent = splitTab ? splitTab.title || prettyUrl(splitTab.url) || 'Neuer Tab' : 'Splitscreen'
    ctx.scheduleLayout?.()
  }

  function render(state) {
    // Wechselt der aktive Tab, gehört die alte Vorschau nicht mehr dazu.
    if (snapshot && snapshot.activeTabId !== state.activeTabId) preview.hide()
    snapshot = state
    renderTabs(state)
    renderOmnibox(state)
    renderBookmarkBar()
    renderSplit(state)
    updateStar()
  }

  onState(render)
  wireControls()
  refreshBookmarks()

  /* ---------------------------------------------------- Ereignisse vom Prozess */

  api.on('ui:hover', ({ url }) => {
    if (lockedStatus) return
    if (!url) {
      els.statusPill.hidden = true
      return
    }
    setStatus(prettyUrl(url))
  })

  api.on('toast', ({ text, tone }) => setStatus(text, tone || 'info', { lock: true }))

  api.on('find:result', ({ matches, active }) => {
    els.findCount.textContent = `${matches ? active : 0}/${matches || 0}`
  })

  api.on('ui:command', (payload) => {
    const name = payload?.name
    if (name === 'focus-omnibox') ctx.focusOmnibox()
    else if (name === 'palette') ctx.openPalette()
    else if (name === 'eve') ctx.toggleEve?.()
    else if (name === 'find') openFind()
    else if (name === 'overlay') ctx.openOverlay(payload.overlay)
    else if (name === 'shortcuts') ctx.openOverlay('settings', { section: 'shortcuts' })
    else if (name === 'clear-data') ctx.openOverlay('clear-data')
    else if (name === 'tab-preview') preview.showNow(payload?.id ?? snapshot?.activeTabId)
    else if (name === 'ambient') ctx.openAmbient?.()
    else if (name === 'quickcapture') ctx.openOverlay('quickcapture')
    else if (name === 'app-create') ctx.openOverlay('app-create', payload)
    else if (name === 'group-rename')
      ctx.openOverlay('group-rename', { groupId: payload.groupId, name: payload.name, color: payload.color })
  })

  api.on('chrome:hidden', (hidden) => {
    document.body.classList.toggle('chrome-hidden', !!hidden)
    ctx.scheduleLayout?.()
  })

  // Nach dem Start einmal messen, damit die Views sofort sitzen.
  requestAnimationFrame(() => ctx.scheduleLayout?.())

  return { setStatus, refreshBookmarks, hydrateIcons }
}
