/**
 * Fuzzy-Suche der Befehlspalette.
 *
 * Reine Funktionen: Die Oberfläche sammelt nur die Einträge (Tabs, Verlauf,
 * Lesezeichen, Befehle) und lässt sie hier nach Relevanz sortieren.
 */

export function fold(text) {
  return String(text ?? '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
}

/**
 * 0 = kein Treffer. Höher ist besser: exakte Treffer, Wortanfänge und
 * zusammenhängende Zeichen schlagen verstreute Buchstaben.
 */
export function fuzzyScore(text, query) {
  const haystack = fold(text)
  const needle = fold(query).trim()
  if (!needle) return 1
  if (!haystack) return 0
  if (haystack === needle) return 1000
  const direct = haystack.indexOf(needle)
  if (direct >= 0) {
    const wordStart = direct === 0 || /[\s\-_./:?&=#]/.test(haystack[direct - 1])
    return 480 + Math.min(needle.length, 24) * 6 + (wordStart ? 90 : 0) - Math.min(direct, 90) * 2
  }
  // Verstreute Zeichen in Reihenfolge („nvtb“ → „Neuer Tab“).
  let cursor = 0
  let first = -1
  let gaps = 0
  for (const char of needle) {
    const found = haystack.indexOf(char, cursor)
    if (found === -1) return 0
    if (first < 0) first = found
    else gaps += found - cursor
    cursor = found + 1
  }
  return Math.max(1, 240 - gaps * 3 - Math.min(first, 60) * 2)
}

/** Sortiert Einträge nach Relevanz; `kindBoost` gewichtet Befehle/Tabs. */
export function rankEntries(entries, query, { limit = 60, kindBoost = {} } = {}) {
  return (Array.isArray(entries) ? entries : [])
    .map((entry) => {
      const haystack = [entry.label, entry.sub, entry.keywords].filter(Boolean).join(' ')
      const match = fuzzyScore(haystack, query)
      // Eine Gewichtung darf keinen Treffer erfinden: ohne Texttreffer bleibt 0.
      const score = match ? match + (kindBoost[entry.kind] || 0) : 0
      return { ...entry, score }
    })
    .filter((entry) => entry.score > 0)
    .sort((a, b) => {
      if (b.score !== a.score) return b.score - a.score
      return String(a.label || '').localeCompare(String(b.label || ''), 'de')
    })
    .slice(0, limit)
}
