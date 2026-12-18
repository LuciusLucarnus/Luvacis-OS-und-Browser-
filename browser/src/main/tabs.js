'use strict'

/**
 * Tabs.
 *
 * Jeder echte Tab ist eine WebContentsView (echtes Chromium). Der interne
 * "Neuer Tab" wird von der Oberfläche gezeichnet, damit er sich nahtlos
 * anfühlt – dort gibt es keine View.
 */

const path = require('node:path')
const { WebContentsView } = require('electron')
const { normalizeInput, hostOf, isHttpUrl, isInternalUrl } = require('./lib/url')
const { previewsEnabled, canCapture, thumbSize, describe: describePreview } = require('./lib/previews')
const { readerScript } = require('./lib/reader')
const { prefsForHost } = require('./lib/readerprefs')

const PAGE_PRELOAD = path.join(__dirname, '..', 'preload', 'page.js')
const ERROR_PAGE = path.join(__dirname, '..', 'renderer', 'error.html')
const BLOCKED_PAGE = path.join(__dirname, '..', 'renderer', 'blocked.html')
const NEWTAB_URL = 'about:newtab'
const HISTORY_LIMIT = 4000
const CLOSED_LIMIT = 30

/** Farben für Tab-Gruppen – bewusst wenige, klar unterscheidbare Töne. */
const GROUP_COLORS = ['#3b82f6', '#14b8a6', '#22c55e', '#eab308', '#f97316', '#ef4444', '#8b7bff', '#ec4899']
const GROUP_NAME_MAX = 40
/** Wie lange eine zugeklappte Gruppe nach dem Ablegen offen bleibt (ms). */
const GROUP_PREVIEW_MS = 1800
const GROUP_COLOR_NAMES = {
  '#3b82f6': 'Blau',
  '#14b8a6': 'Türkis',
  '#22c55e': 'Grün',
  '#eab308': 'Gelb',
  '#f97316': 'Orange',
  '#ef4444': 'Rot',
  '#8b7bff': 'Violett',
  '#ec4899': 'Pink'
}

/**
 * Fehler, bei denen ein HTTP-Fallback nach fehlgeschlagenem HTTPS sinnvoll ist.
 * Bewusst KEINE Zertifikatsfehler (-200…-217): dort wäre der Rückfall ein
 * Sicherheitsloch, kein Komfort.
 */
const HTTP_FALLBACK_CODES = new Set([-101, -102, -104, -118])

let tabSeq = 0

class TabManager {
  constructor(shell) {
    this.shell = shell
    this.app = shell.app
    this.tabs = []
    this.activeId = null
    this.splitId = null
    // Welches Pane Tastatur und Adresszeile bedient: 'main' oder 'split'.
    this.activePane = 'main'
    this.closed = []
    this.groups = []
    this.groupSeq = 0
    this.groupTimers = new Map()
    this.isPrivate = shell.isPrivate
    this.partition = shell.partition
    this.seq = 0
    this._suspendInterval = null
    this._previewInterval = null
    this.startSuspender()
    this.startPreviewTicker()
  }

  get settings() {
    return this.app.store.data.settings
  }

  get active() {
    return this.find(this.activeId)
  }

  find(id) {
    return this.tabs.find((tab) => tab.id === id) || null
  }

  indexOf(id) {
    return this.tabs.findIndex((tab) => tab.id === id)
  }

  /* ------------------------------------------------------------------ Tabs */

  create({
    url = NEWTAB_URL,
    index = null,
    activate = true,
    pinned = false,
    lazy = false,
    title = '',
    groupId = null,
    scrollX = 0,
    scrollY = 0,
    suspended = false,
    muted = false,
    reader = false,
    readerScroll = 0
  } = {}) {
    if (lazy) suspended = true
    const tab = {
      id: ++this.seq,
      url: NEWTAB_URL,
      title: 'Neuer Tab',
      favicon: '',
      loading: false,
      canGoBack: false,
      canGoForward: false,
      muted: !!muted,
      audible: false,
      pinned: !!pinned,
      groupId: null,
      suspended: false,
      internal: true,
      view: null,
      zoom: 1,
      error: null,
      httpTry: null,
      // Ziel einer lokalen Sperrseite; die Adresse bleibt in der Adresszeile.
      blockedUrl: null,
      lastActive: Date.now(),
      suspendedUrl: '',
      scrollX: Math.max(0, Number(scrollX) || 0),
      scrollY: Math.max(0, Number(scrollY) || 0),
      pendingScroll: null,
      // Reader-Zustand gehört zum Tab, nicht zum Fenster.
      readerOpen: false,
      readerScroll: Math.max(0, Number(readerScroll) || 0),
      // Nach dem Aufwachen den Reader wieder öffnen (nur für diesen einen Ladevorgang).
      readerReopen: !!reader,
      private: !!this.isPrivate,
      // Letzter sichtbarer Stand als JPEG-Snapshot (kein laufender Renderer).
      preview: null,
      previewAt: 0,
      previewUrl: '',
      previewBusy: false,
      previewTimer: null
    }
    const group = groupId ? this.groups.find((entry) => entry.id === Number(groupId)) : null
    tab.groupId = group ? group.id : null
    if (tab.scrollX || tab.scrollY) tab.pendingScroll = { x: tab.scrollX, y: tab.scrollY }
    const at = index === null || index < 0 ? this.tabs.length : Math.min(index, this.tabs.length)
    this.tabs.splice(at, 0, tab)
    // Auch ein neuer Tab (dupliziert, wieder geöffnet, „rechts daneben“) darf
    // nie mitten in einem Gruppenblock landen.
    this.keepGroupsTogether()

    if (url && !isInternalUrl(url)) {
      if (suspended) {
        // Aus der Sitzung wiederhergestellt, aber noch nicht geladen: spart beim
        // Start Speicher und Netz – geladen wird beim ersten Aktivieren.
        tab.internal = false
        tab.url = url
        tab.suspendedUrl = url
        tab.title = title || url
        tab.suspended = true
      } else {
        this.navigate(tab, url)
      }
    }
    if (activate) this.activate(tab.id, { focus: true })
    else this.emit()
    return tab
  }

