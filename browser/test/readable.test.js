'use strict'

/**
 * Seiten lesen ohne Browser: sauberer Text, Tabellen, Markierungen und Export.
 * Die fünf Beispielseiten liegen absichtlich im Testordner.
 */
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { extractPage, tableToCsv, findHighlights } = require('../src/main/lib/readable')
const { buildContext, buildMessages, PAGE_TEXT_LIMIT } = require('../src/main/lib/eve')
const { chatToMarkdown, chatToText, chatToFile } = require('../src/main/lib/eve-export')

const fixture = (name) => fs.readFileSync(path.join(__dirname, 'fixtures', 'pages', `${name}.html`), 'utf8')

test('Text-Extraktion: Nachricht ohne Navigation, Werbung und Kommentare', () => {
  const page = extractPage(fixture('nachricht'), { url: 'https://example.org/nachricht' })
  assert.equal(page.kind, 'Nachricht')
  assert.equal(page.operator, 'Beispiel Nachrichten')
  assert.equal(page.date, '2026-12-08')
  assert.match(page.text, /# Stadt beschließt neuen Radweg/)
  assert.match(page.text, /## Was sich ändert/)
  assert.match(page.text, /- Neue Abstellplätze für Fahrräder/)
  assert.match(page.text, /> „Sicherheit geht vor Tempo/)
  assert.match(page.text, /\| Bau \| 1\.200\.000 Euro \|/)
  assert.doesNotMatch(page.text, /ANZEIGE|Startseite|Beliebte Artikel|Kommentar|Impressum/)
  assert.equal(page.sections.length, 3)
  assert.equal(page.tables.length, 1)
})

test('Text-Extraktion: Shop behält Produkt und Tabelle, nicht den Warenkorb', () => {
  const page = extractPage(fixture('shop'), { url: 'https://shop.example/produkt/aurora-x' })
  assert.equal(page.kind, 'Shop')
  assert.equal(page.operator, 'Beispiel Shop')
  assert.match(page.text, /Kopfhörer Aurora X/)
  assert.match(page.text, /249,00 €/)
  assert.match(page.text, /Laufzeit \| 40 Stunden/)
  assert.doesNotMatch(page.text, /Warenkorb|Cookies|Weitere Produkte|Impressum/)
  assert.ok(page.warnings.some((warning) => /Preise/.test(warning)))
})

test('Text-Extraktion: Forum behält Beiträge, nicht die Seitenleiste', () => {
  const page = extractPage(fixture('forum'), { url: 'https://forum.example/thema/akku' })
  assert.equal(page.kind, 'Forum')
  assert.match(page.text, /Frage von Lena/)
  assert.match(page.text, /Antwort von Max/)
  assert.match(page.text, /Antwort von Ada/)
  assert.match(page.text, /Energiesparmodus einschalten/)
  assert.doesNotMatch(page.text, /Aktive Themen|Anmelden|Datenschutz/)
})

test('Text-Extraktion: Tabelle bleibt Text und wird korrekt zu CSV', () => {
  const page = extractPage(fixture('tabelle'), { url: 'https://example.org/messwerte' })
  assert.match(page.text, /Monat \| Wert \| Hinweis/)
  assert.match(page.text, /Januar \| 12,5/)
  const table = page.tables[0]
  assert.deepEqual(table.rows[0], ['Monat', 'Wert', 'Hinweis'])
  assert.equal(
    tableToCsv(table.rows),
    'Monat,Wert,Hinweis\nJanuar,"12,5",„Start“\nFebruar,"14,1","„solide, stabil“"\nMärz,18,"Ausreißer, geprüft"'
  )
})

test('Text-Extraktion: kaputtes HTML stürzt nicht ab und bleibt lesbar', () => {
  const page = extractPage(fixture('kaputt'), { url: 'https://example.org/kaputt' })
  assert.match(page.text, /# Kaputte Testseite/)
  assert.match(page.text, /Der erste Absatz bleibt lesbar/)
  assert.match(page.text, /- Zweiter Punkt mit Betonung/)
  assert.doesNotMatch(page.text, /Dieser Kommentar soll verschwinden/)
  assert.ok(page.text.length > 50)
})

test('1-MB-Grenze kürzt Seitentext sichtbar und nennt den Hinweis', () => {
  const long = 'ä'.repeat(PAGE_TEXT_LIMIT + 100)
  const context = buildContext({ title: 'Groß', text: long })
  assert.equal(context.textTruncated, true)
  assert.equal(context.textLimit, 1000000)
  assert.ok(Buffer.byteLength(context.text, 'utf8') <= PAGE_TEXT_LIMIT)
  assert.ok(context.textBytes <= PAGE_TEXT_LIMIT)
  const messages = buildMessages({ context, prompt: 'Was steht hier?', chat: { messages: [] } })
  assert.match(messages[0].content, /auf 1 MB gekürzt/)
  assert.ok(messages[0].content.length < long.length)

  const small = buildContext({ text: 'Kurzer Text' })
  assert.equal(small.textTruncated, false)
  assert.equal(small.text, 'Kurzer Text')
})

test('Die Modellanfrage enthält den gekürzten Seitentext genau einmal', () => {
  const marker = 'q'.repeat(PAGE_TEXT_LIMIT + 10)
  const context = buildContext({ text: marker })
  const messages = buildMessages({ context, action: 'summarize', chat: { messages: [] } })
  const combined = messages.map((message) => message.content).join('\n')
  assert.equal((combined.match(/q/g) || []).length, PAGE_TEXT_LIMIT)
  assert.doesNotMatch(messages.at(-1).content, /q{100}/)
  assert.match(messages[0].content, /auf 1 MB gekürzt/)
})

test('Markierungen finden Sätze zur Frage und liefern Bereiche', () => {
  const page = extractPage(fixture('forum'), { url: 'https://forum.example/thema/akku' })
  const found = findHighlights(page.text, 'Wie lange hält der Akku?')
  assert.ok(found.terms.includes('akku'))
  assert.ok(found.hits.length >= 1)
  assert.ok(found.occurrences >= found.hits.length)
  assert.match(found.hits[0].text, /Akku|Ladezyklen/)
  const counted = findHighlights('Der Akku hält. Der Akku lädt. Der Akku ist gut.', 'Wie ist der Akku?')
  assert.equal(counted.occurrences, 3)
  assert.match(counted.hits[0].text, /Akku/)
  assert.ok(found.hits[0].end > found.hits[0].start)
  assert.deepEqual(findHighlights(page.text, 'und oder was'), { terms: [], hits: [], occurrences: 0 })
})

test('Chat-Export enthält Seiten-URL und Datum in Markdown und Text', () => {
  const chat = {
    title: 'Testchat',
    messages: [
      { role: 'user', text: 'Was ist neu?', at: '2026-12-09T10:00:00Z' },
      { role: 'assistant', text: 'Der Reader ist neu.', at: '2026-12-09T10:01:00Z' }
    ]
  }
  const markdown = chatToMarkdown(chat, { url: 'https://example.org/seite', date: '2026-12-09T12:00:00Z' })
  assert.match(markdown, /^# Testchat/)
  assert.match(markdown, /Quelle: https:\/\/example.org\/seite/)
  assert.match(markdown, /Datum: 2026-12-09T12:00:00.000Z/)
  assert.match(markdown, /## DU/)
  assert.match(markdown, /## EVE/)
  const text = chatToText(chat, { url: 'https://example.org/seite', date: '2026-12-09T12:00:00Z' })
  assert.match(text, /^Testchat/)
  assert.match(text, /EVE ·/)
  assert.doesNotMatch(text, /^# /)
  assert.equal(chatToFile(chat, { format: 'text' }).extension, 'txt')
  assert.equal(chatToFile(chat, { format: 'markdown' }).extension, 'md')
})
