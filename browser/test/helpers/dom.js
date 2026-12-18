'use strict'

/**
 * Winzige DOM-Attrappe für Tests.
 *
 * Kein jsdom, keine Abhängigkeit: nur das, was die Drag-Verdrahtung und die
 * Vorschau-Karte benutzen – Elemente, Klassen, data-Attribute, Ereignisse mit
 * Blubbern, closest/querySelectorAll mit einfachen Selektoren und Rechtecke.
 * Damit lassen sich die echten Renderer-Module in Node ausführen.
 */

class ClassList {
  constructor(element) {
    this.element = element
  }

  list() {
    return String(this.element.className || '')
      .split(/\s+/)
      .filter(Boolean)
  }

  write(names) {
    this.element.className = names.join(' ')
  }

  add(...names) {
    const set = new Set(this.list())
    for (const name of names) if (name) set.add(name)
    this.write([...set])
  }

  remove(...names) {
    const set = new Set(this.list())
    for (const name of names) set.delete(name)
    this.write([...set])
  }

  contains(name) {
    return this.list().includes(name)
  }

  toggle(name, force) {
    const has = this.contains(name)
    const next = force === undefined ? !has : !!force
    if (next) this.add(name)
    else this.remove(name)
    return next
  }
}

function camelData(name) {
  return String(name)
    .slice(5)
    .replace(/-([a-z])/g, (_match, letter) => letter.toUpperCase())
}

function matchesSimple(element, part) {
  const tag = part.match(/^[a-zA-Z][\w-]*/)
  if (tag && element.tagName !== tag[0].toUpperCase()) return false
  for (const match of part.matchAll(/\.([\w-]+)/g)) {
    if (!element.classList.contains(match[1])) return false
  }
  for (const match of part.matchAll(/\[([\w-]+)(?:="([^"]*)")?\]/g)) {
    const attribute = match[1]
    let value = element.getAttribute(attribute)
    if (value === null && attribute.startsWith('data-')) {
      const key = camelData(attribute)
      if (key in element.dataset) value = String(element.dataset[key])
    }
    if (value === null) return false
    if (match[2] !== undefined && value !== match[2]) return false
  }
  return true
}

function matchesSelector(element, selector) {
  for (const group of String(selector).split(',')) {
    const parts = group.trim().split(/\s+/).filter(Boolean)
    if (!parts.length) continue
    let node = element
    let ok = true
    for (let index = parts.length - 1; index >= 0; index -= 1) {
      if (index === parts.length - 1) {
        if (!matchesSimple(node, parts[index])) {
          ok = false
          break
        }
      } else {
        let parent = node.parentNode
        while (parent && !matchesSimple(parent, parts[index])) parent = parent.parentNode
        if (!parent) {
          ok = false
          break
        }
        node = parent
      }
    }
    if (ok) return true
  }
  return false
}

class DomEvent {
  constructor(type, init = {}) {
    this.type = type
    this.bubbles = init.bubbles !== false
    this.cancelable = init.cancelable !== false
    this.defaultPrevented = false
    this.propagationStopped = false
    this.target = null
    this.currentTarget = null
    this.dataTransfer = init.dataTransfer || null
    this.clientX = Number(init.clientX) || 0
    this.clientY = Number(init.clientY) || 0
    this.relatedTarget = init.relatedTarget || null
    this.key = init.key || ''
  }

  preventDefault() {
    this.defaultPrevented = true
  }

  stopPropagation() {
    this.propagationStopped = true
  }
}

class TextNode {
  constructor(text) {
    this.text = String(text)
    this.parentNode = null
    this.children = []
  }

  get textContent() {
    return this.text
  }
}

class Element {
  constructor(document, tagName) {
    this.ownerDocument = document
    this.tagName = String(tagName || 'div').toUpperCase()
    this.children = []
    this.parentNode = null
    this.className = ''
    this.dataset = {}
    this.attributes = {}
    this.listeners = new Map()
    this.hidden = false
    this.disabled = false
    this.text = ''
    this.rect = { x: 0, y: 0, width: 100, height: 20 }
    this.style = {
      values: {},
      setProperty(name, value) {
        this.values[name] = String(value)
      },
      getPropertyValue(name) {
        return this.values[name] || ''
      },
      get cssText() {
        return ''
      },
      set cssText(_value) {}
    }
    this.classList = new ClassList(this)
  }

  /* --------------------------------------------------------------- Kinder */

  appendChild(child) {
    if (child == null) return child
    if (typeof child === 'string') return this.appendChild(new TextNode(child))
    child.parentNode = this
    this.children.push(child)
    return child
  }

  append(...children) {
    for (const child of children) this.appendChild(child)
  }

  insertBefore(child, before) {
    if (!before) return this.appendChild(child)
    const index = this.children.indexOf(before)
    if (index < 0) return this.appendChild(child)
    if (typeof child === 'string') child = new TextNode(child)
    child.parentNode = this
    this.children.splice(index, 0, child)
    return child
  }

  remove() {
    if (!this.parentNode) return
    const index = this.parentNode.children.indexOf(this)
    if (index >= 0) this.parentNode.children.splice(index, 1)
    this.parentNode = null
  }

  replaceWith(...nodes) {
    const parent = this.parentNode
    if (!parent) return
    const index = parent.children.indexOf(this)
    parent.children.splice(index, 1, ...nodes)
    for (const node of nodes) node.parentNode = parent
    this.parentNode = null
  }

  contains(node) {
    let current = node
    while (current) {
      if (current === this) return true
      current = current.parentNode
    }
    return false
  }

  /* --------------------------------------------------------------- Texte */

  get textContent() {
    const parts = [this.text]
    for (const child of this.children) parts.push(child.textContent || '')
    return parts.join('')
  }

  set textContent(value) {
    this.children = []
    this.text = value == null ? '' : String(value)
  }

  /* ---------------------------------------------------------- Attribute */

  setAttribute(name, value) {
    this.attributes[name] = String(value)
    if (name === 'hidden') this.hidden = true
    if (name === 'class') this.className = String(value)
    if (name === 'disabled') this.disabled = true
    if (name.startsWith('data-')) this.dataset[camelData(name)] = String(value)
  }

  getAttribute(name) {
    if (name in this.attributes) return this.attributes[name]
    if (name.startsWith('data-')) {
      const key = camelData(name)
      if (key in this.dataset) return String(this.dataset[key])
    }
    return null
  }

  removeAttribute(name) {
    delete this.attributes[name]
    if (name === 'hidden') this.hidden = false
  }

  /* ----------------------------------------------------------- Selektoren */

  matches(selector) {
    return matchesSelector(this, selector)
  }

  closest(selector) {
    let node = this
    while (node && node.tagName) {
      if (node.matches(selector)) return node
      node = node.parentNode
    }
    return null
  }

  querySelectorAll(selector) {
    const out = []
    const visit = (node) => {
      for (const child of node.children || []) {
        if (child.tagName && child.matches(selector)) out.push(child)
        if (child.children) visit(child)
      }
    }
    visit(this)
    return out
  }

  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null
  }

  /* ------------------------------------------------------------- Ereignisse */

  addEventListener(type, handler) {
    if (!this.listeners.has(type)) this.listeners.set(type, [])
    this.listeners.get(type).push(handler)
  }

  removeEventListener(type, handler) {
    const list = this.listeners.get(type)
    if (!list) return
    const index = list.indexOf(handler)
    if (index >= 0) list.splice(index, 1)
  }

  dispatchEvent(event) {
    return dispatch(this, event)
  }

  /* ----------------------------------------------------------------- Maße */

  getBoundingClientRect() {
    return { ...this.rect }
  }

  setRect(rect) {
    this.rect = { ...this.rect, ...rect }
    return this
  }

  setPointerCapture() {}
  releasePointerCapture() {}
}