  activate(id, { focus = true, pane = null } = {}) {
    const tab = this.find(id)
    if (!tab) return
    // Vor dem Umschalten den sichtbaren Stand sichern: Danach ist die Ansicht
    // verdeckt und ein Screenshot würde den Renderer wecken.
    const previous = this.find(this.activeId)
    if (previous && previous.id !== id) this.capturePreview(previous)
    // In einem offenen Split kann ein Klick in den Split-Tab dort landen.
    const targetPane = pane === 'split' || (!pane && this.activePane === 'split') ? 'split' : 'main'
    if (targetPane === 'split' && this.splitId && id !== this.activeId) {
      if (tab.groupId) this.cancelGroupPreview(tab.groupId)
      this.splitId = id
      this.activePane = 'split'
      if (tab.suspended) this.restore(tab)
      if (!tab.internal && !tab.view) this.navigate(tab, tab.suspendedUrl || tab.url)
      this.touch(tab)
      this.shell.syncViews()
      this.emit()
      if (focus && tab.view && !tab.view.webContents.isDestroyed()) tab.view.webContents.focus()
      return
    }
    // Wer einen Tab der kurz geöffneten Gruppe aktiviert, will sie offen lassen.
    if (tab.groupId) this.cancelGroupPreview(tab.groupId)
    if (this.activeId === id && tab.view) {
      this.activePane = 'main'
      this.touch(tab)
      this.shell.syncViews()
      this.emit()
      return
    }
    this.activeId = id
    this.activePane = 'main'
    // Derselbe Tab kann nicht in beiden Panes stehen.
    if (this.splitId === id) this.splitId = null
    if (tab.suspended) this.restore(tab)
    if (!tab.internal && !tab.view) this.navigate(tab, tab.suspendedUrl || tab.url)
    this.touch(tab)
    this.shell.syncViews()
    this.emit()
    if (focus && tab.view && !tab.view.webContents.isDestroyed()) tab.view.webContents.focus()
  }

  /* ---------------------------------------------------------------- Vorschau */

  /**
   * Nimmt einen kleinen JPEG-Snapshot der sichtbaren Ansicht auf. Der Aufruf
   * ist absichtlich billig, wenn es nichts aufzunehmen gibt (intern, schläft,
   * deaktiviert) – er wird bei jedem Tab-Wechsel versucht.
   */
  async capturePreview(tab, { force = false } = {}) {
    if (!previewsEnabled(this.settings)) return false
    // Private Fenster werden nie aufgenommen – auch nicht versehentlich.
    if (this.isPrivate) return false
    if (!tab || tab.previewBusy) return false
    if (!canCapture(tab, { force })) return false
    tab.previewBusy = true
    try {
      const image = await tab.view.webContents.capturePage()
      if (!image || (typeof image.isEmpty === 'function' && image.isEmpty())) return false
      const size = thumbSize()
      const small = typeof image.resize === 'function' ? image.resize({ width: size.width, quality: 'good' }) : image
      const buffer = typeof small.toJPEG === 'function' ? small.toJPEG(size.quality) : null
      if (!buffer || !buffer.length) return false
      tab.preview = `data:image/jpeg;base64,${buffer.toString('base64')}`
      tab.previewAt = Date.now()
      tab.previewUrl = tab.url
      return true
    } catch {
      return false
    } finally {
      tab.previewBusy = false
    }
  }

  schedulePreview(tab) {
    if (!tab || !previewsEnabled(this.settings)) return
    if (tab.previewTimer) clearTimeout(tab.previewTimer)
    tab.previewTimer = setTimeout(() => {
      tab.previewTimer = null
      this.capturePreview(tab, { force: true })
    }, 900)
    if (typeof tab.previewTimer.unref === 'function') tab.previewTimer.unref()
  }

  /** Für die Oberfläche: gespeicherter Snapshot, ohne den Tab zu wecken. */
  previewPayload(tabId) {
    const tab = this.find(Number(tabId)) || this.focusedTab()
    return describePreview(tab)
  }

  /** Reader nach dem Aufwachen wieder einschalten, mit gemerkter Leseposition. */
  async reopenReader(tab) {
    if (!tab || !tab.view || tab.view.webContents.isDestroyed()) return false
    try {
      const prefs = prefsForHost(this.app.store.data, tab.url)
      const result = await tab.view.webContents.executeJavaScript(readerScript(prefs, tab.readerScroll || 0), true)
      if (!tab.view || tab.suspended) return false
      if (result && result.ok !== false && result.open) {
        tab.readerOpen = true
        if (result.scrollTop !== undefined) tab.readerScroll = Math.max(0, Number(result.scrollTop) || 0)
      } else {
        tab.readerOpen = false
      }
      this.emit()
      return !!tab.readerOpen
    } catch {
      tab.readerOpen = false
      this.emit()
      return false
    }
  }

  /** Nur die Leseposition nachführen – ohne Broadcast bei jedem Scrollschritt. */
  setReaderScroll(tabId, scrollTop) {
    const tab = this.find(Number(tabId))
    if (!tab) return null
    if (Number.isFinite(Number(scrollTop))) tab.readerScroll = Math.max(0, Number(scrollTop))
    this.shell.scheduleWorkspaceSave?.()
    return tab
  }

  /** Reader-Zustand eines Tabs merken (für Knopf und Leseposition). */
  setReaderState(tabId, { open, scrollTop } = {}) {
    const tab = this.find(Number(tabId))
    if (!tab) return null
    tab.readerOpen = !!open
    if (Number.isFinite(Number(scrollTop))) tab.readerScroll = Math.max(0, Number(scrollTop))
    // Die Leseposition ist Teil der Sitzung; kurz danach sichern.
    this.shell.scheduleWorkspaceSave?.()
    this.emit()
    return tab
  }

  /* ------------------------------------------------------------- Split-Panes */

  /** Der Tab, den Adresszeile und Kürzel gerade bedienen. */
  focusedTab() {
    if (this.activePane === 'split') {
      const split = this.find(this.splitId)
      if (split) return split
    }
    return this.active
  }

  focusPane(pane) {
    const next = pane === 'split' && this.splitId ? 'split' : 'main'
    if (this.activePane === next) return next
    this.activePane = next
    const tab = this.focusedTab()
    if (tab && tab.view && !tab.view.webContents.isDestroyed()) tab.view.webContents.focus()
    this.shell.syncViews()
    this.emit()
    return next
  }

  /** Split öffnen: ohne Angabe den nächsten echten Tab neben den aktiven legen. */
  openSplit(id = null) {
    const target = id ? this.find(Number(id)) : this.tabs.find((tab) => tab.id !== this.activeId && !tab.internal && !tab.suspended)
    if (!target || target.id === this.activeId) return false
    this.splitId = target.id
    this.activePane = 'split'
    if (target.suspended) this.restore(target)
    if (!target.internal && !target.view) this.navigate(target, target.suspendedUrl || target.url)
    this.shell.syncViews()
    this.emit()
    if (target.view && !target.view.webContents.isDestroyed()) target.view.webContents.focus()
    return true
  }

  closeSplit() {
    if (!this.splitId) return false
    this.splitId = null
    this.activePane = 'main'
    this.shell.syncViews()
    this.emit()
    const tab = this.active
    if (tab && tab.view && !tab.view.webContents.isDestroyed()) tab.view.webContents.focus()
    return true
  }

  toggleSplit(id = null) {
    return this.splitId ? this.closeSplit() : this.openSplit(id)
  }

  newInPane() {
    if (this.activePane === 'split' && this.splitId) {
      const tab = this.create({ url: NEWTAB_URL, activate: false })
      this.splitId = tab.id
      this.shell.syncViews()
      this.emit()
      this.shell.send?.('ui:command', { name: 'focus-omnibox' })
      return tab
    }
    return this.create({ url: NEWTAB_URL })
  }

  nextInPane() {
    this.cyclePane(1)
  }

  prevInPane() {
    this.cyclePane(-1)
  }

