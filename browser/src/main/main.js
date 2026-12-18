'use strict'

/**
 * Nova – Einstiegspunkt.
 *
 * Ein Fenster besteht aus einer Oberfläche (Chromium-WebContents) und den
 * eigentlichen Webinhalten als WebContentsViews. Hier werden Sessions,
 * Datenschutz, Fenster und Lebenszyklus verdrahtet.
 */

const path = require('node:path')
const { app, session, nativeTheme, shell: electronShell, Menu, BrowserWindow } = require('electron')
const { Store } = require('./lib/store')
const { Shield } = require('./shield')
const { Downloads } = require('./downloads')
const { ClipboardHistory } = require('./clipboard')
const { Eve } = require('./eve')
const { Apps } = require('./apps')
const { Permissions } = require('./permissions')
const { AuthRequests } = require('./auth')
const { AdultLock } = require('./adultlock')
const { performPanic } = require('./lib/panic')
const { Extensions } = require('./extensions')
const { Shell } = require('./shell')
const { Menus } = require('./menus')
const { Shortcuts } = require('./shortcuts')
const { runCommand } = require('./commands')
const { registerIpc } = require('./ipc')
const { DEFAULT_DATA, publicSettings } = require('./defaults')
const { normalizeInput, hostOf } = require('./lib/url')
const { sanitizeWorkspaces, createWorkspace, ensureScratchWorkspace, renameWorkspace, deleteWorkspace } = require('./lib/workspaces')
const { sanitizeSnapshots, createSnapshot, renameSnapshot, removeSnapshot, prepareSession, summarize } = require('./lib/snapshots')
const { linksFromArgv, protocolRegistration, buildDefaultBrowserStatus } = require('./lib/links')
const { appIdFromArgv } = require('./lib/applinks')

const PARTITION = 'persist:nova'

function cleanUserAgent(userAgent) {
  return String(userAgent || '')
    .replace(/\sElectron\/[^\s]+/gi, '')
    .replace(/\s(?:Nova|Lucavis Browser)\/[^\s]+/gi, '')
    .replace(/\snova-browser\/[^\s]+/gi, '')
    .trim()
}

class Nova {
  constructor() {
    this.electronApp = app
    this.version = app.getVersion()
    this.windows = []
    this.activeShell = null
    this.partition = PARTITION
    this.configuredSessions = new Set()
    this.store = new Store({
      file: path.join(app.getPath('userData'), 'nova.json'),
      defaults: DEFAULT_DATA
    })
    this.shield = new Shield({ store: this.store }).init()
    this.downloads = new Downloads({ app: this, store: this.store })
    this.clipboardHistory = new ClipboardHistory({ app: this })
    this.eve = new Eve({ app: this, store: this.store })
    this.apps = new Apps({ app: this, store: this.store })
    this.permissions = new Permissions({ app: this, store: this.store })
    this.auth = new AuthRequests(this)
    this.adultLock = new AdultLock({ store: this.store })
    this.extensions = new Extensions({ store: this.store })
    this.menus = new Menus(this)
    this.shortcuts = new Shortcuts(this)
    this.browserSession = null
    this.pendingLinks = linksFromArgv(process.argv)
    // Ein Startmenü-Eintrag startet Nova mit --nova-app=<id>.
    this.pendingApp = appIdFromArgv(process.argv)
    // Ein alter oder beschädigter Snapshot darf den Start nicht aufhalten.
    this.store.data.snapshots = sanitizeSnapshots(this.store.data.snapshots)
    this._autoSnapshotDone = new WeakSet()
    this.ensureWorkspaces()
  }

  /* ----------------------------------------------------------- Arbeitsbereiche */

