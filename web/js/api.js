// Talks to the chat backend. By default every URL is relative (works under a path prefix, e.g. tailscale serve /major).
// When the site is hosted somewhere else (GitHub Pages) it queries the "current link" from config.json, or ?api=<url>.
let BASE = "";
const TOKEN_KEY = "major.token", USER_KEY = "major.user";
export async function init() {
  const q = new URLSearchParams(location.search).get("api");
  let base = q || "";
  if (!base) { try { base = (await (await fetch("config.json", { cache: "no-store" })).json()).api_base || ""; } catch { base = ""; } }
  const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  try { if (base && !q && (local || new URL(base).hostname === location.hostname)) base = ""; } catch { base = ""; }
  BASE = base ? base.replace(/\/+$/, "") + "/" : "";
  return BASE;
}
export const backend = () => BASE || location.origin + location.pathname.replace(/chat\/?$/, "");

// fetch, with a readable message when the server can't be reached. Browsers block this site from a backend on the visitor's own private network (a device on the same Tailscale), and only say "NetworkError".
const direct = () => (BASE ? " Try again, or open it directly: " + BASE + "chat/" : " Check your connection and try again.");
async function reach(url, opt) {
  try { return await fetch(url, opt); } catch (e) { if (e.name === "AbortError") throw e; throw new Error("Can't reach Major." + direct()); }
}

/* ───── account session (a bearer token kept in this browser) ───── */
export const token = () => localStorage.getItem(TOKEN_KEY) || "";
export const user = () => localStorage.getItem(USER_KEY) || "";
function setSession(t, u) { if (t) { localStorage.setItem(TOKEN_KEY, t); localStorage.setItem(USER_KEY, u); } else { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); } }
async function call(method, path, body) {
  const h = { "Content-Type": "application/json" };
  if (token()) h.Authorization = "Bearer " + token();
  const r = await reach(BASE + path, { method, headers: h, body: body === undefined ? undefined : JSON.stringify(body), cache: "no-store" });
  let data = {}; try { data = await r.json(); } catch { /* empty body */ }
  if (!r.ok) { const e = new Error(data.detail || ("Request failed (" + r.status + ")")); e.status = r.status; throw e; }
  return data;
}
export async function signup(username, password) { const r = await call("POST", "api/auth/signup", { username, password }); setSession(r.token, r.user); return r.user; }
export async function login(username, password) { const r = await call("POST", "api/auth/login", { username, password }); setSession(r.token, r.user); return r.user; }
export async function logout() { try { await call("POST", "api/auth/logout"); } catch { /* already gone */ } setSession("", ""); }
export const setAvatar = (avatar) => call("PUT", "api/me", { avatar });
export const context = (model, history) => call("POST", "api/context", { model, history });
export async function me() { try { return await call("GET", "api/me"); } catch (e) { if (e.status === 401) setSession("", ""); throw e; } }
export const listChats = async () => (await call("GET", "api/chats")).chats;
export const putChat = (doc) => call("PUT", "api/chats/" + doc.id, doc);
export const deleteChat = (id) => call("DELETE", "api/chats/" + id);
export const deleteAllChats = () => call("DELETE", "api/chats");

export async function models() {
  const h = {};
  if (token()) h.Authorization = "Bearer " + token();                    // restricted models are listed only for the accounts allowed to use them
  const r = await reach(BASE + "api/models", { headers: h, cache: "no-store" });
  if (!r.ok) throw new Error("models " + r.status);
  return r.json();
}
export async function health() {
  const r = await reach(BASE + "api/health", { cache: "no-store" });
  if (!r.ok) throw new Error("health " + r.status);
  return r.json();
}

// Stream one reply. `on` receives {queued} | {start} | {t} | {done,tokens,ms} | {error}. Abort with `signal`.
export async function stream(body, on, signal) {
  const h = { "Content-Type": "application/json" };
  if (token()) h.Authorization = "Bearer " + token();
  const r = await reach(BASE + "api/chat", { method: "POST", headers: h, body: JSON.stringify(body), signal });
  if (!r.ok) throw new Error(r.status === 429 ? "The model is busy, try again in a moment." : "Request failed (" + r.status + ")");
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    let value, done;
    try { ({ value, done } = await reader.read()); } catch (e) { if (e.name === "AbortError") throw e; throw new Error("The connection dropped. Try again."); }
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (line) { try { on(JSON.parse(line)); } catch { /* ignore a malformed line */ } }
    }
  }
}