  cyclePane(direction) {
    if (this.activePane !== 'split' || !this.splitId) {
      if (direction > 0) this.next()
      else this.prev()
      return
    }
    const length = this.tabs.length
    if (length < 2) return
    const start = this.indexOf(this.splitId)
    for (let step = 1; step <= length; step += 1) {
      const candidate = this.tabs[(start + direction * step + length * 2) % length]
      if (!candidate || candidate.id === this.activeId) continue
      this.splitId = candidate.id
      if (candidate.suspended) this.restore(candidate)
      if (!candidate.internal && !candidate.view) this.navigate(candidate, candidate.suspendedUrl || candidate.url)
      this.touch(candidate)
      this.shell.syncViews()
      this.emit()
      if (candidate.view && !candidate.view.webContents.isDestroyed()) candidate.view.webContents.focus()
      return
    }
  }

  closeInPane() {
    if (this.activePane === 'split' && this.splitId) {
      const id = this.splitId
      this.splitId = null
      this.activePane = 'main'
      this.close(id)
      this.shell.syncViews()
      this.emit()
      const tab = this.active
      if (tab && tab.view && !tab.view.webContents.isDestroyed()) tab.view.webContents.focus()
      return
    }
    this.close(this.activeId)
  }

  touch(tab) {
    if (tab) tab.lastActive = Date.now()
  }

  close(id) {
    const index = this.indexOf(id)
    if (index === -1) return
    const tab = this.tabs[index]

    if (!this.isPrivate && tab.url && !tab.internal && !tab.error) {
      this.closed.unshift({ url: tab.url, title: tab.title, index })
      this.closed = this.closed.slice(0, CLOSED_LIMIT)
    }

    this.destroyView(tab)
    this.tabs.splice(index, 1)
    this.pruneGroups()

    if (this.splitId === id) {
      this.splitId = null
      this.activePane = 'main'
    }
    if (this.activeId === id) {
      const next = this.tabs[index] || this.tabs[index - 1] || null
      this.activeId = next ? next.id : null
      if (next && next.id === this.splitId) {
        this.splitId = null
        this.activePane = 'main'
      }
      if (next && !next.internal && !next.view) this.navigate(next, next.suspendedUrl || next.url)
      if (next) this.touch(next)
    }

    if (!this.tabs.length) {
      this.shell.closeWindow()
      return
    }
    this.shell.syncViews()
    this.emit()
  }

  duplicate(id) {
    const tab = this.find(id)
    if (!tab) return null
    return this.create({ url: tab.internal ? NEWTAB_URL : tab.url, index: this.indexOf(id) + 1 })
  }

  reopenClosed() {
    const entry = this.closed.shift()
    if (!entry) return null
    return this.create({ url: entry.url, index: entry.index })
  }

  /* ------------------------------------------------------------ Tab-Gruppen */

  /** Gruppen aus der Sitzung übernehmen (vor dem Anlegen der Tabs). */
  restoreGroups(groups) {
    this.groups = (Array.isArray(groups) ? groups : [])
      .filter((group) => group && Number.isFinite(Number(group.id)))
      .slice(0, 30)
      .map((group) => ({
        id: Number(group.id),
        name: String(group.name || 'Gruppe').slice(0, GROUP_NAME_MAX),
        color: GROUP_COLORS.includes(group.color) ? group.color : GROUP_COLORS[0],
        collapsed: !!group.collapsed
      }))
    this.groupSeq = this.groups.reduce((max, group) => Math.max(max, group.id), 0)
    return this.groups
  }

  createGroup(tabIds, { name = '', color = '' } = {}) {
    const ids = (Array.isArray(tabIds) ? tabIds : [tabIds]).map(Number)
    const members = ids.map((id) => this.find(id)).filter(Boolean)
    if (!members.length) return null
    const index = this.groups.length
    const fallback = `Gruppe ${index + 1}`
    const group = {
      id: ++this.groupSeq,
      name: (String(name || '').trim() || fallback).slice(0, GROUP_NAME_MAX),
      color: GROUP_COLORS.includes(color) ? color : GROUP_COLORS[index % GROUP_COLORS.length],
      collapsed: false
    }
    this.groups.push(group)
    for (const tab of members) tab.groupId = group.id
    this.keepGroupsTogether()
    this.emit()
    return group
  }

  /**
   * Einen Tab in eine Gruppe legen (groupId null = herausnehmen).
   * Mit dock: true rutscht er direkt hinter den letzten Tab der Gruppe – so
   * landet er beim Ziehen auf den Chip sichtbar unter der Gruppe.
   */
  setGroup(tabId, groupId, { dock = false, expand = false, expandMs = GROUP_PREVIEW_MS } = {}) {
    const tab = this.find(Number(tabId))
    if (!tab) return null
    const group = groupId ? this.groups.find((entry) => entry.id === Number(groupId)) : null
    // Angeheftete Tabs stehen vorn und gehören keiner Gruppe an.
    if (group && tab.pinned) return tab.groupId
    tab.groupId = group ? group.id : null
    // Gruppen bleiben ein Block: Verlässt ein Tab die Gruppe, rücken die
    // übrigen Mitglieder zusammen; tritt einer bei (auch ohne docken, etwa
    // über das Tab-Menü), landet er im Block seiner neuen Gruppe.
    this.keepGroupsTogether()
    if (group && dock) this.dockToGroup(tab, group)
    this.pruneGroups()
    // Ablegen auf einen zugeklappten Chip: kurz aufklappen, damit man sieht,
    // wo der Tab gelandet ist. Danach klappt die Gruppe von allein wieder zu.
    if (group && expand) this.previewGroup(group, expandMs)
    this.emit()
    return tab.groupId
  }

  /**
   * Eine zugeklappte Gruppe für einen Moment öffnen. Ein zweites Ablegen
   * während der Vorschau verlängert sie, statt sie offen zu lassen.
   * Rückgabe: true, wenn die Gruppe dafür aufgeklappt wurde.
   */
  previewGroup(group, ms = GROUP_PREVIEW_MS) {
    if (!group) return false
    const running = this.groupTimers.get(group.id)
    if (!group.collapsed && !running) return false
    group.collapsed = false
    if (running) clearTimeout(running)
    const handle = setTimeout(() => {
      this.groupTimers.delete(group.id)
      const current = this.groups.find((entry) => entry.id === group.id)
      if (!current) return
      current.collapsed = true
      this.emit()
    }, Math.max(300, Number(ms) || GROUP_PREVIEW_MS))
    // Der Timer darf den Prozess nicht am Beenden hindern.
    if (typeof handle.unref === 'function') handle.unref()
    this.groupTimers.set(group.id, handle)
    return true
  }

  /** Vorschau beenden, ohne die Gruppe anzufassen (z. B. bei Klick des Nutzers). */
  cancelGroupPreview(groupId) {
    const id = Number(groupId)
    const timer = this.groupTimers.get(id)
    if (!timer) return false
    clearTimeout(timer)
    this.groupTimers.delete(id)
    return true
  }

