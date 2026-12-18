/**
 * Icons als SVG-Strings – keine Icon-Bibliothek, keine Netzverbindung.
 * Alle Icons sind auf 24×24 gezeichnet und mit "currentColor" eingefärbt.
 */

const wrap = (path, { size = 18, strokeWidth = 1.7 } = {}) =>
  `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`

export const icons = {
  back: (o) => wrap('<path d="M15 18l-6-6 6-6"/>', o),
  forward: (o) => wrap('<path d="M9 18l6-6-6-6"/>', o),
  reload: (o) => wrap('<path d="M20 12a8 8 0 1 1-2.3-5.6"/><path d="M20 4v5h-5"/>', o),
  stop: (o) => wrap('<path d="M6 6l12 12M18 6L6 18"/>', o),
  plus: (o) => wrap('<path d="M12 5v14M5 12h14"/>', o),
  close: (o) => wrap('<path d="M6 6l12 12M18 6L6 18"/>', o),
  chevronDown: (o) => wrap('<path d="M6 9l6 6 6-6"/>', o),
  chevronRight: (o) => wrap('<path d="M9 6l6 6-6 6"/>', o),
  shield: (o) => wrap('<path d="M12 3l7 3v6c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6l7-3z"/>', o),
  shieldCheck: (o) => wrap('<path d="M12 3l7 3v6c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6l7-3z"/><path d="M9 12l2 2 4-4"/>', o),
  shieldOff: (o) => wrap('<path d="M12 3l7 3v6c0 4.2-2.9 7.6-7 9-4.1-1.4-7-4.8-7-9V6l7-3z"/><path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>', o),
  star: (o) => wrap('<path d="M12 3.6l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.8-5.2 2.8 1-5.8L3.5 9.8l5.9-.9z"/>', o),
  starFilled: (o) =>
    `<svg viewBox="0 0 24 24" width="${o?.size || 18}" height="${o?.size || 18}" fill="currentColor" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.8-5.2 2.8 1-5.8L3.5 9.8l5.9-.9z"/></svg>`,
  reader: (o) => wrap('<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H19v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M7 7h8M7 10.5h8M7 14h5"/>', o),
  download: (o) => wrap('<path d="M12 3v12"/><path d="M7 11l5 5 5-5"/><path d="M4 20h16"/>', o),
  note: (o) => wrap('<path d="M6 3h9l4 4v14H6z"/><path d="M9 9h6M9 13h6M9 17h4"/>', o),
  menu: (o) => wrap('<path d="M4 7h16M4 12h16M4 17h16"/>', o),
  panel: (o) => wrap('<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M9 4v16"/>', o),
  panelRight: (o) => wrap('<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M15 4v16"/>', o),
  tabs: (o) => wrap('<path d="M4 8h6l2-3h8v11H4z"/><path d="M4 8v9"/>', o),
  bookmarks: (o) => wrap('<path d="M7 4h10a1 1 0 0 1 1 1v15l-6-4-6 4V5a1 1 0 0 1 1-1z"/>', o),
  history: (o) => wrap('<path d="M4 12a8 8 0 1 0 3-6.2"/><path d="M4 4v4h4"/><path d="M12 8v4l3 2"/>', o),
  clipboard: (o) => wrap('<rect x="5" y="5" width="14" height="16" rx="2.5"/><path d="M9 5V3.5h6V5"/><path d="M9 10h6M9 13.5h6M9 17h4"/>', o),
  notes: (o) => wrap('<path d="M5 4h11l3 3v13H5z"/><path d="M8 9h8M8 12.5h8M8 16h5"/>', o),
  lock: (o) => wrap('<rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8.5 10V7.5a3.5 3.5 0 1 1 7 0V10"/>', o),
  globe: (o) => wrap('<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.4 2.3 3.6 5.3 3.6 8.5S14.4 18.2 12 20.5C9.6 18.2 8.4 15.2 8.4 12S9.6 5.8 12 3.5z"/>', o),
  search: (o) => wrap('<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>', o),
  split: (o) => wrap('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M12 5v14"/>', o),
  trash: (o) => wrap('<path d="M4 7h16"/><path d="M9 7V5h6v2"/><path d="M6.5 7l1 13h9l1-13"/>', o),
  edit: (o) => wrap('<path d="M4 20h4L19 9a2.8 2.8 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>', o),
  copy: (o) => wrap('<rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V5.5A2.5 2.5 0 0 1 7.5 3H16"/>', o),
  folder: (o) => wrap('<path d="M3.5 7.5A2 2 0 0 1 5.5 5.5h4l2 2.5h7a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>', o),
  external: (o) => wrap('<path d="M14 4h6v6"/><path d="M20 4l-8.5 8.5"/><path d="M18 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4"/>', o),
  check: (o) => wrap('<path d="M4.5 12.5l5 5 10-11"/>', o),
  settings: (o) =>
    wrap(
      '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.9.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.9V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
      o
    ),
  palette: (o) => wrap('<rect x="3" y="4" width="18" height="7" rx="2"/><path d="M4 15h11M4 19h7"/>', o),
  private: (o) => wrap('<path d="M5 10.5C5 8 7 6 9.5 6h5C17 6 19 8 19 10.5"/><path d="M3.5 10.5h17"/><circle cx="8" cy="15" r="2"/><circle cx="16" cy="15" r="2"/><path d="M10 15h4"/>', o),
  warning: (o) => wrap('<path d="M12 4l9 16H3z"/><path d="M12 9v5"/><circle cx="12" cy="17.2" r=".9" fill="currentColor" stroke="none"/>', o),
  panic: (o) => wrap('<path d="M8.2 3.5h7.6L20.5 8.2v7.6L15.8 20.5H8.2L3.5 15.8V8.2z"/><path d="M9.5 9.5l5 5M14.5 9.5l-5 5"/>', o),
  info: (o) => wrap('<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="8" r=".9" fill="currentColor" stroke="none"/>', o),
  headphones: (o) => wrap('<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="13" width="4.5" height="7" rx="2"/><rect x="16.5" y="13" width="4.5" height="7" rx="2"/>', o),
  pin: (o) => wrap('<path d="M9 4h6l-1 6 3 3H7l3-3z"/><path d="M12 13v7"/>', o),
  zoom: (o) => wrap('<circle cx="11" cy="11" r="6"/><path d="M16 16l4.5 4.5"/><path d="M8.5 11h5M11 8.5v5"/>', o),
  camera: (o) => wrap('<rect x="3" y="7" width="18" height="13" rx="3"/><circle cx="12" cy="13.5" r="3.5"/><path d="M8.5 7l1.2-2h4.6L15.5 7"/>', o),
  extensions: (o) => wrap('<path d="M9 4h2.5a2.5 2.5 0 0 1 0 5H9v3.5A2.5 2.5 0 0 1 6.5 15H5v5h6v-1.5a2.5 2.5 0 0 1 5 0V20h3v-6h-1.5a2.5 2.5 0 0 1 0-5H19V4h-4v2.5A2.5 2.5 0 0 1 12.5 9"/>', o),
  clock: (o) => wrap('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>', o),
  moon: (o) => wrap('<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>', o),
  workspace: (o) => wrap('<rect x="3" y="5" width="18" height="15" rx="2.5"/><path d="M3 9h18M8 5V3.5M16 5V3.5"/>', o),
  sparkles: (o) => wrap('<path d="M12 3l1.8 4.8L19 9.5l-5.2 1.7L12 16l-1.8-4.8L5 9.5l5.2-1.7z"/><path d="M18 15l.9 2.3 2.1.7-2.1.8-.9 2.2-.9-2.2-2.1-.8 2.1-.7z"/>', o)
}

/** Icons für die Seitenleiste. */
export const panelIcons = {
  tabs: icons.tabs,
  bookmarks: icons.bookmarks,
  history: icons.history,
  downloads: icons.download,
  notes: icons.notes,
  clipboard: icons.clipboard,
  shield: icons.shield,
  eve: icons.sparkles,
  panel: icons.panelRight
}

export const panelLabels = {
  tabs: 'Tabs',
  bookmarks: 'Lesezeichen',
  history: 'Verlauf',
  downloads: 'Downloads',
  notes: 'Notizen',
  clipboard: 'Kopierverlauf',
  shield: 'Schutz',
  eve: 'EVE',
  panel: 'Web-Panel'
}
