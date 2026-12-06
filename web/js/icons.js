// Inline SVG icons (1.6px strokes, currentColor). Kept tiny and dependency-free.
const s = (d, extra = "") =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="square" stroke-linejoin="miter" ${extra}>${d}</svg>`;
export const icons = {
  sideClose: s('<rect x="3.5" y="4.5" width="17" height="15"/><path d="M9.5 4.5v15"/>'),
  sideOpen: s('<rect x="3.5" y="4.5" width="17" height="15"/><path d="M9.5 4.5v15"/>'),
  settings: s('<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><rect x="14" y="4.5" width="4" height="5"/><rect x="6" y="14.5" width="4" height="5"/>'),
  x: s('<path d="M6 6l12 12M18 6L6 18"/>'),
  trash: s('<path d="M5 7h14M10 7V4.5h4V7M7 7l1 12.5h8L17 7"/>'),
  send: s('<path d="M12 19V5M5.5 11.5L12 5l6.5 6.5"/>', 'stroke-width="2"'),
  stop: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6.5" y="6.5" width="11" height="11"/></svg>',
  copy: s('<rect x="8.5" y="8.5" width="11" height="11"/><path d="M15.5 8.5V4.5h-11v11h4"/>'),
  check: s('<path d="M5 12.5l4.5 4.5L19 7.5"/>', 'stroke-width="2"'),
  redo: s('<path d="M19.5 12a7.5 7.5 0 11-2.4-5.5M19.5 4.5v4.5H15"/>'),
  down: s('<path d="M12 5v14M5.5 12.5L12 19l6.5-6.5"/>', 'stroke-width="2"'),
  arrow: s('<path d="M4 12h15M13 6l6 6-6 6"/>'),
  user: s('<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c.9-3.6 3.9-5.4 7.5-5.4s6.6 1.8 7.5 5.4"/>'),
};
