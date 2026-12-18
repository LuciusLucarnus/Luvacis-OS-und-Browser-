/**
 * Ambient-Modus: ein ruhiger Vollbild-Layer mit lokal erzeugtem Klang.
 *
 * Kein Video, kein Netz, keine Datei: Die Flächen sind CSS, der Klang entsteht
 * zur Laufzeit mit Web Audio (Rauschen + Filter + wenige Oszillatoren).
 */

import { $ } from './util.js?v=1.15.0'
import { onState, getSettings } from './state.js?v=1.15.0'
import { call } from './api.js?v=1.15.0'
import {
  createAmbientSession,
  formatAmbientClock,
  formatAmbientDate,
  normalizeAmbientPreferences
} from './ambient-core.js?v=1.15.0'

function createLocalAudio() {
  let context = null
  let master = null
  let nodes = []

  function disconnect() {
    for (const node of nodes) {
      try {
        node.stop?.()
      } catch {
        /* schon beendet */
      }
      try {
        node.disconnect?.()
      } catch {
        /* schon getrennt */
      }
    }
    nodes = []
    try {
      master?.disconnect()
    } catch {
      /* schon getrennt */
    }
    master = null
  }

  function stop() {
    disconnect()
    const old = context
    context = null
    if (old) {
      old.close().catch(() => {})
    }
  }

  function buffer(seconds = 3) {
    const length = Math.max(1, Math.floor(context.sampleRate * seconds))
    const data = context.createBuffer(1, length, context.sampleRate)
    const channel = data.getChannelData(0)
    let last = 0
    for (let index = 0; index < length; index += 1) {
      // Braunes Rauschen klingt weicher als reines Weißrauschen.
      const white = Math.random() * 2 - 1
      last = (last + 0.02 * white) / 1.02
      channel[index] = last * 3.5
    }
    return data
  }

  function sourceFor(scene) {
    const source = context.createBufferSource()
    source.buffer = buffer(scene === 'rain' ? 4 : 3)
    source.loop = true
    nodes.push(source)
    return source
  }

  function start(scene, volume) {
    stop()
    if (scene === 'off') return
    try {
      const AudioCtor = window.AudioContext || window.webkitAudioContext
      if (!AudioCtor) return
      context = new AudioCtor()
      master = context.createGain()
      master.gain.value = Math.min(1, Math.max(0, Number(volume) || 0.25)) * 0.35
      master.connect(context.destination)

      if (scene === 'rain' || scene === 'night' || scene === 'fire') {
        const source = sourceFor(scene)
        const filter = context.createBiquadFilter()
        const gain = context.createGain()
        // Kamin: Das Rauschen läuft durch einen eigenen Atem-Gain.
        // Sonst wäre der LFO nur eine huellkurvenlose Verbindung ohne Signal.
        const breath = scene === 'fire' ? context.createGain() : null
        if (breath) {
          breath.gain.value = 0.34
          breath.connect(master)
        }
        if (scene === 'rain') {
          filter.type = 'bandpass'
          filter.frequency.value = 1400
          filter.Q.value = 0.7
          gain.gain.value = 0.7
        } else if (scene === 'night') {
          filter.type = 'lowpass'
          filter.frequency.value = 420
          gain.gain.value = 0.42
        } else {
          filter.type = 'lowpass'
          filter.frequency.value = 820
          gain.gain.value = 0.5
        }
        source.connect(filter).connect(gain).connect(breath || master)
        source.start()
        if (breath) {
          nodes.push(breath)
          // Ein langsames Pulsieren lässt das Rauschen wie Glut atmen.
          const lfo = context.createOscillator()
          const depth = context.createGain()
          lfo.frequency.value = 0.8
          depth.gain.value = 0.12
          lfo.connect(depth).connect(breath.gain)
          lfo.start()
          nodes.push(lfo)
        }
      }

      if (scene === 'night') {
        for (const [frequency, level] of [
          [55, 0.08],
          [82.4, 0.035]
        ]) {
          const oscillator = context.createOscillator()
          const gain = context.createGain()
          oscillator.type = 'sine'
          oscillator.frequency.value = frequency
          gain.gain.value = level
          oscillator.connect(gain).connect(master)
          oscillator.start()
          nodes.push(oscillator)
        }
      }

      context.resume().catch(() => {})
    } catch {
      // Ohne Audio bleibt der visuelle Modus nutzbar.
      stop()
    }
  }

  function setVolume(volume) {
    if (master) master.gain.value = Math.min(1, Math.max(0, Number(volume) || 0)) * 0.35
  }

  return { start, stop, setVolume }
}