class Document {
  constructor() {
    this.documentElement = new Element(this, 'html')
    this.body = new Element(this, 'body')
    this.documentElement.appendChild(this.body)
    this.listeners = new Map()
  }

  createElement(tagName) {
    return new Element(this, tagName)
  }

  createTextNode(text) {
    return new TextNode(text)
  }

  querySelector(selector) {
    return this.documentElement.querySelector(selector)
  }

  querySelectorAll(selector) {
    return this.documentElement.querySelectorAll(selector)
  }

  addEventListener(type, handler) {
    if (!this.listeners.has(type)) this.listeners.set(type, [])
    this.listeners.get(type).push(handler)
  }

  removeEventListener(type, handler) {
    const list = this.listeners.get(type)
    if (!list) return
    const index = list.indexOf(handler)
    if (index >= 0) list.splice(index, 1)
  }

  dispatchEvent(event) {
    for (const handler of this.listeners.get(event.type) || []) handler(event)
    return event
  }
}

function dispatch(target, event) {
  event.target = target
  const path = []
  let node = target
  while (node) {
    path.push(node)
    node = node.parentNode
  }
  for (const current of path) {
    event.currentTarget = current
    for (const handler of current.listeners?.get(event.type) || []) handler(event)
    if (event.propagationStopped || !event.bubbles) break
  }
  return event
}

/** Dokument plus Fenster-Attrappe für Module, die `window` benutzen. */
function createDocument() {
  const document = new Document()
  const windowListeners = new Map()
  const window = {
    innerWidth: 1280,
    innerHeight: 800,
    listeners: windowListeners,
    addEventListener(type, handler) {
      if (!windowListeners.has(type)) windowListeners.set(type, [])
      windowListeners.get(type).push(handler)
    },
    removeEventListener(type, handler) {
      const list = windowListeners.get(type)
      if (!list) return
      const index = list.indexOf(handler)
      if (index >= 0) list.splice(index, 1)
    }
  }
  return { document, window }
}

function fakeDataTransfer() {
  return {
    effectAllowed: '',
    dropEffect: '',
    data: {},
    dragImage: null,
    setData(type, value) {
      this.data[type] = String(value)
    },
    getData(type) {
      return this.data[type] || ''
    },
    setDragImage(node, x, y) {
      this.dragImage = { node, x, y }
    }
  }
}

module.exports = {
  Document,
  Element,
  TextNode,
  DomEvent,
  createDocument,
  fakeDataTransfer,
  matchesSelector
}
