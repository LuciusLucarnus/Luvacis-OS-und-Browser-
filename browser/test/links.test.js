'use strict'

const test = require('node:test')
const assert = require('node:assert/strict')
const { linksFromArgv, protocolRegistration, buildDefaultBrowserStatus } = require('../src/main/lib/links')

test('Adressen werden aus rohen Argumenten gefiltert', () => {
  assert.deepEqual(
    linksFromArgv(['electron', '.', '--no-sandbox', 'https://example.com/a', 'http://example.org', '--x', 'https://example.com/a']),
    ['https://example.com/a', 'http://example.org']
  )
  assert.deepEqual(linksFromArgv(['--url=https://example.com']), [])
  assert.deepEqual(linksFromArgv(['file:///tmp/x']), [])
  assert.deepEqual(linksFromArgv(null), [])
})

test('Protokollregistrierung nutzt in der Entwicklung den Projektpfad', () => {
  assert.deepEqual(protocolRegistration({ packaged: false, execPath: '/e/electron', appPath: '/p' }), {
    path: '/e/electron',
    args: ['/p']
  })
  assert.deepEqual(protocolRegistration({ packaged: true, execPath: 'C:/Nova.exe', appPath: '/p' }), {
    path: 'C:/Nova.exe',
    args: []
  })
})

test('Standardbrowser-Status prüft den aufgelösten Pfad und meldet echte Treffer', () => {
  const calls = []
  const status = buildDefaultBrowserStatus({
    registration: { path: 'D:/Tools/Nova.exe', args: [] },
    isDefaultProtocolClient: (...args) => {
      calls.push(args)
      return true
    },
    platform: 'win32',
    packaged: true,
    registered: { http: true, https: true }
  })
  assert.equal(status.isDefault, true)
  assert.deepEqual(calls, [
    ['http', 'D:/Tools/Nova.exe', []],
    ['https', 'D:/Tools/Nova.exe', []]
  ])
  assert.match(status.hint, /öffnet Links aus anderen Programmen/)
})

test('Abgelehnte Registrierung wird im Status nicht beschönigt', () => {
  const status = buildDefaultBrowserStatus({
    registration: { path: 'C:/Nova.exe', args: [] },
    isDefaultProtocolClient: () => {
      throw new Error('kaputt')
    },
    platform: 'linux',
    packaged: true,
    registered: false
  })
  assert.equal(status.isDefault, false)
  assert.equal(status.registered, false)
  assert.match(status.hint, /nicht bestätigt/)
})

test('Portable Exe registriert die bleibende Datei, nicht den Temp-Ordner', () => {
  assert.deepEqual(
    protocolRegistration({
      packaged: true,
      execPath: 'C:/Users/x/AppData/Local/Temp/2f3a/Nova.exe',
      appPath: '/p',
      portablePath: 'D:/Tools/Nova-1.7.0-portable.exe'
    }),
    { path: 'D:/Tools/Nova-1.7.0-portable.exe', args: [] }
  )
})
