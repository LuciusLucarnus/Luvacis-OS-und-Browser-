'use strict'

/**
 * Ein Browserfenster.
 *
 * Die Oberfläche (Tabs, Adresszeile, Seitenleiste) ist eine normale Seite im
 * Fenster; die eigentlichen Webinhalte liegen als Views darüber. Die
 * Oberfläche meldet, welche Flächen sie freihält – dort werden die Views
 * platziert. Dadurch funktionieren Splitscreen, Seitenleiste und Reader, ohne
 * dass die Seite die Oberfläche überdeckt.
 */

const path = require('node:path')
const { BrowserWindow, WebContentsView, screen } = require('electron')
const { TabManager, NEWTAB_URL } = require('./tabs')
const { hostOf } = require('./lib/url')
const { publicSettings } = require('./defaults')

const CHROME_PRELOAD = path.join(__dirname, '..', 'preload', 'chrome.js')
const RENDERER_FILE = path.join(__dirname, '..', 'renderer', 'index.html')
const PANEL_PRELOAD = path.join(__dirname, '..', 'preload', 'page.js')

let shellSeq = 0

function roundRect(rect) {
  return {
    x: Math.max(0, Math.round(rect.x || 0)),
    y: Math.max(0, Math.round(rect.y || 0)),
    width: Math.max(1, Math.round(rect.width || 1)),
    height: Math.max(1, Math.round(rect.height || 1))
  }
}

class Shell {
  constructor(app, options = {}) {
    this.app = app
    this.id = ++shellSeq
    this.isPrivate = !!options.isPrivate
    // Nur das Hauptfenster schreibt die zuletzt gewählte Leiste in die
    // Einstellungen; Zusatzfenster behalten ihren EVE-Zustand für sich.
    this.isPrimarySidebar = options.restoreSidebar !== false
    // Seiten-App: eigenes Fenster ohne Browserleiste, nur die eine Seite.
    this.isApp = !!options.isApp
    this.appId = this.isApp ? String(options.appId || '') : null
    this.appName = this.isApp ? String(options.appName || '') : ''
    this.partition = options.partition || app.partition
    // Nur beim Wiederherstellen eines Snapshots: gewünschte Fenstermaße.
    this.initialWindowBounds = options.windowBounds || null
    // Wichtig für „Browserdaten löschen“: private Fenster haben eine eigene Session.
    this.browserSession = options.browserSession || app.browserSession
    this.closed = false
    this.overlay = false
    this.ambient = false
    this.ambientFallbackUsed = false
    this.ambientRestoreBounds = null
    this._ambientFallbackTimer = null
    this.chromeHidden = false
    this.workspaceId =
      this.isPrivate || this.isApp || options.workspaceId === false || options.workspaceId === null
        ? null
        : options.workspaceId || app.store.data.activeWorkspaceId || null
    this.splitRatio = Math.min(0.75, Math.max(0.25, Number(options.splitRatio) || 0.5))
    this._workspaceTimer = null
    this.views = new Set()
    this.panelView = null
    this.panelUrl = options.panelUrl || app.store.data.settings.panelUrl || ''
    this.panelLoading = false
    this.panelTitle = ''
    this._broadcastQueued = false
    this.rects = {
      main: { x: 0, y: 96, width: 1000, height: 700 },
      split: null,
      panel: null
    }
    const savedSidebar = app.store.data.settings.sidebar || 'tabs'
    // EVE gehört dem Fenster, in dem es geöffnet wurde. Ein neues Fenster
    // erbt es nicht; das erste Fenster stellt den letzten Stand wieder her.
    const initialSidebar = options.restoreSidebar === false && savedSidebar === 'eve' ? 'tabs' : savedSidebar
    this.ui = {
      sidebar: this.isPrivate || this.isApp ? null : initialSidebar,
      bookmarkBar: app.store.data.settings.bookmarkBar !== false,
      findOpen: false,
      findQuery: '',
      findMatches: 0,
      findActive: 0
    }
    this.createWindow(options)
    this.tabs = new TabManager(this)
    this.loadSession(
      options.session || {
        tabs: options.tabs || [{ url: NEWTAB_URL }],
        groups: options.groups || [],
        splitIndex: options.splitIndex ?? null,
        activePane: options.activePane || 'main'
      }
    )
    this.wireWindow()
  }