  /** Arbeitsbereiche anlegen bzw. die alte Sitzung als ersten übernehmen. */
  ensureWorkspaces() {
    const data = this.store.data
    data.workspaces = sanitizeWorkspaces(data.workspaces)
    if (!data.workspaces.length) {
      const workspace = createWorkspace([], 'Standard')
      const saved = data.session
      if (saved && Array.isArray(saved.tabs) && saved.tabs.length) {
        workspace.session = {
          tabs: saved.tabs
            .filter((tab) => tab && typeof tab.url === 'string')
            .map((tab) => ({
              url: tab.url,
              title: tab.title || '',
              pinned: !!tab.pinned,
              groupId: tab.groupId || null,
              scrollX: tab.scrollX || 0,
              scrollY: tab.scrollY || 0
            })),
          groups: Array.isArray(saved.groups) ? saved.groups : [],
          activeIndex: Math.max(0, saved.tabs.findIndex((tab) => tab && tab.active)),
          splitIndex: Number.isInteger(saved.splitIndex) ? saved.splitIndex : null,
          splitRatio: Number.isFinite(saved.splitRatio) ? saved.splitRatio : null,
          activePane: saved.activePane === 'split' ? 'split' : 'main'
        }
      }
      data.workspaces.push(workspace)
      data.activeWorkspaceId = workspace.id
    }
    if (!this.findWorkspace(data.activeWorkspaceId)) data.activeWorkspaceId = data.workspaces[0].id
  }

  findWorkspace(id) {
    return this.store.data.workspaces.find((workspace) => workspace.id === id) || null
  }

  /** Für die Oberfläche: Name, Anzahl Tabs, aktiver Bereich. */
  workspaceList(shellWindow = null) {
    // Nur das Fenster, dem ein Arbeitsbereich gehört, markiert einen als aktiv.
    // Zusatz- und private Fenster zeigen keine fremde Auswahl.
    const activeId = shellWindow?.workspaceId || null
    return this.store.data.workspaces.map((workspace) => ({
      id: workspace.id,
      name: workspace.name,
      active: workspace.id === activeId,
      tabCount:
        shellWindow && workspace.id === shellWindow.workspaceId
          ? shellWindow.tabs.tabs.length
          : (workspace.session?.tabs?.length || 0)
    }))
  }

  saveWorkspace(id, session) {
    const workspace = this.findWorkspace(id)
    if (!workspace || !session) return false
    workspace.session = session
    workspace.updatedAt = Date.now()
    this.store.data.activeWorkspaceId = id
    return true
  }

  addWorkspace(name) {
    const workspace = createWorkspace(this.store.data.workspaces, name)
    if (!workspace) return null
    this.store.data.workspaces.push(workspace)
    this.store.save()
    return workspace
  }

  renameWorkspace(id, name) {
    const workspace = renameWorkspace(this.store.data.workspaces, id, name)
    if (!workspace) return false
    this.store.save()
    this.broadcastAll()
    return workspace
  }

  removeWorkspace(id, shellWindow = null) {
    const list = this.store.data.workspaces
    const index = list.findIndex((workspace) => workspace.id === id)
    if (index < 0 || list.length <= 1) return false
    const next = list[index + 1] || list[index - 1]
    const wasActive = shellWindow && shellWindow.workspaceId === id
    deleteWorkspace(list, id)
    if (wasActive) {
      shellWindow.workspaceId = next.id
      shellWindow.loadSession(next.session || { tabs: [{ url: 'about:newtab' }] })
    }
    if (!this.findWorkspace(this.store.data.activeWorkspaceId)) this.store.data.activeWorkspaceId = next.id
    this.store.save()
    this.broadcastAll()
    return true
  }

  publicSettings() {
    return publicSettings(this.store.data.settings)
  }

  /* ------------------------------------------------------- Eingefrorene Bereiche */

  snapshotSummaries() {
    return this.store.data.snapshots.map((snapshot) => summarize(snapshot))
  }

  findSnapshot(id) {
    return this.store.data.snapshots.find((snapshot) => snapshot.id === id) || null
  }

  /** Aktuellen Arbeitsbereich als Snapshot sichern (nur aus einem echten Fenster). */
  createSnapshotFromShell(shellWindow, options = {}) {
    if (!shellWindow || shellWindow.isApp || !shellWindow.tabs) return null
    const result = createSnapshot(this.store.data.snapshots, {
      name: options.name || '',
      session: shellWindow.tabs.workspaceSession(),
      window: shellWindow.windowBounds(),
      notes: this.store.data.notes,
      includeNotes: options.includeNotes === true,
      includeReader: options.includeReader !== false,
      source: options.source === 'auto' ? 'auto' : 'manual',
      replaceId: options.replaceId || null
    })
    if (!result) return null
    this.store.data.snapshots = result.list
    this.store.save()
    this.broadcastAll()
    return result.snapshot
  }

