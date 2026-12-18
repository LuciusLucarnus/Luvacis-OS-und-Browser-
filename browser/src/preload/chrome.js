'use strict'

/**
 * Brücke für die Browser-Oberfläche.
 * Die Oberfläche bekommt nur diese vier Funktionen – keinen Node-Zugriff.
 */

const { contextBridge, ipcRenderer } = require('electron')

const listeners = new Map()

contextBridge.exposeInMainWorld('nova', {
  platform: process.platform,

  invoke(method, payload) {
    return ipcRenderer.invoke('nova:invoke', method, payload)
  },

  send(method, payload) {
    ipcRenderer.send('nova:send', method, payload)
  },

  on(type, listener) {
    const channel = `nova:event:${type}`
    const handler = (_event, payload) => {
      try {
        listener(payload)
      } catch (err) {
        console.error(`[nova] Fehler im Zuhörer für ${type}:`, err)
      }
    }
    ipcRenderer.on(channel, handler)
    const entry = { channel, handler }
    const existing = listeners.get(listener) || []
    existing.push(entry)
    listeners.set(listener, existing)
    return () => {
      ipcRenderer.removeListener(channel, handler)
    }
  },

  offAll(listener) {
    for (const entry of listeners.get(listener) || []) {
      ipcRenderer.removeListener(entry.channel, entry.handler)
    }
    listeners.delete(listener)
  }
})
