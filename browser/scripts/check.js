'use strict'

/**
 * Projektprüfung ohne Abhängigkeiten.
 *
 * 1. Syntax aller JavaScript-Dateien (CommonJS im Hauptprozess, ES-Module in
 *    der Oberfläche).
 * 2. Jede in der Oberfläche per `$('#id')` verwendete Kennung muss im HTML
 *    stehen oder dynamisch erzeugt werden.
 * 3. Jedes `data-icon` im HTML muss als Icon existieren.
 * 4. Erwähnte, aber fehlende Dateien (CSS, Module) werden gemeldet.
 *
 * Aufruf: node --experimental-vm-modules scripts/check.js
 */

const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

const root = path.join(__dirname, '..')
const problems = []
const notes = []

function walk(dir, extension, files = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === 'node_modules' || entry.name.startsWith('.')) continue
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) walk(full, extension, files)
    else if (full.endsWith(extension)) files.push(full)
  }
  return files
}

/* ------------------------------------------------------------------ Syntax */

const commonjsFiles = [...walk(path.join(root, 'src', 'main'), '.js'), ...walk(path.join(root, 'scripts'), '.js')]
for (const file of commonjsFiles) {
  const code = fs.readFileSync(file, 'utf8')
  try {
    new vm.Script(code, { filename: file })
  } catch (err) {
    problems.push(`Syntax (CommonJS): ${path.relative(root, file)} – ${err.message}`)
  }
}

const moduleFiles = [
  ...walk(path.join(root, 'src', 'renderer', 'js'), '.js'),
  ...walk(path.join(root, 'src', 'renderer', 'demo'), '.js'),
  ...walk(path.join(root, 'src', 'preload'), '.js')
]
const SourceTextModule = vm.SourceTextModule
if (!SourceTextModule) {
  problems.push('Node wurde ohne --experimental-vm-modules gestartet; ES-Module können nicht geprüft werden.')
} else {
  for (const file of moduleFiles) {
    const code = fs.readFileSync(file, 'utf8')
    try {
      new SourceTextModule(code, { identifier: file })
    } catch (err) {
      problems.push(`Syntax (ESM): ${path.relative(root, file)} – ${err.message}`)
    }
  }
}

/* -------------------------------------------------------------- HTML/IDs */

const htmlFile = path.join(root, 'src', 'renderer', 'index.html')
const html = fs.readFileSync(htmlFile, 'utf8')
const htmlIds = new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]))

