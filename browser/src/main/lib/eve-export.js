'use strict'

/** Chatverlauf als Markdown oder reiner Text, mit Quelle und Datum. */

function safeDate(value) {
  const date = value instanceof Date ? value : new Date(value || Date.now())
  return Number.isNaN(date.getTime()) ? new Date().toISOString() : date.toISOString()
}

function clean(value) {
  return String(value == null ? '' : value).replace(/\r\n/g, '\n').trim()
}

function formatMessage(message) {
  return {
    role: message && message.role === 'assistant' ? 'EVE' : 'DU',
    text: clean(message && (message.text ?? message.content)),
    at: message && message.at ? safeDate(message.at) : ''
  }
}

function chatTitle(chat) {
  return clean(chat && (chat.title || chat.name)) || 'EVE-Chat'
}

function chatToMarkdown(chat, { url = '', date = new Date() } = {}) {
  const messages = Array.isArray(chat && chat.messages) ? chat.messages : []
  const lines = [
    `# ${chatTitle(chat)}`,
    '',
    `- Quelle: ${clean(url || chat?.url || 'keine Seite')}`,
    `- Datum: ${safeDate(date)}`,
    ''
  ]
  for (const raw of messages) {
    const message = formatMessage(raw)
    if (!message.text) continue
    lines.push(`## ${message.role}${message.at ? ` · ${message.at}` : ''}`, '', message.text, '')
  }
  return `${lines.join('\n').trim()}\n`
}

function chatToText(chat, { url = '', date = new Date() } = {}) {
  const messages = Array.isArray(chat && chat.messages) ? chat.messages : []
  const lines = [
    chatTitle(chat),
    `Quelle: ${clean(url || chat?.url || 'keine Seite')}`,
    `Datum: ${safeDate(date)}`,
    ''
  ]
  for (const raw of messages) {
    const message = formatMessage(raw)
    if (!message.text) continue
    lines.push(`${message.role}${message.at ? ` · ${message.at}` : ''}:`, message.text, '')
  }
  return `${lines.join('\n').trim()}\n`
}

function chatToFile(chat, { format = 'markdown', url = '', date = new Date() } = {}) {
  const text = String(format).toLowerCase() === 'text' || String(format).toLowerCase() === 'txt'
  return {
    content: text ? chatToText(chat, { url, date }) : chatToMarkdown(chat, { url, date }),
    format: text ? 'txt' : 'md',
    extension: text ? 'txt' : 'md'
  }
}

module.exports = { chatToMarkdown, chatToText, chatToFile, chatTitle, safeDate }
