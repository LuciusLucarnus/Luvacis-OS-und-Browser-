'use strict'

/**
 * Tests für den Tab-Manager – ohne Electron.
 *
 * Electron wird durch zwei kleine Attrappen ersetzt (WebContentsView und
 * WebContents). Damit lassen sich die riskanten Abläufe prüfen, die man sonst
 * nur mit einem laufenden Browser sieht: Sitzung wiederherstellen, einfrieren,
 * Sortieren, Schließen und Adressen.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const Module = require('node:module')

class FakeWebContents {
  constructor() {
    this.destroyed = false
    this.url = ''
    this.audioMuted = false
    this.zoom = 1
    this.scripts = []
    this.handlers = new Map()
    this.navigationHistory = {
      canGoBack: () => false,
      canGoForward: () => false,
      goBack() {},
      goForward() {}
    }
  }

  loadURL(url) {
    this.url = url
    return Promise.resolve()
  }

  loadFile(file, options = {}) {
    this.loadedFile = file
    this.loadedFileOptions = options
    this.url = file
    return Promise.resolve()
  }

  on(event, handler) {
    if (!this.handlers.has(event)) this.handlers.set(event, [])
    this.handlers.get(event).push(handler)
  }

  once(event, handler) {
    this.on(event, handler)
  }

  emit(event, ...args) {
    for (const handler of this.handlers.get(event) || []) handler({}, ...args)
  }

  setWindowOpenHandler(handler) {
    this.windowOpenHandler = handler
  }
  isDestroyed() {
    return this.destroyed
  }
  close() {
    this.destroyed = true
  }
  getURL() {
    return this.url
  }
  setAudioMuted(value) {
    this.audioMuted = value
  }
  isAudioMuted() {
    return this.audioMuted
  }
  isCurrentlyAudible() {
    return false
  }
  setZoomFactor(value) {
    this.zoom = value
  }
  focus() {}
  reload() {}
  stop() {}
  reloadIgnoringCache() {}
  insertCSS() {
    return Promise.resolve()
  }
  executeJavaScript(code) {
    this.scripts.push(code)
    return Promise.resolve(this.scriptResult)
  }
  isDevToolsOpened() {
    return false
  }
}

class FakeView {
  constructor(options) {
    this.webContents = new FakeWebContents()
    this.options = options
    this.visible = false
  }
  setVisible(value) {
    this.visible = value
  }
  getVisible() {
    return this.visible
  }
  setBounds() {}
  setBackgroundColor() {}
}

const originalLoad = Module._load
Module._load = function (request, parent, isMain) {
  if (request === 'electron') {
    return { WebContentsView: FakeView, Menu: {}, shell: {}, clipboard: {}, dialog: {} }
  }
  return originalLoad.call(this, request, parent, isMain)
}

const { TabManager } = require('../src/main/tabs')

function makeShell({ isPrivate = false } = {}) {
  const store = {
    data: {
      settings: {
        searchEngine: 'duckduckgo',
        customEngine: {},
        httpsFirst: false,
        stripTracking: true,
        zoom: {},
        httpOnlyHosts: [],
        spellcheck: true
      },
      history: []
    },
    save() {}
  }
  const app = {
    store,
    menus: { showPageMenu() {} },
    shortcuts: { handleEvent() {} },
    shield: { cosmeticCss: () => '', isEnabledForUrl: () => true },
    adultLock: { isBlocked: () => false },
    broadcastAll() {}
  }
  return {
    app,
    isPrivate,
    partition: isPrivate ? 'nova-private-test' : 'persist:nova',
    views: new Set(),
    syncCount: 0,
    closed: false,
    attachView(view) {
      this.views.add(view)
    },
    detachView(view) {
      this.views.delete(view)
    },
    syncViews() {
      this.syncCount += 1
    },
    scheduleBroadcast() {},
    send() {},
    closeWindow() {
      this.closed = true
    }
  }
}

test('neuer Tab ist intern und hat keine Webansicht', () => {
  const tabs = new TabManager(makeShell())
  const tab = tabs.create()
  assert.equal(tab.internal, true)
  assert.equal(tab.view, null)
  assert.deepEqual(
    tabs.serialize().map((entry) => entry.url),
    ['about:newtab']
  )
  tabs.stopSuspender()
})

test('Adresse erzeugt eine echte Ansicht und lädt sie', () => {
  const tabs = new TabManager(makeShell())
  const tab = tabs.create({ url: 'https://example.com/seite' })
  assert.equal(tab.internal, false)
  assert.ok(tab.view)
  assert.equal(tab.view.webContents.getURL(), 'https://example.com/seite')
  const serialized = tabs.serialize()[0]
  assert.equal(serialized.url, 'https://example.com/seite')
  assert.equal(serialized.suspended, false)
  assert.equal(serialized.internal, false)
  tabs.stopSuspender()
})

test('Erwachsenensperre: Domain blockiert, lokale Seite mit Zurück-Pfad', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://www.pornhub.com/watch' })
  assert.equal(tab.blockedUrl, 'https://www.pornhub.com/watch')
  assert.equal(tab.url, 'https://www.pornhub.com/watch')
  assert.match(tab.view.webContents.loadedFile, /blocked\.html$/)
  assert.equal(tab.title, 'Gesperrt')
  assert.equal(shell.app.store.data.history.length, 0)
  tabs.stopSuspender()
})

test('Sperrseite: Zurück führt zur Startseite', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://www.pornhub.com/' })
  assert.equal(tabs.backFromBlocked(tab.id), true)
  assert.equal(tab.internal, true)
  assert.equal(tab.url, 'about:newtab')
  assert.equal(tab.blockedUrl, null)
  tabs.stopSuspender()
})

test('Erwachsenensperre: auch view-source einer gesperrten Domain', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'view-source:https://www.pornhub.com/' })
  assert.equal(tab.blockedUrl, 'view-source:https://www.pornhub.com/')
  assert.match(tab.view.webContents.loadedFile, /blocked\.html$/)
  tabs.stopSuspender()
})

test('Erwachsenensperre: gesperrtes iframe-Ziel wird verhindert', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://example.org/' })
  const handler = tab.view.webContents.handlers.get('will-frame-navigate')[0]
  let prevented = false
  handler({ preventDefault: () => { prevented = true } }, { url: 'https://www.pornhub.com/einbettung', isMainFrame: false })
  assert.equal(prevented, true)
  tabs.stopSuspender()
})

test('Erwachsenensperre: Redirect auf gesperrte Domain wird verhindert', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://example.org/' })
  const handler = tab.view.webContents.handlers.get('will-redirect')[0]
  let prevented = false
  handler({ preventDefault: () => { prevented = true } }, 'https://www.pornhub.com/redirect', false, true)
  assert.equal(prevented, true)
  assert.equal(tab.blockedUrl, 'https://www.pornhub.com/redirect')
  assert.match(tab.view.webContents.loadedFile, /blocked\.html$/)
  tabs.stopSuspender()
})

test('Erwachsenensperre: Pop-up auf gesperrte Domain wird verhindert', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://example.org/' })
  const decision = tab.view.webContents.windowOpenHandler({ url: 'https://www.pornhub.com/popup' })
  assert.equal(decision.action, 'deny')
  assert.equal(tab.blockedUrl, 'https://www.pornhub.com/popup')
  assert.match(tab.view.webContents.loadedFile, /blocked\.html$/)
  tabs.stopSuspender()
})

test('Sperrseite: Wechsel auf ähnliche Domain setzt den Sperrtitel zurück', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://www.pornhub.com/' })
  assert.equal(tab.title, 'Gesperrt')
  tabs.navigate(tab, 'https://notpornhub.com/')
  assert.equal(tab.blockedUrl, null)
  assert.equal(tab.title, 'notpornhub.com')
  tabs.stopSuspender()
})

test('Erwachsenensperre: ähnliche Domain bleibt normal', () => {
  const shell = makeShell()
  shell.app.adultLock.isBlocked = (url) => /(^|\.)pornhub\.com$/.test(new URL(String(url)).hostname)
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://notpornhub.com/' })
  assert.equal(tab.blockedUrl, null)
  assert.equal(tab.view.webContents.url, 'https://notpornhub.com/')
  tabs.stopSuspender()
})

test('Sitzung: nur der aktive Tab wird geladen, der Rest wartet', () => {
  const tabs = new TabManager(makeShell())
  tabs.create({ url: 'https://a.example/', lazy: true, activate: false, title: 'A' })
  tabs.create({ url: 'https://b.example/', lazy: false, activate: false, title: 'B' })
  tabs.create({ url: 'https://c.example/', lazy: true, activate: false, title: 'C' })

  assert.equal(tabs.tabs[0].suspended, true)
  assert.equal(tabs.tabs[0].view, null)
  assert.equal(tabs.tabs[0].title, 'A')
  assert.equal(tabs.tabs[1].view !== null, true)
  assert.equal(tabs.tabs[2].suspended, true)

  tabs.activate(tabs.tabs[2].id, { focus: false })
  assert.equal(tabs.tabs[2].suspended, false)
  assert.ok(tabs.tabs[2].view)
  assert.equal(tabs.tabs[2].view.webContents.getURL(), 'https://c.example/')
  tabs.stopSuspender()
})

test('Tracking-Parameter werden nur entfernt, wenn die Einstellung an ist', () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://example.com/?utm_source=test&id=7' })
  assert.equal(tab.url, 'https://example.com/?id=7')

  shell.app.store.data.settings.stripTracking = false
  const second = tabs.create({ url: 'https://example.com/?utm_source=test&id=7' })
  assert.equal(second.url, 'https://example.com/?utm_source=test&id=7')
  tabs.stopSuspender()
})

test('Schließen räumt Splitscreen auf und schließt das letzte Fenster', () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  const first = tabs.create({ url: 'https://a.example/', activate: true })
  const second = tabs.create({ url: 'https://b.example/', activate: false })
  tabs.splitId = second.id

  tabs.close(second.id)
  assert.equal(tabs.splitId, null)
  assert.equal(tabs.count, 1)

  tabs.close(first.id)
  assert.equal(shell.closed, true)
  assert.equal(tabs.count, 0)
  tabs.stopSuspender()
})

test('Aktiver Tab lässt sich nicht einfrieren', () => {
  const tabs = new TabManager(makeShell())
  const tab = tabs.create({ url: 'https://a.example/', activate: true })
  tabs.suspend(tab)
  assert.equal(tab.suspended, false)
  assert.ok(tab.view)

  const other = tabs.create({ url: 'https://b.example/', activate: false })
  tabs.suspend(other)
  assert.equal(other.suspended, true)
  assert.equal(other.view, null)
  tabs.stopSuspender()
})

test('Reader-Leseposition landet in der Sitzung und wird gesichert', () => {
  const shell = makeShell()
  let saves = 0
  shell.scheduleWorkspaceSave = () => {
    saves += 1
  }
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://a.example/artikel' })
  tabs.setReaderState(tab.id, { open: true, scrollTop: 777 })
  const persisted = tabs.workspaceSession().tabs.find((entry) => entry.url === 'https://a.example/artikel')
  assert.equal(persisted.reader, true)
  assert.equal(persisted.readerScroll, 777)
  assert.ok(saves >= 1, 'Sitzung wird nach der neuen Leseposition geplant')
  tabs.stopSuspender()
})

test('Reader-Scroll wird ohne Broadcast nachgeführt', () => {
  const shell = makeShell()
  let saves = 0
  shell.scheduleWorkspaceSave = () => {
    saves += 1
  }
  const tabs = new TabManager(shell)
  const tab = tabs.create({ url: 'https://a.example/artikel' })
  tabs.setReaderState(tab.id, { open: true, scrollTop: 100 })
  const before = saves
  tabs.setReaderScroll(tab.id, 640)
  const persisted = tabs.workspaceSession().tabs.find((entry) => entry.url === 'https://a.example/artikel')
  assert.equal(persisted.readerScroll, 640)
  assert.ok(saves > before, 'Sitzung wird auch beim Scrollen geplant')
  tabs.stopSuspender()
})

test('suspendFlushed holt den echten Reader-Scrollstand vor dem Schlafen', async () => {
  const tabs = new TabManager(makeShell())
  const readerTab = tabs.create({ url: 'https://a.example/artikel' })
  tabs.setReaderState(readerTab.id, { open: true, scrollTop: 100 })
  tabs.create({ url: 'https://b.example/', activate: true })
  readerTab.view.webContents.scriptResult = 640

  assert.equal(await tabs.suspendFlushed(readerTab), true)
  assert.equal(readerTab.suspended, true)
  assert.equal(readerTab.readerReopen, true)
  assert.equal(readerTab.readerScroll, 640)
  const persisted = tabs.workspaceSession().tabs.find((entry) => entry.url === 'https://a.example/artikel')
  assert.equal(persisted.reader, true)
  assert.equal(persisted.readerScroll, 640)
  assert.ok(readerTab.view === null)
  tabs.stopSuspender()
})

test('Auch der automatische Schlaf sichert den Reader-Scrollstand', async () => {
  const shell = makeShell()
  shell.app.store.data.settings.suspendTabs = true
  shell.app.store.data.settings.suspendAfterMinutes = 5
  const tabs = new TabManager(shell)
  const readerTab = tabs.create({ url: 'https://a.example/artikel' })
  tabs.setReaderState(readerTab.id, { open: true, scrollTop: 100 })
  tabs.create({ url: 'https://b.example/', activate: true })
  readerTab.lastActive = 0
  readerTab.view.webContents.scriptResult = 456

  await tabs.suspendIdleTabs()
  assert.equal(readerTab.suspended, true)
  assert.equal(readerTab.readerScroll, 456)
  assert.equal(readerTab.readerReopen, true)
  tabs.stopSuspender()
})

test('Reader-Zustand überlebt das Schlafen als Auftrag zum Wiederöffnen', async () => {
  const tabs = new TabManager(makeShell())
  const readerTab = tabs.create({ url: 'https://a.example/artikel' })
  tabs.setReaderState(readerTab.id, { open: true, scrollTop: 321 })
  const other = tabs.create({ url: 'https://b.example/', activate: true })

  assert.equal(tabs.suspend(readerTab), true)
  assert.equal(readerTab.readerOpen, false, 'schlafender Tab zeigt keinen Reader an')
  assert.equal(readerTab.readerReopen, true)
  assert.equal(tabs.serialize().find((entry) => entry.id === readerTab.id).reader, false)
  const persisted = tabs.workspaceSession().tabs.find((entry) => entry.url === 'https://a.example/artikel')
  assert.equal(persisted.reader, true, 'Reader-Auftrag überlebt die Sitzung')
  assert.equal(persisted.readerScroll, 321)

  // Nach dem Aufwachen wird der Reader mit der Leseposition wieder geöffnet.
  tabs.restore(readerTab)
  const view = readerTab.view
  view.webContents.scriptResult = { ok: true, open: true, scrollTop: 321 }
  view.webContents.emit('did-stop-loading')
  await wait(5)
  assert.equal(readerTab.readerOpen, true)
  assert.equal(readerTab.readerReopen, false)
  assert.equal(readerTab.readerScroll, 321)

  // Ein privates Fenster nimmt nichts auf, auch wenn eine Ansicht da wäre.
  const privateShell = makeShell({ isPrivate: true })
  const privateTabs = new TabManager(privateShell)
  const hidden = privateTabs.create({ url: 'https://geheim.example/' })
  hidden.view.webContents.capturePage = async () => ({
    isEmpty: () => false,
    resize: () => ({ toJPEG: () => Buffer.from('x') })
  })
  assert.equal(await privateTabs.capturePreview(hidden), false)
  assert.equal(hidden.preview, null)
  tabs.stopSuspender()
  privateTabs.stopSuspender()
})

test('Geschlossener Tab kommt mit Adresse zurück', () => {
  const tabs = new TabManager(makeShell())
  const tab = tabs.create({ url: 'https://a.example/x', activate: true })
  tabs.close(tab.id)
  assert.equal(tabs.closed.length, 1)
  const reopened = tabs.reopenClosed()
  assert.equal(reopened.url, 'https://a.example/x')
  tabs.stopSuspender()
})

test('Tab-Gruppen: anlegen, verschieben, zuklappen, auflösen', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const c = tabs.create({ url: 'https://c.example/' })

  const group = tabs.createGroup([a.id, b.id], { name: 'Lesen' })
  assert.equal(group.name, 'Lesen')
  assert.equal(tabs.find(a.id).groupId, group.id)
  assert.equal(tabs.serialize().find((tab) => tab.id === b.id).groupId, group.id)
  assert.equal(tabs.snapshot().groups.length, 1)

  tabs.setGroup(c.id, group.id)
  assert.equal(tabs.membersOf(group.id).length, 3)
  tabs.setGroup(c.id, null)
  assert.equal(tabs.membersOf(group.id).length, 2)

  tabs.toggleGroupCollapsed(group.id)
  assert.equal(tabs.groups[0].collapsed, true)
  tabs.toggleGroupCollapsed(group.id)
  assert.equal(tabs.groups[0].collapsed, false)

  tabs.updateGroup(group.id, { name: '  Später  ', color: '#22c55e' })
  assert.equal(tabs.groups[0].name, 'Später')
  assert.equal(tabs.groups[0].color, '#22c55e')
  // Nur Farben aus der festen Palette sind erlaubt.
  tabs.updateGroup(group.id, { color: 'regenbogen' })
  assert.equal(tabs.groups[0].color, '#22c55e')

  tabs.ungroupAll(group.id)
  assert.equal(tabs.groups.length, 0)
  tabs.stopSuspender()
})

test('Tab-Gruppen: leere Gruppe verschwindet, Gruppe schließen räumt auf', () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const keep = tabs.create({ url: 'https://c.example/' })
  const group = tabs.createGroup([a.id, b.id])

  tabs.close(a.id)
  assert.equal(tabs.groups.length, 1)
  tabs.close(b.id)
  assert.equal(tabs.groups.length, 0)
  assert.equal(tabs.count, 1)

  // Gruppe mit zwei Tabs schließen: nur die Mitglieder gehen, der Rest bleibt.
  const first = tabs.create({ url: 'https://d.example/' })
  const second = tabs.create({ url: 'https://e.example/' })
  const other = tabs.createGroup([first.id, second.id])
  tabs.closeGroup(other.id)
  assert.equal(tabs.count, 1)
  assert.equal(tabs.tabs[0].id, keep.id)
  assert.equal(tabs.groups.length, 0)
  tabs.stopSuspender()
})

test('Tab-Gruppen: ein gezogener Tab dockt direkt hinter der Gruppe an', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const group = tabs.createGroup([a.id], { name: 'Lesen' })

  // Auf den Chip gezogen: landet hinter dem letzten Gruppen-Tab.
  assert.equal(tabs.setGroup(b.id, group.id, { dock: true }), group.id)
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, b.id])
  assert.equal(tabs.membersOf(group.id).length, 2)

  const c = tabs.create({ url: 'https://c.example/' })
  const d = tabs.create({ url: 'https://d.example/' })
  tabs.setGroup(d.id, group.id, { dock: true })
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, b.id, d.id, c.id])

  // Ohne docken bleibt die Reihenfolge unverändert (Menü „Gruppe hinzufügen“).
  tabs.setGroup(c.id, group.id)
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, b.id, d.id, c.id])
  tabs.setGroup(c.id, null)
  assert.equal(tabs.find(c.id).groupId, null)
  tabs.stopSuspender()
})

test('Tab-Gruppen: Lösen eines mittleren Tabs hält den Rest zusammen', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const c = tabs.create({ url: 'https://c.example/' })
  const group = tabs.createGroup([a.id, b.id, c.id], { name: 'Block' })

  // Mittleren Tab herauslösen: die Gruppe rückt zusammen, der Tab landet dahinter.
  tabs.setGroup(b.id, null)
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, c.id, b.id])
  assert.deepEqual(tabs.membersOf(group.id).map((tab) => tab.id), [a.id, c.id])
  assert.equal(tabs.find(b.id).groupId, null)

  // Aus der Mitte eines größeren Blocks ebenso.
  const d = tabs.create({ url: 'https://d.example/' })
  tabs.setGroup(d.id, group.id, { dock: true })
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, c.id, d.id, b.id])
  tabs.setGroup(c.id, null)
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, d.id, c.id, b.id])
  assert.deepEqual(tabs.membersOf(group.id).map((tab) => tab.id), [a.id, d.id])
  tabs.stopSuspender()
})

test('Tab-Gruppen: Menü-Aktionen halten den Block zusammen', () => {
  const ids = (tabs) => tabs.tabs.map((tab) => tab.id)
  const flags = (tabs) => tabs.tabs.map((tab) => (tab.groupId ? 1 : 0))

  // Duplizieren: der Klon landet hinter dem Block, nicht zwischen den Mitgliedern.
  const dup = new TabManager(makeShell())
  const a = dup.create({ url: 'https://a.example/' })
  const b = dup.create({ url: 'https://b.example/' })
  dup.createGroup([a.id, b.id], { name: 'Block' })
  const c = dup.create({ url: 'https://c.example/' })
  const clone = dup.duplicate(a.id)
  assert.deepEqual(ids(dup), [a.id, b.id, clone.id, c.id])
  assert.deepEqual(flags(dup), [1, 1, 0, 0])
  dup.stopSuspender()

  // „Neuer Tab rechts daneben“ mitten im Block rutscht hinter den Block.
  const right = new TabManager(makeShell())
  const r1 = right.create({ url: 'https://r1.example/' })
  const r2 = right.create({ url: 'https://r2.example/' })
  right.createGroup([r1.id, r2.id], { name: 'Block' })
  const r3 = right.create({ url: 'https://r3.example/' })
  const inside = right.create({ url: 'https://inside.example/', index: 1 })
  assert.deepEqual(ids(right), [r1.id, r2.id, inside.id, r3.id])
  right.stopSuspender()

  // Wieder geöffneter Tab aus einem Block landet dahinter.
  const reopen = new TabManager(makeShell())
  const o1 = reopen.create({ url: 'https://o1.example/' })
  const o2 = reopen.create({ url: 'https://o2.example/' })
  const o3 = reopen.create({ url: 'https://o3.example/' })
  reopen.createGroup([o1.id, o2.id, o3.id], { name: 'Block' })
  reopen.close(o2.id)
  const back = reopen.reopenClosed()
  assert.deepEqual(ids(reopen), [o1.id, o3.id, back.id])
  assert.deepEqual(flags(reopen), [1, 1, 0])
  reopen.stopSuspender()

  // Anheften nimmt den Tab aus der Gruppe, der Rest bleibt ein Block.
  const pin = new TabManager(makeShell())
  const p1 = pin.create({ url: 'https://p1.example/' })
  const p2 = pin.create({ url: 'https://p2.example/' })
  const group = pin.createGroup([p1.id, p2.id], { name: 'Block' })
  const p3 = pin.create({ url: 'https://p3.example/' })
  pin.togglePin(p2.id)
  assert.equal(pin.find(p2.id).pinned, true)
  assert.equal(pin.find(p2.id).groupId, null)
  assert.deepEqual(pin.membersOf(group.id).map((tab) => tab.id), [p1.id])
  assert.deepEqual(flags(pin), [0, 1, 0])
  // Ein angehefteter Tab lässt sich auch über das Menü nicht in eine Gruppe legen.
  assert.equal(pin.setGroup(p2.id, group.id), null)
  assert.equal(pin.find(p2.id).groupId, null)
  assert.deepEqual(pin.membersOf(group.id).map((tab) => tab.id), [p1.id])
  pin.stopSuspender()

  // Tab-Menü „In ‚Gruppe‘ verschieben“ (ohne docken) rückt in den Block.
  const menu = new TabManager(makeShell())
  const mA = menu.create({ url: 'https://m1.example/' })
  const mC = menu.create({ url: 'https://m2.example/' })
  const mGroup = menu.createGroup([mA.id, mC.id], { name: 'Block' })
  const mY = menu.create({ url: 'https://m3.example/' })
  const mX = menu.create({ url: 'https://m4.example/' })
  assert.deepEqual(ids(menu), [mA.id, mC.id, mY.id, mX.id])
  menu.setGroup(mX.id, mGroup.id)
  assert.deepEqual(ids(menu), [mA.id, mC.id, mX.id, mY.id])
  menu.stopSuspender()

  // move() hält den Block ebenfalls zusammen (IPC-Pfad).
  const moved = new TabManager(makeShell())
  const x1 = moved.create({ url: 'https://x1.example/' })
  const x2 = moved.create({ url: 'https://x2.example/' })
  moved.createGroup([x1.id, x2.id], { name: 'Block' })
  const x3 = moved.create({ url: 'https://x3.example/' })
  moved.move(x3.id, 1)
  assert.deepEqual(ids(moved), [x1.id, x2.id, x3.id])
  moved.stopSuspender()
})

test('Tab-Gruppen: reorder hält Gruppen zusammen', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const c = tabs.create({ url: 'https://c.example/' })
  tabs.createGroup([a.id, b.id], { name: 'Block' })

  // Ein Aufrufer versucht, ein fremdes Tab mitten in die Gruppe zu setzen.
  tabs.reorder([a.id, c.id, b.id])
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, b.id, c.id])
  tabs.stopSuspender()
})

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

test('Tab-Gruppen: Ablegen auf einem zugeklappten Chip klappt kurz auf', async () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const group = tabs.createGroup([a.id], { name: 'Lesen' })
  tabs.toggleGroupCollapsed(group.id)
  assert.equal(tabs.groups[0].collapsed, true)

  const b = tabs.create({ url: 'https://b.example/' })
  assert.equal(tabs.setGroup(b.id, group.id, { dock: true, expand: true, expandMs: 300 }), group.id)
  // Sofort offen, der abgelegte Tab steht direkt hinter dem Gruppentab.
  assert.equal(tabs.groups[0].collapsed, false)
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [a.id, b.id])

  // Für die Sitzung zählt die Vorschau nicht als offen.
  assert.equal(tabs.snapshot().groups[0].collapsed, false)
  assert.equal(tabs.sessionGroups()[0].collapsed, true)

  await wait(380)
  // Danach klappt die Gruppe von allein wieder zu.
  assert.equal(tabs.groups[0].collapsed, true)

  // Eine schon offene Gruppe bekommt keinen Timer und bleibt offen.
  tabs.toggleGroupCollapsed(group.id)
  const c = tabs.create({ url: 'https://c.example/' })
  tabs.setGroup(c.id, group.id, { expand: true, expandMs: 300 })
  await wait(380)
  assert.equal(tabs.groups[0].collapsed, false)
  tabs.stopSuspender()
})

test('Tab-Gruppen: aktiver Tab in der Vorschau hält die Gruppe offen', async () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const group = tabs.createGroup([a.id], { name: 'Lesen' })
  tabs.toggleGroupCollapsed(group.id)

  const b = tabs.create({ url: 'https://b.example/', activate: false })
  tabs.setGroup(b.id, group.id, { expand: true, expandMs: 300 })
  assert.equal(tabs.groups[0].collapsed, false)

  // Wer in die kurz geöffnete Gruppe wechselt, will sie nicht gleich wieder zu.
  tabs.activate(b.id, { focus: false })
  await wait(380)
  assert.equal(tabs.groups[0].collapsed, false)
  tabs.stopSuspender()
})

test('Tab-Gruppen: eigener Klick beendet die Aufklapp-Vorschau', async () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const group = tabs.createGroup([a.id], { name: 'Lesen' })
  tabs.toggleGroupCollapsed(group.id)

  const b = tabs.create({ url: 'https://b.example/' })
  tabs.setGroup(b.id, group.id, { expand: true, expandMs: 300 })
  assert.equal(tabs.groups[0].collapsed, false)

  // Selbst zu und wieder auf: Der Timer darf nicht später dazwischenfunken.
  tabs.toggleGroupCollapsed(group.id)
  tabs.toggleGroupCollapsed(group.id)
  await wait(380)
  assert.equal(tabs.groups[0].collapsed, false)
  tabs.stopSuspender()
})

test('Tab-Gruppen: Drop auf dem Chip dockt hinter den Gruppenblock', async () => {
  const { dropPlan } = await import('../src/renderer/js/tabdrop.js')
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  const c = tabs.create({ url: 'https://c.example/', activate: false })
  const group = tabs.createGroup([b.id], { name: 'Ziel' })

  const plan = dropPlan(a.groupId || null, { kind: 'chip', groupId: group.id })
  assert.deepEqual(plan, { groupId: group.id, dock: true, changed: true })
  tabs.setGroup(a.id, plan.groupId, { dock: plan.dock })
  assert.deepEqual(tabs.tabs.map((tab) => tab.id), [b.id, a.id, c.id])
  assert.deepEqual(tabs.membersOf(group.id).map((tab) => tab.url), [b.url, a.url])
  tabs.stopSuspender()
})

test('Tab-Gruppen: Drop außerhalb des Chips ändert die Gruppe nicht', async () => {
  const { dropPlan } = await import('../src/renderer/js/tabdrop.js')
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  const group = tabs.createGroup([b.id], { name: 'Ziel' })
  const c = tabs.create({ url: 'https://c.example/', activate: false })

  assert.equal(tabs.find(a.id).groupId, null)
  assert.equal(dropPlan(null, { kind: 'empty' }).changed, false)
  assert.equal(dropPlan(a.groupId, { kind: 'tab', groupId: group.id }).changed, false)
  assert.equal(tabs.find(a.id).groupId, null)
  assert.equal(tabs.find(c.id).groupId, null)
  tabs.stopSuspender()
})

test('Tab-Gruppen: Gruppenzuordnung übersteht Workspace-Reload', async () => {
  const { dropPlan } = await import('../src/renderer/js/tabdrop.js')
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  const c = tabs.create({ url: 'https://c.example/', activate: false })
  const group = tabs.createGroup([b.id], { name: 'Ziel' })

  const plan = dropPlan(a.groupId || null, { kind: 'chip', groupId: group.id })
  tabs.setGroup(a.id, plan.groupId, { dock: plan.dock })

  // Der echte Session-Pfad, nicht ein manuell nachgebauter Snapshot.
  const session = tabs.workspaceSession()
  const restored = new TabManager(makeShell())
  restored.loadSession(session)
  assert.deepEqual(
    restored.tabs.map((tab) => [tab.url, tab.groupId]),
    [
      [b.url, group.id],
      [a.url, group.id],
      [c.url, null]
    ]
  )
  assert.deepEqual(restored.membersOf(group.id).map((tab) => tab.url), [b.url, a.url])
  assert.equal(restored.groups[0].name, 'Ziel')
  tabs.stopSuspender()
  restored.stopSuspender()
})

test('Tab-Gruppen: Sitzung stellt Gruppen wieder her', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/' })
  const group = tabs.createGroup([a.id, b.id], { name: 'Arbeit', color: '#ef4444' })
  const saved = tabs.snapshot()

  const restored = new TabManager(makeShell())
  restored.restoreGroups(saved.groups)
  restored.create({ url: saved.tabs[0].url, groupId: saved.tabs[0].groupId, activate: false })
  restored.create({ url: saved.tabs[1].url, groupId: saved.tabs[1].groupId, activate: false })
  assert.equal(restored.groups.length, 1)
  assert.equal(restored.groups[0].name, 'Arbeit')
  assert.equal(restored.membersOf(group.id).length, 2)
  tabs.stopSuspender()
  restored.stopSuspender()
})

test('Split: zweites Pane bekommt Fokus, Kürzel und Schließen', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  const c = tabs.create({ url: 'https://c.example/', activate: false })

  assert.equal(tabs.openSplit(b.id), true)
  assert.equal(tabs.splitId, b.id)
  assert.equal(tabs.activePane, 'split')
  assert.equal(tabs.focusedTab().id, b.id)

  // Strg+Tab im Pane springt auf den nächsten Tab, nicht auf den Haupt-Tab.
  tabs.nextInPane()
  assert.equal(tabs.splitId, c.id)
  assert.equal(tabs.activeId, a.id)

  // Schließen im Pane klappt den Split sauber zurück.
  tabs.closeInPane()
  assert.equal(tabs.splitId, null)
  assert.equal(tabs.activePane, 'main')
  assert.equal(tabs.count, 2)
  tabs.stopSuspender()
})

test('Split und Scrollposition landen im Arbeitsbereich und kommen zurück', () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  tabs.openSplit(b.id)
  tabs.markScroll(a.id, 0, 640)
  shell.splitRatio = 0.62

  const session = tabs.workspaceSession()
  assert.equal(session.activeIndex, 0)
  assert.equal(session.splitIndex, 1)
  assert.equal(session.activePane, 'split')
  assert.equal(session.splitRatio, 0.62)
  assert.equal(session.tabs[0].scrollY, 640)
  assert.equal(session.tabs[1].suspended, false)

  // Auch der einfache Snapshot (Legacy-Sitzung) trägt den Split-Zustand.
  const snapshot = tabs.snapshot()
  assert.equal(snapshot.splitIndex, 1)
  assert.equal(snapshot.splitRatio, 0.62)
  assert.equal(snapshot.activePane, 'split')

  const restored = new TabManager(makeShell())
  restored.loadSession(session)
  assert.equal(restored.count, 2)
  assert.equal(restored.activeId, restored.tabs[0].id)
  assert.equal(restored.splitId, restored.tabs[1].id)
  assert.equal(restored.activePane, 'split')
  assert.equal(restored.shell.splitRatio, 0.62)
  assert.equal(restored.tabs[0].scrollY, 640)
  assert.equal(restored.tabs[0].pendingScroll?.y, 640)
  restored.stopSuspender()
  tabs.stopSuspender()
})

test('Schlafen: angeheftete, hörbare und Split-Tabs bleiben wach', () => {
  const tabs = new TabManager(makeShell())
  const active = tabs.create({ url: 'https://a.example/' })
  const pinned = tabs.create({ url: 'https://b.example/', pinned: true, activate: false })
  const audible = tabs.create({ url: 'https://c.example/', activate: false })
  audible.view.webContents.isCurrentlyAudible = () => true
  const split = tabs.create({ url: 'https://d.example/', activate: false })
  tabs.openSplit(split.id)

  assert.equal(tabs.suspend(active), false)
  assert.equal(tabs.suspend(pinned), false)
  assert.equal(tabs.suspend(audible), false)
  assert.equal(tabs.suspend(split), false)
  assert.equal(pinned.suspended, false)
  assert.equal(audible.suspended, false)
  assert.equal(split.suspended, false)

  const idle = tabs.create({ url: 'https://e.example/', activate: false })
  assert.equal(tabs.suspend(idle), true)
  assert.equal(idle.suspended, true)
  assert.equal(idle.view, null)
  tabs.stopSuspender()
})

test('Aufwachen setzt die gemerkte Scrollposition nach dem Laden', () => {
  const tabs = new TabManager(makeShell())
  const a = tabs.create({ url: 'https://a.example/' })
  tabs.markScroll(a.id, 0, 777)
  tabs.create({ url: 'https://b.example/' })
  assert.equal(tabs.suspend(a), true)
  assert.equal(a.scrollY, 777)

  tabs.restore(a)
  assert.ok(a.view)
  assert.equal(a.pendingScroll.y, 777)
  a.view.webContents.emit('did-stop-loading')
  assert.ok(a.view.webContents.scripts.some((script) => script.includes('scrollTo(0, 777)')))
  assert.equal(a.pendingScroll, null)
  tabs.stopSuspender()
})

test('Vorschau: Snapshot beim Tabwechsel, ohne den Tab zu wecken', async () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  const a = tabs.create({ url: 'https://a.example/' })
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  let captures = 0
  const image = {
    isEmpty: () => false,
    resize: () => image,
    toJPEG: () => Buffer.from('jpeg-bytes')
  }
  a.view.setVisible(true)
  a.view.webContents.capturePage = async () => {
    captures += 1
    return image
  }

  // Beim Wegwechseln wird der noch sichtbare Stand aufgenommen.
  tabs.activate(b.id, { focus: false })
  await wait(5)
  assert.equal(captures, 1)
  assert.ok(a.preview.startsWith('data:image/jpeg;base64,'))
  assert.ok(a.previewAt > 0)
  assert.equal(String(a.preview).length > 24, true)

  const serialized = tabs.serialize()
  assert.equal(serialized.find((tab) => tab.id === a.id).hasPreview, true)
  assert.equal(serialized.find((tab) => tab.id === b.id).hasPreview, false)

  const payload = tabs.previewPayload(a.id)
  assert.equal(payload.ok, true)
  assert.equal(payload.image, a.preview)
  assert.equal(payload.sleeping, false)
  assert.equal(tabs.previewPayload(b.id).ok, false)
  assert.match(tabs.previewPayload(b.id).note, /Noch keine Aufnahme/)

  // Ein schlafender Tab behält seinen letzten Snapshot und wird nicht geweckt.
  assert.equal(tabs.suspend(a), true)
  assert.equal(a.suspended, true)
  const sleeping = tabs.previewPayload(a.id)
  assert.equal(sleeping.ok, true)
  assert.equal(sleeping.sleeping, true)
  assert.match(sleeping.note, /nicht geweckt/)
  assert.equal(captures, 1)
  tabs.stopSuspender()
})

test('Vorschau: abgeschaltet oder intern gibt es keine Aufnahme', async () => {
  const shell = makeShell()
  const tabs = new TabManager(shell)
  let captures = 0
  const image = { isEmpty: () => false, resize: () => image, toJPEG: () => Buffer.from('x') }
  const a = tabs.create({ url: 'https://a.example/' })
  a.view.webContents.capturePage = async () => {
    captures += 1
    return image
  }
  const b = tabs.create({ url: 'https://b.example/', activate: false })
  shell.app.store.data.settings.tabPreviews = false
  tabs.activate(b.id, { focus: false })
  await wait(5)
  assert.equal(captures, 0)
  assert.equal(a.preview, null)

  shell.app.store.data.settings.tabPreviews = true
  const internal = tabs.create({ url: 'about:newtab', activate: false })
  assert.equal(await tabs.capturePreview(internal, { force: true }), false)
  assert.equal(internal.preview, null)
  tabs.stopSuspender()
})
