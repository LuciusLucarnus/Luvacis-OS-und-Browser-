'use strict'

/**
 * Dienst-Tests für den Kopierverlauf. Electron wird durch eine kleine Attrappe
 * ersetzt; damit lassen sich private Fenster, Frame-Domains, leere Marken und
 * fremde Bilder ohne laufende Oberfläche prüfen.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const Module = require('node:module')
const { hash } = require('../src/main/lib/clipboard-history')

const state = { text: '', image: null }
const fakeClipboard = {
  async readText() {
    return state.text
  },
  async read() {
    return []
  },
  async writeText(value) {
    state.text = value
  },
  async write() {
    state.text = ''
  }
}
const fakeElectron = {
  clipboard: fakeClipboard,
  ClipboardItem: class ClipboardItem {
    constructor(types) {
      this.types = types
    }
  },
  nativeImage: {
    createFromBuffer: () => null,
    createFromDataURL: () => null
  }
}

const originalLoad = Module._load
Module._load = function load(request, parent, isMain) {
  if (request === 'electron') return fakeElectron
  return originalLoad.call(this, request, parent, isMain)
}
let ClipboardHistory
try {
  ;({ ClipboardHistory } = require('../src/main/clipboard'))
} finally {
  Module._load = originalLoad
}

function setup({ privateWindow = false } = {}) {
  state.image = null
  const tab = { id: 7, url: 'https://seite.example/a', title: 'Seite A' }
  const shell = {
    id: 1,
    isPrivate: privateWindow,
    isApp: false,
    tabs: {
      active: tab,
      find(id) {
        return id === tab.id ? tab : null
      }
    }
  }
  const data = {
    settings: { clipboardHistory: true, clipboardBlocklist: [] },
    clipboardHistory: []
  }
  const app = {
    windows: [shell],
    activeShell: shell,
    store: { data, save() {} },
    broadcasts: 0,
    broadcastAll() {
      this.broadcasts += 1
    }
  }
  const service = new ClipboardHistory({ app })
  service.readText = async () => state.text
  service.readImage = async () => state.image
  return { service, shell, tab, app, data }
}

async function pageCopy(ctx, text, url = ctx.tab.url) {
  state.text = text
  ctx.service.noteCopy(ctx.shell, ctx.tab, { text, title: ctx.tab.title, url })
  await ctx.service.pollOnce()
}

test('Dienst speichert Seitentext exakt und meldet die Änderung', async () => {
  state.text = ''
  const ctx = setup()
  const text = '  leading\nline  '
  await pageCopy(ctx, text)
  assert.equal(ctx.data.clipboardHistory.length, 1)
  assert.equal(ctx.data.clipboardHistory[0].text, text)
  assert.equal(ctx.data.clipboardHistory[0].host, 'seite.example')
  assert.equal(ctx.app.broadcasts, 1)
})

test('Private Fenster und leere Kopiermarken erzeugen keinen Eintrag', async () => {
  state.text = ''
  const privateCtx = setup({ privateWindow: true })
  await pageCopy(privateCtx, 'privat')
  assert.equal(privateCtx.data.clipboardHistory.length, 0)

  const ctx = setup()
  state.text = 'fremder Text'
  ctx.service.noteCopy(ctx.shell, ctx.tab, { text: '', title: ctx.tab.title, url: ctx.tab.url })
  await ctx.service.pollOnce()
  assert.equal(ctx.data.clipboardHistory.length, 0)
})

test('Vertrauliche Marke und blockierter Frame bleiben draußen', async () => {
  state.text = ''
  const sensitive = setup()
  state.text = 'geheim'
  sensitive.service.noteCopy(sensitive.shell, sensitive.tab, {
    text: 'geheim',
    sensitive: true,
    url: sensitive.tab.url
  })
  await sensitive.service.pollOnce()
  assert.equal(sensitive.data.clipboardHistory.length, 0)

  const blocked = setup()
  blocked.data.settings.clipboardBlocklist = ['bank.example']
  await pageCopy(blocked, 'Banktext', 'https://bank.example/iframe')
  assert.equal(blocked.data.clipboardHistory.length, 0)

  const allowed = setup()
  await pageCopy(allowed, 'erlaubt', 'https://portal.example/iframe')
  assert.equal(allowed.data.clipboardHistory.length, 1)
  assert.equal(allowed.data.clipboardHistory[0].host, 'portal.example')
})

test('Bilder nur mit belegter Herkunft; fremde Bilder werden ignoriert', async () => {
  state.text = ''
  const png = Buffer.from('fake-png')
  const image = {
    image: {
      getSize: () => ({ width: 10, height: 10 }),
      resize: () => ({ toDataURL: () => 'data:image/png;base64,AAAA' })
    },
    png,
    hash: hash(png)
  }
  const foreign = setup()
  state.image = image
  await foreign.service.pollOnce()
  assert.equal(foreign.data.clipboardHistory.length, 0)

  state.image = null
  await foreign.service.pollOnce()
  foreign.service.noteImageCopy(foreign.shell, foreign.tab, {
    mediaType: 'image',
    pageURL: 'https://seite.example/a',
    srcURL: 'https://seite.example/bild.png'
  })
  state.image = image
  await foreign.service.pollOnce()
  assert.equal(foreign.data.clipboardHistory.length, 1)
  assert.equal(foreign.data.clipboardHistory[0].kind, 'image')

  const blocked = setup()
  blocked.data.settings.clipboardBlocklist = ['bank.example']
  blocked.service.noteImageCopy(blocked.shell, blocked.tab, {
    mediaType: 'image',
    pageURL: 'https://bank.example/frame',
    srcURL: 'https://bank.example/bild.png'
  })
  assert.equal(blocked.service.imageMark, null)
})

test('Eine eigene Kopie wird nur einmal übersprungen, nicht drei Sekunden lang', async () => {
  state.text = ''
  const ctx = setup()
  await pageCopy(ctx, 'erster Text')
  const entry = ctx.data.clipboardHistory[0]

  await ctx.service.copy(entry.id)
  await ctx.service.pollOnce()
  assert.equal(ctx.data.clipboardHistory.length, 1)

  await pageCopy(ctx, 'nächster Text')
  assert.equal(ctx.data.clipboardHistory.length, 2)
})

test('Löschen leert den Verlauf und meldet die Änderung', async () => {
  state.text = ''
  const ctx = setup()
  await pageCopy(ctx, 'etwas')
  const before = ctx.app.broadcasts
  const result = await ctx.service.clear()
  assert.equal(result.ok, true)
  assert.equal(ctx.data.clipboardHistory.length, 0)
  assert.equal(ctx.app.broadcasts, before + 1)
})
