'use strict'

/**
 * Menüs: Rechtsklick im Inhalt, Tab-Menü, Hauptmenü und "+"-Menü.
 * Native Menüs dürfen über den Seitenbereich hinausragen – anders als
 * HTML-Popover, die von der Web-View verdeckt würden.
 */

const { Menu, clipboard } = require('electron')
const { prettyUrl } = require('./lib/url')
const { GROUP_COLORS, GROUP_COLOR_NAMES } = require('./tabs')

class Menus {
  constructor(app) {
    this.app = app
  }

  popup(shellWindow, template, position) {
    if (!shellWindow || !shellWindow.win || shellWindow.win.isDestroyed()) return
    const menu = Menu.buildFromTemplate(template)
    const options = { window: shellWindow.win }
    if (position && Number.isFinite(position.x) && Number.isFinite(position.y)) {
      // Die Oberfläche meldet Mausposition im Fenster – Menüs erwarten Bildschirmpunkte.
      const bounds = shellWindow.win.getContentBounds()
      options.x = Math.round(bounds.x + position.x)
      options.y = Math.round(bounds.y + position.y)
    }
    menu.popup(options)
  }

  showPageMenu(shellWindow, tab, params) {
    const app = this.app
    const tabs = shellWindow.tabs
    const items = []
    const wc = tabs.wcOf(tab.id)

    if (params.linkURL) {
      items.push(
        { label: 'Link in neuem Tab öffnen', click: () => tabs.create({ url: params.linkURL, index: tabs.indexOf(tab.id) + 1 }) },
        { label: 'Link im Hintergrund öffnen', click: () => tabs.create({ url: params.linkURL, index: tabs.indexOf(tab.id) + 1, activate: false }) },
        { label: 'Link in privatem Fenster öffnen', click: () => app.createWindow({ isPrivate: true, urls: [params.linkURL] }) },
        { label: 'Link-Adresse kopieren', click: () => clipboard.writeText(params.linkURL) },
        { type: 'separator' }
      )
    }

    if (params.srcURL) {
      items.push(
        { label: 'Bild in neuem Tab öffnen', click: () => tabs.create({ url: params.srcURL }) },
        { label: 'Bild speichern', click: () => wc && wc.downloadURL(params.srcURL) },
        {
          label: 'Bild kopieren',
          click: () => {
            app.clipboardHistory?.noteImageCopy(shellWindow, tab, params)
            if (wc) wc.copyImageAt(Math.round(params.x), Math.round(params.y))
          }
        },
        { label: 'Bild-Adresse kopieren', click: () => clipboard.writeText(params.srcURL) },
        { type: 'separator' }
      )
    }

    if (params.selectionText && params.selectionText.trim()) {
      const text = params.selectionText.trim()
      const short = text.length > 28 ? `${text.slice(0, 26)}…` : text
      items.push(
        { label: 'Kopieren', role: 'copy' },
        { label: `Nach „${short}“ suchen`, click: () => tabs.create({ url: app.searchUrl(text) }) },
        { type: 'separator' }
      )
    }

    if (params.isEditable) {
      items.push(
        { label: 'Rückgängig', role: 'undo', enabled: params.editFlags.canUndo },
        { label: 'Wiederholen', role: 'redo', enabled: params.editFlags.canRedo },
        { type: 'separator' },
        { label: 'Ausschneiden', role: 'cut', enabled: params.editFlags.canCut },
        { label: 'Kopieren', role: 'copy', enabled: params.editFlags.canCopy },
        { label: 'Einfügen', role: 'paste', enabled: params.editFlags.canPaste },
        { label: 'Alles auswählen', role: 'selectAll' },
        { type: 'separator' }
      )
    } else if (!params.linkURL && !params.srcURL) {
      items.push(
        { label: 'Zurück', enabled: tab.canGoBack, click: () => tabs.back(tab.id) },
        { label: 'Vorwärts', enabled: tab.canGoForward, click: () => tabs.forward(tab.id) },
        { label: 'Neu laden', click: () => tabs.reload(tab.id) },
        { type: 'separator' }
      )
    }

    if (!params.linkURL && !params.srcURL) {
      items.push(
        { label: 'Seite speichern…', click: () => app.runCommand('page.save', { shell: shellWindow }) },
        { label: 'Screenshot', click: () => app.runCommand('page.screenshot', { shell: shellWindow }) },
        { label: 'Im Reader öffnen (F9)', click: () => app.runCommand('page.reader', { shell: shellWindow }) },
        { label: 'Seite als App …', click: () => app.runCommand('page.app', { shell: shellWindow }) },
        { label: 'Quelltext anzeigen', click: () => app.runCommand('page.viewSource', { shell: shellWindow }) },
        { label: 'Drucken…', click: () => app.runCommand('page.print', { shell: shellWindow }) },
        { type: 'separator' },
        { label: 'Untersuchen', click: () => wc && wc.openDevTools({ mode: 'detach' }) }
      )
    }

    if (!items.length) {
      items.push({ label: 'Alles auswählen', role: 'selectAll' })
    }

    this.popup(shellWindow, items)
  }

