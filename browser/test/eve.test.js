'use strict'

/**
 * EVE ohne Netz: Kontext, Nachrichten, Endpoint und Tastenweg.
 */
const test = require('node:test')
const assert = require('node:assert/strict')
const { commandFor } = require('../src/main/lib/shortcuts')
const {
  DEFAULT_ENDPOINT,
  DEFAULT_MODEL,
  TEXT_LIMIT,
  PAGE_TEXT_LIMIT,
  sanitizeEndpoint,
  chatUrl,
  buildContext,
  buildMessages,
  parseReply,
  toggleEveSidebar
} = require('../src/main/lib/eve')

test('EVE: Endpoint und Chat-Pfad sind eindeutig', () => {
  assert.equal(DEFAULT_ENDPOINT, 'http://localhost:11434')
  assert.equal(DEFAULT_MODEL, 'llama3.1:8b')
  assert.equal(sanitizeEndpoint('localhost:11434'), 'http://localhost:11434')
  assert.equal(sanitizeEndpoint('https://api.example.org/v1/'), 'https://api.example.org/v1')
  assert.equal(sanitizeEndpoint('ftp://example.org'), '')
  assert.equal(sanitizeEndpoint('http://user:pass@example.org'), '')
  assert.equal(chatUrl('http://localhost:11434'), 'http://localhost:11434/v1/chat/completions')
  assert.equal(chatUrl('http://localhost:11434/v1'), 'http://localhost:11434/v1/chat/completions')
  assert.equal(chatUrl('https://api.example.org/v1/chat/completions'), 'https://api.example.org/v1/chat/completions')
})

test('EVE: Kontext begrenzt Seitentext und nimmt Tabs auf Wunsch mit', () => {
  const context = buildContext({
    title: 'Titel',
    url: 'https://example.org/a',
    selection: 'markiert',
    text: 'x'.repeat(PAGE_TEXT_LIMIT + 50),
    tabs: Array.from({ length: 25 }, (_, index) => ({ id: index, title: `Tab ${index}`, url: `https://example.org/${index}` }))
  })
  assert.equal(context.title, 'Titel')
  assert.equal(context.selection, 'markiert')
  assert.equal(context.textTruncated, true)
  assert.ok(context.text.length > TEXT_LIMIT)
  assert.ok(Buffer.byteLength(context.text, 'utf8') <= PAGE_TEXT_LIMIT)
  assert.equal(context.tabs.length, 20)
  const messages = buildMessages({ context, prompt: 'Was steht hier?', chat: { messages: [] } })
  assert.equal(messages[0].role, 'system')
  assert.match(messages[0].content, /Markierter Text/)
  assert.match(messages[0].content, /Offene Tabs/)
  assert.equal(messages.at(-1).role, 'user')
})

test('EVE: Schnellaktion nutzt die Markierung und antwortet ohne Treffer leer', () => {
  const context = buildContext({ text: 'Ganze Seite', selection: 'Nur Auswahl' })
  const explain = buildMessages({ context, action: 'explain' })
  assert.match(explain.at(-1).content, /Nur Auswahl/)
  assert.match(explain.at(-1).content, /Erkläre/)
  assert.equal(parseReply({ choices: [{ message: { content: 'Antwort' } }] }), 'Antwort')
  assert.equal(parseReply({ message: { content: 'Ollama' } }), 'Ollama')
  assert.equal(parseReply({}), '')
})

test('EVE: Alt+E und der Seitenleisten-Zustand schalten das Panel', () => {
  assert.equal(commandFor({ type: 'keyDown', alt: true, key: 'e' }), 'eve.toggle')
  assert.equal(toggleEveSidebar('tabs'), 'eve')
  assert.equal(toggleEveSidebar('eve'), null)
})