  renameSnapshot(id, name) {
    const snapshot = renameSnapshot(this.store.data.snapshots, id, name)
    if (!snapshot) return null
    this.store.save()
    this.broadcastAll()
    return snapshot
  }

  removeSnapshot(id) {
    const removed = removeSnapshot(this.store.data.snapshots, id)
    if (!removed) return false
    this.store.save()
    this.broadcastAll()
    return true
  }

  /**
   * Snapshot öffnen: ausgewählte Tabs in ein neues oder das aktuelle Fenster.
   * Die Sitzung wird schlafend vorbereitet, nur der aktive Tab lädt.
   */
  restoreSnapshot(shellWindow, payload = {}) {
    if (!shellWindow || shellWindow.isApp || shellWindow.isPrivate) {
      return { ok: false, error: 'Snapshots lassen sich nur in normalen Fenstern öffnen.' }
    }
    const snapshot = this.findSnapshot(payload.id)
    if (!snapshot) return { ok: false, error: 'Snapshot nicht gefunden.' }
    const session = prepareSession(snapshot, Array.isArray(payload.selected) ? payload.selected : null)
    if (!session) return { ok: false, error: 'Bitte mindestens einen Tab auswählen.' }
    const bounds = payload.restoreBounds === false ? null : snapshot.window
    if (payload.target === 'new') {
      const created = this.createWindow({
        session,
        workspaceId: false,
        windowBounds: bounds,
        splitRatio: session.splitRatio
      })
      if (!created) return { ok: false, error: 'Neues Fenster konnte nicht geöffnet werden.' }
      return { ok: true, target: 'new', windowId: created.id, tabCount: session.tabs.length }
    }
    shellWindow.loadSession(session)
    if (bounds) shellWindow.applyWindowBounds(bounds)
    this.broadcastAll()
    return { ok: true, target: 'current', windowId: shellWindow.id, tabCount: session.tabs.length }
  }

  /**
   * Optionaler Beenden-Snapshot. Es bleibt genau ein Auto-Eintrag: Ein neuer
   * Beenden-Stand ersetzt den alten, damit manuelle Snapshots nicht verdrängt
   * werden. Ohne die Einstellung passiert nichts.
   */
  captureQuitSnapshot(shellWindow) {
    if (!shellWindow || shellWindow.isPrivate || shellWindow.isApp || !shellWindow.workspaceId) return null
    if (this.store.data.settings.autoSnapshotOnQuit !== true) return null
    if (this._autoSnapshotDone.has(shellWindow)) return null
    const previous = this.store.data.snapshots.find((entry) => entry.source === 'auto')
    const snapshot = this.createSnapshotFromShell(shellWindow, {
      name: 'Beim Beenden',
      source: 'auto',
      replaceId: previous ? previous.id : null,
      includeNotes: false,
      includeReader: true
    })
    if (snapshot) this._autoSnapshotDone.add(shellWindow)
    return snapshot
  }

  /* ------------------------------------------------------------------ Start */

  async start() {
    const theme = this.store.data.settings.theme
    nativeTheme.themeSource = theme === 'light' ? 'light' : theme === 'system' ? 'system' : 'dark'

    this.browserSession = session.fromPartition(this.partition)
    this.configureSession(this.browserSession)
    await this.extensions.loadAll(this.browserSession)
    registerIpc(this)
    this.auth.attach()

    this.shield.onUpdate(() => this.broadcastAll())
    this.downloads.onChange(() => this.broadcastAll())
    this.downloads.onDownloadFinished = (record) => {
      this.toastAll(`${record.filename} ist fertig.`, 'ok')
    }
    this.clipboardHistory.start().catch(() => {})

    this.registerDefaultProtocols()
    this.createWindow({})
    this.installAppMenu()
    if (this.pendingApp) {
      const app = this.apps.find(this.pendingApp)
      this.pendingApp = ''
      if (app) this.apps.open(app.id)
    }
    this.apps.refreshJumpList()
    if (this.pendingLinks.length) {
      const links = this.pendingLinks
      this.pendingLinks = []
      this.openLinks(links)
    }
    return this
  }

  /* ----------------------------------------------------------- Standardbrowser */

  protocolRegistration() {
    return protocolRegistration({
      packaged: app.isPackaged,
      execPath: process.execPath,
      appPath: app.getAppPath(),
      portablePath: process.env.PORTABLE_EXECUTABLE_FILE || ''
    })
  }

