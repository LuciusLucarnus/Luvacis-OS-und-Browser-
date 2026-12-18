'use strict'

/**
 * Tests für „Seiten als App“: Prüfung der Einträge, Startargument, Verknüpfung
 * und Entfernen. Die Verknüpfung wird wirklich geschrieben – in einem
 * temporären HOME, damit nichts am echten System hängt.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const Module = require('node:module')
const {
  appIdFromArgv,
  sanitizeApps,
  appFromTab,
  shortcutSpec,
  jumpListEntries,
  APP_ARG
} = require('../src/main/lib/applinks')

const originalLoad = Module._load
Module._load = function (request, parent, isMain) {
  if (request === 'electron') {
    return {
      shell: { writeShortcutLink: () => true, showItemInFolder() {} },
      net: {
        fetch: async () => ({
          ok: true,
          headers: { get: () => 'image/png' },
          arrayBuffer: async () => new Uint8Array([0x89, 0x50, 0x4e, 0x47]).buffer
        })
      }
    }
  }
  return originalLoad.call(this, request, parent, isMain)
}
const { Apps } = require('../src/main/apps')

function tmpHome() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'nova-apps-'))
}

test('Apps: Startargument und gespeicherte Einträge', () => {
  assert.equal(appIdFromArgv(['nova.exe', '--nova-app=app-abc-123']), 'app-abc-123')
  assert.equal(appIdFromArgv(['--nova-app=']), '')
  assert.equal(appIdFromArgv(['https://beispiel.de']), '')
  assert.equal(appIdFromArgv(null), '')

  const list = sanitizeApps([
    { id: 'app-1', name: '  Nachrichten  ', url: 'https://beispiel.de/x', icon: 'https://beispiel.de/f.ico' },
    { id: 'app-1', name: 'Doppelt', url: 'https://doppelt.de' },
    { id: 'kaputt', name: 'Falsche Id', url: 'https://a.de' },
    { id: 'app-2', name: 'Kein Web', url: 'javascript:alert(1)' },
    { id: 'app-3', name: 'Datei', url: 'file:///tmp/x.html' },
    null
  ])
  assert.deepEqual(list.map((entry) => entry.id), ['app-1'])
  assert.equal(list[0].name, 'Nachrichten')
  assert.equal(list[0].icon, 'https://beispiel.de/f.ico')
  assert.equal(sanitizeApps('nope').length, 0)
  const tampered = sanitizeApps([{ id: 'app-ok', name: 'Gut', url: 'https://a.de', iconPath: '/etc/passwd' }])
  assert.equal('iconPath' in tampered[0], false, 'kein beliebiger Pfad aus der Konfiguration')

  const many = Array.from({ length: 60 }, (_v, index) => ({ id: `app-x${index}`, name: 'X', url: 'https://a.de/' }))
  assert.equal(sanitizeApps(many).length, 40)
})

test('Apps: nur echte Webseiten werden zu Apps', () => {
  const fromPage = appFromTab({ url: 'https://beispiel.de/artikel', title: 'Ein Artikel', favicon: 'https://beispiel.de/i.png' })
  assert.ok(fromPage.id.startsWith('app-'))
  assert.equal(fromPage.name, 'Ein Artikel')
  assert.equal(fromPage.url, 'https://beispiel.de/artikel')
  assert.equal(appFromTab({ url: 'about:newtab', internal: true }), null)
  assert.equal(appFromTab({ url: 'file:///tmp/x.html', internal: false }), null)
  assert.equal(appFromTab(null), null)
  const named = appFromTab({ url: 'https://beispiel.de/x', title: 'Titel' }, { name: '  Eigener Name  ' })
  assert.equal(named.name, 'Eigener Name')
})

test('Apps: Verknüpfung für Linux und Windows beschrieben', () => {
  const app = { id: 'app-1', name: 'Nachrichten', url: 'https://beispiel.de/x' }
  const registration = { path: '/opt/Nova/Nova.exe', args: [] }

  const linux = shortcutSpec({ platform: 'linux', registration, home: '/home/demo', appData: '', app })
  assert.equal(linux.kind, 'desktop')
  assert.equal(linux.path, '/home/demo/.local/share/applications/nova-app-app-1.desktop')
  assert.match(linux.contents, /^\[Desktop Entry\]/m)
  assert.match(linux.contents, /Name=Nachrichten/)
  assert.match(linux.contents, /Exec=\/opt\/Nova\/Nova\.exe --nova-app=app-1/)
  assert.match(linux.contents, /X-Nova-App=app-1/)
  assert.equal(linux.contents.includes('Icon='), false, 'ohne geladenes Icon keine erfundene Zeile')
  const withIcon = shortcutSpec({ platform: 'linux', registration, home: '/home/demo', app, iconPath: '/home/demo/.local/share/icons/nova-apps/app-1.png' })
  assert.match(withIcon.contents, /Icon=\/home\/demo\/\.local\/share\/icons\/nova-apps\/app-1\.png/)

  const win = shortcutSpec({
    platform: 'win32',
    registration: { path: 'C:\\Nova\\Nova.exe', args: [] },
    home: '',
    appData: 'C:\\Users\\demo\\AppData\\Roaming',
    app
  })
  assert.equal(win.kind, 'lnk')
  assert.match(win.path, /Start Menu\\Programs\\Lucavis Apps\\Nachrichten\.lnk$/)
  assert.equal(win.target, 'C:\\Nova\\Nova.exe')
  assert.match(win.args, /--nova-app=app-1/)

  // In der Entwicklung startet Electron mit dem Projektordner als Argument.
  const dev = shortcutSpec({
    platform: 'linux',
    registration: { path: '/usr/bin/electron', args: ['/home/demo/nova-browser'] },
    home: '/home/demo',
    app
  })
  assert.match(dev.contents, /--nova-app=app-1/)
  assert.match(dev.contents, /\/home\/demo\/nova-browser/)

  assert.equal(shortcutSpec({ platform: 'freebsd', registration, app }).kind, 'unsupported')
  assert.equal(shortcutSpec({ platform: 'linux', registration: null, app }).kind, 'unsupported')

  const tasks = jumpListEntries([app], registration)
  assert.equal(tasks[0].type, 'task')
  assert.equal(tasks[0].program, '/opt/Nova/Nova.exe')
  assert.match(tasks[0].args, /--nova-app=app-1/)
  assert.equal(tasks[0].title, 'Nachrichten')
  assert.deepEqual(jumpListEntries([app], null), [])
})

test('Apps: anlegen, öffnen, Verknüpfung schreiben, entfernen', async () => {
  const home = tmpHome()
  const store = {
    data: { apps: [], settings: {} },
    saved: 0,
    save() {
      this.saved += 1
    }
  }
  const app = {
    store,
    windows: [],
    electronApp: {
      getPath(name) {
        return name === 'home' ? home : path.join(home, 'appdata')
      }
    },
    protocolRegistration: () => ({ path: '/opt/Nova/Nova', args: [] }),
    broadcastAll() {},
    createWindow(options) {
      const shellWindow = {
        appId: options.appId,
        icon: options.icon,
        isApp: true,
        closed: false,
        win: {
          isDestroyed: () => false,
          isMinimized: () => false,
          show() {},
          focus() {},
          restore() {}
        },
        closeWindow() {
          this.closed = true
        }
      }
      this.windows.push(shellWindow)
      return shellWindow
    }
  }
  const apps = new Apps({ app, store })

  const created = apps.create(
    { url: 'https://beispiel.de/artikel', title: 'Artikel', favicon: 'https://beispiel.de/i.png', internal: false },
    { name: 'Artikel-App' }
  )
  assert.equal(created.ok, true)
  assert.equal(created.app.name, 'Artikel-App')
  assert.equal(store.saved, 1)
  assert.equal(apps.list().length, 1)

  const refused = apps.create({ url: 'about:newtab', internal: true })
  assert.equal(refused.ok, false)

  // Öffnen legt ein Fenster an und lädt das Seiten-Icon dafür herunter.
  const iconPath = path.join(home, '.local', 'share', 'icons', 'nova-apps', `${created.app.id}.png`)
  const opened = await apps.open(created.app.id)
  assert.equal(opened.ok, true)
  assert.equal(app.windows.length, 1)
  assert.equal(app.windows[0].icon, iconPath)
  assert.equal(fs.existsSync(iconPath), true)
  assert.equal(apps.iconFor(created.app.id), iconPath, 'Icon wird aus dem verwalteten Ordner gefunden')
  const again = await apps.open(created.app.id)
  assert.equal(again.ok, true)
  assert.equal(again.focused, true)
  assert.equal(app.windows.length, 1)
  assert.equal((await apps.open('app-gibt-es-nicht')).ok, false)

  // Verknüpfung landet wirklich auf der Platte und nutzt dasselbe Icon.
  const shortcut = await apps.createShortcut(created.app.id)
  assert.equal(shortcut.ok, true)
  assert.equal(shortcut.kind, 'desktop')
  const contents = fs.readFileSync(shortcut.path, 'utf8')
  assert.match(contents, /--nova-app=/)
  assert.match(contents, /Artikel-App/)
  assert.match(contents, new RegExp(`Icon=${iconPath.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`))

  // Entfernen schließt das Fenster und löscht die Verknüpfung.
  const removed = apps.remove(created.app.id)
  assert.equal(removed.ok, true)
  assert.equal(app.windows[0].closed, true)
  assert.equal(fs.existsSync(shortcut.path), false)
  assert.equal(fs.existsSync(iconPath), false)
  assert.equal(apps.list().length, 0)
  assert.equal(apps.remove(created.app.id).ok, false)

  fs.rmSync(home, { recursive: true, force: true })
})

test('Apps: fremde Einträge im Speicher werden beim Start aussortiert', () => {
  const store = {
    data: {
      apps: [
        { id: 'app-ok', name: 'Gut', url: 'https://a.de' },
        { id: 'app-ok', name: 'Doppelt', url: 'https://b.de' },
        { id: 'nicht-app', name: 'Falsch', url: 'https://c.de' }
      ],
      settings: {}
    },
    save() {}
  }
  const apps = new Apps({ app: { store, broadcastAll() {}, windows: [] }, store })
  assert.deepEqual(apps.list().map((entry) => entry.name), ['Gut'])
})
