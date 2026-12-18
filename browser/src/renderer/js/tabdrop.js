/**
 * Ziel-Logik beim Ziehen von Tabs.
 *
 * Eine Gruppe verlässt ein Tab nur über ausdrückliche Ziele: den Chip einer
 * Gruppe (Tab-Streifen), die Gruppenzeile (Seitenleiste) – oder das Feld
 * »Aus Gruppe lösen«, das während des Ziehens erscheint. Auf einem anderen Tab
 * losgelassen wird nur umsortiert; die Gruppe bleibt dabei bestehen.
 *
 *   – Gruppen-Chip: in diese Gruppe, hinter ihren letzten Tab
 *   – »Aus Gruppe lösen«: heraus aus der Gruppe
 *   – Tab oder freie Fläche: nur umsortieren, Gruppe bleibt
 *   – ungruppierter Tab: tritt beim Umsortieren nie still bei
 *
 * Reine Funktion, damit der Ablauf ohne Browser prüfbar bleibt.
 */
export function dropPlan(draggedGroupId, target) {
  const own = draggedGroupId || null
  if (!target) return { groupId: own, dock: false, changed: false }
  if (target.kind === 'detach') {
    return { groupId: null, dock: false, changed: own !== null }
  }
  if (target.kind === 'chip') {
    return { groupId: target.groupId, dock: true, changed: own !== target.groupId }
  }
  return { groupId: own, dock: false, changed: false }
}

/**
 * Gruppen bleiben zusammen: Ein Tab, der nicht dazugehört, darf nicht mitten
 * in einen Gruppenblock rutschen. Wäre die Einfügestelle zwischen zwei Tabs
 * derselben Gruppe, wandert sie hinter den letzten Tab dieser Gruppe.
 * `index` zählt in der Liste ohne den gezogenen Tab.
 */
export function clampIndexForGroups(tabs, draggedId, index) {
  const others = tabs.filter((tab) => tab.id !== draggedId)
  const at = Math.max(0, Math.min(index, others.length))
  const before = others[at - 1]
  const after = others[at]
  if (before?.groupId && after?.groupId === before.groupId) {
    let end = at
    while (end < others.length && others[end].groupId === before.groupId) end += 1
    return end
  }
  return at
}