  get win() {
    return this._win
  }

  get settings() {
    return this.app.store.data.settings
  }

  /* ----------------------------------------------------------------- Fenster */

  createWindow(options = {}) {
    if (this.isApp) {
      this.createAppWindow(options)
      return
    }
    const bounds = this.app.store.data.window || {}
    const wanted = this.initialWindowBounds || {}
    const isMac = process.platform === 'darwin'
    const windowOptions = {
      width: options.width || wanted.width || bounds.width || 1280,
      height: options.height || wanted.height || bounds.height || 840,
      minWidth: 700,
      minHeight: 460,
      show: false,
      frame: isMac,
      titleBarStyle: isMac ? 'hiddenInset' : 'default',
      trafficLightPosition: isMac ? { x: 16, y: 16 } : undefined,
      backgroundColor: '#0b0d12',
      autoHideMenuBar: true,
      title: this.isPrivate ? 'Lucavis Browser – Privat' : 'Lucavis Browser',
      webPreferences: {
        preload: CHROME_PRELOAD,
        contextIsolation: true,
        sandbox: true,
        nodeIntegration: false,
        spellcheck: false,
        backgroundThrottling: false,
        webviewTag: false
      }
    }
    if (!isMac) windowOptions.frame = false
    const wantedX = typeof wanted.x === 'number' ? wanted.x : bounds.x
    const wantedY = typeof wanted.y === 'number' ? wanted.y : bounds.y
    if (typeof wantedX === 'number' && typeof wantedY === 'number') {
      windowOptions.x = wantedX
      windowOptions.y = wantedY
    }

    this._win = new BrowserWindow(windowOptions)
    this._win.loadFile(RENDERER_FILE)
    this._win.once('ready-to-show', () => {
      this._win.show()
      if (wanted.maximized || (!this.initialWindowBounds && bounds.maximized)) this._win.maximize()
    })

    this._win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
    this._win.webContents.on('will-navigate', (event) => event.preventDefault())
    this._win.webContents.setVisualZoomLevelLimits(1, 1).catch(() => {})
    this._win.webContents.on('before-input-event', (event, input) => {
      this.app.shortcuts.handleEvent(this, event, input)
    })
  }

  /**
   * Fenster einer Seiten-App: kein Nova-Rahmen, keine Tabs – nur die Seite.
   * Die Fensterknöpfe und der Titel kommen vom Betriebssystem.
   */
  createAppWindow(options = {}) {
    this._win = new BrowserWindow({
      width: options.width || 1120,
      height: options.height || 820,
      minWidth: 420,
      minHeight: 320,
      show: false,
      frame: true,
      autoHideMenuBar: true,
      title: this.appName || 'Lucavis Browser App',
      icon: options.icon || undefined,
      backgroundColor: '#ffffff',
      webPreferences: {
        partition: this.partition,
        contextIsolation: true,
        sandbox: true,
        nodeIntegration: false,
        spellcheck: false,
        backgroundThrottling: false
      }
    })
    const blank = `data:text/html;charset=utf-8,${encodeURIComponent(
      '<!doctype html><meta charset="utf-8"><title>Lucavis Browser App</title><body style="margin:0;background:#fff"></body>'
    )}`
    this._win.loadURL(blank)
    // Der Name der App bleibt im Fenster – nicht „Nova App“ der leeren Seite.
    this._win.on('page-title-updated', (event) => event.preventDefault())
    this._win.once('ready-to-show', () => this._win.show())
    this._win.webContents.setWindowOpenHandler((details) => {
      this.tabs.create({ url: details.url })
      return { action: 'deny' }
    })
    this._win.webContents.on('will-navigate', (event) => event.preventDefault())
    this._win.webContents.on('before-input-event', (event, input) => {
      this.app.shortcuts.handleEvent(this, event, input)
    })
  }

