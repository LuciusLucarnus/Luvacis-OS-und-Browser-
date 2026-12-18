'use strict'

/**
 * Tab-Vorschauen.
 *
 * Eine Vorschau ist ein gespeichertes Bild (JPEG-Snapshot), kein laufender
 * Renderer. Aufgenommen wird sie, solange ein Tab sichtbar ist – also beim
 * Wegwechseln und kurz nachdem eine Seite fertig geladen hat. Ein schlafender
 * Tab wird dafür nicht geweckt.
 */

const PREVIEW_WIDTH = 420
const PREVIEW_QUALITY = 58
/** Kürzester Abstand zwischen zwei Aufnahmen desselben Tabs (ms). */
const PREVIEW_MIN_INTERVAL = 4000
/** Älter als das gilt eine Vorschau als „nicht mehr frisch“ – sie bleibt trotzdem nutzbar. */
const PREVIEW_STALE_MS = 1000 * 60 * 60 * 6

function previewsEnabled(settings) {
  return settings?.tabPreviews !== false
}

/** Maße für das Vorschaubild: breit genug für Text, klein genug für den Speicher. */
function thumbSize() {
  return { width: PREVIEW_WIDTH, quality: PREVIEW_QUALITY }
}

function isPreviewStale(capturedAt, now = Date.now()) {
  return !capturedAt || now - Number(capturedAt) > PREVIEW_STALE_MS
}

function canCapture(tab, { force = false, now = Date.now() } = {}) {
  if (!tab) return false
  if (tab.internal || tab.suspended || tab.error || tab.private) return false
  if (!tab.view || !tab.view.webContents || tab.view.webContents.isDestroyed()) return false
  // Eine durch ein Overlay verdeckte Ansicht würde ein leeres Bild liefern.
  // Das gilt auch für erzwungene Aufnahmen: force überspringt nur den Mindestabstand.
  if (typeof tab.view.getVisible === 'function' && !tab.view.getVisible()) return false
  if (typeof tab.view.webContents.capturePage !== 'function') return false
  if (!force && tab.previewAt && now - tab.previewAt < PREVIEW_MIN_INTERVAL) return false
  return true
}

/** Was die Oberfläche über eine Vorschau erfährt – ohne den Bilddatenstrom im Zustand. */
function describe(tab) {
  if (!tab) return { ok: false, reason: 'missing' }
  // Nach einer Navigation gehört der alte Snapshot zu einer anderen Seite.
  // Lieber ehrlich "keine Vorschau" als fremde Pixel unter der neuen Adresse.
  if (tab.preview && tab.previewUrl && tab.previewUrl !== tab.url) {
    return {
      ok: false,
      reason: 'outdated',
      id: tab.id,
      title: tab.title || '',
      url: tab.url || '',
      note: 'Die Seite hat sich seit der Aufnahme geändert. Wechsle kurz weg und zurück – dann entsteht ein neuer Snapshot.'
    }
  }
  if (!tab.preview) {
    return {
      ok: false,
      reason: tab.suspended ? 'sleeping' : 'none',
      id: tab.id,
      title: tab.title || '',
      url: tab.url || '',
      note: tab.suspended
        ? 'Dieser Tab schläft. Eine Vorschau gibt es erst wieder, wenn er einmal geladen war.'
        : 'Noch keine Aufnahme. Wechsle kurz auf einen anderen Tab – dann entsteht ein Snapshot.'
    }
  }
  return {
    ok: true,
    id: tab.id,
    image: tab.preview,
    title: tab.title || '',
    url: tab.url || '',
    capturedAt: tab.previewAt || 0,
    stale: isPreviewStale(tab.previewAt),
    sleeping: !!tab.suspended,
    note: tab.suspended ? 'Stand vor dem Einschlafen – der Tab wird nicht geweckt.' : 'Snapshot beim letzten Wechsel'
  }
}

module.exports = {
  PREVIEW_WIDTH,
  PREVIEW_QUALITY,
  PREVIEW_MIN_INTERVAL,
  PREVIEW_STALE_MS,
  previewsEnabled,
  thumbSize,
  isPreviewStale,
  canCapture,
  describe
}
