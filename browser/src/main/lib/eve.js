'use strict'

/**
 * EVE: reine Regeln für Kontext, Endpoint und Nachrichten.
 *
 * Hier gibt es kein Netz. Die Tests können diese Funktionen deshalb ohne
 * laufende Oberfläche und ohne Modell prüfen.
 */

const DEFAULT_ENDPOINT = 'http://localhost:11434'
const DEFAULT_MODEL = 'llama3.1:8b'
const TEXT_LIMIT = 24000
// Höchstens 1 MB Seitentext gehen an das Modell. Der Chatverlauf bleibt
// bewusst kleiner, damit die Anfrage nicht unnötig wächst.
const PAGE_TEXT_LIMIT = 1000000
const SELECTION_LIMIT = 8000
const TABS_LIMIT = 20
const HISTORY_LIMIT = 16

const ACTIONS = new Set(['summarize', 'explain', 'rewrite', 'translate', 'table', 'tabs'])

function cleanText(value) {
  return String(value == null ? '' : value).replace(/\r\n/g, '\n')
}

function clip(value, limit) {
  const text = cleanText(value)
  if (!text) return ''
  if (text.length <= limit) return text
  return `${text.slice(0, limit)}\n[…]`
}

/** Kürzt nach UTF-8-Bytes, ohne ein Zeichen zu zerschneiden. */
function clipBytes(value, limit = PAGE_TEXT_LIMIT) {
  const text = cleanText(value)
  const bytes = Buffer.byteLength(text, 'utf8')
  if (bytes <= limit) return { text, bytes, truncated: false, limit }
  let clipped = Buffer.from(text, 'utf8').subarray(0, limit).toString('utf8')
  clipped = clipped.replace(/\uFFFD+$/, '').replace(/\s+$/, '')
  return { text: clipped, bytes: Buffer.byteLength(clipped, 'utf8'), truncated: true, limit }
}

/** Eine Endpoint-Adresse ohne Anmeldedaten und ohne Slash am Ende. */
function sanitizeEndpoint(value, fallback = DEFAULT_ENDPOINT) {
  const raw = String(value == null ? '' : value).trim()
  if (!raw) return fallback
  const withScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(raw) ? raw : `http://${raw}`
  try {
    const parsed = new URL(withScheme)
    if (!['http:', 'https:'].includes(parsed.protocol)) return ''
    if (parsed.username || parsed.password) return ''
    return `${parsed.protocol}//${parsed.host}${parsed.pathname.replace(/\/+$/, '')}${parsed.search || ''}`
  } catch {
    return ''
  }
}

function sanitizeModel(value, fallback = DEFAULT_MODEL) {
  const model = String(value == null ? '' : value).trim().slice(0, 120)
  return model || fallback
}

/** Ollama und OpenAI-kompatible Dienste sprechen denselben Chat-Pfad. */
function chatUrl(endpoint) {
  const base = sanitizeEndpoint(endpoint)
  if (!base) return ''
  const clean = base.replace(/\/+$/, '')
  if (/\/v1\/chat\/completions$/i.test(clean) || /\/api\/chat$/i.test(clean)) return clean
  if (/\/v1$/i.test(clean)) return `${clean}/chat/completions`
  return `${clean}/v1/chat/completions`
}

function normalizeTabs(value) {
  if (!Array.isArray(value)) return []
  return value
    .filter((tab) => tab && (tab.title || tab.url))
    .slice(0, TABS_LIMIT)
    .map((tab) => ({
      id: tab.id == null ? null : Number(tab.id),
      title: cleanText(tab.title).slice(0, 180),
      url: cleanText(tab.url).slice(0, 1000)
    }))
}

/** Kontext für eine Frage: Seite, Auswahl und optional die offenen Tabs. */
function buildContext(value = {}) {
  const source = value && typeof value === 'object' ? value : {}
  const pageText = clipBytes(source.text, PAGE_TEXT_LIMIT)
  const alreadyTruncated = source.textTruncated === true || source.textLimit === PAGE_TEXT_LIMIT && source.textBytes > PAGE_TEXT_LIMIT
  return {
    title: cleanText(source.title).slice(0, 180),
    url: cleanText(source.url).slice(0, 1000),
    selection: clip(source.selection, SELECTION_LIMIT),
    text: pageText.text,
    textBytes: pageText.bytes,
    textLimit: PAGE_TEXT_LIMIT,
    textTruncated: pageText.truncated || alreadyTruncated,
    readerOpen: source.reader === true,
    tabs: normalizeTabs(source.tabs)
  }
}

function actionPrompt(action, language = 'Deutsch') {
  switch (action) {
    case 'summarize':
      return 'Fasse den folgenden Seitentext klar und knapp zusammen. Nenne die wichtigsten Punkte.'
    case 'explain':
      return 'Erkläre den folgenden markierten Text verständlich. Bleibe bei dem, was im Text steht.'
    case 'rewrite':
      return 'Schreibe den folgenden Text klarer und natürlicher um. Behalte den Inhalt und den Ton.'
    case 'translate':
      return `Übersetze den folgenden Text nach ${language || 'Deutsch'}. Gib nur die Übersetzung aus.`
    case 'table':
      return 'Ziehe aus dem folgenden Seitentext eine übersichtliche Tabelle. Wenn keine Tabelle möglich ist, sage das kurz.'
    case 'tabs':
      return 'Fasse die offenen Tabs zusammen. Nenne die gemeinsamen Themen und die wichtigsten Unterschiede.'
    default:
      return ''
  }
}