  wireWindow() {
    const win = this._win
    const update = () => {
      this.syncViews()
      this.scheduleBroadcast()
    }
    win.on('resize', update)
    win.on('maximize', update)
    win.on('unmaximize', update)
    win.on('enter-full-screen', update)
    win.on('leave-full-screen', update)
    win.on('focus', () => this.app.setActiveShell(this))
    win.on('blur', () => {})

    win.on('close', (event) => {
      // Der Reader lebt in der Seite. Vor dem Schließen einmal seinen echten
      // Scrollstand holen, damit auch „scrollen und sofort beenden“ die
      // letzte Leseposition behält. Der zweite close-Aufruf kommt danach durch.
      if (this._closeReady) {
        this._closeReady = false
        try {
          this.saveSession()
        } catch {
          /* egal */
        }
        return
      }
      if (this._closePending) {
        event.preventDefault()
        return
      }
      this._closePending = true
      event.preventDefault()
      this.flushReaderScroll().finally(() => {
        try {
          // Der letzte Stand für den optionalen Beenden-Snapshot entsteht,
          // solange Tabs und Webansichten noch leben.
          this.app.captureQuitSnapshot?.(this)
        } catch {
          /* egal */
        }
        try {
          this.saveSession()
        } catch {
          /* egal */
        }
        this._closeReady = true
        if (this._win && !this._win.isDestroyed()) this._win.close()
      })
    })

    win.on('closed', () => {
      this.closed = true
      this.app.auth?.cancelFor(this)
      this.tabs?.stopSuspender()
      for (const view of this.views) {
        try {
          if (!view.webContents.isDestroyed()) view.webContents.close()
        } catch {
          /* egal */
        }
      }
      this.views.clear()
      this.app.onShellClosed(this)
    })
  }

  /** Session (Start, Workspace-Wechsel) in die laufende Oberfläche laden. */
  loadSession(session = {}) {
    this.tabs.loadSession(session)
    this.syncViews()
  }

  /** Maße und Position für einen Snapshot – ohne Vollbild-Zustand. */
  windowBounds() {
    if (!this._win || this._win.isDestroyed()) return null
    const bounds = this._win.getNormalBounds ? this._win.getNormalBounds() : this._win.getBounds()
    return {
      x: bounds.x,
      y: bounds.y,
      width: bounds.width,
      height: bounds.height,
      maximized: this._win.isMaximized()
    }
  }

  /** Fenstermaße aus einem Snapshot übernehmen. */
  applyWindowBounds(bounds) {
    if (!bounds || !this._win || this._win.isDestroyed()) return false
    try {
      if (bounds.maximized) {
        this._win.maximize()
        return true
      }
      if (this._win.isMaximized()) this._win.unmaximize()
      const next = {
        width: Math.max(300, Number(bounds.width) || 1280),
        height: Math.max(200, Number(bounds.height) || 840)
      }
      if (typeof bounds.x === 'number' && typeof bounds.y === 'number') {
        next.x = bounds.x
        next.y = bounds.y
      }
      this._win.setBounds(next)
      return true
    } catch {
      return false
    }
  }

  saveSession() {
    if (this.isPrivate || !this.workspaceId) return
    const session = this.tabs.workspaceSession()
    this.app.saveWorkspace(this.workspaceId, session)
    const data = this.app.store.data
    // Alte Sitzung weiter schreiben: ein Downgrade oder ein kaputter
    // Workspace-Eintrag verliert so nicht die zuletzt offenen Tabs.
    data.session = {
      tabs: session.tabs.map((tab, index) => ({ ...tab, active: index === session.activeIndex })),
      groups: session.groups,
      splitIndex: session.splitIndex,
      splitRatio: session.splitRatio,
      activePane: session.activePane,
      savedAt: Date.now()
    }
    if (!this._win.isMinimized() && !this._win.isFullScreen()) {
      const bounds = this._win.getNormalBounds ? this._win.getNormalBounds() : this._win.getBounds()
      data.window = { ...data.window, width: bounds.width, height: bounds.height, x: bounds.x, y: bounds.y, maximized: this._win.isMaximized() }
    }
    if (this.workspaceId) data.activeWorkspaceId = this.workspaceId
    this.app.store.save()
  }

  /** Den echten Reader-Scrollstand vor dem Schließen aus den Seiten holen. */
  async flushReaderScroll() {
    if (!this.tabs) return
    const readers = this.tabs.tabs.filter((tab) => tab.readerOpen && tab.view && !tab.view.webContents.isDestroyed())
    // Die DOM-Abfrage gehört zum Tab-Manager – hier nur der Lebenszyklus.
    await Promise.all(readers.map((tab) => this.tabs.captureReaderScroll(tab)))
  }

