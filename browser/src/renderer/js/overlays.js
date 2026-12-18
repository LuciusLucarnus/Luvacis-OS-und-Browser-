/**
 * Overlays.
 *
 * Große Seiten (Einstellungen, Lesezeichen, Verlauf, Downloads), die
 * Befehlspalette und Dialoge (Berechtigungen, Daten löschen). Solange ein
 * Overlay offen ist, sind die Webansichten ausgeblendet – so ist die Seite
 * vollständig sichtbar und bedienbar.
 */

import {
  $,
  el,
  escapeHtml,
  prettyUrl,
  hostOf,
  faviconNode,
  debounce,
  formatBytes,
  dayLabel,
  relativeTime,
  formatTime
} from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { onState, getSnapshot, getSettings } from './state.js?v=1.15.0'
import { setOverlaySource } from './layout.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import { ENGINES, CUSTOM_ENGINE, engineLabel, normalizeTemplate } from './engines.js?v=1.15.0'
import { renderPalette } from './palette.js?v=1.15.0'

const SETTINGS_SECTIONS = [
  { id: 'allgemein', label: 'Allgemein', icon: 'settings' },
  { id: 'standard', label: 'Standardbrowser', icon: 'globe' },
  { id: 'darstellung', label: 'Darstellung', icon: 'palette' },
  { id: 'suche', label: 'Suche', icon: 'search' },
  { id: 'datenschutz', label: 'Datenschutz', icon: 'shield' },
  { id: 'tabs', label: 'Tabs & Speicher', icon: 'tabs' },
  { id: 'downloads', label: 'Downloads', icon: 'download' },
  { id: 'erweitert', label: 'Erweitert', icon: 'settings' },
  { id: 'erweiterungen', label: 'Erweiterungen', icon: 'extensions' },
  { id: 'daten', label: 'Daten & Pfade', icon: 'folder' },
  { id: 'shortcuts', label: 'Tastenkürzel', icon: 'palette' },
  { id: 'ueber', label: 'Über Lucavis', icon: 'info' }
]

const SHORTCUTS = [
  ['Strg + T', 'Neuer Tab'],
  ['Strg + W', 'Tab schließen'],
  ['Strg + Umschalt + T', 'Geschlossenen Tab zurückholen'],
  ['Strg + Tab', 'Nächster Tab'],
  ['Strg + 1 … 8', 'Tab an Position wählen'],
  ['Strg + 9', 'Letzten Tab wählen'],
  ['Strg + L', 'Adresszeile fokussieren'],
  ['Strg + Umschalt + K', 'Befehlspalette: Tabs, Verlauf, Lesezeichen, Befehle'],
  ['Strg + Umschalt + S', 'Split View öffnen oder schließen'],
  ['Strg + Alt + M', 'Ambient-Modus starten (Esc beendet)'],
  ['Strg + Umschalt + C', 'Quick Capture öffnen'],
  ['Strg + D', 'Lesezeichen setzen oder entfernen'],
  ['Strg + Umschalt + B', 'Lesezeichenleiste ein-/ausblenden'],
  ['Strg + H', 'Verlauf'],
  ['Strg + J', 'Downloads'],
  ['Strg + ,', 'Einstellungen'],
  ['Strg + R', 'Neu laden'],
  ['Strg + Umschalt + R', 'Ohne Cache neu laden'],
  ['Strg + F', 'Auf der Seite suchen'],
  ['Strg + G / Umschalt + G', 'Nächster / vorheriger Treffer'],
  ['F9', 'Reader-Modus (Schrift, Breite, Farbe je Website gemerkt)'],
  ['Im Reader: + / − / W / F / T / P', 'Schrift größer/kleiner, Breite, Schriftart, Farbe, Drucken'],
  ['Strg + Alt + P', 'Tab-Vorschau als Snapshot zeigen'],
  ['Strg + Alt + A', 'Aktuelle Seite als App anlegen'],
  ['Strg + Umschalt + E', 'Seitenleiste ein-/ausblenden'],
  ['Strg + Umschalt + N', 'Privates Fenster'],
  ['Strg + Alt + S', 'Screenshot'],
  ['Strg + O', 'Datei öffnen'],
  ['Strg + U', 'Quelltext anzeigen'],
  ['Strg + P', 'Drucken'],
  ['Strg + S', 'Seite speichern'],
  ['F11', 'Vollbild'],
  ['Strg + Umschalt + I', 'Entwicklerwerkzeuge'],
  ['Alt + ← / →', 'Zurück / Vorwärts'],
  ['Strg + + / − / 0', 'Zoom vergrößern / verkleinern / zurücksetzen'],
  ['Strg + Umschalt + M', 'Tab stummschalten'],
  ['Strg + Umschalt + Entf', 'Browserdaten löschen'],
  ['Alt + Umschalt + X', 'Panik: alle Tabs und Fenster schließen, Startseite zeigen'],
  ['Esc', 'Overlay oder Suche schließen']
]

const GROUP_COLORS = ['#3b82f6', '#14b8a6', '#22c55e', '#eab308', '#f97316', '#ef4444', '#8b7bff', '#ec4899']


