/**
 * EVE im Seitenpanel.
 *
 * Der Chat liegt lokal. Der Renderer kennt nur den öffentlichen
 * Konfigurationsstand; der optionale Key wird nie zurückgeschickt.
 */

import { el, prettyUrl } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { call as apiCall } from './api.js?v=1.15.0'

let api = null

function invoke(method, payload) {
  return apiCall(api, method, payload)
}

const state = {
  loaded: false,
  loading: false,
  config: null,
  chats: [],
  chatId: null,
  messages: [],
  context: null,
  includeTabs: false,
  settings: false,
  busy: false,
  error: '',
  notice: '',
  draft: '',
  language: 'Deutsch',
  tool: null,
  toolBusy: false,
  highlightActive: false,
  exportFormat: 'markdown',
  chatUrl: '',
  pageKey: '',
  contextLoading: false
}

const ACTIONS = [
  ['summarize', 'Zusammenfassen'],
  ['explain', 'Erklären'],
  ['rewrite', 'Umschreiben'],
  ['translate', 'Übersetzen'],
  ['table', 'Tabelle'],
  ['tabs', 'Tabs']
]

async function loadState() {
  if (state.loaded || state.loading) return
  state.loading = true
  try {
    const [config, chats, context] = await Promise.all([
      invoke('eve.config').catch(() => null),
      invoke('eve.chats').catch(() => []),
      invoke('eve.context', { includeTabs: state.includeTabs }).catch(() => null)
    ])
    state.config = config
    state.chats = Array.isArray(chats) ? chats : []
    state.context = context
    const last = state.chats[0]
    if (last) {
      state.chatId = last.id
      const chat = await invoke('eve.chat', { id: last.id }).catch(() => null)
      if (chat) {
        state.messages = chat.messages || []
        state.chatUrl = chat.url || ''
      }
    }
  } finally {
    state.loading = false
    state.loaded = true
  }
}

function icon(name, size = 15) {
  return (icons[name] || icons.info)({ size })
}