  /** Letzten bekannten Stand kurz nach jeder Änderung sichern (Absturzschutz). */
  scheduleWorkspaceSave() {
    if (this.isPrivate || this._workspaceTimer) return
    this._workspaceTimer = setTimeout(() => {
      this._workspaceTimer = null
      try {
        this.saveSession()
      } catch {
        /* egal – der nächste Wechsel schreibt wieder */
      }
    }, 400)
    if (typeof this._workspaceTimer.unref === 'function') this._workspaceTimer.unref()
  }

  switchWorkspace(id) {
    // Zusatzfenster hüten keinen Arbeitsbereich und dürfen ihn nicht übernehmen.
    if (!this.workspaceId || !id || id === this.workspaceId || this.isPrivate) return false
    const workspace = this.app.findWorkspace(id)
    if (!workspace) return false
    this.saveSession()
    this.workspaceId = workspace.id
    this.app.store.data.activeWorkspaceId = workspace.id
    this.loadSession(workspace.session || { tabs: [{ url: NEWTAB_URL }] })
    this.app.store.save()
    return true
  }

  setSplitRatio(ratio) {
    this.splitRatio = Math.min(0.75, Math.max(0.25, Number(ratio) || 0.5))
    this.scheduleWorkspaceSave()
    return this.splitRatio
  }

  /* ------------------------------------------------------------------- Views */

  attachView(view) {
    this.views.add(view)
    this._win.contentView.addChildView(view)
    view.setVisible(false)
  }

  detachView(view) {
    this.views.delete(view)
    try {
      this._win.contentView.removeChildView(view)
    } catch {
      /* war nicht angehängt */
    }
  }

  setLayout(rects) {
    if (!rects) return
    if (rects.main) this.rects.main = rects.main
    this.rects.split = rects.split || null
    this.rects.panel = rects.panel || null
    this.syncViews()
  }

  setOverlay(open) {
    const next = !!open
    if (this.overlay === next) return
    this.overlay = next
    this.syncViews()
    // Nach einem Overlay gehört die Tastatur wieder der Seite – sonst tippt
    // man nach Esc in die Oberfläche statt in das fokussierte Feld.
    if (!next) this.restorePageFocus()
  }

  restorePageFocus() {
    if (!this._win || this._win.isDestroyed() || !this._win.isFocused()) return false
    const active = this.tabs ? (this.tabs.focusedTab ? this.tabs.focusedTab() : this.tabs.active) : null
    if (!active || active.suspended || active.internal) return false
    const wc = active.view && active.view.webContents
    if (!wc || wc.isDestroyed() || wc.isFocused()) return false
    wc.focus()
    return true
  }

  setChromeHidden(hidden) {
    const next = !!hidden
    if (this.chromeHidden === next) return
    this.chromeHidden = next
    this.send('chrome:hidden', next)
    this.scheduleBroadcast()
  }

  /** Ambient liegt im Oberflächen-Renderer; native Seiten dürfen es nicht verdecken. */
  setAmbientMode(open) {
    const next = !!open
    if (this.ambient === next) return
    this.ambient = next
    if (this._win && !this._win.isDestroyed()) {
      if (next) {
        this.ambientRestoreBounds = this._win.getBounds()
        this.ambientFallbackUsed = false
        this._win.setFullScreen(true)
        // Manche Linux-Fenster ohne echten WM melden Fullscreen, ändern aber
        // die Größe nicht. Dann füllt der Fallback wenigstens den Bildschirm.
        clearTimeout(this._ambientFallbackTimer)
        this._ambientFallbackTimer = setTimeout(() => {
          this._ambientFallbackTimer = null
          if (!this.ambient || !this._win || this._win.isDestroyed()) return
          const display = screen.getDisplayMatching(this._win.getBounds())
          const [width, height] = this._win.getContentSize()
          if (width < display.bounds.width || height < display.bounds.height) {
            this.ambientFallbackUsed = true
            this._win.setBounds(display.bounds)
          }
        }, 250)
      } else {
        clearTimeout(this._ambientFallbackTimer)
        this._ambientFallbackTimer = null
        if (this._win.isFullScreen()) this._win.setFullScreen(false)
        if (this.ambientFallbackUsed && this.ambientRestoreBounds) {
          this._win.setBounds(this.ambientRestoreBounds)
          this.ambientFallbackUsed = false
        }
      }
    }
    this.syncViews()
    if (!next) this.restorePageFocus()
  }