  showTabMenu(shellWindow, tabId, position) {
    const tabs = shellWindow.tabs
    const tab = tabs.find(Number(tabId))
    if (!tab) return
    const isSplit = shellWindow.tabs.splitId === tab.id
    const items = [
      { label: 'Neuer Tab rechts davon', click: () => tabs.create({ url: 'about:newtab', index: tabs.indexOf(tab.id) + 1 }) },
      { label: 'Tab duplizieren', click: () => tabs.duplicate(tab.id) },
      { type: 'separator' },
      { label: 'Stummschalten', type: 'checkbox', checked: tab.view ? tab.view.webContents.isAudioMuted() : tab.muted, click: () => tabs.toggleMute(tab.id) },
      {
        label: 'Anheften',
        type: 'checkbox',
        checked: tab.pinned,
        click: () => tabs.togglePin(tab.id)
      },
      {
        label: tab.suspended ? 'Tab wieder laden' : 'Tab schlafen legen (RAM sparen)',
        enabled: !tab.internal,
        click: () => (tab.suspended ? tabs.activate(tab.id) : tabs.suspendFlushed(tab))
      },
      {
        label: isSplit ? 'Splitscreen beenden' : 'Im Splitscreen öffnen',
        // Der aktive Tab kann nicht neben sich selbst stehen.
        enabled: !tab.internal && (isSplit || shellWindow.tabs.activeId !== tab.id),
        click: () => {
          if (isSplit) tabs.closeSplit()
          else if (!tab.internal) tabs.openSplit(tab.id)
        }
      },
      {
        label: 'Tab-Vorschau zeigen',
        enabled: !tab.internal,
        click: () => shellWindow.send('ui:command', { name: 'tab-preview', id: tab.id })
      },
      { type: 'separator' },
      this.groupMenuTemplate(shellWindow, tab),
      { type: 'separator' },
      { label: `Adresse kopieren (${prettyUrl(tab.url)})`, enabled: !tab.internal, click: () => clipboard.writeText(tab.url) },
      { label: 'Tab schließen', click: () => tabs.close(tab.id) },
      {
        label: 'Andere Tabs schließen',
        enabled: tabs.tabs.length > 1,
        click: () => {
          for (const other of [...tabs.tabs]) if (other.id !== tab.id) tabs.close(other.id)
        }
      }
    ]
    this.popup(shellWindow, items, position)
  }

  /** Untermenü für Tab-Gruppen im Tab-Menü. */
  groupMenuTemplate(shellWindow, tab) {
    const tabs = shellWindow.tabs
    const own = tabs.groups.find((group) => group.id === tab.groupId)
    const submenu = [{ label: 'Neue Gruppe aus diesem Tab', enabled: !tab.pinned, click: () => tabs.createGroup([tab.id]) }]
    if (own) {
      submenu.push(
        {
          label: 'Gruppe umbenennen …',
          click: () => shellWindow.send('ui:command', { name: 'group-rename', groupId: own.id, name: own.name, color: own.color })
        },
        { label: own.collapsed ? 'Gruppe aufklappen' : 'Gruppe zuklappen', click: () => tabs.toggleGroupCollapsed(own.id) },
        { type: 'separator' },
        ...GROUP_COLORS.map((color) => ({
          label: `${GROUP_COLOR_NAMES[color] || color}${own.color === color ? ' (aktuell)' : ''}`,
          click: () => tabs.updateGroup(own.id, { color })
        })),
        { type: 'separator' },
        { label: 'Aus der Gruppe nehmen', click: () => tabs.setGroup(tab.id, null) },
        { label: 'Gruppe auflösen', click: () => tabs.ungroupAll(own.id) },
        { label: 'Gruppe schließen', click: () => tabs.closeGroup(own.id) }
      )
    }
    const others = tabs.groups.filter((group) => group.id !== tab.groupId)
    if (others.length) {
      submenu.push({ type: 'separator' })
      for (const group of others) {
        submenu.push({ label: `In „${group.name}“ verschieben`, enabled: !tab.pinned, click: () => tabs.setGroup(tab.id, group.id) })
      }
    }
    return { label: 'Tab-Gruppe', submenu }
  }

