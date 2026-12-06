// Talks to the chat backend. By default every URL is relative (works under a path prefix, e.g. tailscale serve /major).
// When the site is hosted somewhere else (GitHub Pages) it queries the "current link" from config.json, or ?api=<url>.
let BASE = "";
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
export async function models() {
  const r = await fetch(BASE + "api/models", { cache: "no-store" });
  if (!r.ok) throw new Error("models " + r.status);
  return r.json();
}
export async function health() {
  const r = await fetch(BASE + "api/health", { cache: "no-store" });
  if (!r.ok) throw new Error("health " + r.status);
  return r.json();
}

// Stream one reply. `on` receives {queued} | {start} | {t} | {done,tokens,ms} | {error}. Abort with `signal`.
export async function stream(body, on, signal) {
  const r = await fetch(BASE + "api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal });
  if (!r.ok) throw new Error(r.status === 429 ? "The model is busy, try again in a moment." : "Request failed (" + r.status + ")");
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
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