  syncViews() {
    if (!this._win || this._win.isDestroyed()) return
    if (this.ambient) {
      for (const view of this.views) view.setVisible(false)
      if (this.panelView) this.panelView.setVisible(false)
      const chrome = this._win.webContents
      if (this._win.isFocused() && !chrome.isDestroyed() && !chrome.isFocused()) chrome.focus()
      return
    }
    if (this.isApp) {
      // Die App-Seite füllt das ganze Fenster; es gibt keine Leisten daneben.
      const [width, height] = this._win.getContentSize()
      const rect = roundRect({ x: 0, y: 0, width, height })
      const active = this.tabs ? this.tabs.active : null
      for (const view of this.views) view.setVisible(false)
      if (active && active.view && !active.suspended && !active.internal) {
        active.view.setBounds(rect)
        if (!active.view.getVisible()) active.view.setVisible(true)
      }
      return
    }
    const visible = new Map()
    const active = this.tabs ? this.tabs.active : null
    const [windowWidth, windowHeight] = this._win.getContentSize()
    const clamp = (rect) => {
      if (!rect) return null
      const x = Math.max(0, Math.min(rect.x || 0, windowWidth - 1))
      const y = Math.max(0, Math.min(rect.y || 0, windowHeight - 1))
      return {
        x,
        y,
        width: Math.max(1, Math.min(rect.width || 1, windowWidth - x)),
        height: Math.max(1, Math.min(rect.height || 1, windowHeight - y))
      }
    }
    const mainRect = clamp(this.rects.main)
    const splitRect = clamp(this.rects.split)
    const panelRect = clamp(this.rects.panel)

    if (!this.overlay) {
      if (active && active.view && !active.internal && !active.suspended) visible.set(active.view, mainRect)

      const split = this.tabs && this.tabs.splitId ? this.tabs.find(this.tabs.splitId) : null
      if (split && split.view && splitRect && split.id !== (active ? active.id : null)) {
        visible.set(split.view, splitRect)
      }

      if (this.panelView && this.ui.sidebar === 'panel' && panelRect && this.panelUrl) {
        visible.set(this.panelView, panelRect)
      }
    }

    // Reihenfolge: Panel unten, Split darüber, aktiver Tab ganz oben.
    const order = []
    if (this.panelView) order.push(this.panelView)
    if (this.tabs && this.tabs.splitId) {
      const split = this.tabs.find(this.tabs.splitId)
      if (split && split.view) order.push(split.view)
    }
    if (active && active.view) order.push(active.view)

    for (const [view, rect] of visible) {
      if (!roundRect(rect).width || !roundRect(rect).height) {
        view.setVisible(false)
        continue
      }
      view.setBounds(roundRect(rect))
      if (!view.getVisible()) view.setVisible(true)
    }
    for (const view of this.views) {
      if (!visible.has(view) && view.getVisible()) view.setVisible(false)
    }
    for (const view of order) {
      if (visible.has(view)) {
        try {
          this._win.contentView.addChildView(view)
        } catch {
          /* egal */
        }
      }
    }

    // Interne Seiten (Neuer Tab, Fehler) und Overlays haben keine eigene
    // Ansicht. Dann braucht die Oberfläche den Tastaturfokus – sonst bleiben
    // Kürzel wie Strg+W und die Adresszeile nach Strg+T stumm.
    const activeHasView = !!(active && active.view && visible.has(active.view))
    if (!activeHasView && this._win.isFocused()) {
      const chrome = this._win.webContents
      if (!chrome.isDestroyed() && !chrome.isFocused()) chrome.focus()
    }
  }

  hostForWebContentsId(id) {
    if (!this.tabs) return ''
    for (const tab of this.tabs.tabs) {
      if (tab.view && tab.view.webContents.id === id) {
        // view-source: ist keine normale URL; für die Zuordnung zählt die
        // dahinterliegende Adresse. Sonst findet die Sperrseite ihr Fenster nicht.
        return hostOf(String(tab.url).replace(/^view-source:/i, '')) || hostOf(tab.url)
      }
    }
    if (this.panelView && this.panelView.webContents.id === id) return hostOf(this.panelUrl)
    return ''
  }

