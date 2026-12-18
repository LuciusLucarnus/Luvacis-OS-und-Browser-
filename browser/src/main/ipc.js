'use strict'

/**
 * Eine Schnittstelle für die Oberfläche.
 *
 * Die Oberfläche ruft `nova.invoke(methode, daten)`; hier liegt die Tabelle
 * aller erlaubten Methoden. Unbekannte Methoden werden abgewiesen.
 */

const fs = require('node:fs')
const path = require('node:path')
const { ipcMain, dialog, clipboard, shell: electronShell, nativeTheme } = require('electron')
const { hostOf, isHttpUrl, prettyUrl } = require('./lib/url')
const { sanitizeSettingsPatch } = require('./lib/settings')
const { suggest } = require('./lib/suggest')
const { DEFAULT_SETTINGS, clone } = require('./defaults')
const { applyReaderState } = require('./lib/readerstate')
const { addCapture, searchCaptures, removeCapture, capturesToMarkdown } = require('./lib/captures')

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function decodeEntities(text) {
  return String(text || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&nbsp;/g, ' ')
}

function createHandlers(app) {
  const store = app.store

  const topSites = () => {
    const counts = new Map()
    for (const entry of store.data.history) {
      if (!isHttpUrl(entry.url)) continue
      const host = hostOf(entry.url)
      if (!host) continue
      const current = counts.get(host)
      if (current) {
        current.visits += entry.visits || 1
        if (entry.visitedAt > current.visitedAt) {
          current.visitedAt = entry.visitedAt
          current.url = entry.url
          current.title = entry.title || current.title
        }
      } else {
        counts.set(host, {
          host,
          url: entry.url,
          title: entry.title || host,
          visits: entry.visits || 1,
          visitedAt: entry.visitedAt
        })
      }
    }
    return [...counts.values()].sort((a, b) => b.visits - a.visits).slice(0, 10)
  }

  const handlers = {
    'state.get': ({ shell }) => shell.snapshot(),

    /* ------------------------------------------------------------- Navigation */
    'nav.go': ({ shell }, payload) => {
      shell.tabs.navigate(shell.tabs.focusedTab(), payload?.input)
      return { ok: true }
    },
    'nav.back': ({ shell }) => {
      const tab = shell.tabs.focusedTab()
      if (tab) shell.tabs.back(tab.id)
      return { ok: true }
    },
    'nav.forward': ({ shell }) => {
      const tab = shell.tabs.focusedTab()
      if (tab) shell.tabs.forward(tab.id)
      return { ok: true }
    },
    'nav.reload': ({ shell }, payload) => {
      const tab = shell.tabs.focusedTab()
      if (tab) shell.tabs.reload(tab.id, { ignoreCache: !!payload?.hard })
      return { ok: true }
    },
    'nav.stop': ({ shell }) => {
      const tab = shell.tabs.focusedTab()
      if (tab) shell.tabs.stop(tab.id)
      return { ok: true }
    },
    'nav.home': ({ shell }) => {
      shell.tabs.create({ url: 'about:newtab' })
      return { ok: true }
    },
    'nav.suggest': ({ shell }, payload) => {
      const settings = store.data.settings
      const query = String(payload?.query || '')
      return suggest({
        query,
        engineId: settings.searchEngine,
        customEngine: settings.customEngine,
        tabs: shell.tabs
          .serialize()
          .filter((tab) => !tab.internal)
          .map((tab) => ({ id: tab.id, title: tab.title, url: tab.url })),
        bookmarks: store.data.bookmarks,
        history: store.data.history.slice(-600).reverse(),
        limit: 9
      })
    },

    /* ------------------------------------------------------------------- Tabs */
    'tabs.new': ({ shell }) => {
      const tab = shell.tabs.newInPane()
      return { ok: true, id: tab.id, pane: shell.tabs.activePane }
    },
    'tabs.create': ({ shell }, payload) => {
      const tab = shell.tabs.create({
        url: payload?.url || 'about:newtab',
        index: payload?.index ?? null,
        activate: payload?.activate !== false,
        pinned: !!payload?.pinned
      })
      return { id: tab.id }
    },
    'tabs.close': ({ shell }, payload) => {
      shell.tabs.close(Number(payload?.id) || shell.tabs.activeId)
      return { ok: true }
    },
    'tabs.activate': ({ shell }, payload) => {
      shell.tabs.activate(Number(payload?.id), { pane: payload?.pane || null })
      return { ok: true, activePane: shell.tabs.activePane }
    },
    'tabs.focusPane': ({ shell }, payload) => {
      shell.tabs.focusPane(payload?.pane === 'split' ? 'split' : 'main')
      return { ok: true, activePane: shell.tabs.activePane }
    },
    'tabs.duplicate': ({ shell }, payload) => {
      shell.tabs.duplicate(Number(payload?.id))
      return { ok: true }
    },
    'tabs.move': ({ shell }, payload) => {
      shell.tabs.move(Number(payload?.id), Number(payload?.index))
      return { ok: true }
    },
    'tabs.reorder': ({ shell }, payload) => {
      shell.tabs.reorder(payload?.ids || [])
      return { ok: true }
    },
    'tabs.mute': ({ shell }, payload) => {
      shell.tabs.toggleMute(Number(payload?.id) || shell.tabs.activeId)
      return { ok: true }
    },
    'tabs.pin': ({ shell }, payload) => {
      shell.tabs.togglePin(Number(payload?.id) || shell.tabs.activeId)
      return { ok: true }
    },
        'tabs.sleep': async ({ shell }, payload) => {
      const tab = shell.tabs.find(Number(payload?.id)) || shell.tabs.focusedTab()
      const sleeping = await shell.tabs.suspendFlushed(tab)
      if (!sleeping) shell.send('toast', { text: 'Dieser Tab bleibt geladen – aktiv, angeheftet oder hörbar.', tone: 'info' })
      return { ok: sleeping }
    },
    'tabs.split': ({ shell }, payload) => {
      const action = payload?.action || (payload?.id ? 'open' : 'toggle')
      let ok = true
      if (action === 'close') ok = shell.tabs.closeSplit()
      else if (action === 'open') ok = shell.tabs.openSplit(payload?.id ? Number(payload.id) : null)
      else ok = shell.tabs.toggleSplit(payload?.id ? Number(payload.id) : null)
      if (!ok && action === 'open') shell.send('toast', { text: 'Für den Splitscreen braucht es einen zweiten Tab.', tone: 'info' })
      return { ok, splitId: shell.tabs.splitId }
    },
    'win.splitRatio': ({ shell }, payload) => {
      return { ok: true, ratio: shell.setSplitRatio(payload?.ratio) }
    },
    'tabs.contextMenu': ({ shell }, payload) => {
      app.menus.showTabMenu(shell, payload?.id, { x: payload?.x, y: payload?.y })
      return { ok: true }
    },
    'tabs.newMenu': ({ shell }, payload) => {
      app.menus.showNewTabMenu(shell, { x: payload?.x, y: payload?.y })
      return { ok: true }
    },
    'tabs.groupNew': ({ shell }, payload) => {
      const ids = Array.isArray(payload?.ids) && payload.ids.length ? payload.ids : [shell.tabs.activeId]
      const group = shell.tabs.createGroup(ids, { name: payload?.name || '', color: payload?.color || '' })
      return group ? { ok: true, group } : { ok: false }
    },
    'tabs.groupUpdate': ({ shell }, payload) => {
      const group = shell.tabs.updateGroup(payload?.id, payload?.patch || {})
      return group ? { ok: true, group } : { ok: false }
    },
    'tabs.groupCollapse': ({ shell }, payload) => {
      shell.tabs.toggleGroupCollapsed(payload?.id)
      return { ok: true }
    },
    'tabs.groupSet': ({ shell }, payload) => {
      const tabId = Number(payload?.id)
      const groupId = payload?.groupId ? Number(payload.groupId) : null
      if (!shell.tabs.find(tabId)) return { ok: false }
      const applied = shell.tabs.setGroup(tabId, groupId, {
        dock: payload?.dock === true,
        expand: payload?.expand === true
      })
      return { ok: true, groupId: applied }
    },
    'tabs.groupMenu': ({ shell }, payload) => {
      app.menus.showGroupMenu(shell, payload?.id, { x: payload?.x, y: payload?.y })
      return { ok: true }
    },

    /* ----------------------------------------------------------------- Fenster */
    'win.minimize': ({ shell }) => {
      shell.win.minimize()
      return { ok: true }
    },
    'win.maximize': ({ shell }) => {
      if (shell.win.isMaximized()) shell.win.unmaximize()
      else shell.win.maximize()
      return { ok: true }
    },
    'win.close': ({ shell }) => {
      shell.win.close()
      return { ok: true }
    },
    'win.new': ({ app: current, shell }, payload) => {
      current.createWindow({ isPrivate: !!payload?.private, urls: payload?.urls })
      return { ok: true }
    },
    'panic.run': () => app.panic(),
    'win.menu': ({ shell }, payload) => {
      app.menus.showAppMenu(shell, { x: payload?.x, y: payload?.y })
      return { ok: true }
    },
    'win.sidebar': ({ shell }, payload) => {
      shell.setSidebar(payload?.kind || null)
      return { ok: true }
    },
    'win.bookmarkBar': ({ shell }, payload) => {
      shell.setBookmarkBar(!!payload?.open)
      return { ok: true }
    },
    'win.panel': ({ shell }, payload) => shell.setPanelUrl(payload?.url || ''),
    'win.panelReload': ({ shell }) => {
      shell.reloadPanel()
      return { ok: true }
    },
    'win.panelToTab': ({ shell }) => {
      shell.openPanelInTab()
      return { ok: true }
    },
    'ambient.start': ({ shell }) => {
      shell.setAmbientMode(true)
      return { ok: true }
    },
    'ambient.stop': ({ shell }) => {
      shell.setAmbientMode(false)
      return { ok: true }
    },

    /* ------------------------------------------------------------------ Seiten */
    'page.find': ({ shell }, payload) => {
      const text = String(payload?.text || '')
      shell.ui.findQuery = text
      shell.ui.findOpen = true
      const wc = shell.tabs.wcOf(shell.tabs.activeId)
      if (!wc) return { ok: false }
      if (!text) {
        wc.stopFindInPage('clearSelection')
        shell.ui.findMatches = 0
        shell.ui.findActive = 0
        return { ok: true }
      }
      wc.findInPage(text, { forward: payload?.forward !== false, findNext: !!payload?.findNext })
      return { ok: true }
    },
    'page.findStop': ({ shell }) => {
      shell.ui.findOpen = false
      shell.ui.findQuery = ''
      shell.ui.findMatches = 0
      const wc = shell.tabs.wcOf(shell.tabs.activeId)
      if (wc) wc.stopFindInPage('clearSelection')
      return { ok: true }
    },
    'page.zoom': ({ shell }, payload) => {
      const tab = shell.tabs.active
      if (tab) shell.tabs.zoom(tab.id, payload?.direction || 'reset')
      return { ok: true }
    },
    'page.reader': ({ shell }) => {
      app.runCommand('page.reader', { shell })
      return { ok: true }
    },
    'page.screenshot': ({ shell }) => {
      app.runCommand('page.screenshot', { shell })
      return { ok: true }
    },
    'page.print': ({ shell }) => {
      app.runCommand('page.print', { shell })
      return { ok: true }
    },
    'page.save': ({ shell }) => {
      app.runCommand('page.save', { shell })
      return { ok: true }
    },
    'page.viewSource': ({ shell }) => {
      app.runCommand('page.viewSource', { shell })
      return { ok: true }
    },
    'page.devtools': ({ shell }) => {
      app.runCommand('page.devtools', { shell })
      return { ok: true }
    },
    'page.copyUrl': ({ shell }) => {
      const tab = shell.tabs.active
      if (tab && !tab.internal) clipboard.writeText(tab.url)
      return { ok: true }
    },
    /* --------------------------------------------------------------- Lesezeichen */
    'bookmarks.list': () => store.data.bookmarks.slice(),
    'bookmarks.add': ({ shell }, payload) => {
      const url = payload?.url
      if (!url) return { ok: false }
      const existing = store.data.bookmarks.find((bookmark) => bookmark.url === url)
      if (existing) return { ok: true, id: existing.id, existing: true }
      const bookmark = {
        id: `bm-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
        url,
        title: payload?.title || prettyUrl(url),
        bar: !!payload?.bar,
        folder: payload?.folder || '',
        addedAt: Date.now()
      }
      store.data.bookmarks.push(bookmark)
      store.save()
      app.broadcastAll()
      return { ok: true, id: bookmark.id }
    },
    'bookmarks.remove': ({}, payload) => {
      store.data.bookmarks = store.data.bookmarks.filter((bookmark) => bookmark.id !== payload?.id)
      store.save()
      app.broadcastAll()
      return { ok: true }
    },
    'bookmarks.update': ({}, payload) => {
      const bookmark = store.data.bookmarks.find((entry) => entry.id === payload?.id)
      if (!bookmark) return { ok: false }
      for (const key of ['title', 'bar', 'folder']) {
        if (payload.patch && key in payload.patch) bookmark[key] = payload.patch[key]
      }
      store.save()
      app.broadcastAll()
      return { ok: true }
    },
    'bookmarks.menu': ({ shell }, payload) => {
      app.menus.showBookmarkMenu(shell, { ...payload, x: payload?.x, y: payload?.y })
      return { ok: true }
    },
    'bookmarks.toggleBar': ({ shell }, payload) => {
      const url = payload?.url
      const bookmark = store.data.bookmarks.find((entry) => entry.url === url)
      if (!bookmark) return { ok: false }
      bookmark.bar = !bookmark.bar
      store.save()
      app.broadcastAll()
      return { ok: true, bar: bookmark.bar }
    },
    'bookmarks.import': async ({ shell }) => {
      const result = await dialog.showOpenDialog(shell.win, {
        title: 'Lesezeichen importieren',
        properties: ['openFile'],
        filters: [{ name: 'Lesezeichen-Datei', extensions: ['html', 'htm'] }]
      })
      if (result.canceled || !result.filePaths?.length) return { ok: false }
      try {
        const html = fs.readFileSync(result.filePaths[0], 'utf8')
        const links = []
        const re = /<a[^>]+href\s*=\s*"([^"]+)"[^>]*>([\s\S]*?)<\/a>/gi
        let match
        while ((match = re.exec(html))) {
          const url = match[1]
          if (!/^https?:/i.test(url)) continue
          const title = decodeEntities(match[2].replace(/<[^>]+>/g, '')).trim()
          links.push({ url, title: title || prettyUrl(url) })
        }
        const known = new Set(store.data.bookmarks.map((bookmark) => bookmark.url))
        let added = 0
        for (const link of links) {
          if (known.has(link.url)) continue
          known.add(link.url)
          store.data.bookmarks.push({
            id: `bm-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
            url: link.url,
            title: link.title,
            bar: false,
            folder: 'Import',
            addedAt: Date.now()
          })
          added += 1
        }
        store.save()
        app.broadcastAll()
        return { ok: true, added, total: links.length }
      } catch (err) {
        return { ok: false, error: err.message }
      }
    },
    'bookmarks.export': async ({ shell }) => {
      const result = await dialog.showSaveDialog(shell.win, {
        title: 'Lesezeichen exportieren',
        defaultPath: path.join(app.downloads.defaultFolder(), 'nova-lesezeichen.html'),
        filters: [{ name: 'HTML', extensions: ['html'] }]
      })
      if (result.canceled || !result.filePath) return { ok: false }
      const lines = [
        '<!DOCTYPE NETSCAPE-Bookmark-file-1>',
        '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
        '<TITLE>Lucavis Lesezeichen</TITLE>',
        '<H1>Lesezeichen</H1>',
        '<DL><p>'
      ]
      for (const bookmark of store.data.bookmarks) {
        lines.push(
          `    <DT><A HREF="${escapeHtml(bookmark.url)}" ADD_DATE="${Math.floor((bookmark.addedAt || Date.now()) / 1000)}">${escapeHtml(bookmark.title)}</A>`
        )
      }
      lines.push('</DL><p>')
      fs.writeFileSync(result.filePath, lines.join('\n'), 'utf8')
      return { ok: true }
    },

    /* ----------------------------------------------------------------- Verlauf */
    'history.list': ({}, payload) => {
      const query = String(payload?.query || '').toLowerCase()
      const limit = Math.min(Number(payload?.limit) || 500, 3000)
      const entries = []
      for (let index = store.data.history.length - 1; index >= 0 && entries.length < limit; index -= 1) {
        const entry = store.data.history[index]
        if (query && !entry.url.toLowerCase().includes(query) && !(entry.title || '').toLowerCase().includes(query)) continue
        entries.push({ ...entry })
      }
      return entries
    },
    'history.remove': ({}, payload) => {
      const { url, visitedAt } = payload || {}
      store.data.history = store.data.history.filter((entry) => {
        if (entry.url !== url) return true
        if (visitedAt && entry.visitedAt !== visitedAt) return true
        return false
      })
      store.save()
      app.broadcastAll()
      return { ok: true }
    },
    'history.clear': ({}, payload) => {
      const range = payload?.range || 'all'
      if (range === 'all') {
        store.data.history = []
      } else {
        const since = Date.now() - (range === 'hour' ? 3600_000 : 86400_000)
        store.data.history = store.data.history.filter((entry) => entry.visitedAt < since)
      }
      store.save()
      app.broadcastAll()
      return { ok: true }
    },
    'history.topSites': () => topSites(),

    /* ---------------------------------------------------------------- Downloads */
    'downloads.list': () => app.downloads.list(),
    'downloads.open': ({}, payload) => app.downloads.open(payload?.id),
    'downloads.reveal': ({}, payload) => app.downloads.reveal(payload?.id),
    'downloads.pause': ({}, payload) => app.downloads.pause(payload?.id),
    'downloads.resume': ({}, payload) => app.downloads.resume(payload?.id),
    'downloads.cancel': ({}, payload) => app.downloads.cancel(payload?.id),
    'downloads.retry': ({}, payload) => app.downloads.retry(payload?.id),
    'downloads.remove': ({}, payload) => app.downloads.remove(payload?.id),
    'downloads.clear': () => app.downloads.clear(),
    'downloads.hint': () => app.downloads.toolbarHint(),

    /* -------------------------------------------------------------- Seiten-Apps */
    'apps.list': () => app.apps.list(),
    'apps.create': ({ shell }, payload) => {
      if (shell.isPrivate) return { ok: false, error: 'Aus privaten Fenstern entstehen keine Apps.' }
      const tab = payload?.tabId ? shell.tabs.find(Number(payload.tabId)) : shell.tabs.active
      if (!tab) return { ok: false, error: 'Kein Tab zum Anlegen gefunden.' }
      const result = app.apps.create(tab, { name: payload?.name || '' })
      return result
    },
    'apps.open': ({}, payload) => app.apps.open(payload?.id),
    'apps.remove': ({}, payload) => app.apps.remove(payload?.id),
    'apps.shortcut': ({}, payload) => app.apps.createShortcut(payload?.id),
    'apps.close': ({}, payload) => ({ ok: true, closed: app.apps.closeWindows(payload?.id) }),

    /* ------------------------------------------------------ Kopierverlauf */
    // Private Fenster sehen und ändern den Verlauf des normalen Profils nicht.
    'clipboard.list': ({ shell }, payload) =>
      shell.isPrivate ? [] : app.clipboardHistory.list(payload?.query || ''),
    'clipboard.stats': ({ shell }) =>
      shell.isPrivate ? { count: 0, images: 0, bytes: 0 } : app.clipboardHistory.stats(),
    'clipboard.copy': ({ shell }, payload) =>
      shell.isPrivate
        ? { ok: false, error: 'Im privaten Fenster ist der Kopierverlauf nicht verfügbar.' }
        : app.clipboardHistory.copy(payload?.id),
    'clipboard.clear': ({ shell }) =>
      shell.isPrivate
        ? { ok: false, error: 'Im privaten Fenster ist der Kopierverlauf nicht verfügbar.' }
        : app.clipboardHistory.clear(),
    'clipboard.remove': ({ shell }, payload) =>
      shell.isPrivate
        ? { ok: false, error: 'Im privaten Fenster ist der Kopierverlauf nicht verfügbar.' }
        : app.clipboardHistory.remove(payload?.id),

    /* -------------------------------------------------------- Tab-Vorschau */
    'tabs.preview': ({ shell }, payload) => shell.tabs.previewPayload(payload?.id),
    'tabs.previewEnabled': ({ shell }) => ({ ok: true, enabled: shell.settings.tabPreviews !== false }),

    /* ------------------------------------------------------------- Einstellungen */
    'settings.set': async ({ shell }, payload) => {
      const patch = payload || {}
      const settings = store.data.settings
      const allowed = [
        'theme',
        'accent',
        'searchEngine',
        'customEngine',
        'shields',
        'sendDnt',
        'httpsFirst',
        'stripTracking',
        'suspendTabs',
        'suspendAfterMinutes',
        'bookmarkBar',
        'sidebar',
        'restoreSession',
        'autoSnapshotOnQuit',
        'spellcheck',
        'tabPreviews',
        'panicCleanup',
        'panicCalmScreen',
        'reader',
        'ambient',
        'clipboardHistory',
        'clipboardBlocklist',
        'downloadsFolder',
        'panelUrl'
      ]
      // Prüfen, bevor gespeichert wird – sonst überschreibt eine kaputte
      // eigene Vorlage die bisherige.
      const cleaned = sanitizeSettingsPatch(settings, patch)
      for (const key of allowed) {
        if (key in cleaned) settings[key] = cleaned[key]
      }
      if ('theme' in patch) {
        nativeTheme.themeSource = patch.theme === 'light' ? 'light' : patch.theme === 'system' ? 'system' : 'dark'
      }
      if ('shields' in patch) app.shield.setGlobalEnabled(patch.shields)
      store.save()
      app.broadcastAll()
      return { ok: true, settings: app.publicSettings() }
    },

    /* ------------------------------------------------------- Erwachsenensperre */
    'adultLock.enable': () => {
      app.adultLock.enable()
      store.save()
      app.broadcastAll()
      return { ok: true, settings: app.publicSettings() }
    },
    'adultLock.disable': ({}, payload) => {
      const result = app.adultLock.disable(payload?.pin)
      if (!result.ok) return result
      store.save()
      app.broadcastAll()
      return { ok: true, settings: app.publicSettings() }
    },
    'adultLock.setPin': ({}, payload) => {
      const result = app.adultLock.setPin(payload?.oldPin, payload?.newPin)
      if (!result.ok) return result
      store.save()
      app.broadcastAll()
      return { ok: true, settings: app.publicSettings() }
    },

    'settings.pickFolder': async ({ shell }) => {
      const result = await dialog.showOpenDialog(shell.win, {
        title: 'Download-Ordner wählen',
        properties: ['openDirectory', 'createDirectory']
      })
      if (result.canceled || !result.filePaths?.length) return { ok: false }
      store.data.settings.downloadsFolder = result.filePaths[0]
      store.save()
      app.broadcastAll()
      return { ok: true, folder: result.filePaths[0] }
    },
    'settings.reset': () => {
      // Nur Einstellungen zurücksetzen – Lesezeichen, Verlauf und Notizen bleiben.
      // Die Sperre und ihre PIN bleiben bestehen: Ein Reset darf nicht still öffnen.
      const keep = {
        theme: store.data.settings.theme,
        accent: store.data.settings.accent,
        adultLockEnabled: store.data.settings.adultLockEnabled !== false,
        adultLockPin: store.data.settings.adultLockPin || ''
      }
      store.data.settings = { ...clone(DEFAULT_SETTINGS), ...keep }
      nativeTheme.themeSource = keep.theme === 'light' ? 'light' : keep.theme === 'system' ? 'system' : 'dark'
      app.shield.rebuild()
      store.save()
      app.broadcastAll()
      return { ok: true, settings: app.publicSettings() }
    },

    /* ------------------------------------------------------------ Quick Capture */
    'capture.context': async ({ shell }) => {
      const tab = shell.tabs.focusedTab()
      if (!tab || tab.internal) return { ok: true, url: '', title: '', selection: '' }
      let selection = ''
      if (tab.view && !tab.view.webContents.isDestroyed()) {
        try {
          selection = String(await tab.view.webContents.executeJavaScript('window.getSelection().toString()', true) || '').trim()
        } catch {
          selection = ''
        }
      }
      return { ok: true, url: tab.url, title: tab.title || hostOf(tab.url), selection }
    },
    'capture.add': ({}, payload) => {
      const result = addCapture(store.data.captures, payload)
      if (!result.ok) return { ok: false, error: 'Der Eintrag ist leer oder keine gültige Adresse.' }
      store.data.captures = result.list
      store.save()
      return { ok: true, capture: result.capture }
    },
    'capture.list': ({}, payload) => searchCaptures(store.data.captures, payload?.query),
    'capture.remove': ({}, payload) => {
      store.data.captures = removeCapture(store.data.captures, payload?.id)
      store.save()
      return { ok: true }
    },
    'capture.export': async ({ shell }) => {
      const result = await dialog.showSaveDialog(shell.win, {
        title: 'Quick Capture als Markdown exportieren',
        defaultPath: path.join(app.downloads.defaultFolder(), 'nova-quick-capture.md'),
        filters: [{ name: 'Markdown', extensions: ['md', 'markdown'] }]
      })
      if (result.canceled || !result.filePath) return { ok: false }
      fs.writeFileSync(result.filePath, capturesToMarkdown(store.data.captures), 'utf8')
      return { ok: true, path: result.filePath }
    },

    /* --------------------------------------------------------------------- EVE */
    'eve.config': () => app.eve.config(),
    'eve.config.set': ({}, payload) => app.eve.configure(payload || {}),
    'eve.context': ({ shell }, payload) => app.eve.contextFor(shell, { includeTabs: payload?.includeTabs === true }),
    'eve.chats': () => app.eve.listChats(),
    'eve.chat': ({}, payload) => app.eve.getChat(payload?.id),
    'eve.chat.new': () => app.eve.newChat(),
    'eve.chat.delete': ({}, payload) => app.eve.deleteChat(payload?.id),
    'eve.ask': async ({ shell }, payload) => {
      const data = payload || {}
      const context = data.context || (await app.eve.contextFor(shell, { includeTabs: data.includeTabs === true }))
      return app.eve.ask({
        chatId: data.chatId,
        prompt: data.prompt,
        action: data.action,
        context,
        language: data.language
      })
    },
    'eve.note': ({}, payload) => app.eve.saveNote(payload || {}),
    'eve.page.outline': ({ shell }) => app.eve.outline(shell),
    'eve.page.info': ({ shell }) => app.eve.pageInfo(shell),
    'eve.page.tables': ({ shell }) => app.eve.tables(shell),
    'eve.page.highlights': ({ shell }, payload) => app.eve.highlights(shell, { question: payload?.question || '' }),
    'eve.page.highlight.apply': ({ shell }, payload) => app.eve.applyHighlights(shell, { terms: payload?.terms || [] }),
    'eve.page.highlight.clear': ({ shell }) => app.eve.clearHighlights(shell),
    'eve.page.scroll': ({ shell }, payload) => app.eve.scrollToSection(shell, payload?.index),
    'eve.page.copyCsv': ({}, payload) => {
      const text = String(payload?.csv || '')
      if (!text) return { ok: false, error: 'Die Tabelle ist leer.' }
      clipboard.writeText(text)
      return { ok: true, bytes: Buffer.byteLength(text, 'utf8') }
    },
    'eve.chat.export': async ({ shell }, payload) => {
      const data = payload || {}
      const format = ['text', 'txt', 'plain'].includes(String(data.format || '').toLowerCase()) ? 'text' : 'markdown'
      const exported = app.eve.exportChat(data.id, { format, url: data.url || '', date: new Date() })
      if (!exported.ok) return exported
      const safeTitle = String(exported.title || 'EVE-Chat')
        .replace(/[\\/:*?"<>|]+/g, '-')
        .replace(/\s+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 60) || 'EVE-Chat'
      const extension = exported.extension
      const result = await dialog.showSaveDialog(shell.win, {
        title: 'EVE-Chat exportieren',
        defaultPath: path.join(app.downloads.defaultFolder(), `eve-${safeTitle}.${extension}`),
        filters: extension === 'txt'
          ? [{ name: 'Text', extensions: ['txt'] }]
          : [{ name: 'Markdown', extensions: ['md', 'markdown'] }]
      })
      if (result.canceled || !result.filePath) return { ok: false, canceled: true }
      fs.writeFileSync(result.filePath, exported.content, 'utf8')
      return { ok: true, path: result.filePath, format: exported.format }
    },

    /* ------------------------------------------------------------------ Notizen */
    'notes.get': () => store.data.notes || '',
    'notes.set': ({}, payload) => {
      store.data.notes = String(payload?.text || '')
      store.save()
      return { ok: true }
    },
    'notes.savePage': async ({ shell }) => {
      const tab = shell.tabs.focusedTab()
      if (!tab || tab.internal) return { ok: false }
      let selection = ''
      if (tab.view && !tab.view.webContents.isDestroyed()) {
        try {
          selection = await tab.view.webContents.executeJavaScript('window.getSelection().toString()', true)
        } catch {
          selection = ''
        }
      }
      const title = tab.title || hostOf(tab.url)
      const quoted = selection ? `> ${String(selection).trim().replace(/\n/g, '\n> ')}\n\n` : ''
      const entry = `## ${title}\n${tab.url}\n\n${quoted}_${new Date().toLocaleString('de-DE')}_\n\n`
      store.data.notes = entry + (store.data.notes || '')
      store.save()
      app.broadcastAll()
      return { ok: true, title }
    },

    /* ------------------------------------------------------------ Arbeitsbereiche */
    'workspaces.switch': ({ shell }, payload) => ({ ok: shell.switchWorkspace(payload?.id) }),
    'workspaces.create': ({ shell }, payload) => {
      if (!shell.workspaceId) return { ok: false, error: 'Arbeitsbereiche gehören zum Hauptfenster.' }
      const workspace = app.addWorkspace(payload?.name || '')
      if (!workspace) return { ok: false, error: 'Mehr als 20 Arbeitsbereiche sind nicht vorgesehen.' }
      shell.switchWorkspace(workspace.id)
      app.broadcastAll()
      return { ok: true, workspace: { id: workspace.id, name: workspace.name } }
    },
    'workspaces.rename': ({ shell }, payload) => {
      if (!shell.workspaceId) return { ok: false, error: 'Arbeitsbereiche gehören zum Hauptfenster.' }
      const workspace = app.renameWorkspace(payload?.id, payload?.name || '')
      return workspace ? { ok: true, workspace: { id: workspace.id, name: workspace.name } } : { ok: false }
    },
    'workspaces.remove': ({ shell }, payload) => {
      if (!shell.workspaceId) return { ok: false, error: 'Arbeitsbereiche gehören zum Hauptfenster.' }
      const ok = app.removeWorkspace(payload?.id, shell)
      return ok ? { ok: true } : { ok: false, error: 'Der letzte Arbeitsbereich bleibt.' }
    },

    /* --------------------------------------------------- Eingefrorene Bereiche */
    'snapshots.list': () => app.snapshotSummaries(),
    'snapshots.get': ({}, payload) => {
      const snapshot = app.findSnapshot(payload?.id)
      return snapshot ? { ok: true, snapshot } : { ok: false, error: 'Snapshot nicht gefunden.' }
    },
    'snapshots.create': ({ shell }, payload) => {
      if (!shell || shell.isApp || !shell.tabs) return { ok: false, error: 'Kein Fenster zum Einfrieren.' }
      if (shell.isPrivate) return { ok: false, error: 'Im privaten Fenster gibt es keine Snapshots.' }
      const snapshot = app.createSnapshotFromShell(shell, {
        name: payload?.name || '',
        includeNotes: payload?.includeNotes === true,
        includeReader: payload?.includeReader !== false
      })
      if (!snapshot) return { ok: false, error: 'Es gibt keine Tabs zum Einfrieren.' }
      return { ok: true, snapshot: { id: snapshot.id, name: snapshot.name }, tabCount: snapshot.session.tabs.length }
    },
    'snapshots.rename': ({ shell }, payload) => {
      if (shell?.isPrivate) return { ok: false, error: 'Im privaten Fenster gibt es keine Snapshots.' }
      const snapshot = app.renameSnapshot(payload?.id, payload?.name || '')
      return snapshot ? { ok: true, snapshot: { id: snapshot.id, name: snapshot.name } } : { ok: false, error: 'Snapshot nicht gefunden.' }
    },
    'snapshots.remove': ({ shell }, payload) => {
      if (shell?.isPrivate) return { ok: false, error: 'Im privaten Fenster gibt es keine Snapshots.' }
      return app.removeSnapshot(payload?.id) ? { ok: true } : { ok: false, error: 'Snapshot nicht gefunden.' }
    },
    'snapshots.restore': ({ shell }, payload) => app.restoreSnapshot(shell, payload || {}),

    /* ----------------------------------------------------------- Standardbrowser */
    'defaults.status': () => app.defaultBrowserStatus(),
    'defaults.set': () => app.setDefaultBrowser(),

    /* ------------------------------------------------------------------ Shields */
    'shield.state': ({ shell }) => {
      const tab = shell.tabs.active
      const host = tab && !tab.internal ? hostOf(tab.url) : ''
      return {
        ...app.shield.stats(host),
        host,
        lists: app.publicSettings().lists
      }
    },
    'shield.setSite': ({ shell }, payload) => {
      app.shield.setSiteEnabled(payload?.host, payload?.enabled !== false)
      app.broadcastAll()
      return { ok: true }
    },
    'shield.setGlobal': ({}, payload) => {
      app.shield.setGlobalEnabled(payload?.enabled !== false)
      app.broadcastAll()
      return { ok: true }
    },
    'shield.addList': async ({ shell }, payload) => {
      try {
        const result = await app.shield.addList({ url: payload?.url || '', name: payload?.name || '' })
        app.broadcastAll()
        return { ok: true, ...result }
      } catch (err) {
        return { ok: false, error: err.message }
      }
    },
    'shield.addListFile': async ({ shell }) => {
      const result = await dialog.showOpenDialog(shell.win, {
        title: 'Filterliste wählen',
        properties: ['openFile'],
        filters: [{ name: 'Filterliste', extensions: ['txt', 'list', 'hosts'] }]
      })
      if (result.canceled || !result.filePaths?.length) return { ok: false }
      try {
        const text = fs.readFileSync(result.filePaths[0], 'utf8')
        const entry = await app.shield.addList({ text, name: path.basename(result.filePaths[0]) })
        app.broadcastAll()
        return { ok: true, ...entry }
      } catch (err) {
        return { ok: false, error: err.message }
      }
    },
    'shield.removeList': ({}, payload) => {
      app.shield.removeList(payload?.id)
      app.broadcastAll()
      return { ok: true }
    },
    'shield.toggleList': ({}, payload) => {
      app.shield.toggleList(payload?.id, payload?.enabled !== false)
      app.broadcastAll()
      return { ok: true }
    },
    'shield.refresh': async () => {
      const updated = await app.shield.refreshLists()
      app.broadcastAll()
      return { ok: true, updated }
    },
    'shield.resetSession': () => {
      app.shield.resetSession()
      app.broadcastAll()
      return { ok: true }
    },

    /* -------------------------------------------------------------- Erweiterungen */
    'extensions.list': () => app.extensions.list(),
    'extensions.add': async ({ shell }) => {
      const result = await dialog.showOpenDialog(shell.win, {
        title: 'Entpackte Erweiterung wählen',
        properties: ['openDirectory']
      })
      if (result.canceled || !result.filePaths?.length) return { ok: false }
      const loaded = await app.extensions.load(result.filePaths[0])
      app.broadcastAll()
      return loaded
    },
    'extensions.remove': ({}, payload) => app.extensions.remove(payload?.id),

    /* ------------------------------------------------------------ Berechtigungen */
    'permissions.respond': ({}, payload) => app.permissions.respond(payload?.id, !!payload?.allow, !!payload?.remember),
    'permissions.list': () => app.permissions.list(),
    'permissions.reset': () => {
      app.permissions.reset()
      return { ok: true }
    },

    /* -------------------------------------------------------- Anmeldungen */
    'auth.respond': ({}, payload) => app.auth.respond(payload?.id, payload?.username, payload?.password),
    'auth.cancel': ({}, payload) => app.auth.cancel(payload?.id),

    /* --------------------------------------------------------------- Browserdaten */
    'data.clear': async ({ shell }, payload) => {
      const options = payload || {}
      const browserSession = shell.browserSession || app.browserSession
      if (options.cache !== false) await browserSession.clearCache()
      if (options.cookies !== false) {
        await browserSession.clearStorageData({
          storages: ['cookies', 'localstorage', 'indexdb', 'websql', 'shadercache', 'serviceworkers', 'cachestorage']
        })
      }
      if (options.history) {
        store.data.history = []
      }
      if (options.downloads) {
        app.downloads.clear()
      }
      store.save()
      app.broadcastAll()
      return { ok: true }
    },
    'data.info': ({ shell }) => ({
      version: app.version,
      electron: process.versions.electron,
      chrome: process.versions.chrome,
      node: process.versions.node,
      userData: app.electronApp.getPath('userData'),
      downloadFolder: app.downloads.defaultFolder(),
      rules: app.shield.ruleCount,
      sessions: app.windows.length
    }),

    /* -------------------------------------------------------------------- Sonstiges */
    'ui.openExternal': ({}, payload) => {
      if (payload?.url && /^https?:|^mailto:/i.test(payload.url)) app.openExternal(payload.url)
      return { ok: true }
    },
    'ui.copy': ({}, payload) => {
      clipboard.writeText(String(payload?.text || ''))
      return { ok: true }
    },
    'ui.editMenu': ({ shell }, payload) => {
      app.menus.showEditMenu(shell, { x: payload?.x, y: payload?.y })
      return { ok: true }
    },
    'ui.revealPath': ({}, payload) => {
      if (payload?.path) electronShell.showItemInFolder(payload.path)
      return { ok: true }
    },
    'ui.openPath': ({}, payload) => {
      if (payload?.path) electronShell.openPath(payload.path)
      return { ok: true }
    }
  }

  return handlers
}