  cancelAllGroupPreviews() {
    for (const timer of this.groupTimers.values()) clearTimeout(timer)
    this.groupTimers.clear()
  }

  dockToGroup(tab, group) {
    const last = [...this.tabs].reverse().find((entry) => entry.groupId === group.id && entry.id !== tab.id)
    if (!last) return
    const from = this.indexOf(tab.id)
    if (from === -1) return
    this.tabs.splice(from, 1)
    const at = this.indexOf(last.id)
    this.tabs.splice(at === -1 ? from : at + 1, 0, tab)
  }

  updateGroup(groupId, patch = {}) {
    const group = this.groups.find((entry) => entry.id === Number(groupId))
    if (!group) return null
    if (typeof patch.name === 'string' && patch.name.trim()) group.name = patch.name.trim().slice(0, GROUP_NAME_MAX)
    if (GROUP_COLORS.includes(patch.color)) group.color = patch.color
    this.emit()
    return group
  }

  toggleGroupCollapsed(groupId) {
    const group = this.groups.find((entry) => entry.id === Number(groupId))
    if (!group) return null
    // Wer selbst klickt, behält das letzte Wort – kein spätes Zuklappen.
    this.cancelGroupPreview(group.id)
    group.collapsed = !group.collapsed
    this.emit()
    return group
  }

  membersOf(groupId) {
    return this.tabs.filter((tab) => tab.groupId === Number(groupId))
  }

  ungroupAll(groupId) {
    const group = this.groups.find((entry) => entry.id === Number(groupId))
    if (!group) return
    for (const tab of this.tabs) if (tab.groupId === group.id) tab.groupId = null
    this.pruneGroups()
    this.emit()
  }

  closeGroup(groupId) {
    const group = this.groups.find((entry) => entry.id === Number(groupId))
    if (!group) return
    for (const tab of [...this.tabs]) if (tab.groupId === group.id) this.close(tab.id)
    this.pruneGroups()
  }

  /** Leere Gruppen verschwinden von selbst – wie in Chrome. */
  pruneGroups() {
    this.groups = this.groups.filter((group) => {
      const keep = this.tabs.some((tab) => tab.groupId === group.id)
      if (!keep) this.cancelGroupPreview(group.id)
      return keep
    })
  }

  next() {
    if (this.tabs.length < 2) return
    const index = this.indexOf(this.activeId)
    const next = this.tabs[(index + 1) % this.tabs.length]
    if (next) this.activate(next.id)
  }

  prev() {
    if (this.tabs.length < 2) return
    const index = this.indexOf(this.activeId)
    const prev = this.tabs[(index - 1 + this.tabs.length) % this.tabs.length]
    if (prev) this.activate(prev.id)
  }

  selectIndex(number) {
    if (number >= 1 && number <= 8) {
      const tab = this.tabs[number - 1]
      if (tab) this.activate(tab.id)
      return
    }
    const last = this.tabs[this.tabs.length - 1]
    if (last) this.activate(last.id)
  }

  reorder(ids) {
    if (!Array.isArray(ids)) return
    const map = new Map(this.tabs.map((tab) => [tab.id, tab]))
    const ordered = []
    for (const id of ids) {
      const tab = map.get(Number(id))
      if (tab) {
        ordered.push(tab)
        map.delete(Number(id))
      }
    }
    for (const tab of this.tabs) if (map.has(tab.id)) ordered.push(tab)
    this.tabs = ordered
    this.keepGroupsTogether()
    this.emit()
  }

  /**
   * Gruppen bleiben ein Block: Verstreute Mitglieder rücken hinter das erste
   * Mitglied ihrer Gruppe. Der Tab-Streifen verhindert das schon beim Ziehen –
   * hier gilt es zusätzlich für jeden anderen Aufrufer von reorder().
   */
  keepGroupsTogether() {
    const result = []
    const placed = new Set()
    for (const tab of this.tabs) {
      if (!tab.groupId) {
        result.push(tab)
        continue
      }
      if (placed.has(tab.groupId)) continue
      placed.add(tab.groupId)
      for (const member of this.tabs) if (member.groupId === tab.groupId) result.push(member)
    }
    this.tabs = result
  }

  move(id, index) {
    const from = this.indexOf(id)
    if (from === -1) return
    const [tab] = this.tabs.splice(from, 1)
    const at = Math.max(0, Math.min(Number(index) || 0, this.tabs.length))
    this.tabs.splice(at, 0, tab)
    this.keepGroupsTogether()
    this.emit()
  }

  togglePin(id) {
    const tab = this.find(id)
    if (!tab) return
    tab.pinned = !tab.pinned
    if (tab.pinned) {
      // Angeheftete Tabs stehen vorn und gehören keiner Gruppe an – sonst
      // würde ihr Blocksplit die Gruppe auseinanderreißen.
      tab.groupId = null
      const from = this.indexOf(id)
      this.tabs.splice(from, 1)
      this.tabs.unshift(tab)
      this.pruneGroups()
      this.keepGroupsTogether()
    }
    this.emit()
  }

  toggleMute(id) {
    const tab = this.find(id)
    if (!tab || !tab.view) return
    const wc = tab.view.webContents
    const muted = !wc.isAudioMuted()
    wc.setAudioMuted(muted)
    tab.muted = muted
    this.emit()
  }

  /* -------------------------------------------------------------- Navigation */

  navigate(tab, rawInput) {
    if (!tab || !rawInput) return
    // view-source: kennt die Adress-Erkennung nicht – direkt an Chromium geben.
    if (/^view-source:/i.test(String(rawInput))) {
      const sourceUrl = String(rawInput).replace(/^view-source:/i, '')
      if (this.app.adultLock && this.app.adultLock.isBlocked(sourceUrl)) {
        this.showBlocked(tab, String(rawInput))
        return
      }
      tab.internal = false
      tab.error = null
      const sourceView = this.ensureView(tab)
      sourceView.webContents.loadURL(String(rawInput)).catch(() => {
        this.showError(tab, 'VIEWSOURCE', 'Quelltext nicht verfügbar', String(rawInput))
      })
      this.touch(tab)
      return
    }
    const target = normalizeInput(rawInput, this.settings.searchEngine, this.settings.customEngine, {
      strip: this.settings.stripTracking !== false
    })
    if (!target) return
    if (target.external) {
      this.app.openExternal(target.url)
      return
    }
    if (target.kind === 'url' && isInternalUrl(target.url)) {
      this.goInternal(tab)
      return
    }
    if (target.kind === 'url' && /^file:/i.test(target.url) && this.isPrivate) {
      // Dateien sind im privaten Fenster erlaubt, aber ohne Verlauf.
    }
    if (this.app.adultLock && this.app.adultLock.isBlocked(target.url)) {
      this.showBlocked(tab, target.url)
      return
    }
    const wasBlocked = !!tab.blockedUrl
    tab.internal = false
    tab.error = null
    tab.httpTry = null
    tab.blockedUrl = null
    // Sofort setzen: Die Oberfläche soll die neue Adresse zeigen, ohne auf das
    // erste Navigationsereignis zu warten.
    if (wasBlocked) {
      // Nach einer Sperrseite darf deren Titel nicht auf der nächsten Seite
      // stehen bleiben, wenn diese (noch) keinen eigenen Titel liefert.
      tab.title = hostOf(target.url) || 'Lädt…'
      tab.favicon = ''
    }
    tab.url = target.url
    tab.loading = true
    const view = this.ensureView(tab)
    view.webContents.loadURL(target.url).catch(() => {})
    this.touch(tab)
  }