/**
 * Baut die Nachrichten für den Endpoint. Der Kontext steht als System-Meldung
 * vor dem bisherigen Chat; so bleibt die Frage des Nutzers klar getrennt.
 */
function buildMessages({ context, chat, prompt, action = '', language = 'Deutsch' } = {}) {
  const page = buildContext(context)
  const tabs = page.tabs
  const actionText = ACTIONS.has(action) ? actionPrompt(action, language) : ''
  const userPrompt = cleanText(prompt).trim()
  const selected = page.selection
  const source = ['explain', 'rewrite', 'translate'].includes(action) && selected ? selected : page.text
  const contextParts = [
    'Du bist EVE, ein ruhiger, direkter Assistent im Lucavis Browser.',
    'Du arbeitest lokal. Erfinde keine Quellen und behaupte nicht, du hättest etwas gesehen, was nicht im Kontext steht.',
    'Antworte auf Deutsch, außer der Nutzer verlangt eine andere Sprache. Sei konkret und knapp.'
  ]
  if (page.title || page.url) contextParts.push(`Aktuelle Seite: ${page.title || '(ohne Titel)'}\nURL: ${page.url || '(keine URL)'}`)
  if (page.selection) contextParts.push(`Markierter Text:\n${page.selection}`)
  if (page.textTruncated) contextParts.push(`Hinweis: Der Seitentext wurde auf 1 MB gekürzt. Es fehlt der Rest der Seite.`)
  if (source && source !== page.selection) contextParts.push(`Seitentext:\n${source}`)
  if (tabs.length) {
    contextParts.push(
      `Offene Tabs (${tabs.length}):\n` +
        tabs.map((tab, index) => `${index + 1}. ${tab.title || '(ohne Titel)'} — ${tab.url || ''}`).join('\n')
    )
  }
  const messages = [{ role: 'system', content: contextParts.join('\n\n') }]
  const previous = Array.isArray(chat?.messages) ? chat.messages : []
  for (const message of previous.slice(-HISTORY_LIMIT)) {
    if (!message || !['user', 'assistant'].includes(message.role) || !message.content) continue
    messages.push({ role: message.role, content: clip(message.content, TEXT_LIMIT) })
  }
  const finalPrompt = actionText || userPrompt
  if (finalPrompt) {
    // Der Seitentext steht genau einmal in der Systemnachricht. Nur eine
    // ausdrücklich markierte Auswahl darf zusätzlich an der Frage stehen;
    // der ganze Seitentext würde sonst die 1-MB-Grenze verdoppeln.
    const selectionAction = action === 'explain' || action === 'rewrite' || action === 'translate'
    const actionSource = selectionAction && context.selection && source === context.selection
      ? `\n\nText:\n${source}`
      : ''
    messages.push({ role: 'user', content: `${finalPrompt}${actionSource}` })
  }
  return messages
}

/** Liest die Antwort aus OpenAI-kompatiblen und Ollama-Chat-Antworten. */
function parseReply(payload) {
  if (!payload || typeof payload !== 'object') return ''
  const choice = Array.isArray(payload.choices) ? payload.choices[0] : null
  const content = choice?.message?.content ?? payload.message?.content ?? payload.response
  if (Array.isArray(content)) {
    return content.map((part) => (typeof part === 'string' ? part : part?.text || '')).join('').trim()
  }
  return cleanText(content).trim()
}

function modelError(endpoint, detail = '') {
  const base = `EVE erreicht kein Modell unter ${endpoint || DEFAULT_ENDPOINT}.`
  const hint = 'Läuft Ollama? Installiere Ollama, starte es und lade das Modell mit „ollama run llama3.1:8b“.'
  return detail ? `${base} ${detail} ${hint}` : `${base} ${hint}`
}

function toggleEveSidebar(current) {
  return current === 'eve' ? null : 'eve'
}

function makeChat({ id, title = '', messages = [], createdAt = Date.now(), updatedAt = Date.now() } = {}) {
  return {
    id: id || `eve-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
    title: cleanText(title).slice(0, 80) || 'Neuer Chat',
    messages: Array.isArray(messages) ? messages : [],
    createdAt,
    updatedAt
  }
}

module.exports = {
  DEFAULT_ENDPOINT,
  DEFAULT_MODEL,
  TEXT_LIMIT,
  PAGE_TEXT_LIMIT,
  SELECTION_LIMIT,
  TABS_LIMIT,
  ACTIONS,
  cleanText,
  clip,
  clipBytes,
  sanitizeEndpoint,
  sanitizeModel,
  chatUrl,
  buildContext,
  actionPrompt,
  buildMessages,
  parseReply,
  modelError,
  toggleEveSidebar,
  makeChat
}
