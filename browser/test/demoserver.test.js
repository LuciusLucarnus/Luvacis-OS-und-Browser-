'use strict'

/**
 * Vorschau-Server: Umleitung nur ohne ausdrücklichen Demo-Parameter, Dateien
 * werden ausgeliefert und kaputte Adressen beenden den Prozess nicht.
 */

const test = require('node:test')
const assert = require('node:assert/strict')
const { spawn } = require('node:child_process')
const http = require('node:http')
const path = require('node:path')

const ROOT = path.join(__dirname, '..')
let child
let port

function request(pathname) {
  return new Promise((resolve, reject) => {
    const req = http.get({ host: '127.0.0.1', port, path: pathname }, (res) => {
      let body = ''
      res.on('data', (chunk) => {
        body += chunk
      })
      res.on('end', () => {
        resolve({ status: res.statusCode, location: res.headers.location, type: res.headers['content-type'] || '', body })
      })
    })
    req.on('error', reject)
  })
}

test.before(async () => {
  child = spawn(process.execPath, ['scripts/demo-server.js'], {
    cwd: ROOT,
    env: { ...process.env, PORT: '0' },
    stdio: ['ignore', 'pipe', 'pipe']
  })
  port = await new Promise((resolve, reject) => {
    let out = ''
    const timer = setTimeout(() => reject(new Error('Vorschau-Server startet nicht')), 5000)
    child.stdout.on('data', (chunk) => {
      out += chunk
      const match = out.match(/localhost:(\d+)/)
      if (match) {
        clearTimeout(timer)
        resolve(Number(match[1]))
      }
    })
    child.on('exit', (code) => {
      clearTimeout(timer)
      reject(new Error(`Vorschau-Server beendet: ${code}`))
    })
  })
})

test.after(() => {
  if (child) child.kill()
})

test('Wurzel leitet auf den ausdrücklichen Demo-Modus', async () => {
  const res = await request('/')
  assert.equal(res.status, 302)
  assert.equal(res.location, '/index.html?demo=1')
})

test('Demo-Seite und Dateien werden ausgeliefert', async () => {
  const page = await request('/index.html?demo=1')
  assert.equal(page.status, 200)
  assert.match(page.type, /text\/html/)
  const css = await request('/css/app.css')
  assert.equal(css.status, 200)
  assert.match(css.type, /text\/css/)
})

test('ohne Flag wird die Oberfläche ohne erzwungenen Demo-Modus geliefert', async () => {
  const res = await request('/index.html?demo=0')
  assert.equal(res.status, 200)
  assert.match(res.type, /text\/html/)
  assert.doesNotMatch(res.body, /demo%3D1|demo=1/)
})

test('kaputte Adressen beenden den Server nicht', async () => {
  assert.equal((await request('/%E0%A4%A')).status, 400)
  assert.equal((await request('/%00')).status, 400)
  assert.equal((await request('/..%2f..%2fpackage.json')).status, 404)
  assert.equal(child.exitCode, null)
})