const rendererFiles = walk(path.join(root, 'src', 'renderer', 'js'), '.js')
const dynamicIds = new Set()
const usedIds = new Set()
for (const file of rendererFiles) {
  const code = fs.readFileSync(file, 'utf8')
  for (const match of code.matchAll(/\bid:\s*'([A-Za-z0-9_-]+)'/g)) dynamicIds.add(match[1])
  for (const match of code.matchAll(/\bid:\s*"([A-Za-z0-9_-]+)"/g)) dynamicIds.add(match[1])
  for (const match of code.matchAll(/\$\(\s*'#([A-Za-z0-9_-]+)'/g)) usedIds.add(match[1])
}

for (const id of usedIds) {
  if (!htmlIds.has(id) && !dynamicIds.has(id)) problems.push(`Kennung #${id} wird benutzt, existiert aber nicht im HTML.`)
}

/* ------------------------------------------------------------------ Icons */

const iconsFile = path.join(root, 'src', 'renderer', 'js', 'icons.js')
const iconsCode = fs.readFileSync(iconsFile, 'utf8')
const iconNames = new Set([...iconsCode.matchAll(/^\s{2}([a-zA-Z]+):\s*\(/gm)].map((match) => match[1]))
const iconUsages = new Set()
for (const match of html.matchAll(/data-icon="([^"]+)"/g)) iconUsages.add(match[1])
for (const file of rendererFiles) {
  const code = fs.readFileSync(file, 'utf8')
  for (const match of code.matchAll(/(?<!['/.-])icons\.([a-zA-Z]+)/g)) iconUsages.add(match[1])
  for (const match of code.matchAll(/icon\('([a-zA-Z]+)'/g)) iconUsages.add(match[1])
  for (const match of code.matchAll(/iconName:\s*'([a-zA-Z]+)'/g)) iconUsages.add(match[1])
}
for (const name of iconUsages) {
  if (!iconNames.has(name)) problems.push(`Icon "${name}" wird verwendet, ist aber nicht definiert.`)
}

/* ------------------------------------------------- Benutzt, aber nicht importiert */

const exportsByFile = new Map()
const allExports = new Set()
for (const file of rendererFiles) {
  const code = fs.readFileSync(file, 'utf8')
  const names = new Set()
  for (const match of code.matchAll(/export\s+(?:async\s+)?(?:function|const|let|class)\s+([A-Za-z_$][\w$]*)/g)) {
    names.add(match[1])
    allExports.add(match[1])
  }
  exportsByFile.set(file, names)
}
for (const file of rendererFiles) {
  const code = fs.readFileSync(file, 'utf8')
  const imported = new Set()
  for (const match of code.matchAll(/import\s*\{([^}]+)\}\s*from/g)) {
    for (const part of match[1].split(',')) imported.add(part.trim().split(/\s+as\s+/).pop())
  }
  const own = exportsByFile.get(file) || new Set()
  for (const name of allExports) {
    if (own.has(name) || imported.has(name)) continue
    const used = new RegExp('\\b' + name + '\\s*\\(').test(code)
    if (used) problems.push(`„${name}“ wird in ${path.relative(root, file)} benutzt, aber nicht importiert.`)
  }
}

/* ---------------------------------------------------------------- Dateien */

const referenced = []
for (const match of html.matchAll(/(?:href|src)="([^"]+)"/g)) referenced.push(match[1])
for (const match of html.matchAll(/src="([^"]+)"/g)) referenced.push(match[1])
// Cache-Busting hängt `?v=…` an HTML- und Importpfade; für die Dateiprüfung zählt nur der Pfad.
function withoutQuery(reference) {
  return String(reference).split(/[?#]/)[0]
}

for (const rel of new Set(referenced)) {
  if (/^https?:|^data:|^#/.test(rel)) continue
  const clean = withoutQuery(rel)
  const target = path.join(root, 'src', 'renderer', clean)
  if (!fs.existsSync(target)) problems.push(`Im HTML referenziert, aber nicht vorhanden: ${rel}`)
}

for (const file of rendererFiles) {
  const code = fs.readFileSync(file, 'utf8')
  for (const match of code.matchAll(/from\s+'(\.[^']+)'/g)) {
    const clean = withoutQuery(match[1])
    const target = path.resolve(path.dirname(file), clean)
    if (!fs.existsSync(target)) problems.push(`Import fehlt: ${path.relative(root, file)} -> ${match[1]}`)
  }
}

/* -------------------------------------------------------------- Erwartung */

const requiredFiles = [
  'package.json',
  'src/main/cli.js',
  'src/main/main.js',
  'src/main/shell.js',
  'src/main/tabs.js',
  'src/main/ipc.js',
  'src/main/shield.js',
  'src/main/downloads.js',
  'src/main/permissions.js',
  'src/main/extensions.js',
  'src/main/menus.js',
  'src/main/commands.js',
  'src/main/shortcuts.js',
  'src/main/lib/reader.js',
  'src/main/lib/readerstate.js',
  'src/main/lib/ambientprefs.js',
  'src/main/lib/captures.js',
  'src/main/lib/version.js',
  'src/main/lib/url.js',
  'src/main/lib/store.js',
  'src/main/lib/suggest.js',
  'src/main/lib/filter.js',
  'src/main/lib/shortcuts.js',
  'src/main/defaults.js',
  'src/main/assets/blocklist.txt',
  'src/preload/chrome.js',
  'src/preload/page.js',
  'src/renderer/index.html',
  'src/renderer/error.html',
  'src/renderer/css/app.css',
  'src/renderer/css/extra.css',
  'src/renderer/js/app.js',
  'src/renderer/js/api.js',
  'src/renderer/js/state.js',
  'src/renderer/js/layout.js',
  'src/renderer/js/chrome.js',
  'src/renderer/js/omnibox.js',
  'src/renderer/js/panels.js',
  'src/renderer/js/overlays.js',
  'src/renderer/js/newtab.js',
  'src/renderer/js/ambient.js',
  'src/renderer/js/ambient-core.js',
  'src/renderer/js/icons.js',
  'src/renderer/js/util.js',
  'src/renderer/demo/mock.js',
  'src/renderer/demo/site.html',
  'src/renderer/demo/extern.html',
  'README.md'
]
for (const rel of requiredFiles) {
  if (!fs.existsSync(path.join(root, rel))) problems.push(`Fehlt: ${rel}`)
}

/* ---------------------------------------------------------------- Ausgabe */

notes.push(`Dateien geprüft: ${commonjsFiles.length} CommonJS, ${moduleFiles.length} ES-Module`)
notes.push(`HTML-Kennungen: ${htmlIds.size}, benutzt: ${usedIds.size}`)
notes.push(`Icons definiert: ${iconNames.size}, benutzt: ${iconUsages.size}`)

for (const line of notes) console.log(`· ${line}`)
if (problems.length) {
  console.error(`\n${problems.length} Problem(e):`)
  for (const problem of problems) console.error(`  ✖ ${problem}`)
  process.exitCode = 1
} else {
  console.log('\n✔ Keine Probleme gefunden.')
}