  goInternal(tab) {
    if (!tab) return
    this.destroyView(tab)
    tab.internal = true
    tab.url = NEWTAB_URL
    tab.title = 'Neuer Tab'
    tab.favicon = ''
    tab.loading = false
    tab.error = null
    tab.blockedUrl = null
    tab.canGoBack = false
    tab.canGoForward = false
    this.shell.syncViews()
    this.emit()
  }

  back(id) {
    const wc = this.wcOf(id)
    if (!wc) return
    if (wc.navigationHistory && typeof wc.navigationHistory.canGoBack === 'function') {
      if (wc.navigationHistory.canGoBack()) wc.navigationHistory.goBack()
    } else if (wc.canGoBack()) {
      wc.goBack()
    }
  }

  forward(id) {
    const wc = this.wcOf(id)
    if (!wc) return
    if (wc.navigationHistory && typeof wc.navigationHistory.canGoForward === 'function') {
      if (wc.navigationHistory.canGoForward()) wc.navigationHistory.goForward()
    } else if (wc.canGoForward()) {
      wc.goForward()
    }
  }

  reload(id, { ignoreCache = false } = {}) {
    const tab = this.find(id)
    if (!tab) return
    if (tab.error && tab.error.url) {
      const url = tab.error.url
      tab.error = null
      this.navigate(tab, url)
      return
    }
    const wc = this.wcOf(id)
    if (!wc) return
    if (ignoreCache) wc.reloadIgnoringCache()
    else wc.reload()
  }

  stop(id) {
    const wc = this.wcOf(id)
    if (wc) wc.stop()
  }

  wcOf(id) {
    const tab = this.find(id)
    return tab && tab.view && !tab.view.webContents.isDestroyed() ? tab.view.webContents : null
  }

  /* ------------------------------------------------------------------- Zoom */

  applyZoom(tab, factor, { announce = true } = {}) {
    if (!tab || !tab.view) return
    const clamped = Math.min(3, Math.max(0.35, factor))
    tab.zoom = Math.round(clamped * 100) / 100
    tab.view.webContents.setZoomFactor(tab.zoom)
    const host = hostOf(tab.url)
    if (host && !this.isPrivate) {
      this.settings.zoom[host] = tab.zoom
      this.app.store.save()
    }
    if (!announce) return
    this.shell.send('toast', { text: `Zoom ${Math.round(tab.zoom * 100)} %`, tone: 'info' })
    this.emit()
  }

  zoom(id, direction) {
    const tab = this.find(id)
    if (!tab) return
    const steps = [0.5, 0.67, 0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3]
    const current = tab.zoom || 1
    let index = steps.findIndex((step) => step >= current - 0.001)
    if (index === -1) index = steps.length - 1
    if (direction === 'in') index = Math.min(steps.length - 1, index + 1)
    else if (direction === 'out') index = Math.max(0, index - 1)
    else index = steps.indexOf(1)
    this.applyZoom(tab, steps[index])
  }

  zoomFromHost(tab, host) {
    const saved = this.settings.zoom && this.settings.zoom[host]
    // Nur anwenden, wenn der Zoom wirklich abweicht – sonst gäbe es bei jeder
    // Navigation einen Hinweis und ein Neuzeichnen.
    if (saved && Math.abs(saved - (tab.zoom || 1)) > 0.01) this.applyZoom(tab, saved, { announce: false })
  }

  /* ------------------------------------------------------------------ Views */

  ensureView(tab) {
    if (tab.view && !tab.view.webContents.isDestroyed()) return tab.view
    const view = new WebContentsView({
      webPreferences: {
        partition: this.partition,
        preload: PAGE_PRELOAD,
        sandbox: true,
        contextIsolation: true,
        nodeIntegration: false,
        plugins: true,
        spellcheck: this.settings.spellcheck !== false,
        backgroundThrottling: true,
        safeDialogs: true,
        navigateOnDragDrop: false
      }
    })
    view.setBackgroundColor('#ffffff')
    // Stummschaltung ist Teil des Tabs (auch aus einem Snapshot), nicht nur
    // der gerade laufenden Webansicht.
    if (tab.muted) view.webContents.setAudioMuted(true)
    tab.view = view
    tab.suspended = false
    this.shell.attachView(view)
    this.wire(tab, view.webContents)
    return view
  }

  destroyView(tab) {
    if (!tab || !tab.view) return
    const view = tab.view
    tab.view = null
    try {
      this.shell.detachView(view)
    } catch {
      /* schon weg */
    }
    try {
      if (!view.webContents.isDestroyed()) view.webContents.close()
    } catch {
      /* egal */
    }
  }

