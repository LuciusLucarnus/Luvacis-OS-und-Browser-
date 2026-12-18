/**
 * Ein Controller für beide Drag-Lebenszyklen.
 *
 * Tab-Streifen und Seitenleiste ziehen Tabs mit denselben Schritten: Start,
 * Ziel markieren, auf Gruppe oder Tab ablegen, »Aus Gruppe lösen«, aufräumen.
 * Unterschiedlich sind nur Auswahl, Ziele und was das Ablegen bedeutet – das
 * steckt in den Optionen. So kann keine der beiden Flächen eine Regel
 * vergessen, die die andere schon hat.
 *
 * Reines DOM, kein Electron: dadurch mit einer kleinen DOM-Attrappe testbar.
 */

import { dropPlan } from './tabdrop.js?v=1.15.0'

const MARK_CLASSES = ['drop-before', 'drop-after', 'drop-into']
const GHOST_CLASS = 'drag-ghost'

function removeClasses(root, classes) {
  const selector = classes.map((name) => `.${name}`).join(',')
  for (const node of root.querySelectorAll(selector)) {
    for (const name of classes) node.classList.remove(name)
  }
}

/**
 * @param {object} options
 * @param {Element} options.root Fläche, an der gezogen wird
 * @param {string} options.itemSelector ziehbare Zeile (Tab)
 * @param {Element|null} [options.detachZone] Feld »Aus Gruppe lösen«
 * @param {() => object[]} [options.items] aktueller Stand (Tabs)
 * @param {(node: Element) => number} [options.itemId]
 * @param {(id: number) => object|null} [options.itemFor]
 * @param {(event: Event) => Element|null} [options.groupTargetOf] Gruppen-Chip/-Zeile
 * @param {(context: object) => boolean} [options.markItemTarget] Einfügemarke setzen
 * @param {(context: object) => object|null} [options.resolveItemDrop] Ziel für Umsortieren
 * @param {(context: object) => void} [options.dropItem]
 * @param {(context: object) => void} [options.dropGroup]
 * @param {(context: object) => void} [options.dropDetach]
 * @param {(node: Element, event: Event) => boolean} [options.ignoreStart]
 * @param {(item: object|null) => boolean} [options.wantsDetach]
 * @param {(item: object|null) => string} [options.ghostLabel]
 * @param {() => void} [options.onStart]
 * @param {() => void} [options.onFinish]
 * @param {Document} [options.doc]
 */
