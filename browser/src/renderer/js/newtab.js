/**
 * Die Seite "Neuer Tab".
 *
 * Wird von der Oberfläche gezeichnet (keine eigene Webansicht), damit sie
 * sofort da ist und sich wie ein Teil des Browsers anfühlt.
 */

import { $, el, relativeTime, prettyUrl, hostOf, faviconNode, letterOf, hueOf, formatDate } from './util.js?v=1.15.0'
import { icons } from './icons.js?v=1.15.0'
import { onState, activeTab } from './state.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import { scheduleLayout } from './layout.js?v=1.15.0'
import { ENGINES, CUSTOM_ENGINE, engineLabel, normalizeTemplate } from './engines.js?v=1.15.0'

export function initNewtab(ctx) {
  const host = $('#newtab')
  const api = ctx.api
  let snapshot = null
  let clockTimer = null
  let loadedTop = false
  let topSites = []
  let recent = []

  function render() {
    const tab = activeTab()
    const visible = tab?.internal
    host.hidden = !visible
    if (!visible) {
      if (clockTimer) clearInterval(clockTimer)
      clockTimer = null
      scheduleLayout()
      return
    }
    if (host.dataset.rendered === '1') {
      updateClock()
      // Uhr weiterlaufen lassen, auch wenn der Tab zwischendurch versteckt war.
      if (!clockTimer) clockTimer = setInterval(updateClock, 15000)
      scheduleLayout()
      return
    }
    host.dataset.rendered = '1'
    build()
    scheduleLayout()
  }

  function updateClock() {
    const clock = host.querySelector('#ntClock')
    const date = host.querySelector('#ntDate')
    if (!clock || !date) return
    const now = new Date()
    clock.textContent = now.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })
    date.textContent = now.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  }

  function build() {
    host.textContent = ''
    const wrap = el('div', { class: 'nt-wrap' })

    const hero = el('div', { class: 'nt-hero' })
    const greetingRow = el('div', { class: 'nt-greeting' })
    greetingRow.appendChild(el('span', { class: 'nova-mark', text: 'L' }))
    greetingRow.appendChild(el('span', { text: 'Lucavis Browser' }))
    hero.appendChild(greetingRow)
    hero.appendChild(el('div', { class: 'nt-clock', id: 'ntClock', text: '—:—' }))
    hero.appendChild(el('div', { class: 'nt-date', id: 'ntDate', text: formatDate(Date.now()) }))

    const form = el('form', { class: 'nt-search', id: 'ntSearchForm' })
    form.innerHTML = icons.search({ size: 18 })
    const input = el('input', {
      type: 'text',
      placeholder: 'Suchen oder Adresse eingeben',
      spellcheck: 'false',
      autocomplete: 'off',
      'aria-label': 'Suchen oder Adresse eingeben'
    })
    input.id = 'ntSearchInput'
    form.appendChild(input)
    form.appendChild(el('kbd', { text: 'Enter' }))
    form.addEventListener('submit', (event) => {
      event.preventDefault()
      const value = input.value.trim()
      if (!value) return
      api.invoke('nav.go', { input: value })
    })
    hero.appendChild(form)

    // Suchmaschine direkt auf der Startseite wählen – ein Klick, sofort gültig.
    hero.appendChild(el('div', { class: 'nt-engines', id: 'ntEngines' }))

    const meta = el('div', { class: 'nt-meta', id: 'ntMeta' })
    hero.appendChild(meta)
    wrap.appendChild(hero)

    const topSection = el('div', { class: 'nt-section' })
    const topHead = el('div', { class: 'nt-section-head' })
    topHead.appendChild(el('h2', { text: 'Häufig besucht' }))
    const historyLink = el('button', { class: 'link-btn', text: 'Verlauf öffnen' })
    historyLink.addEventListener('click', () => ctx.openOverlay('history'))
    topHead.appendChild(historyLink)
    const grid = el('div', { class: 'nt-grid', id: 'ntTop' })
    topSection.append(topHead, grid)
    wrap.appendChild(topSection)

    const recentSection = el('div', { class: 'nt-section' })
    const recentHead = el('div', { class: 'nt-section-head' })
    recentHead.appendChild(el('h2', { text: 'Zuletzt besucht' }))
    const paletteLink = el('button', { class: 'link-btn', text: 'Alles durchsuchen' })
    paletteLink.addEventListener('click', () => ctx.openPalette())
    recentHead.appendChild(paletteLink)
    const recentList = el('div', { class: 'nt-recent', id: 'ntRecent' })
    recentSection.append(recentHead, recentList)
    wrap.appendChild(recentSection)

    const foot = el('div', { class: 'nt-foot' })
    foot.innerHTML =
      '<span><kbd>Strg</kbd><kbd>Umschalt</kbd><kbd>K</kbd> Befehlspalette</span>' +
      '<span><kbd>Strg</kbd><kbd>T</kbd> Neuer Tab</span>' +
      '<span><kbd>Strg</kbd><kbd>Umschalt</kbd><kbd>E</kbd> Seitenleiste</span>' +
      '<span><kbd>F9</kbd> Reader</span>'
    wrap.appendChild(foot)

    host.appendChild(wrap)
    updateClock()
    clearInterval(clockTimer)
    clockTimer = setInterval(updateClock, 15000)

    renderMeta()
    renderEngines()
    loadData()
  }

  function currentSettings() {
    return (snapshot && snapshot.settings) || {}
  }

  /** Eigene Suchmaschine nur, wenn die Vorlage brauchbar ist. */
  function customEngine() {
    const custom = currentSettings().customEngine
    const template = normalizeTemplate(custom && custom.template)
    return template ? { ...custom, template } : null
  }

  /**
   * Die Suchmaschinen-Wahl unter der Suchmaske. Die aktive Wahl ist markiert und
   * gilt sofort – für die Startseite genauso wie für die Adresszeile.
   */
  function renderEngines() {
    const wrap = host.querySelector('#ntEngines')
    const input = host.querySelector('#ntSearchInput')
    if (!wrap) return
    const settings = currentSettings()
    const active = settings.searchEngine || 'duckduckgo'
    const custom = customEngine()
    const brokenCustom = active === 'custom' && !custom
    if (input) {
      input.placeholder =
        active === 'custom' ? 'Adresse eingeben oder suchen' : `Mit ${engineLabel(active)} suchen oder Adresse eingeben`
    }

    wrap.textContent = ''
    wrap.appendChild(el('span', { class: 'nt-engines-label', text: 'Suchmaschine' }))
    const entries = [...ENGINES]
    if (custom) entries.push(CUSTOM_ENGINE)
    for (const engine of entries) {
      const chip = el('button', {
        type: 'button',
        class: `engine-chip${engine.id === active ? ' is-active' : ''}`,
        title: `${engine.label} als Standardsuche verwenden`,
        dataset: { engine: engine.id }
      })
      chip.appendChild(el('span', { text: engine.label }))
      if (engine.id === active) chip.appendChild(el('span', { class: 'engine-chip-check', html: icons.check({ size: 12 }) }))
      chip.addEventListener('click', () => chooseEngine(engine.id))
      wrap.appendChild(chip)
    }
    const more = el('button', {
      type: 'button',
      class: 'engine-chip ghost',
      title: 'Eigene Suchmaschine einrichten',
      text: '+ Eigene'
    })
    more.addEventListener('click', () => ctx.openOverlay('settings', { section: 'suche' }))
    wrap.appendChild(more)

    const hint = el('div', { class: 'nt-engines-hint' })
    if (brokenCustom) {
      hint.appendChild(
        el('span', { text: 'Eigene Suchmaschine ist noch nicht eingerichtet – Adresse mit %s eintragen.' })
      )
      const setup = el('button', { class: 'link-btn', text: ' Jetzt einrichten' })
      setup.addEventListener('click', () => ctx.openOverlay('settings', { section: 'suche' }))
      hint.appendChild(setup)
    } else {
      hint.appendChild(
        el('span', {
          text: ctx.demo
            ? 'Vorschau: Hier wird nichts geladen. Die portable App sucht mit dieser Einstellung im echten Internet.'
            : 'Gilt sofort für die Adresszeile und für die Suche oben.'
        })
      )
      const known = ENGINES.find((engine) => engine.id === active)
      if (known) {
        hint.appendChild(el('span', { text: ' · ' }))
        const open = el('button', { class: 'link-btn', text: `${hostOf(known.home)} öffnen` })
        open.addEventListener('click', () => api.invoke('nav.go', { input: known.home }))
        hint.appendChild(open)
      }
    }
    wrap.appendChild(hint)
  }

  async function chooseEngine(id) {
    if (currentSettings().searchEngine === id) {
      host.querySelector('#ntSearchInput')?.focus()
      return
    }
    await call(api, 'settings.set', { searchEngine: id })
    ctx.setStatus?.(`Suchmaschine: ${engineLabel(id)}`, 'ok', { lock: true })
    host.querySelector('#ntSearchInput')?.focus()
    scheduleLayout()
  }

  function renderMeta() {
    const meta = host.querySelector('#ntMeta')
    if (!meta || !snapshot) return
    meta.textContent = ''
    const stats = snapshot.stats || {}
    const shieldPill = el('button', { class: `pill${stats.enabled === false ? '' : ' accent'}`, title: 'Lucavis Schutz' })
    shieldPill.innerHTML = `${stats.enabled === false ? icons.shieldOff({ size: 13 }) : icons.shieldCheck({ size: 13 })}<span>${stats.total || 0} geblockt</span>`
    shieldPill.addEventListener('click', () => ctx.setSidebar('shield'))
    meta.appendChild(shieldPill)
    if (snapshot.isPrivate) {
      const pill = el('span', { class: 'pill' })
      pill.innerHTML = `${icons.private({ size: 13 })}<span>Privates Fenster</span>`
      meta.appendChild(pill)
    }
    if (stats.rules) {
      const rules = el('span', { class: 'pill', text: `${stats.rules} Filterregeln` })
      meta.appendChild(rules)
    }
  }

  async function loadData() {
    const grid = host.querySelector('#ntTop')
    const list = host.querySelector('#ntRecent')
    if (!grid || !list) return
    topSites = (await call(api, 'history.topSites')) || []
    recent = (await call(api, 'history.list', { limit: 8 })) || []
    loadedTop = true
    renderTop(grid)
    renderRecent(list)
  }

  function renderTop(grid) {
    grid.textContent = ''
    if (!topSites.length) {
      grid.appendChild(el('div', { class: 'panel-note', text: 'Sobald du Seiten besuchst, erscheinen hier deine Schnellzugriffe.' }))
      return
    }
    for (const site of topSites.slice(0, 8)) {
      const tile = el('button', { class: 'nt-tile', title: `${site.title}\n${site.url}` })
      const avatar = el('span', { class: 'favicon letter', style: 'width:30px;height:30px;font-size:14px;border-radius:9px' })
      avatar.style.setProperty('--letter-hue', String(hueOf(site.host)))
      avatar.textContent = letterOf(site.host)
      tile.appendChild(avatar)
      const text = el('span', { class: 'tile-text' })
      text.appendChild(el('span', { class: 'tile-title', text: site.title || site.host }))
      text.appendChild(el('span', { class: 'tile-sub', text: site.host }))
      tile.appendChild(text)
      tile.addEventListener('click', () => api.invoke('nav.go', { input: site.url }))
      grid.appendChild(tile)
    }
  }

  function renderRecent(list) {
    list.textContent = ''
    if (!recent.length) {
      list.appendChild(el('div', { class: 'panel-note', text: 'Noch kein Verlauf – leg einfach los.' }))
      return
    }
    const seen = new Set()
    for (const entry of recent) {
      const key = entry.url.replace(/#.*$/, '')
      if (seen.has(key)) continue
      seen.add(key)
      const row = el('button', { class: 'recent-item', title: entry.url })
      row.appendChild(faviconNode(entry.url, '', 15))
      const text = el('span', { style: 'min-width:0;display:block' })
      text.appendChild(el('span', { class: 'recent-title', text: entry.title || prettyUrl(entry.url) }))
      text.appendChild(el('span', { class: 'recent-sub', text: `${hostOf(entry.url)} · ${relativeTime(entry.visitedAt)}` }))
      row.appendChild(text)
      row.addEventListener('click', () => api.invoke('nav.go', { input: entry.url }))
      list.appendChild(row)
    }
  }

  onState((state) => {
    const previous = snapshot
    snapshot = state
    render()
    if (previous && previous.stats?.total !== state.stats?.total) renderMeta()
    if (loadedTop && state.activeTabId !== previous?.activeTabId) loadData()
    if (JSON.stringify(previous?.settings) !== JSON.stringify(state.settings)) {
      renderMeta()
      renderEngines()
    }
  })

  return { refresh: loadData }
}