function shortTime(at) {
  if (!at) return ''
  try {
    return new Date(at).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

function contextLabel(context) {
  if (!context) return 'Kontext wird geladen …'
  const title = context.title || 'Keine Webseite aktiv'
  const url = context.url ? prettyUrl(context.url) : ''
  const chars = Number(context.textBytes || String(context.text || '').length)
  const size = chars >= 1000000 ? `${(chars / 1000000).toFixed(2)} MB` : chars >= 1000 ? `${Math.round(chars / 1000)} kB` : `${chars} Zeichen`
  const selection = String(context.selection || '').length
  const tabs = Array.isArray(context.tabs) ? context.tabs.length : 0
  const reader = context.readerOpen ? ' · Reader-Text' : ''
  const clipped = context.textTruncated ? ' · gekürzt auf 1 MB' : ''
  return `${title}${url ? ` · ${url}` : ''} · ${size} Seitentext${clipped}${reader}${selection ? ` · ${selection} Zeichen markiert` : ''}${tabs ? ` · ${tabs} offene Tabs` : ''}`
}

function toolBytes(value) {
  const bytes = Number(value || 0)
  if (bytes >= 1000000) return `${(bytes / 1000000).toFixed(2)} MB`
  if (bytes >= 1000) return `${Math.round(bytes / 1000)} kB`
  return `${bytes} B`
}

const TOOLS = [
  ['outline', 'Seite gliedern', 'Abschnitte mit Überschriften anzeigen'],
  ['info', 'Was ist das für eine Seite', 'Art, Betreiber und Datum einordnen'],
  ['tables', 'Tabelle übernehmen', 'Tabellen als CSV prüfen und kopieren'],
  ['highlights', 'Wichtige Stellen markieren', 'Fundstellen zur Frage hervorheben']
]

function toolPreview(tool, refresh) {
  const wrap = el('div', { class: 'eve-tool-preview' })
  const label = TOOLS.find(([kind]) => kind === tool.kind)?.[1] || 'Werkzeug'
  const head = el('div', { class: 'eve-tool-head' })
  head.append(el('strong', { text: `Vorschau · ${label}` }), el('div', { class: 'grow' }))
  const close = el('button', { class: 'icon-btn tiny', title: 'Vorschau schließen' })
  close.innerHTML = icon('close', 11)
  close.addEventListener('click', () => {
    state.tool = null
    refresh()
  })
  head.appendChild(close)
  wrap.appendChild(head)

  if (tool.loading) {
    wrap.appendChild(el('div', { class: 'eve-tool-loading', text: 'Seite wird gelesen …' }))
    return wrap
  }
  if (tool.error || !tool.data?.ok) {
    wrap.appendChild(el('div', { class: 'eve-tool-error', text: tool.error || tool.data?.error || 'Das Werkzeug konnte die Seite nicht lesen.' }))
    return wrap
  }
  const data = tool.data
  if (data.readerOpen) wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Quelle: sauberer Text aus dem Reader.' }))

  if (tool.kind === 'outline') {
    const sections = Array.isArray(data.sections) ? data.sections : []
    if (!sections.length) {
      wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Keine Überschriften gefunden. Die Seite lässt sich nicht gliedern.' }))
      return wrap
    }
    wrap.appendChild(el('div', { class: 'eve-tool-note', text: `${sections.length} Abschnitte. Ein Klick springt zur Stelle auf der Seite.` }))
    const list = el('div', { class: 'eve-outline-list' })
    for (const section of sections) {
      const item = el('button', { class: 'eve-outline-item', title: 'Zur Stelle springen' })
      item.style.paddingLeft = `${8 + Math.max(0, Number(section.level || 1) - 1) * 10}px`
      item.append(el('span', { class: 'eve-outline-level', text: `H${section.level || 1}` }), el('span', { text: section.text }))
      item.addEventListener('click', async () => {
        const result = await invoke('eve.page.scroll', { index: section.index }).catch((err) => ({ ok: false, error: err.message }))
        if (result?.ok) setNotice(`Sprung zu „${section.text}“.`)
        else setError(result?.error || 'Die Stelle wurde nicht gefunden.')
        refresh()
      })
      list.appendChild(item)
    }
    wrap.appendChild(list)
    return wrap
  }

  if (tool.kind === 'info') {
    const info = data.info || {}
    const rows = [
      ['Art', info.kind || 'Unbekannt'],
      ['Betreiber', info.operator || 'Unbekannt'],
      ['Datum', info.date || 'nicht angegeben'],
      ['Seite', data.url || '']
    ]
    const meta = el('div', { class: 'eve-tool-meta' })
    for (const [key, value] of rows) {
      meta.append(el('span', { class: 'eve-tool-key', text: key }), el('span', { text: value || '—' }))
    }
    wrap.appendChild(meta)
    const warnings = Array.isArray(info.warnings) ? info.warnings : []
    wrap.appendChild(el('div', { class: 'eve-tool-note', text: warnings.length ? `Worauf achten: ${warnings.join(' ')}` : 'Keine besonderen Hinweise gefunden.' }))
    return wrap
  }

  if (tool.kind === 'tables') {
    const tables = Array.isArray(data.tables) ? data.tables : []
    if (!tables.length) {
      wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Keine Tabelle auf dieser Seite gefunden.' }))
      return wrap
    }
    const allSelected = tables.length > 1 && Number(tool.tableIndex) < 0
    const index = allSelected ? 0 : Math.min(Math.max(0, Number(tool.tableIndex) || 0), tables.length - 1)
    const table = tables[index]
    if (tables.length > 1) {
      const select = el('select', { class: 'select eve-table-select', title: 'Tabelle wählen' })
      select.appendChild(el('option', { value: '-1', text: `Alle Tabellen (${tables.length})`, selected: allSelected }))
      tables.forEach((entry, entryIndex) => {
        select.appendChild(el('option', { value: String(entryIndex), text: entry.name, selected: !allSelected && entryIndex === index }))
      })
      select.addEventListener('change', () => {
        tool.tableIndex = Number(select.value) || 0
        refresh()
      })
      wrap.appendChild(select)
    }
    const allCsv = allSelected ? tables.map((entry) => entry.csv).filter(Boolean).join('\n\n') : ''
    const allBytes = tables.reduce((sum, entry) => sum + (Number(entry.bytes) || 0), 0)
    const allRows = tables.reduce((sum, entry) => sum + (Number(entry.rowCount) || 0), 0)
    const infoText = allSelected
      ? `${tables.length} Tabellen · ${allRows} Zeilen · ${toolBytes(allBytes)} CSV`
      : `${table.name} · ${table.rowCount} Zeilen · ${toolBytes(table.bytes)} CSV`
    wrap.appendChild(el('div', { class: 'eve-tool-note', text: infoText }))
    const preview = allSelected
      ? tables.flatMap((entry) => [`${entry.name}:`, ...entry.rows.slice(0, 2).map((row) => row.join(' · '))]).slice(0, 14).join('\n')
      : table.rows.slice(0, 8).map((row) => row.join(' · ')).join('\n')
    wrap.appendChild(el('pre', { class: 'eve-table-preview', text: preview || 'Die Tabelle ist leer.' }))
    if (!allSelected && table.truncated) wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Die CSV-Datei wird bei 1 MB gekürzt kopiert.' }))
    const copy = el('button', { class: 'button primary', text: 'CSV in Zwischenablage', disabled: allSelected ? !allCsv : !table.csv })
    copy.addEventListener('click', async () => {
      const result = await invoke('eve.page.copyCsv', { csv: allSelected ? allCsv : table.csv }).catch((err) => ({ ok: false, error: err.message }))
      if (result?.ok) setNotice(allSelected ? 'Alle Tabellen als CSV in die Zwischenablage kopiert.' : 'Tabelle als CSV in die Zwischenablage kopiert.')
      else setError(result?.error || 'Tabelle wurde nicht kopiert.')
      refresh()
    })
    wrap.appendChild(copy)
    return wrap
  }

  if (tool.kind === 'highlights') {
    const hits = Array.isArray(data.hits) ? data.hits : []
    if (!String(data.question || '').trim()) {
      wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Schreibe zuerst eine Frage in das Feld unten. Danach sucht EVE die passenden Stellen.' }))
      return wrap
    }
    wrap.appendChild(el('div', { class: 'eve-tool-note', text: `Frage: ${data.question}` }))
    if (!hits.length) {
      wrap.appendChild(el('div', { class: 'eve-tool-note', text: 'Keine passenden Stellen gefunden. Versuche eine genauere Frage.' }))
      return wrap
    }
    const list = el('div', { class: 'eve-hit-list' })
    for (const hit of hits) list.appendChild(el('div', { class: 'eve-hit', text: String(hit.text || '').replace(/^#+\s*/, '') }))
    wrap.appendChild(list)
    const actions = el('div', { class: 'eve-actions' })
    const occurrenceCount = Number(data.occurrences) || hits.length
    const mark = el('button', { class: 'button primary', text: `Markieren (${occurrenceCount} ${occurrenceCount === 1 ? 'Stelle' : 'Stellen'})` })
    mark.addEventListener('click', async () => {
      const result = await invoke('eve.page.highlight.apply', { terms: data.terms || [] }).catch((err) => ({ ok: false, error: err.message }))
      if (result?.ok) {
        state.highlightActive = !!result.active
        setNotice(`${result.count || 0} Fundstellen markiert.`)
      } else setError(result?.error || 'Markierungen konnten nicht gesetzt werden.')
      refresh()
    })
    actions.appendChild(mark)
    if (state.highlightActive) {
      const clear = el('button', { class: 'button ghost', text: 'Markierungen aus' })
      clear.addEventListener('click', async () => {
        const result = await invoke('eve.page.highlight.clear').catch((err) => ({ ok: false, error: err.message }))
        if (result?.ok) {
          state.highlightActive = false
          setNotice('Markierungen entfernt.')
        } else setError(result?.error || 'Markierungen konnten nicht entfernt werden.')
        refresh()
      })
      actions.appendChild(clear)
    }
    wrap.appendChild(actions)
    return wrap
  }

  return wrap
}

function setError(text) {
  state.error = String(text || '')
  state.notice = ''
}

function setNotice(text) {
  state.notice = String(text || '')
  state.error = ''
}

function settingsView(refresh) {
  const config = state.config || {}
  const wrap = el('div', { class: 'eve-settings' })
  if (state.error) {
    wrap.appendChild(
      el('div', { class: 'eve-error', role: 'alert' }, [
        el('strong', { text: 'EVE ist nicht bereit.' }),
        el('span', { text: state.error })
      ])
    )
  } else if (state.notice) {
    wrap.appendChild(el('div', { class: 'eve-notice', text: state.notice }))
  }
  const endpoint = el('input', {
    class: 'eve-field',
    type: 'text',
    value: config.endpoint || 'http://localhost:11434',
    placeholder: 'http://localhost:11434',
    spellcheck: 'false'
  })
  endpoint.dataset.focus = 'eve-endpoint'
  const model = el('input', {
    class: 'eve-field',
    type: 'text',
    value: config.model || 'llama3.1:8b',
    placeholder: 'llama3.1:8b',
    spellcheck: 'false'
  })
  model.dataset.focus = 'eve-model'
  const key = el('input', {
    class: 'eve-field',
    type: 'password',
    value: '',
    placeholder: config.hasKey ? '•••••• gespeichert (leer lassen)' : 'optionaler API-Key',
    autocomplete: 'off',
    spellcheck: 'false'
  })
  key.dataset.focus = 'eve-key'

  const save = el('button', { class: 'button primary', text: 'Speichern' })
  save.addEventListener('click', async () => {
    const patch = { endpoint: endpoint.value.trim(), model: model.value.trim() }
    if (key.value.trim()) patch.key = key.value.trim()
    save.disabled = true
    const result = await invoke('eve.config.set', patch).catch((err) => ({ ok: false, error: err.message }))
    save.disabled = false
    if (!result?.ok) {
      setError(result?.error || 'Einstellungen nicht gespeichert.')
    } else {
      state.config = result.config
      setNotice(result.warning ? `Einstellungen gespeichert. ${result.warning}` : 'Einstellungen gespeichert.')
    }
    refresh()
  })
  const clearKey = el('button', { class: 'button ghost', text: 'Key löschen' })
  clearKey.addEventListener('click', async () => {
    const result = await invoke('eve.config.set', { key: '' }).catch((err) => ({ ok: false, error: err.message }))
    if (result?.ok) {
      state.config = result.config
      setNotice('API-Key entfernt.')
    } else setError(result?.error || 'Key nicht entfernt.')
    refresh()
  })
  const back = el('button', { class: 'button ghost', text: 'Zurück zum Chat' })
  back.addEventListener('click', () => {
    state.settings = false
    refresh()
  })

  wrap.append(
    el('div', { class: 'eve-note', text: 'EVE spricht nur mit dem Endpoint, den du hier einträgst. Es gibt keinen Lucavis-Server und keine Telemetrie.' }),
    el('label', { class: 'eve-label', text: 'Endpoint' }),
    endpoint,
    el('label', { class: 'eve-label', text: 'Modell' }),
    model,
    el('label', { class: 'eve-label', text: 'API-Key (optional)' }),
    key,
    el('div', {
      class: 'eve-hint',
      text: config.encryptionAvailable
        ? 'Der Key wird über den OS-Schlüsselbund verschlüsselt. Er steht nie in nova.json.'
        : 'Der OS-Schlüsselbund ist hier nicht verfügbar. Der Key bleibt nur im Arbeitsspeicher; ohne Key funktioniert ein lokales Ollama trotzdem.'
    }),
    el('div', { class: 'eve-actions' }, [save, clearKey, back])
  )
  return wrap
}

function messageNode(message, refresh) {
  const row = el('div', { class: `eve-message ${message.role === 'user' ? 'user' : 'assistant'}` })
  const head = el('div', { class: 'eve-message-head' })
  head.append(el('span', { class: 'eve-role', text: message.role === 'user' ? 'DU' : 'EVE' }))
  if (message.at) head.append(el('span', { class: 'eve-time', text: shortTime(message.at) }))
  row.appendChild(head)
  row.appendChild(el('div', { class: 'eve-message-text', text: message.content || '' }))
  if (message.role === 'assistant' && message.content) {
    const save = el('button', { class: 'icon-btn tiny', title: 'Antwort als Notiz speichern' })
    save.innerHTML = icon('notes', 12)
    save.addEventListener('click', async () => {
      const result = await invoke('eve.note', {
        text: message.content,
        title: state.chatId ? (state.chats.find((chat) => chat.id === state.chatId)?.title || 'EVE') : 'EVE',
        url: state.context?.url || ''
      }).catch((err) => ({ ok: false, error: err.message }))
      if (result?.ok) setNotice('Antwort als Notiz gespeichert.')
      else setError(result?.error || 'Notiz nicht gespeichert.')
      refresh()
    })
    row.appendChild(save)
  }
  return row
}

export async function renderEvePanel(ctx, refreshPanel, snapshot = null) {
  api = ctx.api
  await loadState()
  const refresh = () => refreshPanel()
  const activeTab = snapshot?.tabs?.find((tab) => tab.id === snapshot.activeTabId)
  const pageKey = activeTab ? `${activeTab.id}|${activeTab.url || ''}|${activeTab.reader ? 'reader' : 'page'}` : ''
  if (state.pageKey && state.pageKey !== pageKey) {
    // Vorschau, Markierungen, Meldung und Kontext gehören zur alten Seite.
    state.tool = null
    state.highlightActive = false
    state.context = null
    state.notice = ''
    state.error = ''
  }
  state.pageKey = pageKey
  if (!state.context && pageKey && !state.contextLoading) {
    state.contextLoading = true
    invoke('eve.context', { includeTabs: state.includeTabs })
      .then((context) => {
        if (state.pageKey === pageKey) state.context = context
      })
      .catch(() => {})
      .finally(() => {
        state.contextLoading = false
        if (state.pageKey === pageKey) refresh()
      })
  }

  async function openTool(kind) {
    if (state.toolBusy || state.busy) return
    state.toolBusy = true
    state.tool = { kind, loading: true, tableIndex: 0 }
    setError('')
    refresh()
    let result
    try {
      if (kind === 'outline') result = await invoke('eve.page.outline')
      else if (kind === 'info') result = await invoke('eve.page.info')
      else if (kind === 'tables') result = await invoke('eve.page.tables')
      else {
        const question =
          state.draft.trim() ||
          [...state.messages].reverse().find((message) => message.role === 'user')?.content ||
          state.context?.selection ||
          ''
        result = await invoke('eve.page.highlights', { question })
      }
    } catch (err) {
      result = { ok: false, error: err?.message || 'Das Werkzeug ist nicht erreichbar.' }
    }
    state.tool = { kind, loading: false, data: result || { ok: false, error: 'Keine Antwort vom Werkzeug.' }, tableIndex: 0 }
    state.toolBusy = false
    refresh()
  }

  const root = el('div', { class: 'eve-panel' })
  const head = el('div', { class: 'eve-head' })
  const brand = el('div', { class: 'eve-brand' })
  brand.innerHTML = icon('sparkles', 17)
  brand.appendChild(el('strong', { text: 'EVE' }))
  brand.appendChild(el('span', { class: 'eve-local', text: 'lokal' }))
  head.appendChild(brand)
  head.appendChild(el('div', { class: 'grow' }))
  const gear = el('button', { class: 'icon-btn tiny', title: 'EVE-Einstellungen' })
  gear.innerHTML = icon('settings', 14)
  gear.addEventListener('click', () => {
    state.settings = !state.settings
    refresh()
  })
  head.appendChild(gear)
  root.appendChild(head)

  if (state.settings) {
    root.appendChild(settingsView(refresh))
    return root
  }

  const config = state.config || {}
  root.appendChild(
    el('div', {
      class: 'eve-status',
      text: `${config.model || 'llama3.1:8b'} · ${config.endpoint || 'http://localhost:11434'}${config.keyStored ? ' · Key im Schlüsselbund' : config.hasKey ? ' · Key nur für diese Sitzung' : ''}`
    })
  )

  if (state.error) {
    root.appendChild(
      el('div', { class: 'eve-error', role: 'alert' }, [
        el('strong', { text: 'EVE ist nicht bereit.' }),
        el('span', { text: state.error })
      ])
    )
  } else if (state.notice) {
    root.appendChild(el('div', { class: 'eve-notice', text: state.notice }))
  }

  const context = el('div', { class: 'eve-context' })
  context.appendChild(el('div', { class: 'eve-label', text: 'Kontext der aktuellen Seite' }))
  context.appendChild(el('div', { class: 'eve-context-text', text: contextLabel(state.context) }))
  const contextRow = el('div', { class: 'eve-actions' })
  const refreshContext = el('button', { class: 'button ghost', text: 'Kontext aktualisieren' })
  refreshContext.addEventListener('click', async () => {
    refreshContext.disabled = true
    state.context = await invoke('eve.context', { includeTabs: state.includeTabs }).catch(() => state.context)
    refreshContext.disabled = false
    refresh()
  })
  const tabsLabel = el('label', { class: 'eve-check' })
  const tabsInput = el('input', { type: 'checkbox' })
  tabsInput.checked = state.includeTabs
  tabsInput.addEventListener('change', async () => {
    state.includeTabs = tabsInput.checked
    state.context = await invoke('eve.context', { includeTabs: state.includeTabs }).catch(() => state.context)
    refresh()
  })
  tabsLabel.append(tabsInput, el('span', { text: 'Offene Tabs einbeziehen' }))
  contextRow.append(refreshContext, tabsLabel)
  context.appendChild(contextRow)
  root.appendChild(context)

  const tools = el('div', { class: 'eve-tools' })
  tools.appendChild(el('div', { class: 'eve-label', text: 'Auf dieser Seite' }))
  const toolRow = el('div', { class: 'eve-tools-row' })
  for (const [kind, label, hint] of TOOLS) {
    const button = el('button', {
      class: 'button ghost eve-tool-button',
      text: label,
      title: hint,
      disabled: state.toolBusy || state.busy
    })
    button.addEventListener('click', () => openTool(kind))
    toolRow.appendChild(button)
  }
  if (state.highlightActive) {
    const clear = el('button', { class: 'button ghost eve-tool-clear', text: 'Markierungen aus', title: 'Hervorhebungen auf der Seite entfernen' })
    clear.addEventListener('click', async () => {
      const result = await invoke('eve.page.highlight.clear').catch((err) => ({ ok: false, error: err.message }))
      if (result?.ok) {
        state.highlightActive = false
        setNotice('Markierungen entfernt.')
      } else setError(result?.error || 'Markierungen konnten nicht entfernt werden.')
      refresh()
    })
    toolRow.appendChild(clear)
  }
  tools.appendChild(toolRow)
  if (state.tool) tools.appendChild(toolPreview(state.tool, refresh))
  root.appendChild(tools)

  // Eine offene Werkzeug-Vorschau bekommt den Platz der Schnellaktionen.
  // So bleiben Chat und Eingabe im ruhigen Panel sichtbar.
  if (!state.tool) {
    const quick = el('div', { class: 'eve-quick' })
    for (const [action, label] of ACTIONS) {
      const button = el('button', { class: 'button ghost', text: label, disabled: state.busy })
      button.addEventListener('click', () => runAction(action, '', refresh))
      quick.appendChild(button)
    }
    const language = el('select', { class: 'select eve-language', title: 'Zielsprache für Übersetzen' })
    for (const value of ['Deutsch', 'Englisch']) {
      const option = el('option', { value, text: value, selected: state.language === value })
      language.appendChild(option)
    }
    language.addEventListener('change', () => {
      state.language = language.value
    })
    quick.appendChild(language)
    root.appendChild(quick)
  }

  const chatBar = el('div', { class: 'eve-chatbar' })
  const select = el('select', { class: 'select eve-chat-select', title: 'Chat wählen' })
  select.appendChild(el('option', { value: '', text: 'Neuer Chat' }))
  for (const chat of state.chats) {
    select.appendChild(
      el('option', {
        value: chat.id,
        text: chat.title || 'Neuer Chat',
        selected: chat.id === state.chatId
      })
    )
  }
  select.addEventListener('change', async () => {
    const id = select.value
    if (!id) {
      state.chatId = null
      state.messages = []
      state.chatUrl = ''
      refresh()
      return
    }
    const chat = await invoke('eve.chat', { id }).catch(() => null)
    if (chat) {
      state.chatId = id
      state.messages = chat.messages || []
      state.chatUrl = chat.url || ''
      refresh()
    }
  })
  chatBar.appendChild(select)
  if (state.chatId) {
    const del = el('button', { class: 'icon-btn tiny', title: 'Diesen Chat löschen' })
    del.innerHTML = icon('trash', 12)
    del.addEventListener('click', async () => {
      const result = await invoke('eve.chat.delete', { id: state.chatId }).catch((err) => ({ ok: false, error: err.message }))
      if (!result?.ok) setError(result?.error || 'Chat nicht gelöscht.')
      else {
        state.chatId = null
        state.messages = []
        state.chatUrl = ''
        state.chats = await invoke('eve.chats').catch(() => [])
        setNotice('Chat gelöscht.')
      }
      refresh()
    })
    chatBar.appendChild(del)
  }
  root.appendChild(chatBar)

  if (state.chatId) {
    const exportBar = el('div', { class: 'eve-exportbar' })
    exportBar.appendChild(el('span', { class: 'eve-export-label', text: 'Chat' }))
    const exportFormat = el('select', { class: 'select eve-export-format', title: 'Format für den Chat-Export' })
    for (const [value, label] of [['markdown', 'Markdown'], ['text', 'Text']]) {
      exportFormat.appendChild(el('option', { value, text: label, selected: state.exportFormat === value }))
    }
    exportFormat.addEventListener('change', () => {
      state.exportFormat = exportFormat.value
    })
    const exportButton = el('button', { class: 'button ghost eve-export-button', text: 'Export', title: 'Diesen Chat mit Seiten-URL und Datum exportieren' })
    exportButton.addEventListener('click', async () => {
      exportButton.disabled = true
      const result = await invoke('eve.chat.export', {
        id: state.chatId,
        format: state.exportFormat,
        // Nie die gerade sichtbare Seite unterschieben: der Chat kennt seine eigene Quelle.
        url: state.chatUrl || ''
      }).catch((err) => ({ ok: false, error: err.message }))
      exportButton.disabled = false
      if (result?.ok) setNotice(`Chat exportiert: ${result.path || result.format}`)
      else if (!result?.canceled) setError(result?.error || 'Chat wurde nicht exportiert.')
      refresh()
    })
    exportBar.append(exportFormat, exportButton)
    root.appendChild(exportBar)
  }

  const messages = el('div', { class: 'eve-messages' })
  if (!state.messages.length) {
    messages.appendChild(
      el('div', {
        class: 'eve-empty',
        text: state.includeTabs
          ? 'Markiere Text auf einer Seite oder stelle eine Frage. Die offenen Tabs werden mitgeschickt.'
          : 'Markiere Text auf einer Seite, wähle eine Schnellaktion oder stelle eine Frage. Nichts verlässt deinen Rechner außer an den Endpoint.'
      })
    )
  }
  for (const message of state.messages) messages.appendChild(messageNode(message, refresh))
  if (state.busy) messages.appendChild(el('div', { class: 'eve-thinking', text: 'EVE denkt …' }))
  root.appendChild(messages)

  const composer = el('div', { class: 'eve-composer' })
  const input = el('textarea', {
    class: 'eve-input',
    rows: 2,
    placeholder: 'Frage an EVE … (Strg+Enter sendet)',
    spellcheck: 'false'
  })
  input.value = state.draft
  input.addEventListener('input', () => {
    state.draft = input.value
  })
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      runAction('', input.value, refresh)
    }
  })
  const send = el('button', { class: 'button primary', text: state.busy ? '…' : 'Senden', disabled: state.busy })
  send.addEventListener('click', () => runAction('', input.value, refresh))
  composer.append(input, send)
  root.appendChild(composer)
  return root
}

async function runAction(action, prompt, refresh) {
  if (state.busy) return
  const text = String(prompt || '').trim()
  if (!action && !text) return
  state.busy = true
  setError('')
  state.draft = text
  refresh()
  let result
  try {
    const context = await invoke('eve.context', { includeTabs: state.includeTabs }).catch(() => state.context)
    state.context = context
    result = await invoke('eve.ask', {
      chatId: state.chatId,
      prompt: text,
      action,
      context,
      language: state.language
    })
  } catch (err) {
    result = { ok: false, error: err?.message || 'EVE ist nicht erreichbar.' }
  }
  state.busy = false
  if (!result?.ok) {
    setError(result?.error || 'EVE ist nicht erreichbar.')
    if (result?.chatId) state.chatId = result.chatId
    if (result?.chat) {
      state.messages = result.chat.messages || []
      state.chatUrl = result.chat.url || ''
    }
  } else {
    state.chatId = result.chatId
    state.messages = result.chat?.messages || []
    state.chatUrl = result.chat?.url || ''
    state.draft = ''
    setNotice('Antwort von EVE.')
  }
  state.chats = await invoke('eve.chats').catch(() => state.chats)
  refresh()
}