  /* -------------------------------------------------------------- Seitenleiste */

  closePanel() {
    if (!this.panelView) return
    this.detachView(this.panelView)
    try {
      this.panelView.webContents.close()
    } catch {
      /* egal */
    }
    this.panelView = null
  }

  clearPanelUrl() {
    this.closePanel()
    this.panelUrl = ''
    if (!this.isPrivate) {
      this.settings.panelUrl = ''
      this.app.store.save()
    }
    this.syncViews()
    this.scheduleBroadcast()
  }

  /** Eine gesperrte Panel-Adresse wird als ruhige Sperrseite im Tab geöffnet. */
  blockPanelUrl(url) {
    this.clearPanelUrl()
    this.tabs.create({ url, activate: true })
    return { ok: true, blocked: true }
  }

  setPanelUrl(url) {
    const next = url || ''
    if (next && this.app.adultLock && this.app.adultLock.isBlocked(next)) {
      return this.blockPanelUrl(next)
    }
    this.panelUrl = next
    // Private Fenster hinterlassen keine Spuren im Normalprofil.
    if (!this.isPrivate) {
      this.settings.panelUrl = this.panelUrl
      this.app.store.save()
    }
    if (!next) {
      this.closePanel()
      this.syncViews()
      this.scheduleBroadcast()
      return { ok: true }
    }
    this.ensurePanel()
    this.syncViews()
    this.scheduleBroadcast()
    return { ok: true }
  }

  ensurePanel() {
    if (!this.panelUrl) return null
    if (this.app.adultLock && this.app.adultLock.isBlocked(this.panelUrl)) {
      this.clearPanelUrl()
      return null
    }
    if (this.panelView) {
      const current = this.panelView.webContents.getURL()
      if (current !== this.panelUrl) {
        this.panelView.webContents.loadURL(this.panelUrl).catch(() => {})
      }
      return this.panelView
    }
    const view = new WebContentsView({
      webPreferences: {
        partition: this.partition,
        preload: PANEL_PRELOAD,
        sandbox: true,
        contextIsolation: true,
        nodeIntegration: false,
        plugins: true,
        spellcheck: false
      }
    })
    view.setBackgroundColor('#10131a')
    view.webContents.setWindowOpenHandler((details) => {
      this.tabs.create({ url: details.url })
      return { action: 'deny' }
    })
    const blockNavigation = (event, url) => {
      if (!this.app.adultLock || !this.app.adultLock.isBlocked(url)) return
      event.preventDefault()
      this.blockPanelUrl(url)
    }
    view.webContents.on('will-navigate', blockNavigation)
    view.webContents.on('will-redirect', (event, url) => blockNavigation(event, url))
    view.webContents.on('will-frame-navigate', (event, details) => {
      // Auch ein eingebetteter Rahmen darf das Panel nicht auf eine gesperrte
      // Domain ziehen. Die sichtbare Sperrseite ersetzt dann das Panel.
      if (!details || details.isMainFrame) return
      if (!this.app.adultLock || !this.app.adultLock.isBlocked(details.url)) return
      event.preventDefault()
      this.blockPanelUrl(details.url)
    })
    view.webContents.on('did-start-navigation', (event, url, isInPlace, isMainFrame) => {
      // Fallback, falls Chromium den Rahmenwechsel nicht vorab meldet.
      if (isMainFrame) return
      if (!this.app.adultLock || !this.app.adultLock.isBlocked(url)) return
      this.blockPanelUrl(url)
    })
    view.webContents.on('before-input-event', (event, input) => {
      this.app.shortcuts.handleEvent(this, event, input)
    })
    view.webContents.on('page-title-updated', (event, title) => {
      this.panelTitle = title
      this.scheduleBroadcast()
    })
    view.webContents.on('did-start-loading', () => {
      this.panelLoading = true
      this.scheduleBroadcast()
    })
    view.webContents.on('did-stop-loading', () => {
      this.panelLoading = false
      this.scheduleBroadcast()
    })
    this.panelView = view
    this.attachView(view)
    view.webContents.loadURL(this.panelUrl).catch(() => {})
    return view
  }