  /** Rechtsklick auf den Gruppen-Chip in der Tab-Leiste. */
  showGroupMenu(shellWindow, groupId, position) {
    const tabs = shellWindow.tabs
    const group = tabs.groups.find((entry) => entry.id === Number(groupId))
    if (!group) return
    this.popup(
      shellWindow,
      [
        { label: group.collapsed ? 'Aufklappen' : 'Zuklappen', click: () => tabs.toggleGroupCollapsed(group.id) },
        {
          label: 'Umbenennen …',
          click: () => shellWindow.send('ui:command', { name: 'group-rename', groupId: group.id, name: group.name, color: group.color })
        },
        { type: 'separator' },
        ...GROUP_COLORS.map((color) => ({
          label: GROUP_COLOR_NAMES[color] || color,
          type: 'radio',
          checked: group.color === color,
          click: () => tabs.updateGroup(group.id, { color })
        })),
        { type: 'separator' },
        { label: `Alle ${tabs.membersOf(group.id).length} Tabs schließen`, click: () => tabs.closeGroup(group.id) },
        { label: 'Gruppe auflösen (Tabs behalten)', click: () => tabs.ungroupAll(group.id) }
      ],
      position
    )
  }

  /** Rechtsklick auf ein Lesezeichen: öffnen, kopieren, aus der Leiste nehmen, löschen. */
  showBookmarkMenu(shellWindow, payload) {
    const store = this.app.store
    const bookmark = store.data.bookmarks.find((entry) => entry.id === payload?.id)
    if (!bookmark) return
    const tabs = shellWindow.tabs
    this.popup(
      shellWindow,
      [
        { label: 'Öffnen', click: () => tabs.navigate(tabs.active, bookmark.url) },
        { label: 'In neuem Tab öffnen', click: () => tabs.create({ url: bookmark.url, activate: false }) },
        { type: 'separator' },
        { label: 'Adresse kopieren', click: () => clipboard.writeText(bookmark.url) },
        {
          label: 'In der Lesezeichenleiste zeigen',
          type: 'checkbox',
          checked: !!bookmark.bar,
          click: () => {
            bookmark.bar = !bookmark.bar
            store.save()
            this.app.broadcastAll()
          }
        },
        { type: 'separator' },
        {
          label: 'Entfernen',
          click: () => {
            store.data.bookmarks = store.data.bookmarks.filter((entry) => entry.id !== bookmark.id)
            store.save()
            this.app.broadcastAll()
            shellWindow.send('toast', { text: 'Lesezeichen entfernt.', tone: 'info' })
          }
        }
      ],
      { x: payload?.x, y: payload?.y }
    )
  }

  /** Rechtsklick in einem Textfeld der Oberfläche (Adresszeile, Notizen, Suche). */
  showEditMenu(shellWindow, position) {
    this.popup(
      shellWindow,
      [
        { label: 'Rückgängig', role: 'undo' },
        { label: 'Wiederholen', role: 'redo' },
        { type: 'separator' },
        { label: 'Ausschneiden', role: 'cut' },
        { label: 'Kopieren', role: 'copy' },
        { label: 'Einfügen', role: 'paste' },
        { label: 'Alles auswählen', role: 'selectAll' }
      ],
      position
    )
  }

