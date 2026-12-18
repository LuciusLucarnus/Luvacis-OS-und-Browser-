/**
 * Vorschau-Modus nur auf ausdrücklichen Wunsch.
 *
 * Die Oberfläche läuft normalerweise in Electron und bekommt ihre Daten über
 * die Brücke. Ohne Brücke (etwa in einem normalen Browser) wird sie NICHT
 * stillschweigend zur Beispieldaten-Vorschau – dafür muss die Adresse
 * ausdrücklich `?demo=1` tragen. So kann ein kaputter Preload niemals als
 * Demo-Oberfläche durchgehen.
 */
export function demoRequested(search = '') {
  try {
    return new URLSearchParams(search).get('demo') === '1'
  } catch {
    return false
  }
}
