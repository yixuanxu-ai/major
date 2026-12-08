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
  up: s('<path d="M8 10.5v9H4.5v-9zM8 10.5l3.6-6.3c1.5 0 2.4 1.1 2.1 2.5l-.6 3.3h5.1c1.2 0 2 1 1.8 2.1l-1.1 5.8c-.2 1-1 1.6-2 1.6H8"/>'),
  downThumb: s('<path transform="rotate(180 12 12)" d="M8 10.5v9H4.5v-9zM8 10.5l3.6-6.3c1.5 0 2.4 1.1 2.1 2.5l-.6 3.3h5.1c1.2 0 2 1 1.8 2.1l-1.1 5.8c-.2 1-1 1.6-2 1.6H8"/>'),
  edit: s('<path d="M4.5 19.5l.9-4L15.7 5.2l3.1 3.1L8.5 18.6zM13.6 7.3l3.1 3.1"/>'),
  compose: s('<path d="M19 12.5V19H5V5h6.5M18.2 3.9l1.9 1.9-7.9 7.9-2.6.7.7-2.6z"/>'),
  search: s('<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/>'),
  grid: s('<rect x="4.5" y="4.5" width="5.5" height="5.5"/><rect x="14" y="4.5" width="5.5" height="5.5"/><rect x="4.5" y="14" width="5.5" height="5.5"/><rect x="14" y="14" width="5.5" height="5.5"/>'),
  clock: s('<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/>'),
  cap: s('<path d="M2.8 9.5L12 5l9.2 4.5L12 14zM6.5 11.5v4.4c1.6 1.4 3.4 2 5.5 2s3.9-.6 5.5-2v-4.4M21.2 9.7v4.8"/>'),
  gear: s('<circle cx="12" cy="12" r="2.9"/><circle cx="12" cy="12" r="6.6"/><path d="M12 5.4V3.2M12 20.8v-2.2M18.6 12h2.2M3.2 12h2.2M16.7 7.3l1.5-1.5M5.8 18.2l1.5-1.5M16.7 16.7l1.5 1.5M5.8 5.8l1.5 1.5"/>'),
  user: s('<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c.9-3.6 3.9-5.4 7.5-5.4s6.6 1.8 7.5 5.4"/>'),
};
