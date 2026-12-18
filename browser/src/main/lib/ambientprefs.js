'use strict'

/**
 * Einstellungen des Ambient-Modus.
 *
 * Reine Daten, ohne Electron: Der Hauptprozess prüft jeden Patch, damit eine
 * kaputte Zeile in nova.json weder die Oberfläche noch den Speicher trifft.
 */

const AMBIENT_SOUNDS = ['off', 'rain', 'night', 'fire']
const DEFAULT_AMBIENT = {
  // Bewegung ist die Vorgabe; der Schalter schaltet sie bewusst ab.
  motion: true,
  sound: 'off',
  volume: 0.25,
  // Erst nach dieser Ruhezeit beendet eine Mausbewegung den Modus.
  exitDelayMs: 4000
}
const MAX_EXIT_DELAY = 15_000

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value))
}

function sanitizeAmbient(value, base = DEFAULT_AMBIENT) {
  const current = base && typeof base === 'object' ? base : DEFAULT_AMBIENT
  const source = value && typeof value === 'object' ? value : {}
  const sound = AMBIENT_SOUNDS.includes(source.sound) ? source.sound : current.sound || 'off'
  const volume = Number(source.volume)
  const delay = Number(source.exitDelayMs)
  return {
    motion: typeof source.motion === 'boolean' ? source.motion : current.motion !== false,
    sound: AMBIENT_SOUNDS.includes(sound) ? sound : 'off',
    volume: Number.isFinite(volume) ? clamp(volume, 0, 1) : Number(current.volume) || DEFAULT_AMBIENT.volume,
    exitDelayMs: Number.isFinite(delay) ? clamp(Math.round(delay), 1200, MAX_EXIT_DELAY) : Number(current.exitDelayMs) || DEFAULT_AMBIENT.exitDelayMs
  }
}

module.exports = { AMBIENT_SOUNDS, DEFAULT_AMBIENT, sanitizeAmbient }
