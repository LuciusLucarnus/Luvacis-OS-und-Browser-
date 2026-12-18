/**
 * Befehlspalette.
 *
 * Eine Liste, viele Quellen: offene Tabs, Verlauf, Lesezeichen, Arbeitsbereiche
 * und Befehle. Die Suche bewertet `palette-core.js`; ausgeführt wird immer der
 * normale Weg über IPC – dieselben Funktionen wie Menü und Oberfläche.
 */

import { el, prettyUrl, faviconNode, debounce, relativeTime } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { rankEntries } from './palette-core.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'

export async function renderPalette({ api, ctx, mount, close, icon, snapshot, openOverlay }) {
  const [history, bookmarkList, clipboardEntries] = await Promise.all([
    call(api, 'history.list', { limit: 240 }).catch(() => []),
    call(api, 'bookmarks.list').catch(() => []),
    call(api, 'clipboard.list').catch(() => [])
  ])
  const historyEntries = Array.isArray(history) ? history : []
  const bookmarks = Array.isArray(bookmarkList) ? bookmarkList : []
  const clipboard = Array.isArray(clipboardEntries) ? clipboardEntries : []
  const tabs = snapshot?.tabs || []
  const groups = snapshot?.groups || []
  const workspaces = snapshot?.workspaces || []
  const snapshots = snapshot?.snapshots || []
  const groupMap = new Map(groups.map((group) => [group.id, group]))
  const focused = tabs.find((tab) => tab.id === (snapshot?.focusedTabId || snapshot?.activeTabId)) || tabs.find((tab) => tab.id === snapshot?.activeTabId)
  const splitOpen = !!snapshot?.splitTabId

  const panel = el('div', { class: 'palette' })
  const inputWrap = el('div', { class: 'palette-input' })
  inputWrap.innerHTML = icon('search', 17)
  const input = el('input', { type: 'text', placeholder: 'Befehl, Tab, Verlauf oder Lesezeichen …', spellcheck: 'false' })
  inputWrap.appendChild(input)
  const list = el('div', { class: 'palette-list' })
  panel.append(inputWrap, list)

  let mode = 'root'
  let items = []
  let activeIndex = 0

  function tabEntries() {
    return tabs.map((tab) => {
      const group = tab.groupId ? groupMap.get(tab.groupId) : null
      return {
        kind: 'tab',
        label: tab.internal ? 'Neuer Tab' : tab.title || prettyUrl(tab.url),
        sub: [tab.internal ? 'Interne Seite' : prettyUrl(tab.url), group ? `Gruppe: ${group.name}` : '', tab.suspended ? 'schläft' : '']
          .filter(Boolean)
          .join(' · '),
        keywords: group?.name || '',
        url: tab.url,
        icon: 'tabs',
        run: () => api.invoke('tabs.activate', { id: tab.id, pane: snapshot?.activePane === 'split' ? 'split' : null })
      }
    })
  }

  function historyItems() {
    const seen = new Set()
    return historyEntries
      .filter((entry) => {
        if (!entry?.url || seen.has(entry.url)) return false
        seen.add(entry.url)
        return true
      })
      .map((entry) => ({
        kind: 'history',
        label: entry.title || prettyUrl(entry.url),
        sub: `${prettyUrl(entry.url)} · ${relativeTime(entry.visitedAt)}`,
        keywords: entry.url,
        url: entry.url,
        icon: 'history',
        run: () => api.invoke('nav.go', { input: entry.url })
      }))
  }

  function bookmarkItems() {
    return bookmarks.map((bookmark) => ({
      kind: 'bookmark',
      label: bookmark.title || prettyUrl(bookmark.url),
      sub: [prettyUrl(bookmark.url), bookmark.folder || ''].filter(Boolean).join(' · '),
      keywords: bookmark.folder || '',
      url: bookmark.url,
      icon: 'bookmarks',
      run: () => api.invoke('nav.go', { input: bookmark.url })
    }))
  }

  function workspaceItems() {
    if (!snapshot?.workspaceId) return []
    return workspaces.map((workspace) => ({
      kind: 'workspace',
      label: workspace.name,
      sub: `${workspace.tabCount || 0} Tab${workspace.tabCount === 1 ? '' : 's'}${workspace.active ? ' · aktiv' : ''}`,
      icon: 'workspace',
      run: async () => {
        if (!workspace.active) await call(api, 'workspaces.switch', { id: workspace.id })
      }
    }))
  }

  function snapshotItems() {
    return snapshots.map((entry) => ({
      kind: 'snapshot',
      label: entry.name,
      sub: `${entry.tabCount} Tab${entry.tabCount === 1 ? '' : 's'}${entry.groupCount ? ` · ${entry.groupCount} Gruppe${entry.groupCount === 1 ? '' : 'n'}` : ''}${entry.source === 'auto' ? ' · beim Beenden' : ''}`,
      icon: 'workspace',
      run: () => openOverlay('snapshot-preview', { id: entry.id })
    }))
  }

  function groupItems() {
    const entries = groups.map((group) => {
      const count = tabs.filter((tab) => tab.groupId === group.id).length
      return {
        kind: 'group',
        label: group.name,
        sub: `${count} Tab${count === 1 ? '' : 's'} · »${focused?.title || 'aktiver Tab'}« hier ablegen`,
        color: group.color,
        icon: 'tabs',
        run: async () => {
          if (!focused) return
          const result = await call(api, 'tabs.groupSet', { id: focused.id, groupId: group.id, dock: true, expand: true })
          ctx.setStatus?.(result?.ok ? `In Gruppe »${group.name}« gelegt.` : 'Gruppe nicht gefunden.', result?.ok ? 'ok' : 'warn', { lock: true })
        }
      }
    })
    entries.push({
      kind: 'action',
      label: 'Neue Gruppe aus diesem Tab',
      sub: focused ? `»${focused.title || 'aktiver Tab'}« wird der erste Tab` : 'Kein Tab ausgewählt',
      icon: 'plus',
      run: async () => {
        if (!focused) return
        const result = await call(api, 'tabs.groupNew', { ids: [focused.id] })
        ctx.setStatus?.(result?.ok ? 'Gruppe angelegt.' : 'Gruppe nicht angelegt.', result?.ok ? 'ok' : 'warn', { lock: true })
      }
    })
    return entries
  }

  function clipboardItems() {
    return clipboard.map((entry) => ({
      kind: 'clipboard',
      label:
        entry.kind === 'image'
          ? `Bild${entry.width && entry.height ? ` · ${entry.width} × ${entry.height}` : ''}`
          : String(entry.text || '').replace(/\s+/g, ' ').slice(0, 100) || 'Leerer Eintrag',
      sub: `${entry.title || entry.host || 'Unbekannte Herkunft'} · ${relativeTime(entry.at)} · Enter kopiert`,
      icon: 'clipboard',
      run: async () => {
        const result = await call(api, 'clipboard.copy', { id: entry.id })
        ctx.setStatus?.(
          result?.ok ? 'In die Zwischenablage kopiert.' : result?.error || 'Eintrag lässt sich nicht kopieren.',
          result?.ok ? 'ok' : 'warn',
          { lock: true }
        )
      }
    }))
  }

  function sleepItems() {
    return tabs
      .filter(
        (tab) =>
          !tab.internal &&
          !tab.pinned &&
          !tab.audible &&
          !tab.suspended &&
          tab.id !== snapshot?.activeTabId &&
          tab.id !== snapshot?.splitTabId
      )
      .map((tab) => ({
        kind: 'tab',
        label: tab.title || prettyUrl(tab.url),
        sub: `${prettyUrl(tab.url)} · schlafen legen`,
        icon: 'moon',
        run: async () => {
          const result = await call(api, 'tabs.sleep', { id: tab.id })
          ctx.setStatus?.(
            result?.ok ? `»${tab.title || prettyUrl(tab.url)}« schläft jetzt.` : 'Dieser Tab bleibt geladen.',
            result?.ok ? 'ok' : 'warn',
            { lock: true }
          )
        }
      }))
  }

  function actions() {
    return [
      { id: 'newtab', kind: 'action', label: 'Neuer Tab', hint: 'Strg+T', icon: 'plus', run: () => api.invoke('tabs.new') },
      {
        id: 'split',
        kind: 'action',
        label: splitOpen ? 'Split schließen' : 'Split öffnen',
        sub: splitOpen ? 'Kehrt zur einzelnen Ansicht zurück' : 'Zwei Panes mit eigenen Tabs nebeneinander',
        hint: 'Strg+Umschalt+S',
        icon: 'split',
        run: () => api.invoke('tabs.split', { action: splitOpen ? 'close' : 'open' })
      },
      {
        id: 'group',
        kind: 'action',
        label: 'Tab in Gruppe',
        sub: focused ? `»${focused.title || 'aktiver Tab'}« in eine Gruppe legen` : 'Kein Tab ausgewählt',
        icon: 'tabs',
        keepOpen: true,
        run: () => setMode('group')
      },
      {
        id: 'clipboard',
        kind: 'action',
        label: 'Kopierverlauf durchsuchen',
        sub: clipboard.length ? `${clipboard.length} lokale Einträge · Enter kopiert zurück` : 'Noch kein kopierter Text oder Bild',
        icon: 'clipboard',
        keepOpen: true,
        run: () => setMode('clipboard')
      },
      {
        id: 'sleep',
        kind: 'action',
        label: 'Tab schlafen legen',
        sub: 'Gibt Speicher frei; beim Klick lädt die Seite an ihrer Stelle',
        icon: 'moon',
        keepOpen: true,
        run: () => setMode('sleep')
      },
      {
        id: 'note',
        kind: 'action',
        label: 'Seite als Notiz sichern',
        sub: 'Titel, Adresse und markierten Text in die Notizen',
        icon: 'notes',
        run: async () => {
          const result = await call(api, 'notes.savePage')
          ctx.setStatus?.(
            result?.ok ? `Notiz gesichert: ${result.title}` : 'Keine echte Seite zum Sichern.',
            result?.ok ? 'ok' : 'warn',
            { lock: true }
          )
        }
      },
      {
        id: 'workspace',
        kind: 'action',
        label: 'Arbeitsbereich wechseln',
        sub: 'Tabs, Gruppen und Scrollposition je Bereich',
        icon: 'workspace',
        keepOpen: true,
        run: () => setMode('workspace')
      },
      {
        id: 'newworkspace',
        kind: 'action',
        label: 'Neuer Arbeitsbereich',
        icon: 'plus',
        run: async () => {
          const result = await call(api, 'workspaces.create', {})
          ctx.setStatus?.(result?.ok ? `Arbeitsbereich »${result.workspace.name}« angelegt.` : result?.error || 'Nicht angelegt.', result?.ok ? 'ok' : 'warn', { lock: true })
        }
      },
      {
        id: 'manageworkspaces',
        kind: 'action',
        label: 'Arbeitsbereiche verwalten',
        sub: 'In der Seitenleiste umbenennen oder löschen',
        icon: 'panel',
        run: () => ctx.setSidebar('tabs')
      },
      {
        id: 'freezesnapshot',
        kind: 'action',
        label: 'Arbeitsbereich einfrieren',
        sub: 'Tabs, Gruppen, Fenstergröße und optional Notizen als Snapshot sichern',
        icon: 'workspace',
        run: () => openOverlay('snapshot-save', { count: snapshots.length })
      },
      {
        id: 'restoresnapshot',
        kind: 'action',
        label: 'Snapshot wiederherstellen',
        sub: snapshots.length ? `${snapshots.length} gespeicherte${snapshots.length === 1 ? 'r' : ''} Snapshot${snapshots.length === 1 ? '' : 's'}` : 'Noch kein Snapshot vorhanden',
        icon: 'reload',
        keepOpen: true,
        run: () => setMode('snapshot')
      },
      { id: 'newwindow', kind: 'action', label: 'Neues Fenster', hint: 'Strg+N', icon: 'external', run: () => api.invoke('win.new', {}) },
      {
        id: 'private',
        kind: 'action',
        label: 'Privates Fenster',
        hint: 'Strg+Umschalt+N',
        icon: 'private',
        run: () => api.invoke('win.new', { private: true })
      },
      { id: 'history', kind: 'action', label: 'Verlauf öffnen', hint: 'Strg+H', icon: 'history', run: () => { close(); openOverlay('history') } },
      { id: 'bookmarks', kind: 'action', label: 'Lesezeichen öffnen', hint: 'Strg+Umschalt+O', icon: 'bookmarks', run: () => { close(); openOverlay('bookmarks') } },
      { id: 'downloads', kind: 'action', label: 'Downloads öffnen', hint: 'Strg+J', icon: 'download', run: () => { close(); openOverlay('downloads') } },
      { id: 'settings', kind: 'action', label: 'Einstellungen', hint: 'Strg+,', icon: 'settings', run: () => { close(); openOverlay('settings') } },
      { id: 'reader', kind: 'action', label: 'Reader-Modus', sub: 'Artikelansicht mit Schrift, Breite und Farbe je Website gemerkt', hint: 'F9', icon: 'reader', run: () => api.invoke('page.reader') },
      {
        id: 'ambient',
        kind: 'action',
        label: 'Ambient-Modus',
        sub: 'Ruhiger Vollbild-Farbverlauf mit Uhr und optionalem Klang',
        hint: 'Strg+Alt+M',
        icon: 'moon',
        run: () => api.invoke('ambient.start').then(() => ctx.openAmbient?.())
      },
      {
        id: 'capture',
        kind: 'action',
        label: 'Quick Capture',
        sub: 'Notiz, Link oder Auswahl lokal sammeln und als Markdown exportieren',
        hint: 'Strg+Umschalt+C',
        icon: 'notes',
        run: () => ctx.openOverlay('quickcapture')
      },
      {
        id: 'tabpreview',
        kind: 'action',
        label: 'Tab-Vorschau zeigen',
        sub: focused ? `Snapshot von »${focused.title || prettyUrl(focused.url)}« – ohne den Tab zu wecken` : 'Kein Tab ausgewählt',
        hint: 'Strg+Alt+P',
        icon: 'zoom',
        run: () => ctx.showTabPreview?.(focused ? focused.id : snapshot?.activeTabId)
      },
      {
        id: 'app',
        kind: 'action',
        label: 'Seite als App anlegen',
        sub: 'Eigenes Fenster ohne Adresszeile, Eintrag in der Seitenleiste',
        hint: 'Strg+Alt+A',
        icon: 'external',
        run: () => api.invoke('page.app')
      },
      { id: 'screenshot', kind: 'action', label: 'Screenshot aufnehmen', hint: 'Strg+Alt+S', icon: 'camera', run: () => api.invoke('page.screenshot') },
      {
        id: 'default',
        kind: 'action',
        label: 'Als Standardbrowser festlegen',
        sub: 'http- und https-Links aus anderen Programmen an Lucavis Browser geben',
        icon: 'globe',
        run: async () => {
          const status = await call(api, 'defaults.set')
          ctx.setStatus?.(
            status?.isDefault
              ? 'Lucavis Browser ist Standardbrowser.'
              : 'Registrierung angefordert – das System bestätigt den Standard noch nicht.',
            status?.isDefault ? 'ok' : 'info',
            { lock: true }
          )
        }
      },
      {
        id: 'sidebar',
        kind: 'action',
        label: 'Seitenleiste umschalten',
        hint: 'Strg+Umschalt+E',
        icon: 'panel',
        run: () => ctx.setSidebar(snapshot?.ui?.sidebar ? null : 'tabs')
      },
      { id: 'shield', kind: 'action', label: 'Schutz-Einstellungen', icon: 'shield', run: () => ctx.setSidebar('shield') },
      { id: 'clear', kind: 'action', label: 'Browserdaten löschen', icon: 'trash', run: () => { close(); openOverlay('clear-data') } }
    ]
      .filter((action) => snapshot?.workspaceId || !['workspace', 'newworkspace', 'manageworkspaces'].includes(action.id))
      .filter((action) => !snapshot?.isPrivate || !['freezesnapshot', 'restoresnapshot'].includes(action.id))
      .map((action) => ({ ...action, keywords: [action.id, action.sub, action.hint].filter(Boolean).join(' ') }))
  }

  function rootItems() {
    return [...actions(), ...workspaceItems(), ...snapshotItems(), ...tabEntries(), ...bookmarkItems(), ...historyItems()]
  }

  function modeItems() {
    if (mode === 'group') return groupItems()
    if (mode === 'clipboard') return clipboardItems()
    if (mode === 'sleep') return sleepItems()
    if (mode === 'snapshot') {
      return snapshots.length
        ? snapshotItems()
        : [{ kind: 'action', label: 'Noch kein Snapshot', sub: 'Aktuellen Arbeitsbereich zuerst einfrieren', icon: 'workspace', run: () => openOverlay('snapshot-save', { count: 0 }) }]
    }
    if (mode === 'workspace') {
      return [
        ...workspaceItems(),
        {
          kind: 'action',
          label: 'Neuer Arbeitsbereich',
          icon: 'plus',
          run: async () => {
            const result = await call(api, 'workspaces.create', {})
            if (result?.ok) ctx.setStatus?.(`Arbeitsbereich »${result.workspace.name}« angelegt.`, 'ok', { lock: true })
          }
        }
      ]
    }
    return []
  }

  function setMode(next) {
    mode = next
    input.value = ''
    input.placeholder =
      mode === 'group'
        ? 'Gruppe wählen oder neue Gruppe anlegen …'
        : mode === 'clipboard'
          ? 'Kopierten Text oder Bild suchen – Enter kopiert zurück …'
          : mode === 'sleep'
          ? 'Tab zum Schlafen wählen …'
          : mode === 'workspace'
            ? 'Arbeitsbereich wählen …'
            : mode === 'snapshot'
              ? 'Snapshot zum Wiederherstellen wählen …'
              : 'Befehl, Tab, Verlauf oder Lesezeichen …'
    build('')
    input.focus()
  }

  function build(query) {
    const q = query.trim()
    const pool = mode === 'root' ? rootItems() : modeItems()
    // Ohne Suchbegriff gibt es keine Relevanz – dann bleibt die kuratierte
    // Reihenfolge (Befehle, Arbeitsbereiche, Tabs, Lesezeichen, Verlauf).
    items = q
      ? rankEntries(pool, q, {
          limit: 60,
          kindBoost: { action: 30, workspace: 24, snapshot: 23, clipboard: 21, group: 20, tab: 12, bookmark: 4, history: 2 }
        })
      : pool.slice(0, 60)
    if (q && mode === 'root') {
      items.push({
        kind: 'search',
        label: `Öffnen oder suchen: „${q}“`,
        sub: 'Adresse direkt öffnen oder als Suche starten',
        icon: 'globe',
        run: () => api.invoke('nav.go', { input: q })
      })
    }
    activeIndex = 0
    renderList()
  }

  function emptyText() {
    if (mode === 'sleep') return 'Kein Tab zum Schlafen – aktive, angeheftete und hörbare Tabs bleiben wach.'
    if (mode === 'clipboard') return 'Kein Eintrag gefunden. Kopierter Text und Bilder erscheinen hier lokal.'
    if (mode === 'group') return 'Keine Gruppe gefunden.'
    if (mode === 'workspace') return 'Kein Arbeitsbereich gefunden.'
    if (mode === 'snapshot') return 'Kein Snapshot gefunden.'
    return 'Nichts gefunden.'
  }

  function renderList() {
    list.textContent = ''
    if (!items.length) {
      list.appendChild(el('div', { class: 'card-sub', style: 'padding:18px', text: emptyText() }))
      return
    }
    items.forEach((item, index) => {
      const row = el('div', { class: `palette-item${index === activeIndex ? ' active' : ''}` })
      const iconWrap = el('span', { class: 'p-icon' })
      if (item.color) {
        iconWrap.innerHTML = `<span class="p-dot" style="--group:${item.color}"></span>`
      } else if (item.url) {
        iconWrap.appendChild(faviconNode(item.url, '', 15))
      } else {
        iconWrap.innerHTML = icon(item.icon || 'globe', 15)
      }
      row.appendChild(iconWrap)
      const main = el('div', { class: 'p-main' })
      main.appendChild(el('div', { text: item.label }))
      if (item.sub) main.appendChild(el('div', { class: 'p-sub', text: item.sub }))
      else if (item.kind === 'action') main.appendChild(el('div', { class: 'p-sub', text: 'Befehl ausführen' }))
      row.appendChild(main)
      if (item.hint) row.appendChild(el('span', { class: 'p-hint', text: item.hint }))
      row.addEventListener('mousemove', () => {
        if (activeIndex === index) return
        activeIndex = index
        renderList()
      })
      row.addEventListener('click', () => runAt(index))
      list.appendChild(row)
    })
    const activeNode = list.querySelector('.palette-item.active')
    if (activeNode) activeNode.scrollIntoView({ block: 'nearest' })
  }

  function runAt(index) {
    const item = items[index]
    if (!item) return
    if (item.keepOpen) {
      item.run()
      return
    }
    close()
    setTimeout(() => {
      Promise.resolve(item.run()).catch((err) => ctx.setStatus?.(`Aktion fehlgeschlagen: ${err.message}`, 'danger', { lock: true }))
    }, 0)
  }

  input.addEventListener('input', debounce(() => build(input.value), 70))
  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      activeIndex = (activeIndex + 1) % Math.max(1, items.length)
      renderList()
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      activeIndex = (activeIndex - 1 + items.length) % Math.max(1, items.length)
      renderList()
    } else if (event.key === 'Home') {
      event.preventDefault()
      activeIndex = 0
      renderList()
    } else if (event.key === 'End') {
      event.preventDefault()
      activeIndex = Math.max(0, items.length - 1)
      renderList()
    } else if (event.key === 'Enter') {
      event.preventDefault()
      runAt(activeIndex)
    } else if (event.key === 'Escape') {
      event.preventDefault()
      close()
    } else if (event.key === 'Backspace' && !input.value && mode !== 'root') {
      event.preventDefault()
      setMode('root')
    }
  })

  mount(panel)
  input.focus()
  build('')
}
