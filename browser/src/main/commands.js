'use strict'

/**
 * Alles, was ein Kürzel oder Menüpunkt auslösen kann.
 * Eine Stelle, damit Tastatur, Menü und Oberfläche nie auseinanderlaufen.
 */

const fs = require('node:fs')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { dialog, clipboard } = require('electron')
const { readerScript } = require('./lib/reader')
const { prefsForHost, rememberPrefs } = require('./lib/readerprefs')
const { uniquePath } = require('./downloads')

function toast(shellWindow, text, tone = 'info') {
  shellWindow?.send('toast', { text, tone })
}

function focusedTab(shellWindow) {
  return shellWindow?.tabs?.focusedTab?.() || shellWindow?.tabs?.active || null
}

function webContentsOf(shellWindow) {
  const tab = focusedTab(shellWindow)
  if (!tab || !tab.view) return null
  return tab.view.webContents.isDestroyed() ? null : tab.view.webContents
}

function safeFilename(name) {
  return String(name || 'seite').replace(/[\\/:*?"<>|]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'seite'
}

async function runCommand(app, name, ctx = {}) {
  const shellWindow = ctx.shell || app.activeShell
  if (!shellWindow) return
  const tabs = shellWindow.tabs
  const tab = focusedTab(shellWindow)
  const wc = webContentsOf(shellWindow)

  switch (name) {
    case 'panic.run':
      app.panic()
      break
    case 'tab.new':
      tabs.newInPane()
      break
    case 'tab.close':
      tabs.closeInPane()
      break
    case 'tab.reopen':
      tabs.reopenClosed()
      break
    case 'tab.next':
      tabs.nextInPane()
      break
    case 'tab.prev':
      tabs.prevInPane()
      break
    case 'tab.last':
      tabs.selectIndex(9)
      break
    case 'tab.mute':
      if (tab) tabs.toggleMute(tab.id)
      break
    case 'tab.select1':
    case 'tab.select2':
    case 'tab.select3':
    case 'tab.select4':
    case 'tab.select5':
    case 'tab.select6':
    case 'tab.select7':
    case 'tab.select8':
      tabs.selectIndex(Number(name.slice(-1)))
      break
    case 'omnibox.focus':
      shellWindow.send('ui:command', { name: 'focus-omnibox' })
      break
    case 'palette.open':
      shellWindow.send('ui:command', { name: 'palette' })
      break
    case 'eve.toggle':
      shellWindow.send('ui:command', { name: 'eve' })
      break
    case 'ambient.open':
      // Fullscreen und Ansichten schaltet `ambient.start` im Hauptprozess.
      shellWindow.send('ui:command', { name: 'ambient' })
      break
    case 'capture.open':
      shellWindow.send('ui:command', { name: 'quickcapture' })
      break
    case 'split.toggle':
    case 'tab.split':
      if (tabs.splitId) tabs.closeSplit()
      else if (!tabs.openSplit()) toast(shellWindow, 'Für den Splitscreen braucht es einen zweiten Tab.', 'info')
      break
    case 'split.close':
      tabs.closeSplit()
      break
    case 'split.focusMain':
      tabs.focusPane('main')
      break
    case 'split.focusSide':
      tabs.focusPane('split')
      break
    case 'tab.sleep':
      if (tab) {
        tabs.suspendFlushed(tab).then((sleeping) => {
          if (!sleeping) toast(shellWindow, 'Dieser Tab bleibt aktiv (angeheftet, hörbar oder im Blick).', 'info')
        })
      }
      break
    case 'bookmark.add':
      app.toggleBookmarkForActive(shellWindow)
      break
    case 'bookmarks.open':
      shellWindow.send('ui:command', { name: 'overlay', overlay: 'bookmarks' })
      break
    case 'history.open':
      shellWindow.send('ui:command', { name: 'overlay', overlay: 'history' })
      break
    case 'downloads.open':
      shellWindow.send('ui:command', { name: 'overlay', overlay: 'downloads' })
      break
    case 'settings.open':
      shellWindow.send('ui:command', { name: 'overlay', overlay: 'settings' })
      break
    case 'bookmarkbar.toggle':
      shellWindow.setBookmarkBar(!shellWindow.ui.bookmarkBar)
      break
    case 'page.reload':
      if (tab) tabs.reload(tab.id)
      break
    case 'page.hardReload':
      if (tab) tabs.reload(tab.id, { ignoreCache: true })
      break
    case 'nav.back':
      if (tab) tabs.back(tab.id)
      break
    case 'nav.forward':
      if (tab) tabs.forward(tab.id)
      break
    case 'find.open':
      shellWindow.send('ui:command', { name: 'find' })
      break
    case 'find.next':
      if (wc && shellWindow.ui.findQuery) wc.findInPage(shellWindow.ui.findQuery, { findNext: true, forward: true })
      break
    case 'find.prev':
      if (wc && shellWindow.ui.findQuery) wc.findInPage(shellWindow.ui.findQuery, { findNext: true, forward: false })
      break
    case 'zoom.in':
      if (tab) tabs.zoom(tab.id, 'in')
      break
    case 'zoom.out':
      if (tab) tabs.zoom(tab.id, 'out')
      break
    case 'zoom.reset':
      if (tab) tabs.zoom(tab.id, 'reset')
      break
    case 'window.new':
      app.createWindow({})
      break
    case 'window.private':
      app.createWindow({ isPrivate: true })
      break
    case 'window.fullscreen':
      if (shellWindow.win) shellWindow.win.setFullScreen(!shellWindow.win.isFullScreen())
      break
    case 'sidebar.toggle':
      shellWindow.setSidebar(shellWindow.ui.sidebar ? null : 'tabs')
      break
    case 'data.clear':
      shellWindow.send('ui:command', { name: 'clear-data' })
      break
    case 'page.devtools':
      if (wc) {
        if (wc.isDevToolsOpened()) wc.closeDevTools()
        else wc.openDevTools({ mode: 'detach' })
      }
      break
    case 'page.viewSource':
      if (tab && /^https?:/i.test(tab.url)) tabs.create({ url: `view-source:${tab.url}`, index: tabs.indexOf(tab.id) + 1 })
      break
    case 'page.print':
      if (wc) wc.print({})
      break
    case 'page.reader':
    case 'reader.toggle':
      await toggleReader(app, shellWindow, wc)
      break
    case 'tab.preview':
      // Der Tastaturweg zur Vorschau: dieselbe Karte wie beim Überfahren.
      shellWindow.send('ui:command', { name: 'tab-preview', id: tab ? tab.id : null })
      break
    case 'page.app':
      if (!tab || tab.internal || !/^https?:/i.test(tab.url)) {
        toast(shellWindow, 'Nur eine echte Webseite lässt sich als App anlegen.', 'warn')
        break
      }
      shellWindow.send('ui:command', {
        name: 'app-create',
        tab: { id: tab.id, title: tab.title || '', url: tab.url, favicon: tab.favicon || '' }
      })
      break
    case 'page.copyUrl':
      if (tab && !tab.internal) clipboard.writeText(tab.url)
      break
    case 'page.screenshot':
      await screenshot(app, shellWindow)
      break
    case 'page.save':
      await savePage(app, shellWindow, wc, tab)
      break
    case 'page.openFile':
      await openFile(app, shellWindow)
      break
    default:
      break
  }
}

async function toggleReader(app, shellWindow, wc) {
  const tab = focusedTab(shellWindow)
  if (!wc || !tab || tab.internal || tab.error) {
    toast(shellWindow, 'Der Reader braucht eine echte Webseite mit Artikel – hier gibt es keine.', 'warn')
    return
  }
  // Gemerkte Wahl dieser Website (Schriftgröße, Breite, Schriftart, Farbe).
  const prefs = prefsForHost(app.store.data, tab.url)
  try {
    const result = await wc.executeJavaScript(readerScript(prefs, tab.readerScroll || 0), true)
    if (!result || result.ok === false) {
      const detail = result?.detail || {}
      const length = Number(detail.textLength) || 0
      const required = Number(detail.required) || 400
      toast(
        shellWindow,
        `Kein Artikel erkannt: ${length} Zeichen zusammenhängender Text – nötig sind etwa ${required}.`,
        'warn'
      )
      shellWindow.tabs.setReaderState(tab.id, { open: false })
      return
    }
    if (result.prefs && !shellWindow.isPrivate) {
      rememberPrefs(app.store.data, tab.url, result.prefs)
      app.store.save()
    }
    shellWindow.tabs.setReaderState(tab.id, { open: !!result.open, scrollTop: result.scrollTop })
    if (result.open) toast(shellWindow, `Reader an · ${result.minutes || 1} Min. · Schrift und Farbe merken sich je Website`, 'ok')
    else toast(shellWindow, 'Reader geschlossen – die Seite steht wieder an ihrer Stelle.', 'info')
  } catch (err) {
    toast(shellWindow, `Reader nicht möglich: ${err.message}`, 'warn')
  }
}

async function screenshot(app, shellWindow) {
  const wc = webContentsOf(shellWindow)
  if (!wc) return
  try {
    const image = await wc.capturePage()
    const folder = path.join(app.downloads.defaultFolder(), 'Lucavis Screenshots')
    fs.mkdirSync(folder, { recursive: true })
    const stamp = new Date().toISOString().replace(/[:T]/g, '-').slice(0, 19)
    const filePath = uniquePath(folder, `Lucavis ${stamp}.png`)
    const buffer = image.toPNG()
    fs.writeFileSync(filePath, buffer)
    app.downloads.addManualRecord({
      path: filePath,
      filename: path.basename(filePath),
      bytes: buffer.length,
      url: shellWindow.tabs.active?.url || ''
    })
    toast(shellWindow, `Screenshot gespeichert: ${path.basename(filePath)}`, 'ok')
  } catch (err) {
    toast(shellWindow, `Screenshot fehlgeschlagen: ${err.message}`, 'danger')
  }
}

async function openFile(app, shellWindow) {
  const result = await dialog.showOpenDialog(shellWindow.win, {
    title: 'Datei öffnen',
    properties: ['openFile'],
    filters: [
      { name: 'Webseiten und Dokumente', extensions: ['html', 'htm', 'xhtml', 'pdf', 'svg', 'txt', 'xml', 'json'] },
      { name: 'Alle Dateien', extensions: ['*'] }
    ]
  })
  if (result.canceled || !result.filePaths?.length) return
  shellWindow.tabs.create({ url: pathToFileURL(result.filePaths[0]).href })
}

async function savePage(app, shellWindow, wc, tab) {
  if (!wc || !tab) return
  const defaultPath = path.join(app.downloads.defaultFolder(), `${safeFilename(tab.title)}.html`)
  const result = await dialog.showSaveDialog(shellWindow.win, {
    title: 'Seite speichern',
    defaultPath,
    filters: [
      { name: 'Webseite, vollständig', extensions: ['html'] },
      { name: 'Alle Dateien', extensions: ['*'] }
    ]
  })
  if (result.canceled || !result.filePath) return
  try {
    await wc.savePage(result.filePath, 'HTMLComplete')
    toast(shellWindow, 'Seite gespeichert.', 'ok')
  } catch (err) {
    toast(shellWindow, `Speichern fehlgeschlagen: ${err.message}`, 'danger')
  }
}

module.exports = { runCommand }
