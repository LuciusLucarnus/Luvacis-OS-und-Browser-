/**
 * Schnittstelle zum Hauptprozess.
 *
 * Läuft die Oberfläche in Electron, kommt alles über die Brücke. Die
 * Beispieldaten-Vorschau gibt es nur mit ausdrücklichem `?demo=1` in der
 * Adresse – niemals stillschweigend, wenn die Brücke fehlt.
 */

import { demoRequested } from './demomode.js?v=1.15.0'

let cached = null

export function getApi() {
  if (cached) return cached
  cached = (async () => {
    if (window.nova) {
      return {
        demo: false,
        platform: window.nova.platform || 'win32',
        invoke: (method, payload) => window.nova.invoke(method, payload),
        send: (method, payload) => window.nova.send(method, payload),
        on: (type, listener) => window.nova.on(type, listener)
      }
    }
    if (!demoRequested(window.location.search)) {
      throw new Error(
        'Die Oberfläche braucht die Desktop-App. Vorschau mit Beispieldaten: index.html?demo=1'
      )
    }
    const module = await import('../demo/mock.js?v=1.15.0')
    return module.createDemoApi()
  })()
  return cached
}

/** Kurzform: Aufruf ohne Rückgabewert abwarten. */
export async function call(api, method, payload) {
  try {
    return await api.invoke(method, payload)
  } catch (err) {
    console.error(`[nova] ${method} fehlgeschlagen:`, err)
    return { ok: false, error: err?.message || String(err) }
  }
}