  registerDefaultProtocols() {
    const registration = this.protocolRegistration()
    const results = {}
    for (const protocol of ['http', 'https']) {
      try {
        results[protocol] = app.setAsDefaultProtocolClient(protocol, registration.path, registration.args) === true
      } catch (err) {
        results[protocol] = false
        console.warn('[nova] Standardbrowser:', err.message)
      }
    }
    return results
  }

  defaultBrowserStatus(registration = null) {
    // Auch der reine Lesepfad braucht den konkreten Registrierungspfad.
    const target = registration || this.protocolRegistration()
    return buildDefaultBrowserStatus({
      registration: target,
      isDefaultProtocolClient: (protocol, path, args) => app.isDefaultProtocolClient(protocol, path, args),
      platform: process.platform,
      packaged: app.isPackaged,
      registered: registration ? !!(registration.http || registration.https) : null
    })
  }

  setDefaultBrowser() {
    const registration = this.registerDefaultProtocols()
    setTimeout(() => this.broadcastAll(), 300)
    return { ...this.defaultBrowserStatus(registration), registration }
  }

  /** Links aus Kommandozeile oder macOS open-url öffnen. */
  openLinks(urls) {
    const links = linksFromArgv(urls)
    if (!links.length) return false
    // Links aus anderen Programmen gehören in ein normales Fenster – nicht in
    // ein privates, das gerade den Fokus hat.
    // Nie in ein App-Fenster: Dort gäbe es keine Tabs, um den Link zu zeigen.
    const shellWindow = this.windows.find((entry) => !entry.isPrivate && !entry.isApp)
    if (!shellWindow) {
      // Nie in ein privates Fenster fallen: externe Links öffnen normal.
      this.createWindow({ urls: links })
      return true
    }
    links.forEach((url, index) => {
      const tab = shellWindow.tabs.create({ url, activate: false })
      if (index === 0) shellWindow.tabs.activate(tab.id, { pane: 'main' })
    })
    if (shellWindow.win && !shellWindow.win.isDestroyed()) {
      if (shellWindow.win.isMinimized()) shellWindow.win.restore()
      shellWindow.win.show()
      shellWindow.win.focus()
    }
    return true
  }

  /**
   * Kein Anwendungsmenü – die Tastenkürzel kommen aus shortcuts.js. Nur macOS
   * braucht ein Menü, sonst fehlen Cmd+Q, Cmd+C und das Fenster-Menü.
   */
  installAppMenu() {
    if (process.platform !== 'darwin') {
      Menu.setApplicationMenu(null)
      return
    }
    Menu.setApplicationMenu(
      Menu.buildFromTemplate([
        { role: 'appMenu' },
        { role: 'editMenu' },
        { role: 'windowMenu' }
      ])
    )
  }

  /** Startstand: letzter aktiver Arbeitsbereich (oder leerer Standard). */
  firstWindowSession() {
    if (!this.store.data.settings.restoreSession) {
      // »Sitzung nicht wiederherstellen« darf den gespeicherten Bereich nicht
      // mit einem leeren Tab überschreiben: frische Sitzung, alter Stand bleibt.
      const scratch = ensureScratchWorkspace(this.store.data.workspaces, 'Neu')
      // Bei 20 belegten Bereichen bleibt das Fenster ohne Arbeitsbereich:
      // lieber eine flüchtige Sitzung als den gespeicherten Stand überschreiben.
      if (!scratch) return { workspaceId: null, session: { tabs: [{ url: 'about:newtab' }], groups: [], activeIndex: 0 } }
      this.store.data.activeWorkspaceId = scratch.id
      return { workspaceId: scratch.id, session: { tabs: [{ url: 'about:newtab' }], groups: [], activeIndex: 0 } }
    }
    const workspace = this.findWorkspace(this.store.data.activeWorkspaceId)
    if (!workspace) return null
    const session = workspace.session
    if (!session || !Array.isArray(session.tabs) || !session.tabs.length) {
      return { workspaceId: workspace.id, session: { tabs: [{ url: 'about:newtab' }], groups: [], activeIndex: 0 } }
    }
    return { workspaceId: workspace.id, session: { ...session, tabs: session.tabs.slice(0, 40) } }
  }

