'use strict'

/**
 * Vorschau-Server für `npm run demo`.
 *
 * Liefert die Oberfläche aus `src/renderer`. Die Wurzel leitet auf
 * `index.html?demo=1` um – der Demo-Modus ist damit ausdrücklich markiert,
 * auch wenn die Seite nur im Browser läuft.
 */

const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')

const ROOT = path.join(__dirname, '..', 'src', 'renderer')
// PORT=0 ist erlaubt (freier Port, z. B. für Tests).
const wanted = process.env.PORT === undefined ? 3003 : Number(process.env.PORT)
const PORT = Number.isInteger(wanted) && wanted >= 0 && wanted <= 65535 ? wanted : 3003

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2'
}

function send(res, status, type, body) {
  res.writeHead(status, {
    'Content-Type': type,
    'Cache-Control': 'no-cache',
    'X-Content-Type-Options': 'nosniff'
  })
  res.end(body)
}

const server = http.createServer((req, res) => {
  let url
  try {
    url = new URL(req.url, `http://${req.headers.host || 'localhost'}`)
  } catch {
    send(res, 400, 'text/plain; charset=utf-8', 'Ungültige Anfrage')
    return
  }
  if (url.pathname === '/' || url.pathname === '/index.html') {
    // Nur ohne ausdrücklichen Parameter wird umgeleitet. `?demo=0` liefert die
    // Oberfläche ohne Demo – sie zeigt dann ihren fehlenden-Brücke-Fehler.
    if (url.searchParams.has('demo')) {
      const file = path.join(ROOT, 'index.html')
      fs.readFile(file, (err, data) => {
        if (err) send(res, 500, 'text/plain; charset=utf-8', 'index.html fehlt')
        else send(res, 200, TYPES['.html'], data)
      })
      return
    }
    res.writeHead(302, { Location: '/index.html?demo=1', 'Cache-Control': 'no-cache' })
    res.end()
    return
  }

  let pathname
  try {
    pathname = decodeURIComponent(url.pathname)
  } catch {
    send(res, 400, 'text/plain; charset=utf-8', 'Ungültige Adresse')
    return
  }
  if (pathname.includes('\0')) {
    send(res, 400, 'text/plain; charset=utf-8', 'Ungültige Adresse')
    return
  }
  const clean = path.normalize(pathname).replace(/^(\.\.[/\\])+/, '')
  const file = path.join(ROOT, clean)
  if (!file.startsWith(ROOT + path.sep)) {
    send(res, 403, 'text/plain; charset=utf-8', 'Nicht erlaubt')
    return
  }
  try {
    fs.readFile(file, (err, data) => {
      if (err) {
        send(res, 404, 'text/plain; charset=utf-8', 'Nicht gefunden')
        return
      }
      send(res, 200, TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream', data)
    })
  } catch {
    // Z. B. Zeichen, die fs ablehnt: Der Server läuft weiter.
    send(res, 400, 'text/plain; charset=utf-8', 'Ungültige Adresse')
  }
})

server.listen(PORT, '0.0.0.0', () => {
  const { port } = server.address()
  console.log(`Lucavis-Browser-Vorschau: http://localhost:${port}/ (Demo-Modus, ?demo=1)`)
})
