'use strict'

/**
 * Dienst-Tests für EVE. Kein Netz: fetch ist eine Attrappe. Damit sind
 * Chatablage, Key-Trennung, Endpoint und Fehlerpfad reproduzierbar.
 */
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const Module = require('node:module')
const { Store } = require('../src/main/lib/store')
const { buildContext } = require('../src/main/lib/eve')

const safeStorage = {
  available: true,
  encrypted: [],
  isEncryptionAvailable() {
    return this.available
  },
  encryptString(value) {
    const buffer = Buffer.from(`enc:${value}`).toString('base64')
    this.encrypted.push(buffer)
    return buffer
  },
  decryptString(buffer) {
    const text = Buffer.from(buffer.toString('utf8'), 'base64').toString('utf8')
    return text.startsWith('enc:') ? text.slice(4) : ''
  }
}

const originalLoad = Module._load
Module._load = function load(request, parent, isMain) {
  if (request === 'electron') return { safeStorage }
  return originalLoad.call(this, request, parent, isMain)
}
let Eve
try {
  ;({ Eve } = require('../src/main/eve'))
} finally {
  Module._load = originalLoad
}

function setup({ fetchImpl = null, available = true } = {}) {
  safeStorage.available = available
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'nova-eve-'))
  const file = path.join(dir, 'nova.json')
  const store = new Store({ file, defaults: { eve: {}, eveChats: [], notes: '', settings: {} }, debounceMs: 1 })
  const calls = []
  const fakeFetch = fetchImpl || (async (url, options) => {
    calls.push({ url, options, body: JSON.parse(options.body) })
    return { ok: true, async json() { return { choices: [{ message: { content: 'Lokale Antwort' } }] } } }
  })
  const app = { broadcastAll() {} }
  const eve = new Eve({ app, store, fetchImpl: fakeFetch, safeStorageImpl: safeStorage })
  return { eve, store, file, dir, calls }
}

test('EVE speichert Endpoint und Modell, aber keinen Key im Klartext', () => {
  const { eve, store, file } = setup({ available: true })
  const saved = eve.configure({ endpoint: 'http://127.0.0.1:11434', model: 'llama3.1:8b', key: 'streng-geheim' })
  assert.equal(saved.ok, true)
  assert.equal(eve.config().endpoint, 'http://127.0.0.1:11434')
  assert.equal(eve.config().model, 'llama3.1:8b')
  assert.equal(eve.config().hasKey, true)
  assert.equal(eve.config().keyStored, true)
  store.flush()
  const raw = fs.readFileSync(file, 'utf8')
  assert.equal(raw.includes('streng-geheim'), false)
  assert.equal(fs.readFileSync(path.join(path.dirname(file), 'eve-key.bin'), 'utf8').includes('streng-geheim'), false)
  assert.equal(eve.configure({ key: '' }).ok, true)
  assert.equal(eve.config().hasKey, false)
})

test('EVE ohne Schlüsselbund behält den Key nur im Speicher', () => {
  const { eve, store, file } = setup({ available: false })
  const result = eve.configure({ key: 'nur-im-ram' })
  assert.equal(result.ok, true)
  assert.match(result.warning, /Schlüsselbund/)
  assert.equal(result.config.hasKey, true)
  store.flush()
  assert.equal(fs.readFileSync(file, 'utf8').includes('nur-im-ram'), false)
  assert.equal(fs.existsSync(path.join(path.dirname(file), 'eve-key.bin')), false)
})

test('EVE baut und speichert einen Chat und löscht ihn lokal', async () => {
  const { eve, calls } = setup()
  const context = buildContext({ title: 'Seite', url: 'https://example.org/', text: 'Seitentext', selection: 'Auswahl' })
  const result = await eve.ask({ prompt: 'Was steht hier?', context })
  assert.equal(result.ok, true)
  assert.equal(result.chat.messages[0].role, 'user')
  assert.equal(result.chat.messages[1].content, 'Lokale Antwort')
  assert.equal(calls.length, 1)
  assert.equal(calls[0].url, 'http://localhost:11434/v1/chat/completions')
  assert.equal(calls[0].body.model, 'llama3.1:8b')
  assert.match(calls[0].body.messages[0].content, /Seitentext/)
  assert.equal(eve.listChats().length, 1)
  assert.equal(eve.deleteChat(result.chatId).ok, true)
  assert.equal(eve.listChats().length, 0)
})

test('EVE liefert bei fehlendem Modell einen klaren, sicheren Fehler', async () => {
  const { eve } = setup({
    fetchImpl: async () => {
      throw new Error('connect ECONNREFUSED')
    }
  })
  const result = await eve.ask({ prompt: 'Hallo', context: {} })
  assert.equal(result.ok, false)
  assert.match(result.error, /Ollama/)
  assert.match(result.error, /localhost:11434/)
  assert.equal(result.chat.messages.length, 1)
  assert.equal(result.chat.messages[0].role, 'user')
})

test('EVE exportiert einen Chat mit der Seite als Markdown', async () => {
  const { eve } = setup()
  const context = buildContext({ title: 'Seite', url: 'https://example.org/seite', text: 'Inhalt' })
  const result = await eve.ask({ prompt: 'Was steht hier?', context })
  assert.equal(result.ok, true)
  const exported = eve.exportChat(result.chatId, { format: 'markdown' })
  assert.equal(exported.ok, true)
  assert.equal(exported.extension, 'md')
  assert.match(exported.content, /Quelle: https:\/\/example.org\/seite/)
  assert.match(exported.content, /Was steht hier\?/)
  assert.match(exported.content, /Lokale Antwort/)
  assert.match(eve.getChat(result.chatId).url, /example\.org/)
})

test('EVE speichert eine Antwort als lokale Notiz', async () => {
  const { eve, store } = setup()
  const saved = eve.saveNote({ text: 'Antworttext', title: 'Seite', url: 'https://example.org/' })
  assert.equal(saved.ok, true)
  assert.match(store.data.notes, /## EVE · Seite/)
      assert.match(store.data.notes, /Antworttext/)
})

test('EVE exportiert denselben Chat auch als reinen Text', async () => {
  const { eve } = setup()
  const result = await eve.ask({ prompt: 'Hallo', context: buildContext({ url: 'https://example.org/x' }) })
  const exported = eve.exportChat(result.chatId, { format: 'text' })
  assert.equal(exported.extension, 'txt')
  assert.doesNotMatch(exported.content, /^# /)
  assert.match(exported.content, /Lokale Antwort/)
})