  configureSession(browserSession) {
    if (!browserSession || this.configuredSessions.has(browserSession)) return
    this.configuredSessions.add(browserSession)

    this.shield.attach(browserSession, { getSiteHost: (id) => this.getSiteHostForWebContentsId(id) })
    this.downloads.attach(browserSession)
    this.permissions.attach(browserSession)

    browserSession.webRequest.onBeforeSendHeaders({ urls: ['<all_urls>'] }, (details, callback) => {
      if (this.store.data.settings.shields && this.store.data.settings.sendDnt !== false) {
        details.requestHeaders.DNT = '1'
        details.requestHeaders['Sec-GPC'] = '1'
      }
      callback({ requestHeaders: details.requestHeaders })
    })

    try {
      browserSession.setSpellCheckerLanguages(['de', 'en-US'])
    } catch {
      /* Rechtschreibprüfung ist optional */
    }
  }

  /* ---------------------------------------------------------------- Fenster */

  createWindow({
    isPrivate = false,
    urls = null,
    tabs = null,
    groups = null,
    session: initialSession = null,
    splitRatio = null,
    appId = null,
    windowBounds = null,
    workspaceId = undefined
  } = {}) {
    const appEntry = appId ? this.apps.find(appId) : null
    if (appId && !appEntry) return null
    const isApp = !!appEntry
    if (isApp) isPrivate = false
    const partition = isPrivate ? `nova-private-${Date.now().toString(36)}` : this.partition
    let browserSession = this.browserSession
    if (isPrivate) {
      browserSession = session.fromPartition(partition, { cache: false })
      this.configureSession(browserSession)
    }
    const initialTabs = isApp
      ? [{ url: appEntry.url }]
      : Array.isArray(urls) && urls.length
        ? urls.map((url) => ({ url }))
        : Array.isArray(tabs) && tabs.length
          ? tabs
          : [{ url: 'about:newtab' }]

    // Nur das erste Fenster hütet den Arbeitsbereich; Zusatzfenster und
    // Linkfenster würden dessen gespeicherten Stand sonst überschreiben.
    const primary = !isApp && !isPrivate && !urls && !tabs && !initialSession && this.windows.length === 0
    const restored = primary ? initialSession || this.firstWindowSession() : null
    const targetWorkspaceId =
      workspaceId !== undefined
        ? workspaceId
        : isApp
          ? false
          : primary
            ? restored
              ? restored.workspaceId ?? null
              : null
            : false
    const shellWindow = new Shell(this, {
      isPrivate,
      isApp,
      appId: appEntry ? appEntry.id : null,
      appName: appEntry ? appEntry.name : '',
      partition,
      browserSession,
      tabs: initialTabs,
      groups: Array.isArray(groups) ? groups : [],
      session: restored ? restored.session : initialSession,
      workspaceId: targetWorkspaceId,
      splitRatio,
      windowBounds,
      restoreSidebar: primary
    })
    this.windows.push(shellWindow)
    this.activeShell = shellWindow
    return shellWindow
  }

  onShellClosed(shellWindow) {
    this.windows = this.windows.filter((entry) => entry !== shellWindow)
    if (this.activeShell === shellWindow) this.activeShell = this.windows[this.windows.length - 1] || null
    if (!this.windows.length && process.platform !== 'darwin') app.quit()
  }

  setActiveShell(shellWindow) {
    this.activeShell = shellWindow
  }

  shellForWebContents(webContents) {
    if (!webContents) return null
    const id = webContents.id
    for (const shellWindow of this.windows) {
      if (!shellWindow.win || shellWindow.win.isDestroyed()) continue
      if (shellWindow.win.webContents.id === id) return shellWindow
      if (shellWindow.hostForWebContentsId(id)) return shellWindow
    }
    return null
  }

  getSiteHostForWebContentsId(id) {
    for (const shellWindow of this.windows) {
      const host = shellWindow.hostForWebContentsId(id)
      if (host) return host
    }
    return ''
  }

  /* ---------------------------------------------------------------- Aktionen */

  runCommand(name, ctx = {}) {
    return runCommand(this, name, ctx)
  }

  /**
   * Panik: alle Tabs und Fenster schließen, Startseite zeigen. Keine
   * Rückfrage, keine Meldung, kein Protokoll und keine Zählung.
   */
  panic() {
    return performPanic(this, { allWindows: BrowserWindow.getAllWindows() })
  }

