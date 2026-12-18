/**
 * Seitenleiste.
 *
 * Acht Ansichten, immer dieselbe Breite: Tabs, Lesezeichen, Verlauf,
 * Downloads, Notizen, Kopierverlauf, Schutz und ein echtes Web-Panel (eigene
 * Webansicht, z. B. für Messenger oder Musik).
 */

import { $, el, debounce, prettyUrl, hostOf, faviconNode, formatBytes, dayLabel, formatTime, relativeTime } from './util.js?v=1.15.0'
import { icons, panelIcons, panelLabels } from './icons.js?v=1.15.0'
import { onState } from './state.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import { scheduleLayout } from './layout.js?v=1.15.0'
import { createDragController } from './dragcontroller.js?v=1.15.0'
import { renderEvePanel } from './eve-panel.js?v=1.15.0'

const PANELS = ['tabs', 'bookmarks', 'history', 'downloads', 'notes', 'clipboard', 'eve', 'shield', 'panel']

const PANEL_SUGGESTIONS = [
  { label: 'WhatsApp Web', url: 'https://web.whatsapp.com/' },
  { label: 'Discord', url: 'https://discord.com/app' },
  { label: 'YouTube Music', url: 'https://music.youtube.com/' },
  { label: 'Notion', url: 'https://www.notion.so/' },
  { label: 'Gmail', url: 'https://mail.google.com/' }
]