  wire(tab, wc) {
    wc.setWindowOpenHandler((details) => this.handleWindowOpen(tab, details))

    wc.on('did-start-loading', () => {
      tab.loading = true
      this.emit()
    })

    wc.on('did-stop-loading', () => {
      tab.loading = false
      this.updateNav(tab)
      this.applyPendingScroll(tab)
      // Ein Tab, der mit offenem Reader eingeschlafen ist, bekommt ihn zurück.
      if (tab.readerReopen && !tab.suspended) {
        tab.readerReopen = false
        this.reopenReader(tab)
      }
      // Frischer Snapshot für die Vorschau – nur für den sichtbaren Tab.
      if (tab.id === this.activeId) this.schedulePreview(tab)
      this.emit()
    })

    wc.on('will-redirect', (event, url, isInPlace, isMainFrame) => {
      if (!this.app.adultLock || !this.app.adultLock.isBlocked(url)) return
      event.preventDefault()
      if (isMainFrame) this.showBlocked(tab, url)
    })

    wc.on('will-frame-navigate', (event, details) => {
      if (!details || details.isMainFrame) return
      if (this.app.adultLock && this.app.adultLock.isBlocked(details.url)) event.preventDefault()
    })

    wc.on('did-start-navigation', (event, url, isInPlace, isMainFrame) => {
      if (!isMainFrame) {
        // Sicherheitsnetz für Chromium-Versionen, die den Rahmenwechsel nicht
        // über will-frame-navigate melden: lieber die ruhige Sperrseite als
        // den gesperrten Rahmen sichtbar laden.
        if (this.app.adultLock && this.app.adultLock.isBlocked(url)) this.showBlocked(tab, url)
        return
      }
      this.setUrl(tab, url)
      tab.readerOpen = false
      tab.loading = true
      this.updateNav(tab)
      this.emit()
    })

    wc.on('did-navigate', (event, url) => {
      this.setUrl(tab, url)
      this.updateNav(tab)
      this.recordHistory(tab)
      this.emit()
    })

    wc.on('did-navigate-in-page', (event, url, isMainFrame) => {
      if (!isMainFrame) return
      this.setUrl(tab, url)
      this.updateNav(tab)
      this.recordHistory(tab)
      this.emit()
    })

    wc.on('page-title-updated', (event, title) => {
      tab.title = (title || tab.url || 'Neuer Tab').trim()
      if (!tab.internal && !tab.error) this.updateHistoryTitle(tab)
      this.emit()
    })

    wc.on('page-favicon-updated', (event, favicons) => {
      tab.favicon = Array.isArray(favicons) && favicons.length ? favicons[0] : ''
      this.emit()
    })

    wc.on('did-fail-load', (event, code, description, url, isMainFrame) => {
      if (!isMainFrame) return
      if (code === -3) return // abgebrochen (z. B. durch Weiterleitung)
      if (this.tryHttpFallback(tab, url, code)) return
      this.showError(tab, code, description, url)
    })

    wc.on('render-process-gone', (event, details) => {
      this.showError(tab, 'CRASH', details.reason || 'abgestürzt', tab.url)
    })

    wc.on('unresponsive', () => {
      this.shell.send('toast', { text: 'Die Seite reagiert nicht mehr.', tone: 'warn' })
    })

    wc.on('media-started-playing', () => {
      tab.audible = true
      this.emit()
    })

    wc.on('media-paused', () => {
      tab.audible = false
      this.emit()
    })

    wc.on('context-menu', (event, params) => {
      this.app.menus.showPageMenu(this.shell, tab, params)
    })

    wc.on('before-input-event', (event, input) => {
      this.app.shortcuts.handleEvent(this.shell, event, input)
    })

    wc.on('focus', () => {
      const pane = this.splitId === tab.id ? 'split' : this.activeId === tab.id ? 'main' : null
      if (pane && this.activePane !== pane) {
        this.activePane = pane
        this.emit()
      }
    })

    wc.on('zoom-changed', (event, direction) => {
      this.zoom(tab.id, direction)
    })

    wc.on('enter-html-full-screen', () => {
      this.shell.setChromeHidden(true)
      if (this.shell.win && !this.shell.win.isFullScreen()) this.shell.win.setFullScreen(true)
    })

    wc.on('leave-html-full-screen', () => {
      this.shell.setChromeHidden(false)
      if (this.shell.win && this.shell.win.isFullScreen()) this.shell.win.setFullScreen(false)
    })

    wc.on('will-prevent-unload', (event) => {
      // Wie Chrome: Verlassen erlauben, statt den Nutzer festzuhalten.
      event.preventDefault()
    })

    wc.on('will-navigate', (event, url) => {
      this.handleWillNavigate(tab, event, url)
    })

    wc.on('found-in-page', (event, result) => {
      this.shell.onFoundInPage(result)
    })

    wc.on('dom-ready', () => {
      const css = this.app.shield.cosmeticCss()
      if (css && this.app.shield.isEnabledForUrl(wc.getURL())) {
        wc.insertCSS(css).catch(() => {})
      }
    })

    wc.once('destroyed', () => {
      if (tab.view && tab.view.webContents === wc) tab.view = null
    })
  }