export function createDragController(options = {}) {
  const {
    root,
    itemSelector,
    detachZone = null,
    doc = (root && root.ownerDocument) || globalThis.document,
    items = () => [],
    itemId = (node) => Number(node && node.dataset ? node.dataset.id ?? node.dataset.tab : NaN),
    itemFor = (id) => items().find((entry) => entry.id === id) || null,
    groupTargetOf = () => null,
    markItemTarget = () => false,
    resolveItemDrop = () => null,
    dropItem = () => {},
    dropGroup = () => {},
    dropDetach = () => {},
    ignoreStart = () => false,
    wantsDetach = (item) => !!(item && item.groupId),
    ghostLabel = (item) => (item && item.title) || 'Tab',
    onStart = () => {},
    onFinish = () => {}
  } = options

  if (!root || !itemSelector) throw new Error('Drag-Controller braucht root und itemSelector.')

  let dragId = null

  function clearMarks() {
    removeClasses(root, MARK_CLASSES)
    if (detachZone) {
      detachZone.classList.remove('drop-into', 'is-over')
    }
  }

  function showDetach(show) {
    if (!detachZone) return
    detachZone.hidden = !show
    if (!show) detachZone.classList.remove('is-over', 'drop-into')
  }

  function ghostNode(label) {
    const ghost = doc.createElement('div')
    ghost.className = GHOST_CLASS
    ghost.textContent = String(label || 'Tab')
    if (doc.body) doc.body.appendChild(ghost)
    return ghost
  }

  function clearGhost() {
    if (!doc.querySelectorAll) return
    for (const node of doc.querySelectorAll(`.${GHOST_CLASS}`)) node.remove()
  }

  function groupNodeOf(event) {
    const node = groupTargetOf(event)
    return node && node.classList ? node : null
  }

  function mark(event) {
    if (!dragId) return false
    clearMarks()
    const groupNode = groupNodeOf(event)
    if (groupNode) {
      groupNode.classList.add('drop-into')
      return true
    }
    return markItemTarget({ event, dragId, item: itemFor(dragId), controller: api }) === true
  }

  function start(event) {
    const node = event.target && event.target.closest ? event.target.closest(itemSelector) : null
    if (!node) return
    if (ignoreStart(node, event) || node.classList.contains('pinned')) {
      event.preventDefault()
      return
    }
    const id = itemId(node)
    if (!Number.isFinite(id)) {
      event.preventDefault()
      return
    }
    dragId = id
    node.classList.add('dragging')
    root.classList.add('is-dragging')
    const item = itemFor(id)
    const transfer = event.dataTransfer
    if (transfer) {
      transfer.effectAllowed = 'move'
      if (typeof transfer.setData === 'function') transfer.setData('text/plain', String(id))
      if (typeof transfer.setDragImage === 'function') {
        // Kleines eigenes Bild: das native ist so breit wie der Tab und deckt
        // den Gruppen-Chip samt Leuchtrahmen zu.
        const ghost = ghostNode(ghostLabel(item))
        transfer.setDragImage(ghost, 48, 13)
      }
    }
    showDetach(wantsDetach(item))
    onStart({ id, item })
  }

  function finish() {
    dragId = null
    clearMarks()
    clearGhost()
    showDetach(false)
    root.classList.remove('is-dragging')
    for (const node of root.querySelectorAll('.dragging')) node.classList.remove('dragging')
    onFinish()
  }

  function handleEnter(event) {
    if (!dragId) return
    mark(event)
  }

  function handleOver(event) {
    if (!dragId) return
    if (!mark(event)) return
    event.preventDefault()
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  }

  function handleDrop(event) {
    if (!dragId) return
    const draggedId = dragId
    const item = itemFor(draggedId)
    const groupNode = groupNodeOf(event)
    if (groupNode) {
      event.preventDefault()
      const groupId = Number(groupNode.dataset ? groupNode.dataset.group : NaN)
      finish()
      if (!Number.isFinite(groupId)) return
      const plan = dropPlan(item ? item.groupId || null : null, { kind: 'chip', groupId })
      if (!plan.changed) return
      dropGroup({ id: draggedId, groupId, item })
      return
    }
    const target = resolveItemDrop({ event, dragId: draggedId, item, controller: api })
    if (!target) return
    event.preventDefault()
    finish()
    dropItem({ id: draggedId, item, event, ...target })
  }

  function handleLeave(event) {
    if (!dragId) return
    if (event.relatedTarget && root.contains && root.contains(event.relatedTarget)) return
    const rect = root.getBoundingClientRect ? root.getBoundingClientRect() : null
    if (rect && typeof event.clientX === 'number') {
      const inside =
        event.clientX >= rect.left && event.clientX <= rect.right && event.clientY >= rect.top && event.clientY <= rect.bottom
      if (inside) return
    }
    clearMarks()
  }

  root.addEventListener('dragstart', start)
  root.addEventListener('dragend', finish)
  root.addEventListener('dragenter', handleEnter)
  root.addEventListener('dragover', handleOver)
  root.addEventListener('drop', handleDrop)
  root.addEventListener('dragleave', handleLeave)

  if (detachZone) {
    detachZone.addEventListener('dragenter', (event) => {
      if (!dragId) return
      event.preventDefault()
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
      clearMarks()
      detachZone.classList.add('is-over')
    })
    detachZone.addEventListener('dragover', (event) => {
      if (!dragId) return
      event.preventDefault()
      if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
      detachZone.classList.add('is-over')
    })
    detachZone.addEventListener('dragleave', () => detachZone.classList.remove('is-over'))
    detachZone.addEventListener('drop', (event) => {
      if (!dragId) return
      event.preventDefault()
      const draggedId = dragId
      const item = itemFor(draggedId)
      finish()
      const plan = dropPlan(item ? item.groupId || null : null, { kind: 'detach' })
      if (!plan.changed) return
      dropDetach({ id: draggedId, item, groupId: plan.groupId })
    })
  }

  const api = {
    isDragging: () => dragId !== null,
    draggingId: () => dragId,
    clearMarks,
    finish
  }

  return api
}
