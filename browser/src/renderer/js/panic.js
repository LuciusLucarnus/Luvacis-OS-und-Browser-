/**
 * Optionaler Ruhebildschirm nach dem Panik-Knopf.
 *
 * Fünf Minuten, dann kehrt die Startseite von allein zurück. Es gibt keine
 * Animation, keine Meldung und keinen Zähler.
 */

import { el } from './util.js?v=1.15.0'

export const PANIC_CALM_MS = 5 * 60 * 1000

export function initPanic({ api }) {
  let screen = null
  let timer = null

  function hide() {
    if (timer) clearTimeout(timer)
    timer = null
    if (screen) screen.hidden = true
  }

  function ensureScreen() {
    if (screen) return screen
    const back = el('button', { class: 'panic-calm-back', type: 'button', text: 'Zurück' })
    back.addEventListener('click', hide)
    screen = el('div', { class: 'panic-calm', role: 'dialog', 'aria-modal': 'true', 'aria-live': 'polite' }, [
      el('div', { class: 'panic-calm-card' }, [
        el('div', { class: 'panic-calm-eyebrow', text: 'Kurz durchgeatmet' }),
        el('h1', { text: 'Alles ist geschlossen.' }),
        el('p', { text: 'Du kannst hier bleiben, bis du bereit bist.' }),
        back
      ])
    ])
    document.body.appendChild(screen)
    return screen
  }

  function show(payload = {}) {
    const node = ensureScreen()
    node.hidden = false
    if (timer) clearTimeout(timer)
    const duration = Math.max(1000, Number(payload?.ms) || PANIC_CALM_MS)
    timer = setTimeout(hide, duration)
    node.querySelector('.panic-calm-back')?.focus()
  }

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !screen || screen.hidden) return
    event.preventDefault()
    hide()
  })

  api.on('panic:calm', show)
  return { show, hide }
}