  setUrl(tab, url) {
    if (!url) return
    if (tab.blockedUrl && /\/blocked\.html(?:[?#]|$)/.test(url)) return
    if (tab.error && tab.error.url && url.startsWith('file:')) return
    if (url.startsWith('file:') && url.includes('error.html')) return
    if (tab.error && tab.error.url === url) tab.error = null
    tab.blockedUrl = null
    tab.url = url
    if (isHttpUrl(url)) {
      const host = hostOf(url)
      if (host) this.zoomFromHost(tab, host)
    }
  }

  updateNav(tab) {
    const wc = tab.view && !tab.view.webContents.isDestroyed() ? tab.view.webContents : null
    if (!wc) return
    if (wc.navigationHistory && typeof wc.navigationHistory.canGoBack === 'function') {
      tab.canGoBack = wc.navigationHistory.canGoBack()
      tab.canGoForward = wc.navigationHistory.canGoForward()
    } else {
      tab.canGoBack = wc.canGoBack()
      tab.canGoForward = wc.canGoForward()
    }
  }

  /* --------------------------------------------------------------- HTTPS zuerst */

  handleWillNavigate(tab, event, url) {
    if (this.app.adultLock && this.app.adultLock.isBlocked(url)) {
      event.preventDefault()
      this.showBlocked(tab, url)
      return
    }
    if (/^(mailto|tel|sms|callto|webcal|magnet):/i.test(url)) {
      event.preventDefault()
      this.app.openExternal(url)
      return
    }
    if (!this.settings.httpsFirst) return
    if (!/^http:\/\//i.test(url)) return
    const host = hostOf(url)
    if (!host) return
    if (/^(localhost|127\.|0\.0\.0\.0|\[::1\])/i.test(host)) return
    if ((this.settings.httpOnlyHosts || []).includes(host)) return
    tab.httpTry = { host, from: url }
    event.preventDefault()
    this.navigate(tab, url.replace(/^http:/i, 'https:'))
  }

  tryHttpFallback(tab, url, code) {
    if (!tab.httpTry) return false
    if (!/^https:/i.test(url)) return false
    if (!HTTP_FALLBACK_CODES.has(code)) return false
    const { host, from } = tab.httpTry
    tab.httpTry = null
    const list = new Set(this.settings.httpOnlyHosts || [])
    list.add(host)
    this.settings.httpOnlyHosts = [...list].slice(-500)
    this.app.store.save()
    this.navigate(tab, from)
    return true
  }

  /* ------------------------------------------------------------ Fehler/Seiten */

  /**
   * Zurück von der Sperrseite: immer zur Startseite. Ein Schließen der
   * Ansicht würde den Tab nicht verlassen. Die eigene History der blockierten
   * Ansicht ist unbrauchbar: Sie kann wieder auf die gesperrte Adresse zeigen.
   */
  backFromBlocked(id) {
    const tab = this.find(Number(id))
    if (!tab || !tab.blockedUrl) return false
    // Die Startseite ist der sichere, immer erreichbare Rückweg. Die eigene
    // History der blockierten Ansicht kann auf die gesperrte Adresse zeigen.
    this.goInternal(tab)
    return true
  }

  /** Lokale, ruhige Sperrseite – ohne Seiteninhalt und ohne Verlaufseintrag. */
  showBlocked(tab, url) {
    if (!tab) return
    tab.internal = false
    tab.error = null
    tab.loading = false
    tab.httpTry = null
    tab.blockedUrl = String(url || '')
    tab.title = 'Gesperrt'
    tab.favicon = ''
    tab.url = String(url || '')
    const view = this.ensureView(tab)
    view.webContents.loadFile(BLOCKED_PAGE).catch(() => {})
    this.updateNav(tab)
    this.touch(tab)
    this.emit()
  }

  showError(tab, code, description, url) {
    if (!tab || !tab.view) return
    tab.error = { code, description, url }
    tab.loading = false
    const target = url || tab.url
    tab.view.webContents
      .loadFile(ERROR_PAGE, {
        query: {
          code: String(code),
          description: String(description || ''),
          url: String(target || '')
        }
      })
      .catch(() => {})
    this.updateNav(tab)
    this.emit()
  }

  /* ------------------------------------------------------------- Neue Fenster */

  handleWindowOpen(tab, details) {
    const url = details.url || ''
    if (this.app.adultLock && this.app.adultLock.isBlocked(url)) {
      this.showBlocked(tab, url)
      return { action: 'deny' }
    }
    if (/^(mailto|tel|sms|callto|webcal):/i.test(url)) {
      this.app.openExternal(url)
      return { action: 'deny' }
    }
    if (details.disposition === 'new-window' || (details.features && details.features.includes('width='))) {
      return {
        action: 'allow',
        overrideBrowserWindowOptions: {
          width: 520,
          height: 700,
          autoHideMenuBar: true,
          backgroundColor: '#ffffff',
          webPreferences: {
            partition: this.partition,
            contextIsolation: true,
            nodeIntegration: false,
            sandbox: true
          }
        }
      }
    }
    const background = details.disposition === 'background-tab'
    this.create({
      url: url || NEWTAB_URL,
      index: this.indexOf(tab.id) + 1,
      activate: !background
    })
    return { action: 'deny' }
  }

  /* ----------------------------------------------------------------- Verlauf */

  recordHistory(tab) {
    if (this.isPrivate) return
    if (!tab.url || tab.internal || tab.error || tab.blockedUrl) return
    if (!isHttpUrl(tab.url)) return
    const history = this.app.store.data.history
    const entry = {
      url: tab.url,
      title: tab.title || tab.url,
      visitedAt: Date.now(),
      visits: 1
    }
    const previous = history[history.length - 1]
    if (previous && previous.url === entry.url) {
      previous.visitedAt = entry.visitedAt
      previous.title = entry.title
      previous.visits = (previous.visits || 1) + 1
    } else {
      history.push(entry)
      if (history.length > HISTORY_LIMIT) history.splice(0, history.length - HISTORY_LIMIT)
    }
    this.app.store.save()
  }

  updateHistoryTitle(tab) {
    if (this.isPrivate || tab.blockedUrl) return
    const history = this.app.store.data.history
    for (let index = history.length - 1; index >= Math.max(0, history.length - 6); index -= 1) {
      if (history[index].url === tab.url) {
        history[index].title = tab.title
        this.app.store.save()
        return
      }
    }
  }

  /* --------------------------------------------------------------- Speichern */

  /** Alles, was die Oberfläche über die Tabs wissen muss. */
  /**
   * Gruppen für die Sitzung: Eine laufende Aufklapp-Vorschau ist kein
   * Nutzerwunsch – nach einem Neustart ist die Gruppe wieder zu.
   */
  sessionGroups() {
    return this.groups.map((group) => ({
      ...group,
      collapsed: this.groupTimers.has(group.id) ? true : group.collapsed
    }))
  }

  serialize() {
    return this.tabs.map((tab) => ({
      id: tab.id,
      url: tab.internal ? NEWTAB_URL : (tab.error && tab.error.url) || tab.url,
      title: tab.internal ? 'Neuer Tab' : tab.title || tab.url,
      favicon: tab.favicon || '',
      loading: !!tab.loading,
      canGoBack: !!tab.canGoBack,
      canGoForward: !!tab.canGoForward,
      muted: !!tab.muted,
      audible: !!tab.audible && !tab.muted,
      pinned: !!tab.pinned,
      groupId: tab.groupId || null,
      suspended: !!tab.suspended,
      internal: !!tab.internal,
      zoom: tab.zoom || 1,
      reader: !!tab.readerOpen,
      hasPreview: !!tab.preview,
      error: !!tab.error
    }))
  }

  /** Kurzform für die Sitzung (wird beim nächsten Start wieder geöffnet). */
  snapshot() {
    const splitIndex = this.splitId ? this.indexOf(this.splitId) : -1
    return {
      tabs: this.serialize().map((tab) => ({
        id: tab.id,
        url: tab.url,
        title: tab.title,
        pinned: tab.pinned,
        groupId: tab.groupId
      })),
      groups: this.groups.map((group) => ({ ...group })),
      activeIndex: Math.max(0, this.indexOf(this.activeId)),
      splitIndex: splitIndex >= 0 ? splitIndex : null,
      splitRatio: Math.min(0.75, Math.max(0.25, Number(this.shell.splitRatio) || 0.5)),
      activePane: this.splitId ? this.activePane : 'main'
    }
  }

  /* ---------------------------------------------------------- Arbeitsbereiche */

  /** Vollständiger Stand eines Arbeitsbereichs (inkl. Split und Scrollposition). */
  workspaceSession() {
    const splitIndex = this.splitId ? this.indexOf(this.splitId) : -1
    return {
      tabs: this.tabs.map((tab) => ({
        url: tab.internal ? NEWTAB_URL : (tab.error && tab.error.url) || tab.suspendedUrl || tab.url,
        title: tab.internal ? 'Neuer Tab' : tab.title || tab.url,
        pinned: !!tab.pinned,
        groupId: tab.groupId || null,
        muted: !!tab.muted,
        suspended: !!tab.suspended,
        scrollX: tab.scrollX || 0,
        scrollY: tab.scrollY || 0,
        reader: !!(tab.readerOpen || tab.readerReopen),
        readerScroll: tab.readerScroll || 0
      })),
      groups: this.sessionGroups(),
      activeIndex: Math.max(0, this.indexOf(this.activeId)),
      splitIndex: splitIndex >= 0 ? splitIndex : null,
      splitRatio: Math.min(0.75, Math.max(0.25, Number(this.shell.splitRatio) || 0.5)),
      activePane: this.splitId ? this.activePane : 'main',
      savedAt: Date.now()
    }
  }

  /** Einen gespeicherten Arbeitsbereich übernehmen – ohne Neustart. */
  loadSession(session = {}) {
    this.cancelAllGroupPreviews()
    for (const tab of this.tabs) {
      if (tab.previewTimer) clearTimeout(tab.previewTimer)
      this.destroyView(tab)
    }
    this.tabs = []
    this.groups = []
    this.activeId = null
    this.splitId = null
    this.activePane = 'main'
    this.seq = 0
    this.closed = []

    this.restoreGroups(Array.isArray(session.groups) ? session.groups : [])
    const list = Array.isArray(session.tabs) && session.tabs.length ? session.tabs : [{ url: NEWTAB_URL }]
    const splitIndex = Number.isInteger(session.splitIndex) ? session.splitIndex : -1
    let activeIndex = Number.isInteger(session.activeIndex) ? session.activeIndex : list.findIndex((entry) => entry && entry.active)
    if (activeIndex < 0 || activeIndex >= list.length) activeIndex = 0

    let activeTab = null
    list.forEach((entry, index) => {
      const url = (entry && entry.url) || NEWTAB_URL
      const tab = this.create({
        url,
        activate: false,
        pinned: !!(entry && entry.pinned),
        title: (entry && entry.title) || '',
        groupId: (entry && entry.groupId) || null,
        muted: !!(entry && entry.muted),
        scrollX: (entry && entry.scrollX) || 0,
        scrollY: (entry && entry.scrollY) || 0,
        // Der aktive Tab und der Split-Tab werden geladen, der Rest wartet.
        lazy: index !== activeIndex && index !== splitIndex,
        suspended: !!(entry && entry.suspended),
        reader: !!(entry && entry.reader),
        readerScroll: Number(entry && entry.readerScroll) || 0
      })
      if (index === activeIndex) activeTab = tab
    })

    const active = activeTab || this.tabs[0]
    this.activeId = active ? active.id : null
    if (active && active.suspended) this.restore(active)
    const splitTab = splitIndex >= 0 ? this.tabs[splitIndex] : null
    if (splitTab && splitTab.id !== this.activeId) {
      this.splitId = splitTab.id
      this.activePane = session.activePane === 'split' ? 'split' : 'main'
      if (Number.isFinite(session.splitRatio)) {
        this.shell.splitRatio = Math.min(0.75, Math.max(0.25, session.splitRatio))
      }
      if (splitTab.suspended) this.restore(splitTab)
    }
    this.shell.syncViews()
    this.emit()
  }

  /* --------------------------------------------------------------- Einfrieren */

  startSuspender() {
    if (this._suspendInterval) clearInterval(this._suspendInterval)
    this._suspendInterval = setInterval(() => {
      this.suspendIdleTabs().catch(() => {})
    }, 60000)
    if (typeof this._suspendInterval.unref === 'function') this._suspendInterval.unref()
  }

  /**
   * Alle paar Sekunden einen frischen Snapshot des sichtbaren Tabs. Der
   * Wegwechsel-Versuch allein ist knapp: dort wird die Ansicht kurz danach
   * verdeckt, und ein leeres Bild wäre nutzlos.
   */
  startPreviewTicker() {
    if (this._previewInterval) clearInterval(this._previewInterval)
    this._previewInterval = setInterval(() => {
      if (!previewsEnabled(this.settings)) return
      this.capturePreview(this.active)
    }, 8000)
    if (typeof this._previewInterval.unref === 'function') this._previewInterval.unref()
  }

  stopSuspender() {
    if (this._suspendInterval) clearInterval(this._suspendInterval)
    this._suspendInterval = null
    if (this._previewInterval) clearInterval(this._previewInterval)
    this._previewInterval = null
    this.cancelAllGroupPreviews()
  }

  async suspendIdleTabs() {
    if (!this.settings.suspendTabs) return
    const minutes = Math.max(5, Number(this.settings.suspendAfterMinutes) || 30)
    const limit = minutes * 60000
    const now = Date.now()
    let changed = false
    for (const tab of [...this.tabs]) {
      if (tab.id === this.activeId || tab.id === this.splitId) continue
      if (tab.internal || tab.suspended || !tab.view) continue
      if (tab.pinned) continue
      if (now - tab.lastActive < limit) continue
      const wc = tab.view.webContents
      if (wc.isDestroyed() || wc.isCurrentlyAudible()) continue
      // Auch der automatische Schlaf holt den letzten Reader-Stand aus der
      // Seite, nicht nur der ausdrückliche Befehl.
      if (await this.suspendFlushed(tab)) changed = true
    }
    if (changed) this.emit()
  }

  /** Den echten Scrollstand des Readers aus der Seite holen. */
  async captureReaderScroll(tab) {
    if (!tab || !tab.readerOpen || !tab.view || tab.view.webContents.isDestroyed()) return
    try {
      const value = await Promise.race([
        tab.view.webContents.executeJavaScript('(() => { const root = document.getElementById("nova-reader"); return root ? root.scrollTop : null })()', true),
        new Promise((resolve) => setTimeout(() => resolve(null), 300))
      ])
      if (Number.isFinite(Number(value))) tab.readerScroll = Math.max(0, Number(value))
    } catch {
      /* Seite schon weg – der letzte gemeldete Stand bleibt */
    }
  }

  /** Schlafen legen, aber vorher den Reader-Stand flushen. */
  async suspendFlushed(tab) {
    if (!tab || !tab.view) return false
    if (tab.readerOpen) await this.captureReaderScroll(tab)
    return this.suspend(tab)
  }

  suspend(tab) {
    if (!tab || !tab.view) return false
    // Aktive, sichtbare, angeheftete oder hörbare Tabs bleiben geladen.
    if (tab.id === this.activeId || tab.id === this.splitId) return false
    if (tab.pinned || tab.internal) return false
    const wc = tab.view.webContents
    if (wc.isDestroyed() || wc.isCurrentlyAudible()) return false
    tab.suspendedUrl = wc.getURL() || tab.url
    if (tab.suspendedUrl && tab.suspendedUrl !== NEWTAB_URL) tab.url = tab.suspendedUrl
    // Der Reader gehört nicht zur schlafenden Seite; nach dem Aufwachen wird
    // er mit derselben Wahl und Leseposition wieder geöffnet.
    if (tab.readerOpen) {
      tab.readerReopen = true
      tab.readerOpen = false
    }
    this.destroyView(tab)
    tab.suspended = true
    tab.loading = false
    this.shell.syncViews()
    this.emit()
    return true
  }

  restore(tab) {
    if (!tab) return
    const url = tab.suspendedUrl || tab.url
    tab.suspended = false
    // Scrollposition erst nach dem Laden setzen.
    if (tab.scrollX || tab.scrollY) tab.pendingScroll = { x: tab.scrollX || 0, y: tab.scrollY || 0 }
    if (!url || isInternalUrl(url)) {
      this.goInternal(tab)
      return
    }
    this.navigate(tab, url)
  }

  markScroll(id, x, y) {
    const tab = this.find(Number(id))
    if (!tab) return
    tab.scrollX = Math.max(0, Number(x) || 0)
    tab.scrollY = Math.max(0, Number(y) || 0)
    // Auch ohne Tab-Wechsel sichern: Nach einem Absturz soll die zuletzt
    // bekannte Scrollposition im Arbeitsbereich stehen.
    this.shell.scheduleWorkspaceSave?.()
  }

  applyPendingScroll(tab) {
    if (!tab || !tab.pendingScroll) return
    const pending = tab.pendingScroll
    tab.pendingScroll = null
    if (!pending.x && !pending.y) return
    const wc = this.wcOf(tab.id)
    if (!wc) return
    wc.executeJavaScript(`window.scrollTo(${Math.round(pending.x)}, ${Math.round(pending.y)})`, true).catch(() => {})
  }

  /* -------------------------------------------------------------------- Misc */

  emit() {
    this.shell.scheduleBroadcast()
    this.shell.scheduleWorkspaceSave?.()
  }

  get count() {
    return this.tabs.length
  }
}

module.exports = { TabManager, NEWTAB_URL, GROUP_COLORS, GROUP_COLOR_NAMES }