  openExternal(url) {
    if (!url) return
    electronShell.openExternal(url).catch((err) => console.warn('[openExternal]', err.message))
  }

  searchUrl(text) {
    const target = normalizeInput(text, this.store.data.settings.searchEngine, this.store.data.settings.customEngine)
    return target ? target.url : ''
  }

  toggleBookmarkForActive(shellWindow) {
    const tab = shellWindow?.tabs?.active
    if (!tab || tab.internal) {
      shellWindow?.send('toast', { text: 'Diese Seite lässt sich nicht speichern.', tone: 'warn' })
      return
    }
    const list = this.store.data.bookmarks
    const index = list.findIndex((bookmark) => bookmark.url === tab.url)
    if (index >= 0) {
      list.splice(index, 1)
      shellWindow.send('toast', { text: 'Lesezeichen entfernt.', tone: 'info' })
    } else {
      list.push({
        id: `bm-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`,
        url: tab.url,
        title: tab.title || hostOf(tab.url),
        bar: shellWindow.ui.bookmarkBar,
        folder: '',
        addedAt: Date.now()
      })
      shellWindow.send('toast', { text: 'Lesezeichen gesetzt.', tone: 'ok' })
    }
    this.store.save()
    this.broadcastAll()
  }

  broadcastAll() {
    for (const shellWindow of this.windows) shellWindow.scheduleBroadcast()
  }

  toastAll(text, tone = 'info') {
    for (const shellWindow of this.windows) shellWindow.send('toast', { text, tone })
  }

  /* ----------------------------------------------------------------- Ende */

  quit() {
    for (const shellWindow of this.windows) {
      try {
        this.captureQuitSnapshot(shellWindow)
        shellWindow.saveSession()
      } catch {
        /* egal */
      }
    }
    this.store.flush()
    app.quit()
  }
}

/* -------------------------------------------------------------------------- */

app.setName('Lucavis Browser')
app.setAppUserModelId('de.nova.browser')
app.userAgentFallback = cleanUserAgent(app.userAgentFallback)

const gotLock = app.requestSingleInstanceLock()
let nova = null

if (!gotLock) {
  app.quit()
} else {
  const earlyLinks = []

  app.on('second-instance', (event, argv) => {
    // Eine App-Verknüpfung schickt --nova-app=<id> an die laufende Instanz.
    const requestedApp = appIdFromArgv(argv)
    if (nova && requestedApp && nova.apps.find(requestedApp)) {
      nova.apps.open(requestedApp)
      return
    }
    const shellWindow =
      nova && (nova.windows.find((entry) => !entry.isApp) || nova.activeShell || nova.windows[0])
    if (shellWindow && shellWindow.win && !shellWindow.win.isDestroyed()) {
      if (shellWindow.win.isMinimized()) shellWindow.win.restore()
      shellWindow.win.show()
      shellWindow.win.focus()
    }
    const links = linksFromArgv(argv)
    if (!links.length) return
    if (nova) nova.openLinks(links)
    else earlyLinks.push(...links)
  })

  app.on('open-url', (event, url) => {
    event.preventDefault()
    if (!url) return
    if (nova) nova.openLinks([url])
    else earlyLinks.push(url)
  })

  app.on('web-contents-created', (event, contents) => {
    contents.on('will-attach-webview', (attachEvent) => attachEvent.preventDefault())
  })

  app.whenReady().then(async () => {
    nova = new Nova()
    if (earlyLinks.length) nova.pendingLinks.push(...earlyLinks)
    await nova.start()
  })

  app.on('activate', () => {
    if (nova && !nova.windows.length) nova.createWindow({})
  })

  app.on('before-quit', () => {
    if (!nova) return
    for (const shellWindow of nova.windows) {
      try {
        nova.captureQuitSnapshot(shellWindow)
        shellWindow.saveSession()
      } catch {
        /* egal */
      }
    }
    nova.store.flush()
  })

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit()
  })

  process.on('uncaughtException', (err) => {
    console.error('[nova] Unerwarteter Fehler:', err)
  })
  process.on('unhandledRejection', (err) => {
    console.error('[nova] Unbehandelte Zusage:', err)
  })
}

module.exports = { Nova }