function registerIpc(app) {
  const handlers = createHandlers(app)

  const resolveContext = (event) => {
    const shell = app.shellForWebContents(event.sender)
    return { app, shell, event }
  }

  ipcMain.handle('nova:invoke', async (event, method, payload) => {
    const handler = handlers[method]
    if (!handler) {
      return { ok: false, error: `Unbekannte Aktion: ${method}` }
    }
    const ctx = resolveContext(event)
    if (!ctx.shell && method !== 'win.new' && method.startsWith('tab')) {
      return { ok: false, error: 'Kein Fenster' }
    }
    try {
      const result = await handler(ctx, payload)
      return result === undefined ? { ok: true } : result
    } catch (err) {
      console.error(`[ipc] ${method} fehlgeschlagen:`, err)
      return { ok: false, error: err.message }
    }
  })

  ipcMain.on('nova:send', (event, method, payload) => {
    const ctx = resolveContext(event)
    const shell = ctx.shell
    if (!shell) return
    if (method === 'layout') {
      shell.setLayout(payload)
      return
    }
    if (method === 'overlay') {
      shell.setOverlay(!!payload?.open)
      return
    }
    if (method === 'findQuery') {
      shell.ui.findQuery = String(payload?.query || '')
    }
  })

  ipcMain.on('page:hover', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    if (shell.panelView && shell.panelView.webContents.id === event.sender.id) return
    shell.send('ui:hover', { url: data?.url || '' })
  })

  ipcMain.on('page:open-tab', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell || !data?.url) return
    shell.tabs.create({ url: data.url, activate: !data.background, index: shell.tabs.indexOf(shell.tabs.activeId) + 1 })
  })

  ipcMain.on('page:retry', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    const tab = shell.tabs.tabs.find((entry) => entry.view && entry.view.webContents.id === event.sender.id)
    if (tab && data?.url) shell.tabs.navigate(tab, data.url)
  })

  ipcMain.on('page:newtab', (event) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    shell.tabs.create({ url: 'about:newtab' })
  })

  ipcMain.on('page:blocked-back', (event) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    const tab =
      shell.tabs.tabs.find((entry) => entry.view && entry.view.webContents.id === event.sender.id) ||
      shell.tabs.active
    if (tab) shell.tabs.backFromBlocked(tab.id)
  })

  ipcMain.on('page:copy', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    const tab = shell.tabs.tabs.find((entry) => entry.view && entry.view.webContents.id === event.sender.id)
    if (tab) app.clipboardHistory?.noteCopy(shell, tab, data || {})
  })

  ipcMain.on('page:scroll', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    const tab = shell.tabs.tabs.find((entry) => entry.view && entry.view.webContents.id === event.sender.id)
    if (tab) shell.tabs.markScroll(tab.id, data?.x, data?.y)
  })

  // Der Reader meldet sich selbst zu Wort – so stimmt der Knopf nach Esc.
  ipcMain.on('page:reader-state', (event, data) => {
    const shell = app.shellForWebContents(event.sender)
    if (!shell) return
    applyReaderState(app, shell, event.sender, data)
  })

}

module.exports = { registerIpc, createHandlers, applyReaderState }