export function initOverlays(ctx) {
  const api = ctx.api
  const overlay = $('#overlay')

  let current = null
  let settingsSection = 'allgemein'
  let downloadsTimer = null
  let refreshKey = ''

  /* ------------------------------------------------------------------ Helfer */

  function icon(name, size = 16) {
    return (icons[name] || icons.info)({ size })
  }

  function close() {
    current = null
    overlay.hidden = true
    overlay.textContent = ''
    setOverlaySource('overlay', false)
    clearInterval(downloadsTimer)
    downloadsTimer = null
    refreshKey = ''
  }

  function open(kind, data = {}) {
    current = { kind, data }
    if (kind === 'settings' && data.section) settingsSection = data.section
    // Beim direkten Wechsel zwischen Ansichten darf kein alter Timer weiterlaufen.
    clearInterval(downloadsTimer)
    downloadsTimer = null
    render()
  }

  function mount(panel, { modal = false } = {}) {
    overlay.textContent = ''
    overlay.hidden = false
    overlay.dataset.modal = modal ? '1' : '0'
    overlay.appendChild(panel)
    setOverlaySource('overlay', true)
  }

  function closeButton() {
    const button = el('button', { class: 'overlay-close', title: 'Schließen (Esc)', 'aria-label': 'Schließen' })
    button.innerHTML = icon('close', 15)
    button.addEventListener('click', close)
    return button
  }

  function pagePanel(title, subtitle, content, actions = [], { modal = false } = {}) {
    const panel = el('div', { class: 'overlay-panel' })
    const head = el('div', { class: 'overlay-head' })
    const titleWrap = el('div', {})
    titleWrap.appendChild(el('h1', { text: title }))
    if (subtitle) titleWrap.appendChild(el('div', { class: 'sub', text: subtitle }))
    head.appendChild(titleWrap)
    head.appendChild(el('div', { class: 'grow' }))
    for (const action of actions) head.appendChild(action)
    head.appendChild(closeButton())
    const body = el('div', { class: 'overlay-body' })
    body.appendChild(content)
    panel.append(head, body)
    mount(panel, { modal })
    return body
  }

  function toggle(initial, onChange, title = '') {
    const button = el('button', { class: `switch${initial ? ' on' : ''}`, title, role: 'switch', 'aria-checked': initial ? 'true' : 'false' })
    button.addEventListener('click', () => {
      const next = !button.classList.contains('on')
      button.classList.toggle('on', next)
      button.setAttribute('aria-checked', next ? 'true' : 'false')
      onChange(next)
    })
    return button
  }

  function settingRow(field, hint, control) {
    const row = el('div', { class: 'setting' })
    const text = el('div', {})
    text.appendChild(el('div', { class: 'field', text: field }))
    if (hint) text.appendChild(el('div', { class: 'hint', text: hint }))
    const controlWrap = el('div', { class: 'control' })
    controlWrap.appendChild(control)
    row.append(text, controlWrap)
    return row
  }

  function section(title, children = []) {
    const wrap = el('div', { class: 'settings-section' })
    if (title) wrap.appendChild(el('h2', { text: title }))
    for (const child of children) wrap.appendChild(child)
    return wrap
  }

  function button(label, { variant = '', iconName = '', onClick } = {}) {
    const node = el('button', { class: `button${variant ? ' ' + variant : ''}` })
    if (iconName) node.innerHTML = icon(iconName, 14)
    if (label) node.appendChild(el('span', { text: label }))
    if (onClick) node.addEventListener('click', onClick)
    return node
  }

  function saveSettings(patch) {
    api.invoke('settings.set', patch)
  }

  /** Zweite Rückfrage vor dem Ausschalten der Erwachsenensperre. */
  function askAdultDisable() {
    const settings = getSettings()
    const pin = settings.adultLockHasPin
      ? el('input', {
          class: 'text-input',
          type: 'password',
          inputmode: 'numeric',
          maxlength: '12',
          autocomplete: 'current-password',
          placeholder: 'PIN',
          'aria-label': 'PIN zum Ausschalten'
        })
      : null
    if (pin) pin.style.width = '100%'
    const error = el('div', { class: 'hint settings-small' })
    const content = el('div', {}, [
      el('div', {
        class: 'card-sub',
        text: 'Die Sperre bleibt lokal. Ohne die richtige PIN wird sie nicht ausgeschaltet.'
      }),
      pin ? el('div', { class: 'field-label', text: 'PIN', style: 'margin-top:16px' }) : null,
      pin,
      error
    ])
    const cancel = button('Abbrechen', { onClick: () => renderSettings() })
    const confirm = button('Sperre wirklich ausschalten', {
      variant: 'danger',
      onClick: async () => {
        confirm.disabled = true
        const result = await call(api, 'adultLock.disable', { pin: pin ? pin.value : '' })
        confirm.disabled = false
        if (!result?.ok) {
          error.textContent = result?.error || 'Die Sperre bleibt an.'
          error.style.color = 'var(--danger)'
          return
        }
        close()
        ctx.setStatus?.('Erwachsenensperre ausgeschaltet.', 'info', { lock: true })
        open('settings', { section: 'erweitert' })
      }
    })
    content.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && pin) {
        event.preventDefault()
        confirm.click()
      }
    })
    pagePanel('Sperre ausschalten', 'Bitte bestätigen', content, [cancel, confirm], { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('narrow')
    pin?.focus()
  }

  /** PIN setzen, ändern oder entfernen. Die alte PIN ist Pflicht, wenn eine gesetzt ist. */
  function askAdultPin() {
    const settings = getSettings()
    const hasPin = !!settings.adultLockHasPin
    const oldPin = hasPin
      ? el('input', {
          class: 'text-input',
          type: 'password',
          inputmode: 'numeric',
          maxlength: '12',
          autocomplete: 'current-password',
          placeholder: 'Alte PIN',
          'aria-label': 'Alte PIN'
        })
      : null
    const newPin = el('input', {
      class: 'text-input',
      type: 'password',
      inputmode: 'numeric',
      maxlength: '12',
      autocomplete: 'new-password',
      placeholder: 'Neue PIN (4 bis 12 Ziffern)',
      'aria-label': 'Neue PIN'
    })
    for (const field of [oldPin, newPin]) if (field) field.style.width = '100%'
    const error = el('div', { class: 'hint settings-small' })
    const content = el('div', {}, [
      el('div', {
        class: 'card-sub',
        text: hasPin
          ? 'Zum Ändern ist die alte PIN nötig. Leer lassen und „PIN entfernen“ wählt keine PIN.'
          : 'Optional. Die PIN schützt das Ausschalten der Sperre. 4 bis 12 Ziffern.'
      }),
      oldPin ? el('div', { class: 'field-label', text: 'Alte PIN', style: 'margin-top:14px' }) : null,
      oldPin,
      el('div', { class: 'field-label', text: 'Neue PIN', style: 'margin-top:14px' }),
      newPin,
      error
    ])
    const cancel = button('Abbrechen', { onClick: () => renderSettings() })
    const save = button('PIN speichern', {
      variant: 'primary',
      onClick: async () => {
        save.disabled = true
        const result = await call(api, 'adultLock.setPin', {
          oldPin: oldPin ? oldPin.value : '',
          newPin: newPin.value
        })
        save.disabled = false
        if (!result?.ok) {
          error.textContent = result?.error || 'PIN nicht geändert.'
          error.style.color = 'var(--danger)'
          return
        }
        close()
        ctx.setStatus?.(hasPin ? 'PIN geändert.' : 'PIN gesetzt.', 'ok', { lock: true })
        open('settings', { section: 'erweitert' })
      }
    })
    const actions = [cancel, save]
    if (hasPin) {
      actions.push(
        button('PIN entfernen', {
          onClick: async () => {
            const result = await call(api, 'adultLock.setPin', {
              oldPin: oldPin ? oldPin.value : '',
              newPin: ''
            })
            if (!result?.ok) {
              error.textContent = result?.error || 'PIN nicht entfernt.'
              error.style.color = 'var(--danger)'
              return
            }
            close()
            ctx.setStatus?.('PIN entfernt. Die Sperre lässt sich ohne PIN ausschalten.', 'info', { lock: true })
            open('settings', { section: 'erweitert' })
          }
        })
      )
    }
    content.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault()
        save.click()
      }
    })
    pagePanel(hasPin ? 'PIN ändern' : 'PIN setzen', 'Optional und nur lokal', content, actions, { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('narrow')
    ;(oldPin || newPin).focus()
  }

  /* -------------------------------------------------------------- Einstellungen */

  function renderSettings() {
    const settings = getSettings()
    const panel = el('div', { class: 'overlay-panel settings-panel' })
    const head = el('div', { class: 'overlay-head' })
    const titleWrap = el('div', {})
    titleWrap.appendChild(el('h1', { text: 'Einstellungen' }))
    titleWrap.appendChild(el('div', { class: 'sub', text: 'Alles bleibt auf diesem Rechner. Keine Konten, keine Cloud.' }))
    head.append(titleWrap, el('div', { class: 'grow' }), closeButton())

    const layout = el('div', { class: 'settings' })
    const nav = el('div', { class: 'settings-nav' })
    const main = el('div', { class: 'settings-main' })

    for (const entry of SETTINGS_SECTIONS) {
      const navButton = el('button', { class: settingsSection === entry.id ? 'is-active' : '' })
      navButton.innerHTML = icon(entry.icon, 15)
      navButton.appendChild(el('span', { text: entry.label }))
      navButton.addEventListener('click', () => {
        settingsSection = entry.id
        renderSettings()
      })
      nav.appendChild(navButton)
    }

    main.appendChild(buildSettingsSection(settings))
    layout.append(nav, main)
    panel.append(head, layout)
    mount(panel)
  }

  function buildSettingsSection(settings) {
    const view = el('div', {})

    if (settingsSection === 'allgemein') {
      view.append(
        section('Verhalten', [
          settingRow(
            'Sitzung wiederherstellen',
            'Beim nächsten Start die zuletzt offenen Tabs zurückholen.',
            toggle(settings.restoreSession !== false, (value) => saveSettings({ restoreSession: value }))
          ),
          settingRow(
            'Lesezeichenleiste anzeigen',
            'Direkt unter der Adresszeile (Strg+Umschalt+B).',
            toggle(settings.bookmarkBar !== false, (value) => saveSettings({ bookmarkBar: value }))
          ),
          settingRow(
            'Rechtschreibprüfung',
            'Prüft Eingabefelder auf Websites. Greift für neue Tabs.',
            toggle(settings.spellcheck !== false, (value) => saveSettings({ spellcheck: value }))
          )
        ]),
        section('Start', [
          settingRow(
            'Neuer Tab',
            'Zeigt Uhr, Schnellzugriffe und den letzten Verlauf.',
            el('span', { class: 'badge', text: 'Standard' })
          )
        ]),
        section('Panik', [
          settingRow(
            'Verlauf und Downloads löschen',
            'Nach dem Panik-Knopf: Verlauf der letzten 15 Minuten und Downloadliste. Standard an.',
            toggle(settings.panicCleanup !== false, (value) => saveSettings({ panicCleanup: value }))
          ),
          settingRow(
            'Ruhebildschirm',
            'Zeigt fünf Minuten lang „Kurz durchgeatmet“ mit einem Knopf zurück. Standard aus.',
            toggle(settings.panicCalmScreen === true, (value) => saveSettings({ panicCalmScreen: value }))
          )
        ])
      )
    }

    if (settingsSection === 'standard') {
      const statusBadge = el('span', { class: 'badge', text: 'Wird geprüft …' })
      const hint = el('div', {
        class: 'card-sub',
        text: 'Lucavis Browser prüft beim Start, ob er http- und https-Links aus anderen Programmen bekommt.'
      })
      const setButton = button('Als Standard festlegen', {
        variant: 'primary',
        iconName: 'globe',
        onClick: async () => {
          const status = await call(api, 'defaults.set')
          statusBadge.textContent = status?.isDefault ? 'Standard' : 'Nicht Standard'
          hint.textContent = status?.hint || ''
          ctx.setStatus?.(
            status?.isDefault
              ? 'Lucavis Browser ist Standardbrowser.'
              : 'Lucavis Browser hat die Registrierung angefordert – das System bestätigt den Standard noch nicht.',
            status?.isDefault ? 'ok' : 'info',
            { lock: true }
          )
        }
      })
      view.append(
        section('Standardbrowser', [
          settingRow('Status', 'Ob Lucavis Browser Links aus anderen Apps annimmt.', statusBadge),
          settingRow(
            'Festlegen',
            'Trägt Lucavis Browser für http und https ein. Unter Linux entscheidet die Desktop-Umgebung (xdg-settings).',
            setButton
          )
        ]),
        el('div', { class: 'card' }, [
          el('div', { class: 'card-title', text: 'Links aus anderen Programmen' }),
          hint,
          el('div', {
            class: 'card-sub',
            text: 'Beim Start und bei laufendem Lucavis Browser werden Adressen als neue Tabs geöffnet. Ohne Link startet Lucavis Browser normal mit dem letzten Arbeitsbereich.'
          })
        ])
      )
      call(api, 'defaults.status')
        .then((status) => {
          if (!status) return
          statusBadge.textContent = status.isDefault ? 'Standard' : 'Nicht Standard'
          hint.textContent = status.hint || ''
        })
        .catch(() => {
          statusBadge.textContent = 'Unbekannt'
        })
    }

    if (settingsSection === 'darstellung') {
      const swatches = el('div', { class: 'theme-swatches' })
      for (const [value, label] of [
        ['dark', 'Dunkel'],
        ['light', 'Hell'],
        ['amoled', 'Schwarz'],
        ['system', 'System']
      ]) {
        const swatch = el('button', { class: `swatch${settings.theme === value ? ' is-active' : ''}`, dataset: { value }, text: label })
        swatch.addEventListener('click', () => saveSettings({ theme: value }))
        swatches.appendChild(swatch)
      }
      const accents = el('div', { class: 'accent-dots' })
      const accentColors = { violet: '#8b7bff', teal: '#14b8a6', amber: '#f59e0b', rose: '#f43f5e', blue: '#3b82f6' }
      for (const [value, color] of Object.entries(accentColors)) {
        const dot = el('button', {
          class: `accent-dot${settings.accent === value ? ' is-active' : ''}`,
          title: value,
          style: `--dot:${color}`
        })
        dot.addEventListener('click', () => saveSettings({ accent: value }))
        accents.appendChild(dot)
      }
      const readerTheme = el('select', { class: 'select' })
      for (const [value, label] of [
        ['dark', 'Dunkel'],
        ['sepia', 'Sepia'],
        ['light', 'Hell']
      ]) {
        readerTheme.appendChild(
          el('option', { value, text: label, selected: (settings.reader?.theme || 'dark') === value })
        )
      }
      readerTheme.addEventListener('change', () => {
        saveSettings({ reader: { ...(settings.reader || {}), theme: readerTheme.value } })
      })
      const readerFont = el('select', { class: 'select' })
      for (const [value, label] of [
        ['serif', 'Serif'],
        ['sans', 'Sans']
      ]) {
        readerFont.appendChild(
          el('option', { value, text: label, selected: (settings.reader?.font || 'serif') === value })
        )
      }
      readerFont.addEventListener('change', () => {
        saveSettings({ reader: { ...(settings.reader || {}), font: readerFont.value } })
      })
      const readerSize = el('select', { class: 'select' })
      for (const value of [0.9, 1, 1.05, 1.15, 1.3, 1.5]) {
        readerSize.appendChild(
          el('option', {
            value: String(value),
            text: `${Math.round(value * 100)} %`,
            selected: Math.abs((settings.reader?.size || 1.05) - value) < 0.001
          })
        )
      }
      readerSize.addEventListener('change', () => {
        saveSettings({ reader: { ...(settings.reader || {}), size: Number(readerSize.value) } })
      })
      const readerWide = toggle(!!settings.reader?.wide, (value) =>
        saveSettings({ reader: { ...(settings.reader || {}), wide: value } })
      )
      view.append(
        section('Farbschema', [
          settingRow('Erscheinungsbild', 'Dunkel ist Standard. „System“ folgt Windows.', swatches),
          settingRow('Akzentfarbe', 'Gilt für aktive Tabs, Schalter und Buttons.', accents)
        ]),
        section('Reader-Vorgabe', [
          settingRow(
            'Schrift, Farbe, Größe',
            'Gilt für neue Seiten. Was du im Reader umstellst, merkt sich Lucavis Browser je Website – Strg+Alt+Entf löscht nur die Browserdaten, nicht diese Wahl.',
            el('div', { class: 'inline-controls' }, [readerFont, readerTheme, readerSize])
          ),
          settingRow('Breite', 'Breite Lesespalte (58 statt 44 rem).', readerWide)
        ]),
        section('Hinweis', [
          el('div', {
            class: 'card',
            html: `<div class="card-title">Ruhig statt grell</div><div class="card-sub">Lucavis Browser verzichtet bewusst auf blinkende Werbeflächen, News-Feeds und Belohnungssysteme. Die Oberfläche bleibt ruhig, auch nach Wochen.</div>`
          })
        ])
      )
    }

    if (settingsSection === 'suche') {
      const hasCustom = !!normalizeTemplate(settings.customEngine?.template)
      const custom = el('input', {
        class: 'text-input',
        type: 'text',
        value: settings.customEngine?.template || '',
        placeholder: 'https://example.org/s?q=%s',
        spellcheck: 'false'
      })
      const saveCustom = () => {
        const template = normalizeTemplate(custom.value)
        if (!template) {
          custom.classList.add('is-invalid')
          ctx.setStatus?.(
            'Eigene Suchmaschine: Adresse mit %s angeben, z. B. https://example.org/s?q=%s',
            'danger',
            { lock: true }
          )
          return
        }
        custom.classList.remove('is-invalid')
        custom.value = template
        saveSettings({ customEngine: { template, label: CUSTOM_ENGINE.label } })
        ctx.setStatus?.('Eigene Suchmaschine gespeichert.', 'ok', { lock: true })
        renderSettings()
      }
      custom.addEventListener('change', saveCustom)
      custom.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') saveCustom()
      })

      // Erst nach dem Feld: Die Prüfung greift auf seinen Wert zu.
      const select = el('select', { class: 'select' })
      for (const engine of [...ENGINES, CUSTOM_ENGINE]) {
        const option = el('option', {
          value: engine.id,
          text: engine.label,
          selected: settings.searchEngine === engine.id
        })
        // Ohne brauchbare Vorlage wäre die Wahl ein stiller Fallback auf DuckDuckGo.
        if (engine.id === 'custom' && !hasCustom) option.disabled = true
        select.appendChild(option)
      }
      select.addEventListener('change', () => {
        const chosen = select.value
        if (chosen === 'custom' && !normalizeTemplate(custom.value)) {
          ctx.setStatus?.('Eigene Suchmaschine: erst eine Adresse mit %s eintragen.', 'danger', { lock: true })
          renderSettings()
          return
        }
        saveSettings({ searchEngine: chosen })
        ctx.setStatus?.(`Suchmaschine: ${engineLabel(chosen)}`, 'ok', { lock: true })
      })

      view.append(
        section('Suchmaschine', [
          settingRow('Standard', 'Wird benutzt, wenn die Eingabe keine Adresse ist.', select),
          settingRow(
            'Eigene Suchmaschine',
            'URL mit %s an der Stelle des Suchbegriffs. Fehlendes https:// wird ergänzt.',
            custom
          )
        ]),
        section('Adresszeile', [
          settingRow(
            'Tracking-Parameter entfernen',
            'Entfernt utm_*, fbclid, gclid & Co. aus eingefügten und getippten Adressen.',
            toggle(settings.stripTracking !== false, (value) => saveSettings({ stripTracking: value }))
          )
        ])
      )
    }

    if (settingsSection === 'datenschutz') {
      view.append(
        section('Schutz', [
          settingRow(
            'Werbung und Tracking blocken',
            'Basisliste mit Werbe-, Analyse- und Attributionsdiensten. Pro Seite abschaltbar.',
            toggle(settings.shields !== false, (value) => saveSettings({ shields: value }))
          ),
          settingRow(
            'HTTPS zuerst',
            'Versucht zuerst die verschlüsselte Variante einer Adresse und fällt bei Bedarf zurück.',
            toggle(settings.httpsFirst !== false, (value) => saveSettings({ httpsFirst: value }))
          ),
          settingRow(
            'Do Not Track mitsenden',
            'Sendet DNT und Sec-GPC an Websites (freiwillig, viele ignorieren es).',
            toggle(settings.sendDnt !== false, (value) => saveSettings({ sendDnt: value }))
          )
        ]),
        section('Kopierverlauf', [
          settingRow(
            'Kopierten Text und Bilder merken',
            'Nur lokal, ohne Konto und ohne Netzwerk. Höchstens 200 Einträge, Bilder bis 4 MiB. Passwortfelder werden nie erfasst.',
            toggle(settings.clipboardHistory !== false, (value) => saveSettings({ clipboardHistory: value }))
          ),
          settingRow(
            'Nie erfassen',
            'Eine Domain pro Zeile, z. B. bank.de. Subdomains wie online.bank.de gelten mit. Text und Bilder dieser Seiten landen nie im Verlauf.',
            (() => {
              const list = el('textarea', {
                class: 'text-input',
                rows: '4',
                spellcheck: 'false',
                placeholder: 'bank.de\nmein-konto.example',
                style: 'width:100%;min-height:86px;resize:vertical'
              })
              list.value = (settings.clipboardBlocklist || []).join('\n')
              list.addEventListener('change', () => {
                saveSettings({ clipboardBlocklist: list.value.split(/\r?\n/) })
                ctx.setStatus?.('Ausnahmen für den Kopierverlauf gespeichert.', 'ok', { lock: true })
              })
              return list
            })()
          ),
          settingRow(
            'Verlauf löschen',
            'Entfernt alle gemerkten Texte und Bilder von diesem Rechner.',
            button('Alles löschen', {
              iconName: 'trash',
              onClick: async () => {
                await call(api, 'clipboard.clear')
                ctx.setStatus?.('Kopierverlauf gelöscht.', 'info', { lock: true })
              }
            })
          )
        ]),
        section('Aufräumen', [
          settingRow(
            'Website-Daten',
            'Cookies, Speicher und Cache dieser Sitzung löschen.',
            button('Daten löschen …', { iconName: 'trash', onClick: () => open('clear-data') })
          ),
          settingRow(
            'Berechtigungen',
            'Gespeicherte Entscheidungen für Kamera, Standort und Benachrichtigungen verwerfen.',
            button('Zurücksetzen', {
              onClick: async () => {
                await call(api, 'permissions.reset')
                ctx.setStatus?.('Berechtigungen zurückgesetzt.', 'ok', { lock: true })
              }
            })
          ),
          settingRow(
            'Eigene Filterlisten',
            'EasyList oder Hosts-Listen ergänzen.',
            button('Listen verwalten', {
              iconName: 'shield',
              onClick: () => {
                close()
                ctx.setSidebar('shield')
              }
            })
          )
        ]),
        el('div', {
          class: 'card',
          html: `<div class="card-title">Kein Telemetrie-Versand</div><div class="card-sub">Lucavis Browser sendet keine Nutzungsdaten. Es gibt keine Konten, keine Werbe-IDs und keine Synchronisation.</div>`
        })
      )
    }

    if (settingsSection === 'tabs') {
      const minutes = el('select', { class: 'select' })
      for (const value of [10, 15, 30, 60, 120]) {
        minutes.appendChild(
          el('option', { value: String(value), text: `${value} Minuten`, selected: Number(settings.suspendAfterMinutes) === value })
        )
      }
      minutes.addEventListener('change', () => saveSettings({ suspendAfterMinutes: Number(minutes.value) }))
      view.append(
        section('Speicher', [
          settingRow(
            'Inaktive Tabs einfrieren',
            'Gibt den Speicher ungenutzter Tabs frei und lädt sie beim nächsten Klick neu.',
            toggle(settings.suspendTabs !== false, (value) => saveSettings({ suspendTabs: value }))
          ),
          settingRow('Einfrieren nach', 'Angeheftete Tabs und Tabs mit Ton bleiben aktiv.', minutes),
          settingRow(
            'Vorschau beim Überfahren',
            'Zeigt nach kurzem Verweilen einen gespeicherten Snapshot des Tabs – kein laufender Renderer, schlafende Tabs bleiben schlafend. Tastaturweg: Strg+Alt+P oder Befehlspalette.',
            toggle(settings.tabPreviews !== false, (value) => saveSettings({ tabPreviews: value }))
          )
        ]),
        section('Arbeitsbereich-Snapshots', [
          settingRow(
            'Beim Beenden automatisch',
            'Legt beim Schließen des Hauptfensters einen Snapshot »Beim Beenden« an. Aus ist der Standard; ein neuer Auto-Stand ersetzt den alten.',
            toggle(settings.autoSnapshotOnQuit === true, (value) => saveSettings({ autoSnapshotOnQuit: value }))
          ),
          settingRow(
            'Jetzt einfrieren',
            'Tabs, Reihenfolge, Gruppen, stumm/aktiv, Fenstergröße und optional Notizen und Reader-Zustand sichern.',
            button('Snapshot anlegen …', {
              iconName: 'workspace',
              onClick: () => {
                close()
                open('snapshot-save', { count: (getSnapshot()?.snapshots || []).length })
              }
            })
          )
        ]),
        section('Verhalten', [
          settingRow(
            'Kontextmenü für Tabs',
            'Rechtsklick auf einen Tab: Gruppe, anheften, einfrieren, Splitscreen, duplizieren.',
            el('span', { class: 'badge', text: 'aktiv' })
          ),
          settingRow(
            'Split View',
            'Zwei Panes mit eigenen Tabs, ziehbarer Trenner – Symbol in der Adresszeile, Rechtsklick auf einen Tab oder Strg+Umschalt+S.',
            el('span', { class: 'badge', text: 'aktiv' })
          ),
          settingRow(
            'Arbeitsbereiche',
            'Eigene Tabs und Gruppen je Bereich. In der Seitenleiste unter »Tabs« umschalten, umbenennen (Doppelklick) und löschen.',
            el('span', { class: 'badge', text: 'aktiv' })
          )
        ])
      )
    }

    if (settingsSection === 'downloads') {
      const folder = el('input', {
        class: 'text-input',
        type: 'text',
        value: settings.downloadsFolder || '',
        placeholder: 'Standardordner des Systems',
        spellcheck: 'false'
      })
      folder.addEventListener('change', () => saveSettings({ downloadsFolder: folder.value.trim() }))
      view.append(
        section('Speicherort', [
          settingRow('Ordner', 'Leer lassen für den normalen Download-Ordner.', folder),
          settingRow(
            'Ordner wählen',
            'Alternativ direkt im Dateidialog.',
            button('Durchsuchen …', {
              iconName: 'folder',
              onClick: async () => {
                const result = await call(api, 'settings.pickFolder')
                if (result?.ok) {
                  folder.value = result.folder
                  ctx.setStatus?.('Download-Ordner gesetzt.', 'ok', { lock: true })
                }
              }
            })
          )
        ]),
        el('div', {
          class: 'card',
          html: `<div class="card-sub">Downloads laufen ohne Rückfrage in diesen Ordner, mit Fortschritt und Pause in der Seitenleiste. Screenshots landen in <code>Lucavis Screenshots</code>.</div>`
        })
      )
    }

    if (settingsSection === 'erweitert') {
      const enabled = settings.adultLockEnabled !== false
      const lockSwitch = el('button', {
        class: `switch${enabled ? ' on' : ''}`,
        role: 'switch',
        'aria-checked': enabled ? 'true' : 'false',
        title: enabled ? 'Erwachsenensperre ausschalten' : 'Erwachsenensperre einschalten',
        'aria-label': 'Erwachsenensperre'
      })
      lockSwitch.addEventListener('click', async () => {
        if (enabled) {
          askAdultDisable()
          return
        }
        const result = await call(api, 'adultLock.enable')
        if (!result?.ok) {
          ctx.setStatus?.(result?.error || 'Sperre nicht eingeschaltet.', 'warn', { lock: true })
          return
        }
        ctx.setStatus?.('Erwachsenensperre eingeschaltet.', 'ok', { lock: true })
        renderSettings()
      })
      const pinButton = button(settings.adultLockHasPin ? 'PIN ändern' : 'PIN setzen', {
        iconName: 'lock',
        onClick: () => askAdultPin()
      })
      view.append(
        el('div', { class: 'card' }, [
          el('div', { class: 'card-title', text: 'Erweitert' }),
          el('div', {
            class: 'card-sub',
            text: 'Diese Einstellungen sind absichtlich nicht in der Leiste und nicht in der Befehlspalette.'
          })
        ]),
        section('Schutz', [
          el('div', {
            class: 'hint settings-small',
            text: 'Die Sperre gilt nur für Domains und Subdomains. Sie prüft keine einzelnen Seiteninhalte. Ein anderes Gerät oder ein VPN umgeht sie.'
          }),
          settingRow(
            'Erwachsenenseiten sperren',
            'Lokale Liste, ab dem ersten Start an. Keine Cloud, keine Meldung von Adressen, keine Telemetrie.',
            lockSwitch
          ),
          settingRow(
            'PIN',
            'Optional. Ist eine PIN gesetzt, braucht das Ausschalten die PIN; das Ändern braucht die alte PIN. Ohne PIN ist der Schalter frei.',
            pinButton
          ),
          el('div', {
            class: 'hint settings-small',
            text: 'Zum Ausschalten: Einstellungen → Erweitert → Schutz, ganz unten.'
          })
        ])
      )
    }

    if (settingsSection === 'erweiterungen') {
      const listWrap = el('div', { class: 'grid-cards' })
      const addButton = button('Erweiterung laden …', {
        variant: 'primary',
        iconName: 'extensions',
        onClick: async () => {
          const result = await call(api, 'extensions.add')
          if (result?.ok) {
            ctx.setStatus?.(`${result.extension.name} geladen.`, 'ok', { lock: true })
            renderSettings()
          } else if (result?.error) {
            ctx.setStatus?.(result.error, 'danger', { lock: true })
          }
        }
      })
      view.append(
        section('Geladen', [listWrap]),
        el('div', { class: 'toolbar-row' }, [addButton]),
        el('div', {
          class: 'card',
          html: `<div class="card-title">Was funktioniert – und was nicht</div><div class="card-sub">Lucavis Browser lädt entpackte Chrome-Erweiterungen (Manifest V2/V3) aus einem Ordner. Der Chrome Web Store selbst wird nicht unterstützt, weil Anmeldung und Signaturprüfung fehlen. Nach dem Laden greifen Inhalts-Skripte und die meisten Lesezeichen-/Tab-APIs.</div>`
        })
      )
      call(api, 'extensions.list').then((entries) => {
        listWrap.textContent = ''
        if (!entries || !entries.length) {
          listWrap.appendChild(el('div', { class: 'card-sub', text: 'Noch keine Erweiterung geladen.' }))
          return
        }
        for (const entry of entries) {
          const card = el('div', { class: 'bookmark-card' })
          const main = el('div', { class: 'main' })
          main.appendChild(el('div', { class: 'title', text: entry.name }))
          main.appendChild(el('div', { class: 'url', text: `${entry.version || ''} ${entry.path || ''}` }))
          card.appendChild(main)
          card.appendChild(el('span', { class: `badge ${entry.active ? 'ok' : 'warn'}`, text: entry.active ? 'aktiv' : 'inaktiv' }))
          const remove = el('button', { class: 'icon-btn tiny', title: 'Entfernen' })
          remove.innerHTML = icon('trash', 13)
          remove.addEventListener('click', async () => {
            await call(api, 'extensions.remove', { id: entry.id })
            renderSettings()
          })
          card.appendChild(remove)
          listWrap.appendChild(card)
        }
      })
    }

    if (settingsSection === 'daten') {
      const info = el('div', { class: 'card' })
      info.innerHTML = '<div class="card-sub">Lade Pfade …</div>'
      call(api, 'data.info').then((data) => {
        if (!data) return
        info.innerHTML = `
          <div class="card-title">Version ${escapeHtml(data.version || '1.0.0')}</div>
          <div class="card-sub">
            Chromium ${escapeHtml(data.chrome || '')} · Electron ${escapeHtml(data.electron || '')}<br />
            Daten: <code>${escapeHtml(data.userData || '')}</code><br />
            Downloads: <code>${escapeHtml(data.downloadFolder || '')}</code><br />
            Filterregeln: ${data.rules || 0}
          </div>`
      })
      view.append(
        section('Speicherorte', [info]),
        section('Zurücksetzen', [
          settingRow(
            'Alle Browserdaten löschen',
            'Cookies, Cache, Verlauf und Downloadliste.',
            button('Löschen …', { variant: 'danger', iconName: 'trash', onClick: () => open('clear-data') })
          ),
          settingRow(
            'Einstellungen zurücksetzen',
            'Setzt alles außer Farbschema auf den Ausgangszustand.',
            button('Zurücksetzen', {
              onClick: async () => {
                await call(api, 'settings.reset')
                ctx.setStatus?.('Einstellungen zurückgesetzt.', 'ok', { lock: true })
                renderSettings()
              }
            })
          )
        ])
      )
    }

    if (settingsSection === 'shortcuts') {
      const grid = el('div', { class: 'shortcut-grid' })
      for (const [keys, label] of SHORTCUTS) {
        const row = el('div', { class: 'shortcut-row' })
        row.appendChild(el('span', { text: label }))
        row.appendChild(el('kbd', { text: keys }))
        grid.appendChild(row)
      }
      view.append(section('Tastatur', [grid]))
    }

    if (settingsSection === 'ueber') {
      const info = el('div', { class: 'card' })
      info.innerHTML = '<div class="card-sub">Lade …</div>'
      call(api, 'data.info').then((data) => {
        if (!data) return
        info.innerHTML = `
          <div class="card-title">Lucavis Browser ${escapeHtml(data.version || '1.0.0')}</div>
          <div class="card-sub">Ein Browser auf Chromium-Basis: echte Engine, echte Websites, keine Werbung im Browser.</div>`
      })
      view.append(
        section('Version', [
          info,
          el('div', {
            class: 'card',
            html: `<div class="card-title">Was drin ist</div><div class="card-sub">Tabs (auch senkrecht und in farbigen Gruppen), Splitscreen, Lesezeichen mit Import/Export, Verlauf, Downloads mit Pause, Reader-Modus, Screenshots, Seitenleiste mit Web-Panel, Notizen, Werbe- und Trackingschutz mit eigenen Listen, private Fenster, HTTPS zuerst, ein-/ausfrierbare Tabs, Anmelde-Dialoge für geschützte Seiten, Rechtschreibprüfung, PDF-Anzeige, Erweiterungen aus Ordnern.</div>`
          }),
          el('div', {
            class: 'card',
            html: `<div class="card-title">Was bewusst fehlt</div><div class="card-sub">Krypto-Token, Rewards, Werbe-Feeds, „GX Corner“, Musikplayer-Zwang, Telemetrie, Konten und Cloud-Sync. Ebenso: Passwort-Speicher im Browser (nutze den Schlüsselbund des Systems) und DRM-Streaming (Netflix & Co. brauchen Widevine, das Electron nicht mitbringt).</div>`
          }),
          el('div', {
            class: 'card',
            html: `<div class="card-title">Panik-Knopf</div><div class="card-sub">Alt + Umschalt + X oder der Knopf in der Leiste schließt alle Tabs in allen Fenstern und zeigt die Startseite. Laufende Downloads brechen ab. Eingaben in Passwortfeldern anderer Tabs gehen verloren. Es gibt keine Warnung beim Drücken.</div>`
          }),
          el('div', {
            class: 'card',
            html: `<div class="card-title">Erwachsenensperre</div><div class="card-sub">Zum Ausschalten: Einstellungen → Erweitert → Schutz, ganz unten. Die Sperre prüft nur Domains und Subdomains; ein anderes Gerät oder ein VPN umgeht sie.</div>`
          })
        ])
      )
    }

    return view
  }

  /* ------------------------------------------------------------ Lesezeichen */

  async function renderBookmarksOverlay() {
    const bookmarks = (await call(api, 'bookmarks.list')) || []
    let query = ''
    const content = el('div', {})
    const toolbar = el('div', { class: 'toolbar-row' })
    const search = el('input', { class: 'text-input', type: 'text', placeholder: 'Lesezeichen suchen…', spellcheck: 'false' })
    search.style.flex = '1 1 240px'
    const addCurrent = button('Aktuelle Seite merken', {
      variant: 'primary',
      iconName: 'star',
      onClick: async () => {
        const state = getSnapshot()
        const tab = state?.tabs.find((entry) => entry.id === state.activeTabId)
        if (!tab || tab.internal) return
        await call(api, 'bookmarks.add', { url: tab.url, title: tab.title, bar: true })
        ctx.refreshBookmarks?.()
        renderBookmarksOverlay()
      }
    })
    const importButton = button('Importieren', {
      iconName: 'folder',
      onClick: async () => {
        const result = await call(api, 'bookmarks.import')
        if (result?.ok) {
          ctx.setStatus?.(`${result.added} Lesezeichen importiert.`, 'ok', { lock: true })
          ctx.refreshBookmarks?.()
          renderBookmarksOverlay()
        }
      }
    })
    const exportButton = button('Exportieren', {
      iconName: 'external',
      onClick: async () => {
        const result = await call(api, 'bookmarks.export')
        if (result?.ok) ctx.setStatus?.('Lesezeichen exportiert.', 'ok', { lock: true })
      }
    })
    toolbar.append(search, addCurrent, importButton, exportButton)

    const listWrap = el('div', {})
    const rebuild = () => {
      listWrap.textContent = ''
      const needle = query.trim().toLowerCase()
      const filtered = bookmarks.filter(
        (bookmark) =>
          !needle || (bookmark.title || '').toLowerCase().includes(needle) || (bookmark.url || '').toLowerCase().includes(needle)
      )
      if (!filtered.length) {
        listWrap.appendChild(el('div', { class: 'card-sub', text: 'Keine Lesezeichen gefunden.' }))
        return
      }
      const groups = new Map()
      for (const bookmark of filtered) {
        const key = bookmark.folder || 'Ohne Ordner'
        if (!groups.has(key)) groups.set(key, [])
        groups.get(key).push(bookmark)
      }
      for (const [folder, entries] of groups) {
        listWrap.appendChild(el('div', { class: 'list-group-label', text: `${folder} · ${entries.length}` }))
        const grid = el('div', { class: 'grid-cards' })
        for (const bookmark of entries) {
          const card = el('div', { class: 'bookmark-card' })
          card.appendChild(faviconNode(bookmark.url, '', 16))
          const main = el('div', { class: 'main' })
          main.appendChild(el('div', { class: 'title', text: bookmark.title || prettyUrl(bookmark.url) }))
          main.appendChild(el('div', { class: 'url', text: prettyUrl(bookmark.url) }))
          card.appendChild(main)
          const barToggle = el('button', {
            class: `icon-btn tiny${bookmark.bar ? ' is-saved' : ''}`,
            title: bookmark.bar ? 'Aus der Lesezeichenleiste nehmen' : 'In die Lesezeichenleiste'
          })
          barToggle.innerHTML = icon(bookmark.bar ? 'starFilled' : 'star', 13)
          barToggle.style.opacity = '1'
          barToggle.addEventListener('click', async (event) => {
            event.stopPropagation()
            await call(api, 'bookmarks.update', { id: bookmark.id, patch: { bar: !bookmark.bar } })
            bookmark.bar = !bookmark.bar
            ctx.refreshBookmarks?.()
            rebuild()
          })
          const edit = el('button', { class: 'icon-btn tiny', title: 'Bearbeiten' })
          edit.innerHTML = icon('edit', 13)
          edit.style.opacity = '1'
          edit.addEventListener('click', (event) => {
            event.stopPropagation()
            // Titel und Ordner direkt in der Karte ändern.
            const titleField = el('input', { class: 'text-input', type: 'text', value: bookmark.title || '', placeholder: 'Titel' })
            titleField.style.cssText = 'width:100%;height:26px;min-width:0'
            const folderField = el('input', { class: 'text-input', type: 'text', value: bookmark.folder || '', placeholder: 'Ordner (leer = keiner)' })
            folderField.style.cssText = 'width:100%;height:26px;min-width:0;margin-top:4px'
            main.textContent = ''
            main.append(titleField, folderField)
            main.addEventListener('click', (inner) => inner.stopPropagation())
            const saveEdit = async () => {
              await call(api, 'bookmarks.update', {
                id: bookmark.id,
                patch: { title: titleField.value.trim() || bookmark.title, folder: folderField.value.trim() }
              })
              ctx.refreshBookmarks?.()
              renderBookmarksOverlay()
            }
            const confirm = el('button', { class: 'icon-btn tiny', title: 'Speichern' })
            confirm.innerHTML = icons.check({ size: 13 })
            confirm.style.opacity = '1'
            confirm.addEventListener('click', (inner) => {
              inner.stopPropagation()
              saveEdit()
            })
            const abort = el('button', { class: 'icon-btn tiny', title: 'Abbrechen' })
            abort.innerHTML = icons.close({ size: 13 })
            abort.style.opacity = '1'
            abort.addEventListener('click', (inner) => {
              inner.stopPropagation()
              renderBookmarksOverlay()
            })
            for (const field of [titleField, folderField]) {
              field.addEventListener('keydown', (inner) => {
                if (inner.key === 'Enter') {
                  inner.preventDefault()
                  saveEdit()
                } else if (inner.key === 'Escape') {
                  inner.preventDefault()
                  renderBookmarksOverlay()
                }
              })
            }
            edit.replaceWith(confirm, abort)
            titleField.focus()
            titleField.select()
          })
          const remove = el('button', { class: 'icon-btn tiny', title: 'Entfernen' })
          remove.innerHTML = icon('trash', 13)
          remove.style.opacity = '1'
          remove.addEventListener('click', async (event) => {
            event.stopPropagation()
            await call(api, 'bookmarks.remove', { id: bookmark.id })
            ctx.refreshBookmarks?.()
            renderBookmarksOverlay()
          })
          card.append(edit, barToggle, remove)
          card.addEventListener('click', () => {
            close()
            api.invoke('nav.go', { input: bookmark.url })
          })
          grid.appendChild(card)
        }
        listWrap.appendChild(grid)
      }
    }
    search.addEventListener(
      'input',
      debounce(() => {
        query = search.value
        rebuild()
      }, 120)
    )
    content.append(toolbar, listWrap)
    rebuild()
    pagePanel('Lesezeichen', `${bookmarks.length} gespeichert`, content)
  }

  /* ----------------------------------------------------------------- Verlauf */

  async function renderHistoryOverlay() {
    let query = ''
    const content = el('div', {})
    const toolbar = el('div', { class: 'toolbar-row' })
    const search = el('input', { class: 'text-input', type: 'text', placeholder: 'Verlauf durchsuchen…', spellcheck: 'false' })
    search.style.flex = '1 1 260px'
    const clearHour = button('Letzte Stunde löschen', {
      onClick: async () => {
        await call(api, 'history.clear', { range: 'hour' })
        renderHistoryOverlay()
      }
    })
    const clearDay = button('Letzten Tag löschen', {
      onClick: async () => {
        await call(api, 'history.clear', { range: 'day' })
        renderHistoryOverlay()
      }
    })
    const clearAll = button('Alles löschen', {
      variant: 'danger',
      iconName: 'trash',
      onClick: async () => {
        await call(api, 'history.clear', { range: 'all' })
        renderHistoryOverlay()
      }
    })
    toolbar.append(search, clearHour, clearDay, clearAll)

    const list = el('div', {})
    content.append(toolbar, list)

    const load = async () => {
      list.textContent = ''
      const entries = (await call(api, 'history.list', { query, limit: 400 })) || []
      if (!entries.length) {
        list.appendChild(el('div', { class: 'card-sub', text: query ? 'Kein Treffer.' : 'Der Verlauf ist leer.' }))
        return
      }
      let currentDay = ''
      let group = null
      for (const entry of entries) {
        const label = dayLabel(entry.visitedAt)
        if (label !== currentDay) {
          currentDay = label
          list.appendChild(el('div', { class: 'list-group-label', text: label }))
          group = el('div', { class: 'group-card' })
          list.appendChild(group)
        }
        const row = el('div', { class: 'list-item' })
        row.appendChild(faviconNode(entry.url, '', 15))
        const main = el('div', { class: 'list-item-main' })
        main.appendChild(el('div', { class: 'list-item-title', text: entry.title || prettyUrl(entry.url) }))
        main.appendChild(el('div', { class: 'list-item-sub', text: `${prettyUrl(entry.url)} · ${formatTime(entry.visitedAt)}` }))
        row.appendChild(main)
        const remove = el('button', { class: 'icon-btn tiny', title: 'Eintrag löschen' })
        remove.innerHTML = icon('trash', 13)
        remove.addEventListener('click', async (event) => {
          event.stopPropagation()
          await call(api, 'history.remove', { url: entry.url, visitedAt: entry.visitedAt })
          load()
        })
        const rowActions = el('div', { class: 'row-actions' }, [remove])
        row.appendChild(rowActions)
        row.addEventListener('click', () => {
          close()
          api.invoke('nav.go', { input: entry.url })
        })
        group.appendChild(row)
      }
    }

    search.addEventListener(
      'input',
      debounce(() => {
        query = search.value
        load()
      }, 160)
    )
    await load()
    pagePanel('Verlauf', 'Wird nur auf diesem Rechner gespeichert', content)
  }

  /* --------------------------------------------------------------- Downloads */

  async function renderDownloadsOverlay() {
    const content = el('div', {})
    const toolbar = el('div', { class: 'toolbar-row' })
    const clearButton = button('Liste leeren', {
      iconName: 'trash',
      onClick: async () => {
        await call(api, 'downloads.clear')
        renderDownloadsOverlay()
      }
    })
    toolbar.appendChild(clearButton)
    const list = el('div', { class: 'group-card' })
    content.append(toolbar, list)

    const fill = async () => {
      const downloads = (await call(api, 'downloads.list')) || []
      list.textContent = ''
      if (!downloads.length) {
        list.appendChild(el('div', { class: 'card-sub', style: 'padding:18px', text: 'Noch keine Downloads.' }))
        return
      }
      for (const item of downloads) {
        const row = el('div', { class: 'dl-item' })
        const main = el('div', { class: 'main' })
        main.appendChild(el('div', { class: 'name', text: item.filename }))
        const percent = item.total ? Math.round((item.received / item.total) * 100) : 0
        const speed = item.rate ? ` · ${formatBytes(item.rate)}/s` : ''
        const meta =
          item.state === 'completed'
            ? `${formatBytes(item.received)} · ${relativeTime(item.doneAt || item.startedAt)} · ${hostOf(item.url) || ''}`
            : item.state === 'progress'
              ? `${formatBytes(item.received)} von ${formatBytes(item.total)} (${percent} %)${speed}`
              : item.state === 'paused'
                ? `Pausiert · ${formatBytes(item.received)} von ${formatBytes(item.total)}`
                : item.state === 'interrupted'
                  ? 'Unterbrochen – beim Beenden lief der Download noch. Erneut versuchen beginnt von vorn.'
                  : item.state === 'failed'
                    ? 'Fehlgeschlagen'
                    : item.state === 'cancelled'
                      ? 'Abgebrochen'
                      : item.state
        main.appendChild(el('div', { class: 'meta', text: meta }))
        // Zielpfad: ganz, nicht gekürzt – der Titel zeigt ihn zusätzlich.
        if (item.path) {
          const pathRow = el('div', { class: 'dl-path', title: item.path })
          pathRow.appendChild(el('span', { text: item.path }))
          const copy = el('button', { class: 'icon-btn tiny', title: 'Pfad kopieren' })
          copy.innerHTML = icon('copy', 12)
          copy.addEventListener('click', async (event) => {
            event.stopPropagation()
            await call(api, 'ui.copy', { text: item.path })
            ctx.setStatus?.('Pfad kopiert.', 'ok', { lock: true })
          })
          pathRow.appendChild(copy)
          main.appendChild(pathRow)
        }
        if (item.state === 'progress' || item.state === 'paused') {
          const progress = el('div', { class: 'progress' })
          progress.appendChild(el('i', { style: `width:${percent}%` }))
          main.appendChild(progress)
        }
        row.appendChild(main)

        const actions = el('div', { class: 'toolbar-row', style: 'margin:0' })
        if (item.state === 'completed') {
          actions.appendChild(button('Öffnen', { iconName: 'external', onClick: () => api.invoke('downloads.open', { id: item.id }) }))
          actions.appendChild(button('Im Ordner', { iconName: 'folder', onClick: () => api.invoke('downloads.reveal', { id: item.id }) }))
        } else if (item.state === 'progress' || item.state === 'paused') {
          if (item.state === 'progress') {
            actions.appendChild(button('Pause', { onClick: () => api.invoke('downloads.pause', { id: item.id }) }))
          } else {
            actions.appendChild(button('Fortsetzen', { onClick: () => api.invoke('downloads.resume', { id: item.id }) }))
          }
          actions.appendChild(button('Abbrechen', { onClick: () => api.invoke('downloads.cancel', { id: item.id }) }))
        } else if (item.state === 'interrupted' || item.state === 'failed' || item.state === 'cancelled') {
          actions.appendChild(
            button('Erneut versuchen', { iconName: 'reload', onClick: async () => {
              const result = await call(api, 'downloads.retry', { id: item.id })
              if (!result?.ok) ctx.setStatus?.(result?.error || 'Erneut versuchen nicht möglich.', 'warn', { lock: true })
              else ctx.setStatus?.(`Erneut versucht: ${item.filename}`, 'ok', { lock: true })
              fill()
            } })
          )
          actions.appendChild(button('Entfernen', { onClick: () => api.invoke('downloads.remove', { id: item.id }) }))
        } else {
          actions.appendChild(button('Entfernen', { onClick: () => api.invoke('downloads.remove', { id: item.id }) }))
        }
        const removeDone = el('button', { class: 'icon-btn', title: 'Aus der Liste entfernen' })
        removeDone.innerHTML = icon('close', 14)
        removeDone.addEventListener('click', async () => {
          await call(api, 'downloads.remove', { id: item.id })
          fill()
        })
        actions.appendChild(removeDone)
        row.appendChild(actions)
        list.appendChild(row)
      }
    }

    pagePanel('Downloads', 'Dateien liegen im eingestellten Ordner', content)
    await fill()
    clearInterval(downloadsTimer)
    downloadsTimer = setInterval(fill, 700)
  }

  /* ----------------------------------------------------------- Palette */

  async function showPalette() {
    return renderPalette({
      api,
      ctx,
      mount,
      close,
      icon,
      snapshot: getSnapshot(),
      openOverlay: open
    })
  }

  /* --------------------------------------------------------------- Quick Capture */

  async function renderQuickCapture() {
    const context = (await call(api, 'capture.context')) || { ok: true, url: '', title: '', selection: '' }
    const content = el('div', { class: 'capture-wrap' })
    const intro = el('div', { class: 'capture-context' })
    intro.appendChild(el('span', { class: 'capture-context-label', text: 'Aktuelle Seite' }))
    intro.appendChild(
      el('span', {
        class: 'capture-context-value',
        text: context.url ? `${context.title || prettyUrl(context.url)} · ${prettyUrl(context.url)}` : 'Keine echte Seite geöffnet'
      })
    )

    const field = el('textarea', {
      class: 'capture-field',
      placeholder: 'Notiz, Gedanke oder Link …',
      spellcheck: 'false'
    })
    field.rows = 3

    const formActions = el('div', { class: 'capture-actions' })
    const noteButton = button('Notiz speichern', {
      variant: 'primary',
      iconName: 'notes',
      onClick: () => saveCapture('note')
    })
    const linkButton = button('Link der Seite', {
      iconName: 'external',
      onClick: () => saveCapture('link')
    })
    const selectionButton = button('Auswahl sichern', {
      iconName: 'reader',
      onClick: () => saveCapture('selection')
    })
    linkButton.disabled = !context.url
    selectionButton.disabled = !context.selection
    formActions.append(noteButton, linkButton, selectionButton)
    const hint = el('div', {
      class: 'capture-hint',
      text: context.selection
        ? `${context.selection.length} Zeichen markiert · Strg+Enter speichert die Notiz`
        : 'Strg+Enter speichert die Notiz · alles bleibt auf diesem Rechner'
    })

    field.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault()
        saveCapture('note')
      }
    })

    const search = el('input', {
      class: 'text-input capture-search',
      type: 'text',
      placeholder: 'Sammlung durchsuchen …',
      spellcheck: 'false'
    })
    const count = el('span', { class: 'capture-count', text: '0 Einträge' })
    const list = el('div', { class: 'capture-list' })
    let query = ''

    async function refresh() {
      const entries = (await call(api, 'capture.list', { query })) || []
      list.textContent = ''
      count.textContent = `${entries.length} ${entries.length === 1 ? 'Eintrag' : 'Einträge'}`
      if (!entries.length) {
        list.appendChild(
          el('div', { class: 'capture-empty', text: query ? 'Kein Treffer.' : 'Noch nichts gesammelt. Notiz schreiben oder Link sichern.' })
        )
        return
      }
      for (const entry of entries) {
        const row = el('div', { class: 'capture-item' })
        const head = el('div', { class: 'capture-item-head' })
        head.appendChild(el('span', { class: `capture-kind kind-${entry.kind}`, text: entry.kind === 'link' ? 'Link' : entry.kind === 'selection' ? 'Auswahl' : 'Notiz' }))
        head.appendChild(el('span', { class: 'capture-time', text: relativeTime(entry.createdAt) }))
        row.appendChild(head)
        row.appendChild(el('div', { class: 'capture-text', text: entry.text }))
        if (entry.url) {
          const urlButton = el('button', { class: 'capture-url', text: prettyUrl(entry.url), title: entry.url })
          urlButton.addEventListener('click', () => {
            close()
            api.invoke('nav.go', { input: entry.url })
          })
          row.appendChild(urlButton)
        }
        const actions = el('div', { class: 'capture-item-actions' })
        const copy = el('button', { class: 'button ghost small', text: 'Kopieren' })
        copy.addEventListener('click', async () => {
          await call(api, 'ui.copy', { text: entry.kind === 'link' ? entry.url : entry.text })
          ctx.setStatus?.('In die Zwischenablage kopiert.', 'ok', { lock: true })
        })
        const remove = el('button', { class: 'button ghost small danger-text', text: 'Löschen' })
        remove.addEventListener('click', async () => {
          await call(api, 'capture.remove', { id: entry.id })
          refresh()
        })
        actions.append(copy, remove)
        row.appendChild(actions)
        list.appendChild(row)
      }
    }

    async function saveCapture(kind) {
      const text = field.value.trim()
      if (kind === 'note' && !text) {
        ctx.setStatus?.('Bitte zuerst eine Notiz schreiben.', 'warn', { lock: true })
        field.focus()
        return
      }
      if (kind === 'link' && !context.url) {
        ctx.setStatus?.('Diese Seite hat keine Adresse zum Sichern.', 'warn', { lock: true })
        return
      }
      if (kind === 'selection' && !context.selection) {
        ctx.setStatus?.('Keine Auswahl auf der Seite markiert.', 'warn', { lock: true })
        return
      }
      const payload = {
        kind,
        text: kind === 'note' ? text : kind === 'selection' ? context.selection : context.title || context.url,
        title: context.title || '',
        url: context.url || ''
      }
      const result = await call(api, 'capture.add', payload)
      if (!result?.ok) {
        ctx.setStatus?.(result?.error || 'Eintrag nicht gespeichert.', 'warn', { lock: true })
        return
      }
      field.value = ''
      await refresh()
      ctx.setStatus?.('In Quick Capture gespeichert.', 'ok', { lock: true })
      field.focus()
    }

    search.addEventListener(
      'input',
      debounce(() => {
        query = search.value.trim()
        refresh()
      }, 120)
    )
    const exportButton = button('Markdown exportieren', {
      iconName: 'download',
      onClick: async () => {
        const result = await call(api, 'capture.export')
        if (result?.ok) ctx.setStatus?.(`Markdown gespeichert: ${result.path}`, 'ok', { lock: true })
        else if (result?.error) ctx.setStatus?.(result.error, 'danger', { lock: true })
      }
    })

    content.append(
      intro,
      field,
      formActions,
      hint,
      el('div', { class: 'capture-toolbar' }, [search, count]),
      list
    )
    const body = pagePanel('Quick Capture', 'Notizen, Links und Auswahl – nur lokal', content, [exportButton], { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('narrow', 'capture-panel')
    body.classList.add('capture-body')
    await refresh()
    field.focus()
  }

  /* ------------------------------------------------------------ Seite als App */

  function renderAppCreate(data = {}) {
    const tab = data.tab
    if (!tab || !tab.url) {
      close()
      return
    }
    const name = el('input', {
      class: 'text-input',
      type: 'text',
      value: tab.title || '',
      placeholder: 'Name der App',
      spellcheck: 'false'
    })
    name.style.width = '100%'
    const content = el('div', {}, [
      el('div', { class: 'field-label', text: 'Name im Startmenü und in der Seitenleiste' }),
      name,
      el('div', { class: 'field-label', text: 'Adresse', style: 'margin-top:14px' }),
      el('div', { class: 'card-sub', text: tab.url, style: 'word-break:break-all' }),
      el('div', {
        class: 'card-sub',
        style: 'margin-top:14px',
        text: 'Eigenes Fenster ohne Adresszeile und Tabs. Der Eintrag steht danach in der Seitenleiste; dort legst du auch die Verknüpfung fürs Startmenü an und entfernst die App wieder.'
      })
    ])
    const cancel = button('Abbrechen', { onClick: close })
    const create = button('Als App anlegen', {
      variant: 'primary',
      iconName: 'external',
      onClick: async () => {
        create.disabled = true
        const result = await call(api, 'apps.create', { tabId: tab.id, name: name.value.trim() })
        create.disabled = false
        if (!result?.ok) {
          ctx.setStatus?.(result?.error || 'App nicht angelegt.', 'warn', { lock: true })
          return
        }
        close()
        await call(api, 'apps.open', { id: result.app.id })
        ctx.setStatus?.(`»${result.app.name}« als App angelegt – eigenes Fenster geöffnet.`, 'ok', { lock: true })
      }
    })
    name.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter') return
      event.preventDefault()
      create.click()
    })
    pagePanel('Seite als App', 'Eigenes Fenster, eigener Name, eigenes Icon', content, [cancel, create], { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('narrow')
    name.focus()
    name.select()
  }

  /* ------------------------------------------------------ Snapshot anlegen */

  function renderSnapshotSave(data = {}) {
    const name = el('input', {
      class: 'text-input',
      type: 'text',
      value: `Snapshot ${Number(data.count || 0) + 1}`,
      placeholder: 'Name des Snapshots',
      spellcheck: 'false'
    })
    name.style.width = '100%'
    const notes = el('input', { type: 'checkbox' })
    const reader = el('input', { type: 'checkbox', checked: true })
    const content = el('div', { class: 'snapshot-save' })
    content.append(
      el('div', { class: 'field-label', text: 'Name' }),
      name,
      el('div', { class: 'snapshot-options' }, [
        el('label', { class: 'snapshot-check' }, [notes, el('span', { text: 'Notizen mit einfrieren' })]),
        el('label', { class: 'snapshot-check' }, [reader, el('span', { text: 'Reader-Zustand je Tab merken' })])
      ]),
      el('div', {
        class: 'card-sub',
        style: 'margin-top:12px',
        text: 'Gesichert werden alle Tabs in ihrer Reihenfolge, Gruppen, stumm/aktiv, Fenstergröße und -position. Alles bleibt lokal, ohne Konto und ohne Netzwerk.'
      })
    )
    name.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter') return
      event.preventDefault()
      save.click()
    })
    const cancel = button('Abbrechen', { onClick: close })
    const save = button('Einfrieren', {
      variant: 'primary',
      iconName: 'workspace',
      onClick: async () => {
        save.disabled = true
        const result = await call(api, 'snapshots.create', {
          name: name.value.trim(),
          includeNotes: notes.checked,
          includeReader: reader.checked
        })
        save.disabled = false
        if (!result?.ok) {
          ctx.setStatus?.(result?.error || 'Snapshot nicht angelegt.', 'warn', { lock: true })
          return
        }
        close()
        ctx.setStatus?.(`Snapshot »${result.snapshot.name}« mit ${result.tabCount} Tab${result.tabCount === 1 ? '' : 's'} gesichert.`, 'ok', { lock: true })
      }
    })
    pagePanel('Arbeitsbereich einfrieren', 'Ein Snapshot für später – lokal auf diesem Rechner', content, [cancel, save], { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('narrow')
    name.focus()
    name.select()
  }

  /* --------------------------------------------------- Snapshot wiederherstellen */

  async function renderSnapshotPreview(data = {}) {
    const result = await call(api, 'snapshots.get', { id: data.id })
    if (!result?.ok || !result.snapshot) {
      close()
      return
    }
    const snapshot = result.snapshot
    let target = 'new'
    let includeBounds = !!snapshot.window
    const selected = new Set(snapshot.session.tabs.map((_tab, index) => index))

    const content = el('div', { class: 'snapshot-preview' })
    const meta = el('div', { class: 'snap-meta' })
    meta.appendChild(
      el('span', {
        text: `${snapshot.session.tabs.length} Tab${snapshot.session.tabs.length === 1 ? '' : 's'} · ${snapshot.session.groups.length} Gruppe${snapshot.session.groups.length === 1 ? '' : 'n'} · ${relativeTime(snapshot.createdAt)}`
      })
    )
    if (snapshot.window) {
      meta.appendChild(
        el('span', { text: `${snapshot.window.width} × ${snapshot.window.height}${snapshot.window.maximized ? ' · maximiert' : ''}` })
      )
    }
    if (snapshot.includeNotes) meta.appendChild(el('span', { class: 'badge ok', text: 'Notizen' }))
    if (snapshot.includeReader) meta.appendChild(el('span', { class: 'badge', text: 'Reader-Zustand' }))
    content.appendChild(meta)

    const nameRow = el('div', { class: 'snap-name-row' })
    const nameInput = el('input', { class: 'text-input', type: 'text', value: snapshot.name, spellcheck: 'false' })
    const rename = button('Umbenennen', {
      onClick: async () => {
        const value = nameInput.value.trim()
        if (!value || value === snapshot.name) return
        const renamed = await call(api, 'snapshots.rename', { id: snapshot.id, name: value })
        if (!renamed?.ok) {
          ctx.setStatus?.(renamed?.error || 'Name nicht gespeichert.', 'warn', { lock: true })
          return
        }
        snapshot.name = renamed.snapshot.name
        nameInput.value = renamed.snapshot.name
        ctx.setStatus?.('Snapshot umbenannt.', 'ok', { lock: true })
      }
    })
    nameInput.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter') return
      event.preventDefault()
      rename.click()
    })
    nameRow.append(nameInput, rename)
    content.appendChild(nameRow)

    const selectAll = el('div', { class: 'snap-select-row' })
    const count = el('span', { class: 'snap-count' })
    const allButton = button('Alle', { onClick: () => setAll(true) })
    const noneButton = button('Keine', { onClick: () => setAll(false) })
    selectAll.append(el('span', { class: 'field-label', text: 'Tabs für das Wiederherstellen' }), el('div', { class: 'grow' }), count, allButton, noneButton)
    content.appendChild(selectAll)

    const tabs = el('div', { class: 'snap-tabs' })
    const groupMap = new Map((snapshot.session.groups || []).map((group) => [group.id, group]))
    snapshot.session.tabs.forEach((tab, index) => {
      const row = el('label', { class: 'snap-tab-row', style: tab.groupId && groupMap.has(tab.groupId) ? `--group:${groupMap.get(tab.groupId).color}` : '' })
      const box = el('input', { type: 'checkbox', checked: true })
      box.addEventListener('change', () => {
        if (box.checked) selected.add(index)
        else selected.delete(index)
        updateCount()
      })
      row.appendChild(box)
      row.appendChild(faviconNode(tab.url, '', 15))
      const main = el('div', { class: 'snap-tab-main' })
      main.appendChild(el('div', { class: 'snap-tab-title', text: tab.title || prettyUrl(tab.url) }))
      const group = tab.groupId ? groupMap.get(tab.groupId) : null
      const bits = [prettyUrl(tab.url)]
      if (group) bits.push(group.name)
      if (tab.muted) bits.push('stumm')
      if (tab.reader) bits.push('Reader')
      if (tab.pinned) bits.push('angeheftet')
      main.appendChild(el('div', { class: 'snap-tab-sub', text: bits.filter(Boolean).join(' · ') }))
      row.appendChild(main)
      if (group) row.appendChild(el('span', { class: 'snap-group', text: group.name }))
      tabs.appendChild(row)
    })
    content.appendChild(tabs)

    const targetRow = el('div', { class: 'snap-target-row' })
    const newButton = el('button', { class: 'snap-target is-active', type: 'button', text: 'In neues Fenster' })
    const currentButton = el('button', { class: 'snap-target', type: 'button', text: 'In aktuelles Fenster' })
    const setTarget = (value) => {
      target = value
      newButton.classList.toggle('is-active', value === 'new')
      currentButton.classList.toggle('is-active', value === 'current')
      warning.textContent = value === 'current' ? 'Die offenen Tabs des aktuellen Fensters werden ersetzt.' : 'Das aktuelle Fenster bleibt unverändert.'
    }
    newButton.addEventListener('click', () => setTarget('new'))
    currentButton.addEventListener('click', () => setTarget('current'))
    targetRow.append(newButton, currentButton)
    content.appendChild(targetRow)
    const warning = el('div', { class: 'snap-warning', text: 'Das aktuelle Fenster bleibt unverändert.' })
    content.appendChild(warning)

    if (snapshot.window) {
      const boundsRow = el('label', { class: 'snapshot-check snap-bounds' })
      const boundsBox = el('input', { type: 'checkbox', checked: true })
      boundsBox.addEventListener('change', () => {
        includeBounds = boundsBox.checked
      })
      boundsRow.append(boundsBox, el('span', { text: 'Fenstergröße und Position aus dem Snapshot übernehmen' }))
      content.appendChild(boundsRow)
    }

    function updateCount() {
      count.textContent = `${selected.size} von ${snapshot.session.tabs.length} gewählt`
    }
    function setAll(value) {
      selected.clear()
      if (value) snapshot.session.tabs.forEach((_tab, index) => selected.add(index))
      for (const box of tabs.querySelectorAll('input[type="checkbox"]')) box.checked = value
      updateCount()
    }
    updateCount()

    const remove = button('Löschen', {
      variant: 'ghost',
      iconName: 'trash',
      onClick: async () => {
        const removed = await call(api, 'snapshots.remove', { id: snapshot.id })
        if (!removed?.ok) {
          ctx.setStatus?.(removed?.error || 'Snapshot nicht gelöscht.', 'warn', { lock: true })
          return
        }
        close()
        ctx.setStatus?.(`Snapshot »${snapshot.name}« gelöscht.`, 'info', { lock: true })
      }
    })
    const restore = button('Wiederherstellen', {
      variant: 'primary',
      iconName: 'reload',
      onClick: async () => {
        if (!selected.size) {
          ctx.setStatus?.('Bitte mindestens einen Tab auswählen.', 'warn', { lock: true })
          return
        }
        restore.disabled = true
        const restored = await call(api, 'snapshots.restore', {
          id: snapshot.id,
          selected: [...selected],
          target,
          restoreBounds: includeBounds
        })
        restore.disabled = false
        if (!restored?.ok) {
          ctx.setStatus?.(restored?.error || 'Snapshot nicht wiederhergestellt.', 'warn', { lock: true })
          return
        }
        close()
        ctx.setStatus?.(
          `${restored.tabCount} Tab${restored.tabCount === 1 ? '' : 's'} wiederhergestellt – im ${target === 'new' ? 'neuen' : 'aktuellen'} Fenster.`,
          'ok',
          { lock: true }
        )
      }
    })
    pagePanel(`Snapshot »${snapshot.name}«`, 'Tabs auswählen und im Hintergrund wiederherstellen', content, [remove, restore], { modal: true })
    overlay.querySelector('.overlay-panel')?.classList.add('snapshot-panel')
  }

  /* ------------------------------------------------------------------ Router */

  async function render() {
    if (!current) {
      overlay.hidden = true
      return
    }
    overlay.dataset.modal = '0'
    if (current.kind === 'settings') return renderSettings()
    if (current.kind === 'bookmarks') return renderBookmarksOverlay()
    if (current.kind === 'history') return renderHistoryOverlay()
    if (current.kind === 'downloads') return renderDownloadsOverlay()
    if (current.kind === 'quickcapture') return renderQuickCapture()
    if (current.kind === 'app-create') return renderAppCreate(current.data)
    if (current.kind === 'snapshot-save') return renderSnapshotSave(current.data)
    if (current.kind === 'snapshot-preview') return renderSnapshotPreview(current.data)
    if (current.kind === 'palette') return showPalette()
    if (current.kind === 'clear-data') return renderClearData()
    if (current.kind === 'permission') return renderPermission(current.data)
    if (current.kind === 'auth') return renderAuth(current.data)
    if (current.kind === 'group-rename') return renderGroupRename(current.data)
    return close()
  }

  /* --------------------------------------------------------------- Ereignisse */

  overlay.addEventListener('mousedown', (event) => {
    if (event.target !== overlay) return
    if (overlay.dataset.modal === '1') return
    close()
  })

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return
    if (!current) return
    if (current.kind === 'permission' || current.kind === 'auth') return
    event.preventDefault()
    event.stopPropagation()
    close()
  })

  api.on('permission:request', (payload) => {
    open('permission', payload)
  })

  api.on('auth:request', (payload) => {
    open('auth', payload)
  })

  onState((state) => {
    if (!current) return
    const key = `${current.kind}|${state.settings ? JSON.stringify(state.settings) : ''}|${state.bookmarkCount}|${state.downloadCount}`
    if (current.kind === 'palette') return
    if (current.kind === 'permission' || current.kind === 'auth' || current.kind === 'group-rename') return
    if (current.kind === 'app-create') return
    if (current.kind === 'quickcapture' || current.kind === 'snapshot-save' || current.kind === 'snapshot-preview') return
    if (key === refreshKey) return
    refreshKey = key
    if (current.kind === 'settings' || current.kind === 'bookmarks' || current.kind === 'history' || current.kind === 'downloads') {
      render()
    }
  })

  return { open, close, openPalette: () => open('palette'), isOpen: () => !!current }
}