  reloadPanel() {
    if (this.panelUrl && this.app.adultLock && this.app.adultLock.isBlocked(this.panelUrl)) {
      this.blockPanelUrl(this.panelUrl)
      return
    }
    if (this.panelView) this.panelView.webContents.reload()
  }

  openPanelInTab() {
    if (this.panelUrl) this.tabs.create({ url: this.panelUrl })
  }

  /* ------------------------------------------------------------------ Zustand */

  setSidebar(kind) {
    this.ui.sidebar = kind || null
    if (!this.isPrivate && this.isPrimarySidebar) {
      this.settings.sidebar = this.ui.sidebar
      this.app.store.save()
    }
    if (this.ui.sidebar === 'panel' && this.panelUrl) {
      this.setPanelUrl(this.panelUrl)
      this.ensurePanel()
    }
    this.syncViews()
    this.scheduleBroadcast()
  }

  setBookmarkBar(open) {
    this.ui.bookmarkBar = !!open
    if (!this.isPrivate) {
      this.settings.bookmarkBar = this.ui.bookmarkBar
      this.app.store.save()
    }
    this.scheduleBroadcast()
  }

  onFoundInPage(result) {
    this.ui.findOpen = true
    this.ui.findMatches = result.matches || 0
    this.ui.findActive = result.activeMatchOrdinal || 0
    this.send('find:result', {
      matches: result.matches || 0,
      active: result.activeMatchOrdinal || 0,
      final: !!result.finalUpdate
    })
  }

  snapshot() {
    const active = this.tabs ? this.tabs.active : null
    const siteHost = active ? hostOf(active.url) : ''
    return {
      windowId: this.id,
      isPrivate: this.isPrivate,
      platform: process.platform,
      maximized: this._win ? this._win.isMaximized() : false,
      fullscreen: this._win ? this._win.isFullScreen() : false,
      chromeHidden: this.chromeHidden,
      activeTabId: this.tabs ? this.tabs.activeId : null,
      splitTabId: this.tabs ? this.tabs.splitId : null,
      activePane: this.tabs ? this.tabs.activePane : 'main',
      focusedTabId: this.tabs ? this.tabs.focusedTab()?.id || null : null,
      splitRatio: this.splitRatio,
      workspaceId: this.workspaceId,
      workspaces: this.app.workspaceList(this),
      snapshots: this.app.snapshotSummaries(),
      clipboardCount:
        !this.isPrivate && this.app.clipboardHistory ? this.app.clipboardHistory.stats().count : 0,
      tabs: this.tabs ? this.tabs.serialize() : [],
      // Ohne die Gruppen gäbe es in der echten Oberfläche keine Chips.
      groups: this.tabs ? this.tabs.groups.map((group) => ({ ...group })) : [],
      settings: publicSettings(this.settings),
      ui: { ...this.ui },
      stats: this.app.shield.stats(siteHost),
      panel: {
        url: this.panelUrl,
        title: this.panelTitle,
        loading: this.panelLoading
      },
      downloadCount: this.app.downloads.active().length,
      downloadHint: this.app.downloads.toolbarHint(),
      downloadTick: this.app.downloads.progressTick(),
      apps: this.app.apps ? this.app.apps.list() : [],
      bookmarkCount: this.app.store.data.bookmarks.length,
      historyCount: this.app.store.data.history.length,
      closedCount: this.tabs ? this.tabs.closed.length : 0,
      version: this.app.version
    }
  }

  send(type, payload) {
    // App-Fenster haben keine Nova-Oberfläche, die zuhören könnte.
    if (this.isApp) return
    if (!this._win || this._win.isDestroyed()) return
    this._win.webContents.send(`nova:event:${type}`, payload)
  }

  scheduleBroadcast() {
    if (this.isApp) return
    if (this._broadcastQueued) return
    this._broadcastQueued = true
    setTimeout(() => {
      this._broadcastQueued = false
      this.broadcast()
    }, 16)
  }

  broadcast() {
    if (this.isApp) return
    if (!this._win || this._win.isDestroyed()) return
    this.send('state', this.snapshot())
  }

  closeWindow() {
    if (this._win && !this._win.isDestroyed()) this._win.close()
  }
}

module.exports = { Shell, NEWTAB_URL }
