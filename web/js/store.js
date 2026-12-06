// Chats, settings and UI state live in this browser (localStorage). Nothing is sent anywhere except the message itself.
const KEY = "major.v1";
const DEFAULT = { chats: [], settings: { temp: 0.3, max_new: 256 }, model: null, side: true };

let state;
try { state = { ...DEFAULT, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { state = { ...DEFAULT }; }
state.settings = { ...DEFAULT.settings, ...(state.settings || {}) };
if (state.settings.max_new === 120) state.settings.max_new = 256;      // the old default; raised after measuring that replies end on their own
state.chats = Array.isArray(state.chats) ? state.chats : [];

let timer = 0;
export function save() {                       // debounced so streaming never blocks on storage
  clearTimeout(timer);
  timer = setTimeout(() => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* quota: ignore */ } }, 150);
}
export const get = () => state;
export const uid = () => (crypto.randomUUID ? crypto.randomUUID().replace(/-/g, "").slice(0, 16) : Math.random().toString(36).slice(2, 18));

export function newChat(model) {
  const c = { id: uid(), title: "New chat", model, turns: [], updated: Date.now() };
  state.chats.unshift(c);
  save();
  return c;
}
export const byId = (id) => state.chats.find((c) => c.id === id);
export function remove(id) { state.chats = state.chats.filter((c) => c.id !== id); save(); }
export function clearAll() { state.chats = []; save(); }