export function initPanels(ctx) {
  const api = ctx.api
  const sidebar = $('#sidebar')
  const nav = $('#sidebarNav')
  const body = $('#sidebarBody')
  const title = $('#sidebarTitle')
  const panelSlot = $('#panelSlot')
  const panelBar = el('div', { class: 'panel-bar', hidden: true })
  sidebar.insertBefore(panelBar, panelSlot)

  /**
   * Sichtbares Ziel während des Ziehens: Ein gruppierter Tab verlässt seine
   * Gruppe nur hier – nicht mehr durch Ablegen auf einem anderen Tab.
   */
  const detachZone = el('div', {
    class: 'detach-zone sidebar-detach',
    hidden: true,
    title: 'Tab hierher ziehen, um ihn aus seiner Gruppe zu lösen'
  })
  detachZone.textContent = 'Aus Gruppe lösen'
  sidebar.insertBefore(detachZone, body)

  let snapshot = null
  let panel = null
  let currentQuery = ''
  let notesLoaded = false
  let notesTimer = null
  let bookmarksCache = []
  let lastPanel = null

  /* ---------------------------------------------------------------- Navigationsleiste */

  const navButtons = new Map()
  for (const kind of PANELS) {
    const button = el('button', {
      class: 'nav-tab',
      title: panelLabels[kind],
      'aria-label': panelLabels[kind]
    })
    button.innerHTML = panelIcons[kind]({ size: 16 })
    button.addEventListener('click', () => {
      if (snapshot?.ui?.sidebar === kind) setSidebar(null)
      else setSidebar(kind)
    })
    navButtons.set(kind, button)
    nav.appendChild(button)
  }

  $('#sidebarClose').innerHTML = icons.close({ size: 15 })
  $('#sidebarClose').addEventListener('click', () => setSidebar(null))
  $('#sidebarToggle').innerHTML = icons.panel({ size: 17 })

  /* ------------------------------------------------------------------ Web-Panel */

  const panelUrlInput = el('input', {
    class: 'panel-url',
    type: 'text',
    placeholder: 'Adresse für das Web-Panel',
    spellcheck: 'false'
  })
  const panelReload = el('button', { class: 'icon-btn small', title: 'Neu laden' })
  panelReload.innerHTML = icons.reload({ size: 15 })
  const panelTab = el('button', { class: 'icon-btn small', title: 'In einem Tab öffnen' })
  panelTab.innerHTML = icons.external({ size: 15 })
  panelBar.append(panelUrlInput, panelReload, panelTab)

  panelReload.addEventListener('click', () => api.invoke('win.panelReload'))
  panelTab.addEventListener('click', () => api.invoke('win.panelToTab'))
  panelUrlInput.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return
    let value = panelUrlInput.value.trim()
    if (!value) return
    if (!/^https?:\/\//i.test(value)) value = `https://${value}`
    api.invoke('win.panel', { url: value })
  })

  /* ------------------------------------------------------------------- Helfer */

  function setSidebar(kind) {
    if (kind && !PANELS.includes(kind)) kind = null
    api.invoke('win.sidebar', { kind })
  }
  ctx.setSidebar = setSidebar
  ctx.toggleEve = () => setSidebar(snapshot?.ui?.sidebar === 'eve' ? null : 'eve')

  /* ------------------------------------------------ Tabs in Gruppen ziehen */

  let dragFromButton = false
  let pendingRender = false

  function dropGroupRow(event) {
    return event.target instanceof Element ? event.target.closest('.group-row') : null
  }

  /** Während des Ziehens nicht neu zeichnen – sonst verschwindet die Zeile. */
  function flushPendingRender() {
    if (!pendingRender) return
    pendingRender = false
    renderPanel()
  }

  // Derselbe Controller wie im Tab-Streifen. Hier sind Gruppenzeilen die
  // einzigen Ziele; ein Ablegen auf einem anderen Tab verschiebt nichts.
  const drag = createDragController({
    root: body,
    itemSelector: '.list-item[data-tab]',
    detachZone,
    items: () => snapshot?.tabs || [],
    itemId: (node) => Number(node.dataset.tab),
    itemFor: (id) => (snapshot?.tabs || []).find((tab) => tab.id === id) || null,
    ignoreStart: () => dragFromButton,
    groupTargetOf: dropGroupRow,
    markItemTarget: () => false,
    resolveItemDrop: () => null,
    dropGroup({ id: dragged, groupId }) {
      // dock: hinter die Gruppe sortieren; expand: zugeklappte Gruppe kurz öffnen.
      api.invoke('tabs.groupSet', { id: dragged, groupId, dock: true, expand: true })
      const group = (snapshot?.groups || []).find((entry) => entry.id === groupId)
      ctx.setStatus?.(`In Gruppe »${group?.name || 'Gruppe'}« gelegt.`, 'ok', { lock: true })
    },
    dropDetach({ id: dragged }) {
      api.invoke('tabs.groupSet', { id: dragged, groupId: null })
      ctx.setStatus?.('Aus der Gruppe gelöst.', 'ok', { lock: true })
    },
    onFinish() {
      dragFromButton = false
      flushPendingRender()
    }
  })

  // Ein Druck auf Anheften/Schließen soll kein Ziehen auslösen.
  body.addEventListener('mousedown', (event) => {
    dragFromButton = event.target instanceof Element && !!event.target.closest('.row-actions')
  })

  function rowOpen(url, newTab = false) {
    if (newTab) api.invoke('tabs.create', { url, activate: true })
    else api.invoke('nav.go', { input: url })
  }

  function searchField(placeholder, value, onChange) {
    const input = el('input', { type: 'text', placeholder, value, spellcheck: 'false' })
    input.dataset.focus = `${panel}-search`
    input.addEventListener('input', () => {
      currentQuery = input.value
      onChange(input.value)
      scheduleLayout()
    })
    const wrap = el('div', { class: 'panel-search' })
    wrap.appendChild(input)
    return wrap
  }

  function emptyState(iconName, text) {
    const wrap = el('div', { class: 'empty' })
    wrap.innerHTML = panelIcons[iconName]?.({ size: 22 }) || icons.info({ size: 22 })
    wrap.appendChild(el('span', { text }))
    return wrap
  }

  /* --------------------------------------------------------------------- Tabs */

  function workspaceBar() {
    const wrap = el('div', { class: 'workspace-switch' })
    const head = el('div', { class: 'workspace-switch-head' })
    head.appendChild(el('span', { text: 'Arbeitsbereiche' }))
    head.appendChild(el('div', { class: 'grow' }))
    const add = el('button', { class: 'icon-btn tiny', title: 'Neuen Arbeitsbereich anlegen' })
    add.innerHTML = icons.plus({ size: 13 })
    add.addEventListener('click', async () => {
      const result = await call(api, 'workspaces.create', {})
      if (!result?.ok) ctx.setStatus?.(result?.error || 'Arbeitsbereich nicht angelegt.', 'warn', { lock: true })
      else ctx.setStatus?.(`Arbeitsbereich »${result.workspace.name}« angelegt.`, 'ok', { lock: true })
    })
    head.appendChild(add)
    wrap.appendChild(head)

    for (const workspace of snapshot.workspaces || []) {
      const row = el('div', {
        class: `workspace-row${workspace.active ? ' is-active' : ''}`,
        role: 'button',
        tabindex: '0',
        title: `${workspace.name} · ${workspace.tabCount} Tab${workspace.tabCount === 1 ? '' : 's'}\nKlick: wechseln · Doppelklick: umbenennen`
      })
      row.appendChild(el('span', { class: 'ws-name', text: workspace.name }))
      row.appendChild(el('span', { class: 'ws-count', text: String(workspace.tabCount || 0) }))
      const remove = el('button', { class: 'ws-del', title: 'Arbeitsbereich löschen' })
      remove.innerHTML = icons.close({ size: 11 })
      remove.addEventListener('click', async (event) => {
        event.stopPropagation()
        const result = await call(api, 'workspaces.remove', { id: workspace.id })
        if (!result?.ok) ctx.setStatus?.(result?.error || 'Löschen nicht möglich.', 'warn', { lock: true })
        else ctx.setStatus?.(`Arbeitsbereich »${workspace.name}« gelöscht.`, 'info', { lock: true })
      })
      row.appendChild(remove)
      row.addEventListener('click', () => {
        if (!workspace.active) call(api, 'workspaces.switch', { id: workspace.id })
      })
      row.addEventListener('keydown', (event) => {
        // Enter auf dem Löschen-Knopf darf nicht zusätzlich wechseln.
        if (event.target !== row) return
        if (event.key !== 'Enter' && event.key !== ' ') return
        event.preventDefault()
        if (!workspace.active) call(api, 'workspaces.switch', { id: workspace.id })
      })
      row.addEventListener('dblclick', (event) => {
        event.preventDefault()
        startWorkspaceRename(workspace, row)
      })
      wrap.appendChild(row)
    }
    return wrap
  }

  function startWorkspaceRename(workspace, row) {
    const input = el('input', { class: 'workspace-rename', type: 'text', value: workspace.name, spellcheck: 'false' })
    row.replaceWith(input)
    input.focus()
    input.select()
    let done = false
    const finish = async (save) => {
      if (done) return
      done = true
      const name = input.value.trim()
      if (save && name && name !== workspace.name) {
        const result = await call(api, 'workspaces.rename', { id: workspace.id, name })
        if (!result?.ok) ctx.setStatus?.('Umbenennen fehlgeschlagen.', 'warn', { lock: true })
      }
      window.setTimeout(() => renderPanel(), 120)
    }
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault()
        finish(true)
      } else if (event.key === 'Escape') {
        event.preventDefault()
        finish(false)
      }
    })
    input.addEventListener('blur', () => finish(true))
  }

  /** Eingefrorene Arbeitsbereiche – lokal, direkt über den Tabs. */
  function snapshotsSection() {
    const list = Array.isArray(snapshot?.snapshots) ? snapshot.snapshots : []
    const wrap = el('div', { class: 'snapshots-section' })
    const head = el('div', { class: 'workspace-switch-head' })
    head.appendChild(el('span', { text: 'Snapshots' }))
    head.appendChild(el('div', { class: 'grow' }))
    const add = el('button', { class: 'icon-btn tiny', title: 'Aktuellen Arbeitsbereich einfrieren' })
    add.innerHTML = icons.workspace({ size: 13 })
    add.addEventListener('click', () => ctx.openOverlay?.('snapshot-save', { count: list.length }))
    head.appendChild(add)
    wrap.appendChild(head)

    if (!list.length) {
      wrap.appendChild(
        el('div', {
          class: 'panel-note',
          text: 'Noch kein Snapshot. Friert Tabs, Gruppen, Notizen und die Fenstergröße ein – lokal und ohne Konto.'
        })
      )
      return wrap
    }
    for (const entry of list) {
      const row = el('div', {
        class: 'snapshot-row',
        role: 'button',
        tabindex: '0',
        dataset: { snapshot: entry.id },
        title: `${entry.name}\n${entry.tabCount} Tab${entry.tabCount === 1 ? '' : 's'}${entry.groupCount ? ` · ${entry.groupCount} Gruppe${entry.groupCount === 1 ? '' : 'n'}` : ''}\nKlick: Vorschau und Wiederherstellen`
      })
      const icon = el('span', { class: 'snap-row-icon' })
      icon.innerHTML = icons.workspace({ size: 14 })
      row.appendChild(icon)
      const main = el('div', { class: 'snap-row-main' })
      main.appendChild(el('div', { class: 'snap-row-name', text: entry.name }))
      main.appendChild(
        el('div', {
          class: 'snap-row-meta',
          text: `${entry.tabCount} Tab${entry.tabCount === 1 ? '' : 's'}${entry.groupCount ? ` · ${entry.groupCount} Gruppe${entry.groupCount === 1 ? '' : 'n'}` : ''}${entry.source === 'auto' ? ' · beim Beenden' : ''}`
        })
      )
      row.appendChild(main)
      const remove = el('button', { class: 'snap-row-del', title: 'Snapshot löschen' })
      remove.innerHTML = icons.trash({ size: 12 })
      remove.addEventListener('click', async (event) => {
        event.stopPropagation()
        const result = await call(api, 'snapshots.remove', { id: entry.id })
        if (result?.ok) ctx.setStatus?.(`Snapshot »${entry.name}« gelöscht.`, 'info', { lock: true })
        else ctx.setStatus?.(result?.error || 'Snapshot nicht gelöscht.', 'warn', { lock: true })
      })
      row.appendChild(remove)
      const open = () => ctx.openOverlay?.('snapshot-preview', { id: entry.id })
      row.addEventListener('click', open)
      row.addEventListener('keydown', (event) => {
        if (event.target !== row) return
        if (event.key !== 'Enter' && event.key !== ' ') return
        event.preventDefault()
        open()
      })
      wrap.appendChild(row)
    }
    return wrap
  }

  /** Seiten-Apps: eigenes Fenster ohne Browserleiste, Verknüpfung, Entfernen. */
  function appsSection() {
    const wrap = el('div', { class: 'apps-section' })
    const head = el('div', { class: 'workspace-switch-head' })
    head.appendChild(el('span', { text: 'Seiten-Apps' }))
    head.appendChild(el('div', { class: 'grow' }))
    const add = el('button', { class: 'icon-btn tiny', title: 'Aktuelle Seite als App anlegen (Strg+Alt+A)' })
    add.innerHTML = icons.plus({ size: 13 })
    add.addEventListener('click', () => {
      const tab = snapshot.tabs.find((entry) => entry.id === snapshot.activeTabId)
      if (!tab || tab.internal) {
        ctx.setStatus?.('Nur eine echte Webseite lässt sich als App anlegen.', 'warn', { lock: true })
        return
      }
      ctx.openOverlay?.('app-create', {
        tab: { id: tab.id, title: tab.title, url: tab.url, favicon: tab.favicon || '' }
      })
    })
    head.appendChild(add)
    wrap.appendChild(head)

    const apps = Array.isArray(snapshot.apps) ? snapshot.apps : []
    if (!apps.length) {
      wrap.appendChild(
        el('div', {
          class: 'panel-note',
          text: 'Noch keine Seite als App. Sie öffnet sich dann in einem eigenen Fenster ohne Adresszeile und Tabs.'
        })
      )
      return wrap
    }
    for (const app of apps) {
      const row = el('div', { class: 'list-item app-row', title: `${app.name}\n${app.url}` })
      row.appendChild(faviconNode(app.url, app.icon, 15))
      const main = el('div', { class: 'list-item-main' })
      main.appendChild(el('div', { class: 'list-item-title', text: app.name }))
      main.appendChild(el('div', { class: 'list-item-sub', text: prettyUrl(app.url) }))
      row.appendChild(main)

      const actions = el('div', { class: 'row-actions', style: 'opacity:1' })
      const shortcut = el('button', { class: 'icon-btn tiny', title: 'Verknüpfung im Startmenü anlegen' })
      shortcut.innerHTML = icons.pin({ size: 13 })
      shortcut.addEventListener('click', async (event) => {
        event.stopPropagation()
        const result = await call(api, 'apps.shortcut', { id: app.id })
        if (result?.ok) ctx.setStatus?.(`Verknüpfung angelegt: ${result.path}`, 'ok', { lock: true })
        else ctx.setStatus?.(result?.error || 'Verknüpfung nicht möglich.', 'warn', { lock: true })
      })
      const remove = el('button', { class: 'icon-btn tiny', title: 'App entfernen (Fenster wird geschlossen)' })
      remove.innerHTML = icons.trash({ size: 13 })
      remove.addEventListener('click', async (event) => {
        event.stopPropagation()
        const result = await call(api, 'apps.remove', { id: app.id })
        if (result?.ok) ctx.setStatus?.(`»${app.name}« entfernt.`, 'info', { lock: true })
        else ctx.setStatus?.(result?.error || 'Entfernen nicht möglich.', 'warn', { lock: true })
      })
      actions.append(shortcut, remove)
      row.appendChild(actions)
      row.addEventListener('click', () => api.invoke('apps.open', { id: app.id }))
      wrap.appendChild(row)
    }
    return wrap
  }

  function renderTabs() {
    const wrap = el('div', { class: 'vertical-tabs' })
    if (snapshot.workspaceId) wrap.appendChild(workspaceBar())
    wrap.appendChild(searchField('Tab suchen…', '', (value) => filterTabs(value)))
    const list = el('div', {})
    list.dataset.list = 'tabs'
    wrap.appendChild(list)
    fillTabList(list, snapshot.tabs)
    if (!snapshot.tabs.length) wrap.appendChild(emptyState('tabs', 'Keine Tabs offen'))
    if ((snapshot.groups || []).length) {
      wrap.appendChild(
        el('div', {
          class: 'panel-note',
          text: 'Tab auf eine Gruppe ziehen, um ihn dort abzulegen – zum Lösen auf »Aus Gruppe lösen«.'
        })
      )
    }
    if (!snapshot?.isPrivate) wrap.appendChild(snapshotsSection())
    wrap.appendChild(appsSection())
    return wrap
  }

  function filterTabs(query) {
    const list = body.querySelector('[data-list="tabs"]')
    if (!list) return
    list.textContent = ''
    const needle = query.trim().toLowerCase()
    const visible = snapshot.tabs.filter(
      (tab) => !needle || (tab.title || '').toLowerCase().includes(needle) || (tab.url || '').toLowerCase().includes(needle)
    )
    fillTabList(list, visible)
    if (!visible.length) list.appendChild(emptyState('tabs', 'Kein Treffer'))
  }

  /** Gruppenkopf in der senkrechten Tab-Liste – Klick klappt sie zu. */
  function groupRow(group, count) {
    const row = el('div', {
      class: 'list-item group-row',
      style: `--group:${group.color}`,
      dataset: { group: String(group.id) },
      title: `${group.name} · ${count} Tab${count === 1 ? '' : 's'} · Tab hierher ziehen, um ihn in die Gruppe zu legen`
    })
    row.appendChild(el('span', { class: 'group-marker' }))
    const main = el('div', { class: 'list-item-main' })
    main.appendChild(el('div', { class: 'list-item-title', text: group.name }))
    main.appendChild(
      el('div', {
        class: 'list-item-sub',
        text: `${count} Tab${count === 1 ? '' : 's'}${group.collapsed ? ' · zugeklappt' : ''}`
      })
    )
    row.appendChild(main)
    row.appendChild(el('span', { class: `group-chevron${group.collapsed ? ' is-collapsed' : ''}`, html: icons.chevronDown({ size: 13 }) }))
    row.addEventListener('click', () => api.invoke('tabs.groupCollapse', { id: group.id }))
    row.addEventListener('contextmenu', (event) => {
      event.preventDefault()
      api.invoke('tabs.groupMenu', { id: group.id, x: event.clientX, y: event.clientY })
    })
    return row
  }

  function fillTabList(list, tabs) {
    const groups = Array.isArray(snapshot.groups) ? snapshot.groups : []
    const groupMap = new Map(groups.map((group) => [group.id, group]))
    const placed = new Set()
    for (const tab of tabs) {
      const group = tab.groupId ? groupMap.get(tab.groupId) : null
      if (!group) {
        list.appendChild(tabRow(tab, null))
        continue
      }
      if (!placed.has(group.id)) {
        placed.add(group.id)
        const members = snapshot.tabs.filter((entry) => entry.groupId === group.id)
        list.appendChild(groupRow(group, members.length))
        if (group.collapsed) {
          const activeMember = members.find((entry) => entry.id === snapshot.activeTabId)
          if (activeMember) list.appendChild(tabRow(activeMember, group))
        }
      }
      if (group.collapsed) continue
      list.appendChild(tabRow(tab, group))
    }
  }

  function tabRow(tab, group = null) {
    const row = el('div', {
      class: `list-item${tab.id === snapshot.activeTabId ? ' is-current' : ''}${group ? ' is-grouped' : ''}`,
      style: group ? `--group:${group.color}` : '',
      dataset: { tab: String(tab.id) },
      draggable: tab.pinned ? 'false' : 'true'
    })
    row.appendChild(faviconNode(tab.url, tab.favicon, 15))
    if (tab.suspended && !tab.internal) row.appendChild(el('span', { class: 'tab-sleep', html: icons.moon({ size: 12 }) }))
    const main = el('div', { class: 'list-item-main' })
    main.appendChild(el('div', { class: 'list-item-title', text: tab.title || prettyUrl(tab.url) }))
    const sub = el('div', {
      class: 'list-item-sub',
      text: tab.internal ? 'Neuer Tab' : `${prettyUrl(tab.url)}${tab.suspended ? ' · schläft' : ''}`
    })
    main.appendChild(sub)
    row.appendChild(main)

    const actions = el('div', { class: 'row-actions' })
    const pin = el('button', { class: 'icon-btn tiny', title: tab.pinned ? 'Anheften lösen' : 'Anheften' })
    pin.innerHTML = icons.pin({ size: 13 })
    pin.addEventListener('click', (event) => {
      event.stopPropagation()
      api.invoke('tabs.pin', { id: tab.id })
    })
    const close = el('button', { class: 'icon-btn tiny', title: 'Tab schließen' })
    close.innerHTML = icons.close({ size: 13 })
    close.addEventListener('click', (event) => {
      event.stopPropagation()
      api.invoke('tabs.close', { id: tab.id })
    })
    actions.append(pin, close)
    row.appendChild(actions)

    row.addEventListener('click', () => api.invoke('tabs.activate', { id: tab.id }))
    row.addEventListener('auxclick', (event) => {
      if (event.button === 1) {
        event.preventDefault()
        api.invoke('tabs.close', { id: tab.id })
      }
    })
    row.addEventListener('contextmenu', (event) => {
      event.preventDefault()
      api.invoke('tabs.contextMenu', { id: tab.id, x: event.clientX, y: event.clientY })
    })
    return row
  }

  /* --------------------------------------------------------------- Lesezeichen */

  async function renderBookmarks() {
    const wrap = el('div', {})
    wrap.appendChild(searchField('Lesezeichen suchen…', currentQuery, (value) => filterBookmarks(value)))
    const list = el('div', {})
    list.dataset.list = 'bookmarks'
    wrap.appendChild(list)
    const bookmarks = (await call(api, 'bookmarks.list')) || []
    bookmarksCache = bookmarks
    fillBookmarkList(list, bookmarks, currentQuery)
    return wrap
  }

  function filterBookmarks(query) {
    const list = body.querySelector('[data-list="bookmarks"]')
    if (!list) return
    list.textContent = ''
    fillBookmarkList(list, bookmarksCache, query)
  }

  function fillBookmarkList(list, bookmarks, query) {
    const needle = String(query || '').trim().toLowerCase()
    const filtered = bookmarks.filter(
      (bookmark) =>
        !needle || (bookmark.title || '').toLowerCase().includes(needle) || (bookmark.url || '').toLowerCase().includes(needle)
    )
    if (!filtered.length) {
      list.appendChild(emptyState('bookmarks', needle ? 'Kein Treffer' : 'Noch keine Lesezeichen'))
      return
    }
    const groups = new Map()
    for (const bookmark of filtered) {
      const key = bookmark.folder || 'Ohne Ordner'
      if (!groups.has(key)) groups.set(key, [])
      groups.get(key).push(bookmark)
    }
    for (const [folder, entries] of groups) {
      list.appendChild(el('div', { class: 'list-group-label', text: folder }))
      for (const bookmark of entries) {
        const row = el('div', { class: 'list-item' })
        row.appendChild(faviconNode(bookmark.url, '', 15))
        const main = el('div', { class: 'list-item-main' })
        main.appendChild(el('div', { class: 'list-item-title', text: bookmark.title || prettyUrl(bookmark.url) }))
        main.appendChild(el('div', { class: 'list-item-sub', text: prettyUrl(bookmark.url) }))
        row.appendChild(main)
        const actions = el('div', { class: 'row-actions' })
        const remove = el('button', { class: 'icon-btn tiny', title: 'Lesezeichen entfernen' })
        remove.innerHTML = icons.trash({ size: 13 })
        remove.addEventListener('click', async (event) => {
          event.stopPropagation()
          await call(api, 'bookmarks.remove', { id: bookmark.id })
          ctx.refreshBookmarks?.()
          renderPanel()
        })
        actions.appendChild(remove)
        row.appendChild(actions)
        row.addEventListener('click', () => rowOpen(bookmark.url))
        row.addEventListener('auxclick', (event) => {
          if (event.button === 1) rowOpen(bookmark.url, true)
        })
        list.appendChild(row)
      }
    }
  }

  /* -------------------------------------------------------------------- Verlauf */

  async function renderHistory() {
    const wrap = el('div', {})
    wrap.appendChild(searchField('Verlauf durchsuchen…', currentQuery, debounce(() => renderPanel(), 180)))
    const list = el('div', {})
    wrap.appendChild(list)
    const entries = (await call(api, 'history.list', { query: currentQuery, limit: 120 })) || []
    if (!entries.length) {
      list.appendChild(emptyState('history', currentQuery ? 'Kein Treffer' : 'Noch keinen Verlauf'))
      return wrap
    }
    let currentDay = ''
    for (const entry of entries) {
      const label = dayLabel(entry.visitedAt)
      if (label !== currentDay) {
        currentDay = label
        list.appendChild(el('div', { class: 'list-group-label', text: label }))
      }
      const row = el('div', { class: 'list-item' })
      row.appendChild(faviconNode(entry.url, '', 15))
      const main = el('div', { class: 'list-item-main' })
      main.appendChild(el('div', { class: 'list-item-title', text: entry.title || prettyUrl(entry.url) }))
      main.appendChild(el('div', { class: 'list-item-sub', text: `${prettyUrl(entry.url)} · ${formatTime(entry.visitedAt)}` }))
      row.appendChild(main)
      const actions = el('div', { class: 'row-actions' })
      const remove = el('button', { class: 'icon-btn tiny', title: 'Eintrag löschen' })
      remove.innerHTML = icons.trash({ size: 13 })
      remove.addEventListener('click', async (event) => {
        event.stopPropagation()
        await call(api, 'history.remove', { url: entry.url, visitedAt: entry.visitedAt })
        renderPanel()
      })
      actions.appendChild(remove)
      row.appendChild(actions)
      row.addEventListener('click', () => rowOpen(entry.url))
      row.addEventListener('auxclick', (event) => {
        if (event.button === 1) rowOpen(entry.url, true)
      })
      list.appendChild(row)
    }
    const more = el('button', { class: 'button ghost', text: 'Gesamten Verlauf öffnen' })
    more.addEventListener('click', () => ctx.openOverlay('history'))
    list.appendChild(el('div', { class: 'panel-note' }, [more]))
    return wrap
  }

  /* ------------------------------------------------------------------ Downloads */

  async function renderDownloads() {
    const wrap = el('div', {})
    const list = el('div', {})
    wrap.appendChild(list)
    const downloads = (await call(api, 'downloads.list')) || []
    if (!downloads.length) {
      list.appendChild(emptyState('downloads', 'Noch keine Downloads'))
      return wrap
    }
    for (const item of downloads.slice(0, 20)) {
      const row = el('div', { class: 'dl-item', title: item.path || item.filename })
      const main = el('div', { class: 'main' })
      main.appendChild(el('div', { class: 'name', text: item.filename }))
      const percent = item.total ? Math.round((item.received / item.total) * 100) : 0
      const metaText =
        item.state === 'completed'
          ? `${formatBytes(item.received)} · fertig`
          : item.state === 'progress'
            ? `${formatBytes(item.received)} von ${formatBytes(item.total)} (${percent} %)${item.rate ? ` · ${formatBytes(item.rate)}/s` : ''}`
            : item.state === 'paused'
              ? `pausiert · ${formatBytes(item.received)} von ${formatBytes(item.total)}`
              : item.state === 'interrupted'
                ? 'unterbrochen – erneut versuchen ist möglich'
                : item.state === 'failed'
                  ? 'fehlgeschlagen'
                  : item.state
      main.appendChild(el('div', { class: 'meta', text: metaText }))
      if (item.state === 'progress' || item.state === 'paused') {
        const progress = el('div', { class: 'progress' })
        progress.appendChild(el('i', { style: `width:${percent}%` }))
        main.appendChild(progress)
      }
      row.appendChild(main)

      const actions = el('div', { class: 'row-actions', style: 'opacity:1' })
      if (item.state === 'completed') {
        const open = el('button', { class: 'icon-btn tiny', title: 'Öffnen' })
        open.innerHTML = icons.external({ size: 13 })
        open.addEventListener('click', () => api.invoke('downloads.open', { id: item.id }))
        const reveal = el('button', { class: 'icon-btn tiny', title: 'Im Ordner zeigen' })
        reveal.innerHTML = icons.folder({ size: 13 })
        reveal.addEventListener('click', () => api.invoke('downloads.reveal', { id: item.id }))
        actions.append(open, reveal)
      } else if (item.state === 'progress' || item.state === 'paused') {
        const cancel = el('button', { class: 'icon-btn tiny', title: 'Abbrechen' })
        cancel.innerHTML = icons.close({ size: 13 })
        cancel.addEventListener('click', () => api.invoke('downloads.cancel', { id: item.id }))
        actions.append(cancel)
      } else if (item.state === 'interrupted' || item.state === 'failed' || item.state === 'cancelled') {
        const retry = el('button', { class: 'icon-btn tiny', title: 'Erneut versuchen' })
        retry.innerHTML = icons.reload({ size: 13 })
        retry.addEventListener('click', () => api.invoke('downloads.retry', { id: item.id }))
        actions.append(retry)
      }
      row.appendChild(actions)
      list.appendChild(row)
    }
    const more = el('button', { class: 'button ghost', text: 'Alle Downloads' })
    more.addEventListener('click', () => ctx.openOverlay('downloads'))
    wrap.appendChild(el('div', { class: 'panel-note' }, [more]))
    return wrap
  }

  /* -------------------------------------------------------------------- Notizen */

  async function renderNotes() {
    const wrap = el('div', { class: 'notes-wrap' })
    const area = el('textarea', { class: 'notes-area', placeholder: 'Gedanken, Links, Merkzettel …' })
    if (!notesLoaded) {
      area.value = (await call(api, 'notes.get')) || ''
      notesLoaded = true
    } else {
      const existing = body.querySelector('.notes-area')
      area.value = existing ? existing.value : ''
    }
    const meta = el('div', { class: 'notes-meta' })
    const count = el('span', { text: `${area.value.length} Zeichen` })
    const state = el('span', { text: 'gespeichert' })
    meta.append(count, state)
    area.addEventListener('input', () => {
      count.textContent = `${area.value.length} Zeichen`
      state.textContent = 'speichert …'
      clearTimeout(notesTimer)
      notesTimer = setTimeout(async () => {
        await call(api, 'notes.set', { text: area.value })
        state.textContent = 'gespeichert'
      }, 400)
    })
    wrap.append(area, meta)
    return wrap
  }

  /* ------------------------------------------------------------ Kopierverlauf */

  let clipboardCache = []

  async function renderClipboard() {
    const wrap = el('div', {})
    const stats = (await call(api, 'clipboard.stats').catch(() => null)) || { count: 0 }
    const head = el('div', { class: 'workspace-switch-head' })
    head.appendChild(el('span', { text: `${stats.count || 0} Eintr${stats.count === 1 ? 'ag' : 'äge'}` }))
    head.appendChild(el('div', { class: 'grow' }))
    if (stats.count) {
      const clear = el('button', { class: 'icon-btn tiny', title: 'Gesamten Kopierverlauf löschen' })
      clear.innerHTML = icons.trash({ size: 13 })
      clear.addEventListener('click', async () => {
        const result = await call(api, 'clipboard.clear')
        if (result?.ok) {
          ctx.setStatus?.('Kopierverlauf gelöscht.', 'info', { lock: true })
          clipboardCache = []
          renderPanel()
        } else {
          ctx.setStatus?.('Kopierverlauf nicht gelöscht.', 'warn', { lock: true })
        }
      })
      head.appendChild(clear)
    }
    wrap.appendChild(head)
    wrap.appendChild(searchField('Kopierverlauf durchsuchen…', currentQuery, (value) => filterClipboard(value)))
    const list = el('div', { class: 'clipboard-list' })
    list.dataset.list = 'clipboard'
    wrap.appendChild(list)
    clipboardCache = (await call(api, 'clipboard.list').catch(() => [])) || []
    fillClipboardList(list, clipboardCache, currentQuery)
    wrap.appendChild(
      el('div', {
        class: 'panel-note',
        text: 'Alles bleibt lokal. Passwortfelder werden nie erfasst; Ausnahmen für Domains stehen unter Einstellungen → Datenschutz.'
      })
    )
    return wrap
  }

  function filterClipboard(query) {
    const list = body.querySelector('[data-list="clipboard"]')
    if (!list) return
    list.textContent = ''
    fillClipboardList(list, clipboardCache, query)
  }

  function fillClipboardList(list, entries, query) {
    const needle = String(query || '').trim().toLowerCase()
    const filtered = entries.filter((entry) => {
      if (!needle) return true
      const haystack = `${entry.text || ''} ${entry.title || ''} ${entry.host || ''} ${entry.url || ''} ${entry.kind === 'image' ? 'Bild' : ''}`.toLowerCase()
      return haystack.includes(needle)
    })
    if (!filtered.length) {
      list.appendChild(emptyState('clipboard', needle ? 'Kein Treffer' : 'Noch kein Kopierverlauf'))
      return
    }
    for (const entry of filtered) {
      const row = el('div', { class: 'list-item clipboard-row', role: 'button', tabindex: '0', dataset: { clipId: entry.id } })
      if (entry.kind === 'image' && entry.thumb) {
        row.appendChild(el('img', { class: 'clipboard-thumb', src: entry.thumb, alt: 'Kopiertes Bild' }))
      } else {
        const icon = el('span', { class: 'clipboard-type' })
        icon.innerHTML = icons.clipboard({ size: 15 })
        row.appendChild(icon)
      }
      const main = el('div', { class: 'list-item-main' })
      const preview =
        entry.kind === 'image'
          ? `Bild${entry.width && entry.height ? ` · ${entry.width} × ${entry.height}` : ''}`
          : String(entry.text || '').replace(/\s+/g, ' ').slice(0, 140)
      main.appendChild(el('div', { class: 'list-item-title clipboard-preview', text: preview || 'Leerer Eintrag' }))
      main.appendChild(
        el('div', {
          class: 'list-item-sub',
          text: `${entry.title || entry.host || 'Unbekannte Herkunft'} · ${relativeTime(entry.at)}`
        })
      )
      row.appendChild(main)
      const copy = () => copyClipboardEntry(entry)
      row.addEventListener('click', copy)
      row.addEventListener('keydown', (event) => {
        if (event.target !== row) return
        if (event.key !== 'Enter' && event.key !== ' ') return
        event.preventDefault()
        copy()
      })
      list.appendChild(row)
    }
    // Enter im Suchfeld nimmt den ersten sichtbaren Eintrag.
    const input = body.querySelector('[data-focus="clipboard-search"]')
    if (input) {
      input.onkeydown = (event) => {
        if (event.key !== 'Enter') return
        event.preventDefault()
        const first = list.querySelector('.clipboard-row')
        if (!first) return
        const entry = clipboardCache.find((item) => item.id === first.dataset.clipId)
        if (entry) copyClipboardEntry(entry)
      }
    }
  }

  async function copyClipboardEntry(entry) {
    const result = await call(api, 'clipboard.copy', { id: entry.id }).catch(() => null)
    if (result?.ok) ctx.setStatus?.('In die Zwischenablage kopiert.', 'ok', { lock: true })
    else ctx.setStatus?.(result?.error || 'Eintrag lässt sich nicht kopieren.', 'warn', { lock: true })
  }

  /* -------------------------------------------------------------------- Schutz */

  async function renderShield() {
    const wrap = el('div', { class: 'shield-panel' })
    const state = (await call(api, 'shield.state')) || {}
    const hero = el('div', { class: 'shield-hero' })
    hero.innerHTML = icons.shieldCheck({ size: 26 })
    const heroText = el('div', {})
    heroText.appendChild(el('strong', { text: String(state.total || 0) }))
    heroText.appendChild(el('span', { text: 'Anzeigen & Tracker insgesamt geblockt' }))
    hero.appendChild(heroText)
    wrap.appendChild(hero)

    const globalRow = el('div', { class: 'switch-row' })
    const globalLabel = el('div', {})
    globalLabel.appendChild(el('div', { class: 'label', text: 'Schutz aktiv' }))
    globalLabel.appendChild(el('div', { class: 'hint', text: `${state.rules || 0} Regeln aktiv` }))
    const globalSwitch = el('button', { class: `switch${state.global ? ' on' : ''}`, title: 'Schutz umschalten' })
    globalSwitch.addEventListener('click', () => api.invoke('shield.setGlobal', { enabled: !state.global }))
    globalRow.append(globalLabel, globalSwitch)
    wrap.appendChild(globalRow)

    if (state.host) {
      const siteRow = el('div', { class: 'switch-row' })
      const siteLabel = el('div', {})
      siteLabel.appendChild(el('div', { class: 'label', text: `Auf ${state.host}` }))
      siteLabel.appendChild(el('div', { class: 'hint', text: `${state.site || 0} Elemente auf dieser Seite geblockt` }))
      const siteEnabled = state.siteEnabled !== false
      const siteSwitch = el('button', { class: `switch${siteEnabled ? ' on' : ''}` })
      siteSwitch.addEventListener('click', () =>
        api.invoke('shield.setSite', { host: state.host, enabled: !siteEnabled })
      )
      siteRow.append(siteLabel, siteSwitch)
      wrap.appendChild(siteRow)
    }

    const listsLabel = el('div', { class: 'list-group-label', text: 'Eigene Listen' })
    wrap.appendChild(listsLabel)
    const lists = el('div', { class: 'shield-lists' })
    const entries = state.lists || []
    if (!entries.length) {
      lists.appendChild(el('div', { class: 'panel-note', text: 'Optional: EasyList oder eine eigene Hosts-Liste als URL hinzufügen.' }))
    }
    for (const list of entries) {
      const row = el('div', { class: 'list-row' })
      const main = el('div', { class: 'grow' })
      main.appendChild(el('div', { text: list.name }))
      main.appendChild(el('div', { class: 'sub', text: `${list.rules || 0} Regeln${list.url ? ' · ' + hostOf(list.url) : ''}` }))
      const toggle = el('button', { class: `switch${list.enabled ? ' on' : ''}`, title: 'Liste umschalten' })
      toggle.addEventListener('click', () => api.invoke('shield.toggleList', { id: list.id, enabled: !list.enabled }))
      const remove = el('button', { class: 'icon-btn tiny', title: 'Liste entfernen' })
      remove.innerHTML = icons.trash({ size: 13 })
      remove.addEventListener('click', () => api.invoke('shield.removeList', { id: list.id }))
      row.append(main, toggle, remove)
      lists.appendChild(row)
    }
    wrap.appendChild(lists)

    const addInput = el('input', { class: 'text-input', type: 'text', placeholder: 'https://…/easylist.txt', spellcheck: 'false', style: 'width:100%' })
    addInput.dataset.focus = 'shield-list-url'
    const addRow = el('div', { class: 'toolbar-row', style: 'margin:0' })
    const addButton = el('button', { class: 'button primary', text: 'Liste hinzufügen' })
    addButton.addEventListener('click', async () => {
      const url = addInput.value.trim()
      if (!url) return
      addButton.disabled = true
      addButton.textContent = 'Lädt …'
      const result = await call(api, 'shield.addList', { url })
      addButton.disabled = false
      addButton.textContent = 'Liste hinzufügen'
      if (result?.ok) {
        addInput.value = ''
        ctx.setStatus?.(`Liste mit ${result.rules} Regeln hinzugefügt.`, 'ok', { lock: true })
        renderPanel()
      } else {
        ctx.setStatus?.(result?.error || 'Liste konnte nicht geladen werden.', 'danger', { lock: true })
      }
    })
    const fileButton = el('button', { class: 'button', title: 'Datei wählen' })
    fileButton.innerHTML = icons.folder({ size: 14 })
    fileButton.addEventListener('click', async () => {
      const result = await call(api, 'shield.addListFile')
      if (result?.ok) {
        ctx.setStatus?.(`Liste mit ${result.rules} Regeln hinzugefügt.`, 'ok', { lock: true })
        renderPanel()
      }
    })
    const refreshButton = el('button', { class: 'button ghost', title: 'Listen aktualisieren' })
    refreshButton.innerHTML = icons.reload({ size: 14 })
    refreshButton.addEventListener('click', async () => {
      const result = await call(api, 'shield.refresh')
      ctx.setStatus?.(`${result?.updated || 0} Listen aktualisiert.`, 'info', { lock: true })
      renderPanel()
    })
    addRow.append(addButton, fileButton, refreshButton)
    wrap.append(addInput, addRow)

    const resetBtn = el('button', { class: 'button ghost', text: 'Zähler dieser Sitzung zurücksetzen' })
    resetBtn.addEventListener('click', async () => {
      await call(api, 'shield.resetSession')
      renderPanel()
    })
    wrap.appendChild(resetBtn)
    return wrap
  }

  /* ------------------------------------------------------------------ Web-Panel */

  function renderPanelSetup() {
    const wrap = el('div', {})
    wrap.appendChild(
      el('div', { class: 'panel-note', text: 'Eine Website dauerhaft in der Seitenleiste – praktisch für Messenger, Musik oder Notizen.' })
    )
    const input = el('input', { class: 'text-input', type: 'text', placeholder: 'https://web.whatsapp.com', style: 'width:100%;margin-bottom:10px' })
    const openButton = el('button', { class: 'button primary', text: 'Panel öffnen', style: 'width:100%' })
    const start = () => {
      let value = input.value.trim()
      if (!value) return
      if (!/^https?:\/\//i.test(value)) value = `https://${value}`
      api.invoke('win.panel', { url: value })
      setSidebar('panel')
    }
    openButton.addEventListener('click', start)
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') start()
    })
    wrap.append(input, openButton)
    wrap.appendChild(el('div', { class: 'list-group-label', text: 'Vorschläge' }))
    for (const suggestion of PANEL_SUGGESTIONS) {
      const row = el('div', { class: 'list-item' })
      row.appendChild(faviconNode(suggestion.url, '', 15))
      const main = el('div', { class: 'list-item-main' })
      main.appendChild(el('div', { class: 'list-item-title', text: suggestion.label }))
      main.appendChild(el('div', { class: 'list-item-sub', text: hostOf(suggestion.url) }))
      row.appendChild(main)
      row.addEventListener('click', () => {
        api.invoke('win.panel', { url: suggestion.url })
        setSidebar('panel')
      })
      wrap.appendChild(row)
    }
    return wrap
  }

  /* ------------------------------------------------------------------- Rendern */

  async function renderPanel() {
    if (!snapshot) return
    panel = snapshot.ui?.sidebar || null
    if (panel !== lastPanel) {
      currentQuery = ''
      lastPanel = panel
    }
    sidebar.hidden = !panel
    for (const [kind, button] of navButtons) button.classList.toggle('is-active', kind === panel)
    if (!panel) {
      scheduleLayout()
      return
    }

    title.textContent = panelLabels[panel] || ''
    const isPanel = panel === 'panel'
    const hasPanelUrl = !!(snapshot.panel && snapshot.panel.url)
    panelSlot.hidden = !(isPanel && hasPanelUrl)
    body.hidden = isPanel && hasPanelUrl
    panelBar.hidden = !isPanel
    if (isPanel) {
      // Nicht überschreiben, während jemand tippt.
      if (document.activeElement !== panelUrlInput) panelUrlInput.value = snapshot.panel?.url || ''
      title.textContent = snapshot.panel?.title ? snapshot.panel.title.slice(0, 40) : 'Web-Panel'
    }

    if (isPanel && hasPanelUrl) {
      scheduleLayout()
      return
    }
    if (isPanel) {
      body.textContent = ''
      body.appendChild(renderPanelSetup())
      scheduleLayout()
      return
    }

    // Fokus und Cursorposition beim Neuzeichnen erhalten.
    const active = document.activeElement
    const focusId = active && body.contains(active) ? active.getAttribute('data-focus') : null
    const focusValue = active && body.contains(active) && typeof active.value === 'string' ? active.value : null
    const selection = active && typeof active.selectionStart === 'number' ? active.selectionStart : null

    let view = null
    if (panel === 'tabs') view = renderTabs()
    else if (panel === 'bookmarks') view = await renderBookmarks()
    else if (panel === 'history') view = await renderHistory()
    else if (panel === 'downloads') view = await renderDownloads()
    else if (panel === 'notes') view = await renderNotes()
    else if (panel === 'clipboard') view = await renderClipboard()
    else if (panel === 'eve') view = await renderEvePanel(ctx, renderPanel, snapshot)
    else if (panel === 'shield') view = await renderShield()

    if (view) {
      if (panel !== 'notes' || !body.querySelector('.notes-area')) {
        body.textContent = ''
        body.appendChild(view)
      }
    }

    if (focusId) {
      const target = body.querySelector('[data-focus="' + focusId + '"]')
      if (target) {
        target.focus()
        if (focusValue != null && target.value !== focusValue) target.value = focusValue
        if (selection != null && typeof target.setSelectionRange === 'function') {
          target.setSelectionRange(selection, selection)
        }
      }
    }
    scheduleLayout()
  }

  const scheduleRender = debounce(() => {
    renderPanel()
  }, 120)

  onState((state) => {
    const previous = snapshot
    snapshot = state
    if (!previous) {
      renderPanel()
      return
    }
    const structural =
      previous.ui?.sidebar !== state.ui?.sidebar ||
      previous.tabs.length !== state.tabs.length ||
      previous.activeTabId !== state.activeTabId ||
      previous.tabs.some((tab, index) => state.tabs[index]?.title !== tab.title || state.tabs[index]?.url !== tab.url) ||
      previous.workspaceId !== state.workspaceId ||
      (previous.workspaces || []).map((entry) => entry.id + entry.name + entry.tabCount).join('~') !==
        (state.workspaces || []).map((entry) => entry.id + entry.name + entry.tabCount).join('~') ||
      (previous.snapshots || []).map((entry) => entry.id + entry.name + entry.tabCount).join('~') !==
        (state.snapshots || []).map((entry) => entry.id + entry.name + entry.tabCount).join('~') ||
      previous.clipboardCount !== state.clipboardCount ||
      previous.tabs.some((tab, index) => state.tabs[index]?.groupId !== tab.groupId) ||
      // Anheften ändert nur den Zustand – die Zeile muss danach (nicht) ziehbar sein.
      previous.tabs.some((tab, index) => state.tabs[index]?.pinned !== tab.pinned) ||
      previous.tabs.some((tab, index) => state.tabs[index]?.reader !== tab.reader) ||
      // Gruppen ändern sich ohne neuen Tab: Farbe, Name, zugeklappt.
      JSON.stringify(previous.groups || []) !== JSON.stringify(state.groups || []) ||
      previous.stats?.total !== state.stats?.total ||
      previous.stats?.enabled !== state.stats?.enabled ||
      JSON.stringify(previous.settings) !== JSON.stringify(state.settings) ||
      previous.panel?.url !== state.panel?.url ||
      previous.downloadCount !== state.downloadCount ||
      // Echter Fortschritt: Bytes ändern sich ohne neuen Download.
      previous.downloadTick !== state.downloadTick ||
      (previous.apps || []).length !== (state.apps || []).length ||
      (previous.apps || []).map((entry) => entry.id + entry.name).join('~') !==
        (state.apps || []).map((entry) => entry.id + entry.name).join('~')
    if (!structural) return
    // Mitten im Ziehen würde ein Neuzeichnen die Geste abbrechen.
    if (drag.isDragging()) {
      pendingRender = true
      return
    }
    scheduleRender()
  })

  return { setSidebar, renderPanel, toggleEve: ctx.toggleEve }
}
