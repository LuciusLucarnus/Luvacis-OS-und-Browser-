/**
 * Regeln des Ambient-Modus – ohne DOM und ohne Audio.
 *
 * Die Oberfläche entscheidet damit, ob Bewegung läuft und wann eine
 * Mausbewegung den Modus beendet. So lässt sich das Verhalten testen, ohne
 * einen Bildschirm oder einen Audiokontext zu starten.
 */

export const AMBIENT_EXIT_DELAY_MS = 4000
export const AMBIENT_SOUNDS = ['off', 'rain', 'night', 'fire']

export function formatAmbientClock(date = new Date()) {
  try {
    return new Intl.DateTimeFormat('de-DE', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    }).format(date)
  } catch {
    const hours = String(date.getHours()).padStart(2, '0')
    const minutes = String(date.getMinutes()).padStart(2, '0')
    return `${hours}:${minutes}`
  }
}

export function formatAmbientDate(date = new Date()) {
  try {
    return new Intl.DateTimeFormat('de-DE', {
      weekday: 'long',
      day: 'numeric',
      month: 'long'
    }).format(date)
  } catch {
    return ''
  }
}

export function normalizeAmbientPreferences(value = {}) {
  const source = value && typeof value === 'object' ? value : {}
  const sound = AMBIENT_SOUNDS.includes(source.sound) ? source.sound : 'off'
  const volume = Number(source.volume)
  const delay = Number(source.exitDelayMs)
  return {
    motion: source.motion !== false,
    sound,
    volume: Number.isFinite(volume) ? Math.min(1, Math.max(0, volume)) : 0.25,
    exitDelayMs: Number.isFinite(delay) ? Math.min(15000, Math.max(1200, Math.round(delay))) : AMBIENT_EXIT_DELAY_MS
  }
}

/**
 * Start/Stop und die verzögerte Mausbewegung.
 *
 * `pointer()` beendet nur nach `exitDelayMs`; vorher darf der Zeiger den Modus
 * nicht versehentlich schließen. `setReducedMotion(true)` schaltet nur die
 * Bewegung ab – der Modus bleibt offen.
 */
export function createAmbientSession({ motion = true, exitDelayMs = AMBIENT_EXIT_DELAY_MS, now = Date.now } = {}) {
  let active = false
  let startedAt = 0
  let reducedMotion = motion === false

  return {
    get active() {
      return active
    },
    get reducedMotion() {
      return reducedMotion
    },
    get startedAt() {
      return startedAt
    },
    start(at = now()) {
      active = true
      startedAt = Number(at) || 0
      return { active, reducedMotion, startedAt }
    },
    stop() {
      active = false
      return { active: false, reducedMotion, startedAt }
    },
    setReducedMotion(value) {
      reducedMotion = !!value
      return reducedMotion
    },
    /** true = der Zeiger hat den Modus beendet. */
    pointer(at = now()) {
      if (!active) return false
      if (Number(at) - startedAt < exitDelayMs) return false
      active = false
      return true
    }
  }
}