  showAppMenu(shellWindow, position) {
    const app = this.app
    const items = [
      { label: 'Neuer Tab', accelerator: 'CmdOrCtrl+T', click: () => app.runCommand('tab.new', { shell: shellWindow }) },
      { label: 'Neues Fenster', accelerator: 'CmdOrCtrl+N', click: () => app.createWindow({}) },
      { label: 'Privates Fenster', accelerator: 'CmdOrCtrl+Shift+N', click: () => app.createWindow({ isPrivate: true }) },
      { type: 'separator' },
      { label: 'Lesezeichen', accelerator: 'CmdOrCtrl+Shift+O', click: () => app.runCommand('bookmarks.open', { shell: shellWindow }) },
      { label: 'Verlauf', accelerator: 'CmdOrCtrl+H', click: () => app.runCommand('history.open', { shell: shellWindow }) },
      { label: 'Downloads', accelerator: 'CmdOrCtrl+J', click: () => app.runCommand('downloads.open', { shell: shellWindow }) },
      { type: 'separator' },
      {
        label: 'Seitenleiste',
        submenu: [
          { label: 'Tabs', type: 'checkbox', checked: shellWindow.ui.sidebar === 'tabs', click: () => shellWindow.setSidebar(shellWindow.ui.sidebar === 'tabs' ? null : 'tabs') },
          { label: 'Lesezeichen', type: 'checkbox', checked: shellWindow.ui.sidebar === 'bookmarks', click: () => shellWindow.setSidebar('bookmarks') },
          { label: 'Verlauf', type: 'checkbox', checked: shellWindow.ui.sidebar === 'history', click: () => shellWindow.setSidebar('history') },
          { label: 'Downloads', type: 'checkbox', checked: shellWindow.ui.sidebar === 'downloads', click: () => shellWindow.setSidebar('downloads') },
          { label: 'Notizen', type: 'checkbox', checked: shellWindow.ui.sidebar === 'notes', click: () => shellWindow.setSidebar('notes') },
          { label: 'Schutz', type: 'checkbox', checked: shellWindow.ui.sidebar === 'shield', click: () => shellWindow.setSidebar('shield') },
          { label: 'Web-Panel', type: 'checkbox', checked: shellWindow.ui.sidebar === 'panel', click: () => shellWindow.setSidebar('panel') }
        ]
      },
      { label: 'Lesezeichenleiste', type: 'checkbox', checked: shellWindow.ui.bookmarkBar, click: () => shellWindow.setBookmarkBar(!shellWindow.ui.bookmarkBar) },
      { type: 'separator' },
      { label: 'Reader-Modus', accelerator: 'F9', click: () => app.runCommand('page.reader', { shell: shellWindow }) },
      { label: 'Ambient-Modus', accelerator: 'CmdOrCtrl+Alt+M', click: () => app.runCommand('ambient.open', { shell: shellWindow }) },
      { label: 'Quick Capture', accelerator: 'CmdOrCtrl+Shift+C', click: () => app.runCommand('capture.open', { shell: shellWindow }) },
      { label: 'Tab-Vorschau', accelerator: 'CmdOrCtrl+Alt+P', click: () => app.runCommand('tab.preview', { shell: shellWindow }) },
      { label: 'Seite als App …', accelerator: 'CmdOrCtrl+Alt+A', click: () => app.runCommand('page.app', { shell: shellWindow }) },
      { label: 'Screenshot', click: () => app.runCommand('page.screenshot', { shell: shellWindow }) },
      { label: 'Drucken…', click: () => app.runCommand('page.print', { shell: shellWindow }) },
      { type: 'separator' },
      { label: 'Einstellungen', accelerator: 'CmdOrCtrl+,', click: () => app.runCommand('settings.open', { shell: shellWindow }) },
      { label: 'Tastenkürzel', click: () => shellWindow.send('ui:command', { name: 'shortcuts' }) },
      { label: 'Browserdaten löschen…', click: () => shellWindow.send('ui:command', { name: 'clear-data' }) },
      { type: 'separator' },
      { label: 'Beenden', click: () => app.quit() }
    ]
    this.popup(shellWindow, items, position)
  }

  showNewTabMenu(shellWindow, position) {
    const app = this.app
    const items = [
      { label: 'Neuer Tab', click: () => app.runCommand('tab.new', { shell: shellWindow }) },
      { label: 'Neues Fenster', click: () => app.createWindow({}) },
      { label: 'Privates Fenster', click: () => app.createWindow({ isPrivate: true }) },
      { type: 'separator' },
      { label: 'Verlauf', click: () => app.runCommand('history.open', { shell: shellWindow }) },
      { label: 'Lesezeichen', click: () => app.runCommand('bookmarks.open', { shell: shellWindow }) },
      { type: 'separator' },
      { label: 'Geschlossenen Tab zurückholen', enabled: shellWindow.tabs.closed.length > 0, click: () => shellWindow.tabs.reopenClosed() }
    ]
    this.popup(shellWindow, items, position)
  }
}

module.exports = { Menus }