export function initAmbient(ctx) {
  const api = ctx.api
  const root = $('#ambient')
  if (!root) return { open() {}, close() {} }
  const clock = $('#ambientClock')
  const date = $('#ambientDate')
  const hint = $('#ambientHint')
  const motion = $('#ambientMotion')
  const sound = $('#ambientSound')
  const volume = $('#ambientVolume')
  const closeButton = $('#ambientClose')

  let prefs = normalizeAmbientPreferences(getSettings().ambient)
  let session = createAmbientSession({ motion: prefs.motion, exitDelayMs: prefs.exitDelayMs })
  let clockTimer = null
  let hideTimer = null
  let volumeTimer = null
  const audio = createLocalAudio()

  function syncControls() {
    motion.checked = !prefs.motion
    sound.value = prefs.sound
    volume.value = String(prefs.volume)
    root.classList.toggle('is-still', !prefs.motion)
    hint.textContent = `Esc beendet · Mausbewegung nach ${Math.round(prefs.exitDelayMs / 1000)} s`
  }

  function updateClock() {
    const now = new Date()
    clock.textContent = formatAmbientClock(now)
    date.textContent = formatAmbientDate(now)
  }

  function persist() {
    call(api, 'settings.set', { ambient: prefs })
  }

  function open() {
    if (session.active) return
    clearTimeout(hideTimer)
    prefs = normalizeAmbientPreferences(getSettings().ambient)
    session = createAmbientSession({ motion: prefs.motion, exitDelayMs: prefs.exitDelayMs })
    session.start()
    syncControls()
    updateClock()
    clearInterval(clockTimer)
    clockTimer = setInterval(updateClock, 1000)
    root.hidden = false
    requestAnimationFrame(() => root.classList.add('is-open'))
    document.body.classList.add('ambient-open')
    ctx.closeOverlay?.()
    audio.start(prefs.sound, prefs.volume)
    call(api, 'ambient.start')
    closeButton.focus({ preventScroll: true })
  }

  function close({ force = false } = {}) {
    // pointer() beendet die Session selbst; der Aufräumweg muss dann trotzdem laufen.
    if (!session.active && !force) return
    session.stop()
    clearInterval(clockTimer)
    clockTimer = null
    audio.stop()
    root.classList.remove('is-open')
    document.body.classList.remove('ambient-open')
    call(api, 'ambient.stop')
    hideTimer = setTimeout(() => {
      if (!session.active) root.hidden = true
    }, 220)
    if (document.activeElement === closeButton) closeButton.blur()
    ctx.setStatus?.('Ambient-Modus beendet.', 'info', { lock: true })
  }

  motion.addEventListener('change', () => {
    prefs.motion = !motion.checked
    session.setReducedMotion(motion.checked)
    root.classList.toggle('is-still', !prefs.motion)
    persist()
  })

  sound.addEventListener('change', () => {
    prefs.sound = sound.value
    if (session.active) audio.start(prefs.sound, prefs.volume)
    persist()
  })

  volume.addEventListener('input', () => {
    prefs.volume = Number(volume.value)
    audio.setVolume(prefs.volume)
    clearTimeout(volumeTimer)
    volumeTimer = setTimeout(persist, 180)
  })

  closeButton.addEventListener('click', close)

  document.addEventListener(
    'keydown',
    (event) => {
      if (!session.active || event.key !== 'Escape') return
      event.preventDefault()
      event.stopImmediatePropagation()
      close()
    },
    true
  )

  root.addEventListener('pointermove', (event) => {
    if (!session.active) return
    // Die Bedienleiste bleibt erreichbar; erst Bewegung im Bild beendet.
    if (event.target instanceof Element && event.target.closest('.ambient-controls')) return
    if (session.pointer(Date.now())) close({ force: true })
  })

  onState((state) => {
    if (session.active) return
    const next = normalizeAmbientPreferences(state.settings?.ambient)
    if (JSON.stringify(next) !== JSON.stringify(prefs)) {
      prefs = next
      syncControls()
    }
  })

  syncControls()
  return { open, close, isOpen: () => session.active }
}
