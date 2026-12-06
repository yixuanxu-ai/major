import { icons } from "./icons.js";
import * as store from "./store.js";
import * as api from "./api.js";
import { format, renderReply, splitReply } from "./format.js";

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const S = store.get();
const ui = { chat: null, busy: false, ctrl: null, models: [], stick: true, intro: true, listAnim: true, health: null };
const mobile = matchMedia("(max-width: 860px)");
let LOGO = "", MARK = "";

const STARTERS = ["Who are you?", "yo whats up", "Write a two-line poem about the sea", "Explain how a magnet works"];
const SPECS = [["43.4M", "parameters"], ["2-bit", "weights"], ["13.2 MB", "model file"], ["256", "context"], ["ESP32-S3", "target chip"]];

/* ───────── small helpers ───────── */
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const current = () => store.byId(ui.chat);
let toastT = 0;
function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("show"), 2200);
}
function raf(fn) { let q = 0; return () => { if (!q) q = requestAnimationFrame(() => { q = 0; fn(); }); }; }
const dayKey = (ts) => {
  const d = new Date(ts), n = new Date(); d.setHours(0, 0, 0, 0); n.setHours(0, 0, 0, 0);
  const diff = Math.round((n - d) / 864e5);
  return diff <= 0 ? "Today" : diff === 1 ? "Yesterday" : diff < 7 ? "Previous 7 days" : "Earlier";
};

/* ───────── scroll ───────── */
const scroller = $("scroller");
const toBottom = raf(() => { if (ui.stick) scroller.scrollTop = scroller.scrollHeight; });
scroller.addEventListener("scroll", () => {
  const away = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;
  ui.stick = away < 90;
  $("jump").hidden = ui.stick || !current()?.turns.length && !ui.busy;
}, { passive: true });
$("jump").addEventListener("click", () => { ui.stick = true; scroller.scrollTo({ top: scroller.scrollHeight, behavior: "smooth" }); });

/* ───────── sidebar ───────── */
function setSide(open) {
  S.side = open; root.dataset.side = open ? "open" : "closed"; store.save();
  $("sideClose").setAttribute("aria-expanded", String(open));
}
function renderChats() {
  const box = $("chats"); box.innerHTML = "";
  box.classList.toggle("still", !ui.listAnim);
  const chats = [...S.chats].sort((a, b) => b.updated - a.updated);
  $("chatCount").textContent = chats.length ? String(chats.length).padStart(2, "0") : "";
  if (!chats.length) { box.append(el("p", "empty-list", "No chats yet. Start one below; it stays in this browser.")); return; }
  let last = "", i = 0;
  for (const c of chats) {
    const g = dayKey(c.updated);
    if (g !== last) { box.append(el("div", "grp", g)); last = g; }
    const row = el("div", "chat" + (c.id === ui.chat ? " on" : ""));
    row.style.setProperty("--i", String(i++));
    row.tabIndex = 0; row.setAttribute("role", "button");
    row.append(el("span", "t")); row.firstChild.textContent = c.title;
    const x = el("button", "x", icons.trash); x.setAttribute("aria-label", "Delete chat"); x.title = "Delete";
    x.addEventListener("click", (e) => { e.stopPropagation(); deleteChat(c.id); });
    row.append(x);
    row.addEventListener("click", () => openChat(c.id));
    row.addEventListener("keydown", (e) => { if (e.key === "Enter") openChat(c.id); });
    box.append(row);
  }
  ui.listAnim = false;
}
function openChat(id) {
  if (ui.busy) return toast("Wait for the reply, or press Stop.");
  ui.chat = id; ui.stick = true;
  const c = current(); if (c && c.model && ui.models.some((m) => m.id === c.model)) setModel(c.model, true);
  renderChats(); renderThread();
  if (mobile.matches) setSide(false);
}
function newChat() {
  if (ui.busy) return toast("Wait for the reply, or press Stop.");
  ui.chat = null; ui.stick = true; renderChats(); renderThread(); $("input").focus();
  if (mobile.matches) setSide(false);
}
function deleteChat(id) {
  if (ui.busy && ui.chat === id) return toast("Stop the reply first.");
  store.remove(id);
  if (ui.chat === id) { ui.chat = null; renderThread(); }
  renderChats();
}

/* ───────── model menu ───────── */
function setModel(id, silent) {
  S.model = id; store.save(); $("modelName").textContent = id;
  const c = current(); if (c) c.model = id;
  for (const o of $("modelMenu").children) o.setAttribute("aria-selected", String(o.dataset.id === id));
  if (!silent && c && c.turns.length) toast(`Switched to ${id}. The conversation carries over.`);
}
function buildModelMenu() {
  const m = $("modelMenu"); m.innerHTML = "";
  for (const mod of ui.models) {
    const o = el("div", "opt");
    o.dataset.id = mod.id; o.setAttribute("role", "option"); o.tabIndex = 0;
    o.innerHTML = `<span class="n"></span><span class="s">${mod.size_mb} MB</span><span class="d"></span><i class="tick"></i>`;
    o.querySelector(".n").textContent = mod.label; o.querySelector(".d").textContent = mod.desc;
    const pick = () => { setModel(mod.id); toggleMenu(false); };
    o.addEventListener("click", pick); o.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    m.append(o);
  }
}
function toggleMenu(open) {
  const m = $("modelMenu"); open = open ?? m.hidden;
  m.hidden = !open; $("modelBtn").setAttribute("aria-expanded", String(open));
}
$("modelBtn").addEventListener("click", (e) => { e.stopPropagation(); toggleMenu(); });
document.addEventListener("click", (e) => { if (!$("modelMenu").hidden && !$("modelMenu").contains(e.target)) toggleMenu(false); });

/* ───────── thread rendering ───────── */
function hero() {
  const h = el("div", "hero" + (ui.intro ? "" : " quick"));
  const logo = el("div", "logo", LOGO); logo.setAttribute("role", "img"); logo.setAttribute("aria-label", "Major 1");
  const tag = el("p", "tag", "A language model with <b>43 million parameters</b> and 2-bit weights, small enough to run on a microcontroller. Ask it something.");
  const specs = el("div", "specs");
  SPECS.forEach(([v, k], i) => { const s = el("div", "spec"); s.style.setProperty("--i", i); s.innerHTML = `<div class="v">${v}</div><div class="k">${k}</div>`; specs.append(s); });
  const st = el("div", "starters", `<h3>Try</h3>`);
  STARTERS.forEach((t, i) => {
    const b = el("button", "start"); b.type = "button"; b.style.setProperty("--i", i);
    b.innerHTML = `<span class="n">${String(i + 1).padStart(2, "0")}</span><span class="tx"></span><span class="ar">${icons.arrow}</span>`;
    b.querySelector(".tx").textContent = t;
    b.addEventListener("click", () => send(t));
    st.append(b);
  });
  h.append(logo, tag, specs, st);
  ui.intro = false;
  return h;
}
function turnEl(role) {
  const t = el("article", "turn " + (role === "user" ? "usr" : "bot") + " rise");
  t.append(el("div", "who", role === "user" ? "&gt;" : MARK));
  const m = el("div", "msg"); t.append(m);
  return { t, m };
}
function userTurn(text) {
  const { t, m } = turnEl("user"); const b = el("div", "u-box"); b.textContent = text; m.append(b); return t;
}
function botTurn(text, meta, isLast) {
  const { t, m } = turnEl("bot");
  const body = el("div", "body"); body.replaceChildren(renderReply(text || "", null));
  const mt = el("div", "meta");
  m.append(body, mt);
  fillMeta(mt, text, meta, isLast, t);
  t.classList.toggle("last", !!isLast);
  return t;
}
function fillMeta(mt, text, meta, isLast, turn) {
  mt.innerHTML = "";
  if (meta?.tokens) {
    const tps = meta.ms ? Math.round(meta.tokens * 1000 / meta.ms) : 0;
    const s = el("span"); s.textContent = [`${meta.tokens} tokens`, tps ? `${tps} tok/s` : "", meta.model].filter(Boolean).join(" · ");
    mt.append(s);
  } else if (meta?.stopped) { const s = el("span"); s.textContent = `stopped · ${meta.model || ""}`; mt.append(s); }
  const acts = el("div", "acts");
  const copy = el("button", "act", icons.copy); copy.title = "Copy"; copy.setAttribute("aria-label", "Copy reply");
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(text); } catch { const ta = el("textarea"); ta.value = text; document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    copy.innerHTML = icons.check; copy.classList.add("done"); setTimeout(() => { copy.innerHTML = icons.copy; copy.classList.remove("done"); }, 1300);
  });
  acts.append(copy);
  if (isLast) {
    const re = el("button", "act", icons.redo); re.title = "Regenerate"; re.setAttribute("aria-label", "Regenerate reply");
    re.addEventListener("click", regenerate); acts.append(re);
  }
  mt.append(acts);
}
function renderThread() {
  const th = $("thread"); th.innerHTML = "";
  const c = current();
  if (!c || !c.turns.length) { th.append(hero()); $("jump").hidden = true; return; }
  c.turns.forEach((t, i) => {
    const u = userTurn(t.u), b = botTurn(t.a, t.meta, i === c.turns.length - 1);
    u.classList.remove("rise"); b.classList.remove("rise");
    th.append(u, b);
  });
  requestAnimationFrame(() => { scroller.scrollTop = scroller.scrollHeight; });
}

/* ───────── sending ───────── */
function setBusy(b) {
  ui.busy = b;
  $("box").classList.toggle("busy", b);
  const s = $("send"); s.classList.toggle("stop", b); s.type = b ? "button" : "submit";
  s.innerHTML = b ? icons.stop : icons.send; s.setAttribute("aria-label", b ? "Stop" : "Send");
  s.disabled = !b && !$("input").value.trim();
}
function stopGeneration() { if (ui.ctrl) ui.ctrl.abort(); }

async function send(raw) {
  if (ui.busy) return;
  const text = (raw ?? $("input").value).trim();
  if (!text || !ui.models.length) return;
  let chat = current();
  if (!chat) { chat = store.newChat(S.model); ui.chat = chat.id; $("thread").innerHTML = ""; }
  else if (!chat.turns.length) $("thread").innerHTML = "";
  chat.model = S.model;
  if (!chat.turns.length) chat.title = text.slice(0, 44);
  $("input").value = ""; autosize();

  const th = $("thread");
  th.querySelectorAll(".turn.last").forEach((n) => n.classList.remove("last"));
  th.querySelectorAll('.act[aria-label="Regenerate reply"]').forEach((b) => b.remove());
  th.append(userTurn(text));
  const bot = turnEl("bot"); const body = el("div", "body"); const meta = el("div", "meta");
  const think = el("div", "think", "<span>thinking</span>");
  body.append(think); bot.m.append(body, meta); th.append(bot.t); bot.t.classList.add("live");
  ui.stick = true; toBottom(); setBusy(true); renderChats();

  const caret = el("span", "caret");
  let acc = "", stats = null, errMsg = "", stopped = false, started = false;
  ui.ctrl = new AbortController();
  const payload = { chat_id: chat.id, model: S.model, temp: S.settings.temp, max_new: S.settings.max_new,
    history: chat.turns.map((t) => [t.u, t.a]), message: text };
  try {
    await api.stream(payload, (ev) => {
      if (ev.queued) think.querySelector("span").textContent = "waiting for another chat";
      else if (ev.start) think.querySelector("span").textContent = ev.restored ? "restoring context" : "thinking";
      else if (ev.t) {
        if (!started) { started = true; think.remove(); body.append(caret); }
        acc += ev.t;
        if (/^\s*Thinking:/.test(acc)) { body.replaceChildren(renderReply(acc, caret)); toBottom(); }
        else { const s = el("span", "ch"); s.textContent = ev.t; body.insertBefore(s, caret); toBottom(); }
      } else if (ev.done) stats = { tokens: ev.tokens, ms: ev.ms };
      else if (ev.error) errMsg = ev.error;
    }, ui.ctrl.signal);
  } catch (e) {
    if (e.name === "AbortError") stopped = true; else errMsg = e.message || "Something went wrong.";
  }
  ui.ctrl = null; think.remove(); caret.remove(); bot.t.classList.remove("live");
  acc = acc.trim();
  if (errMsg && !acc) { body.innerHTML = ""; const m = el("span", "err"); m.textContent = errMsg; body.append(m); }
  else if (!acc) body.textContent = stopped ? "(stopped)" : "(no reply)";
  else body.replaceChildren(renderReply(acc, null));

  if (acc && !errMsg) {
    const m = { ...(stats || { stopped: true }), model: S.model };
    chat.turns.push({ u: text, a: acc, meta: m }); chat.updated = Date.now();
    fillMeta(meta, acc, m, true, bot.t); bot.t.classList.add("last");
    if (stats?.ms) $("speed").textContent = `${Math.round(stats.tokens * 1000 / stats.ms)} tok/s`;
  }
  store.save(); setBusy(false); renderChats(); toBottom(); if (!mobile.matches) $("input").focus();
}
function regenerate() {
  if (ui.busy) return;
  const c = current(); if (!c || !c.turns.length) return;
  const last = c.turns.pop(); renderThread(); send(last.u);
}

/* ───────── composer ───────── */
const input = $("input");
function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 190) + "px"; $("send").disabled = !ui.busy && !input.value.trim(); }
input.addEventListener("input", autosize);
input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); if (!ui.busy) send(); }
  else if (e.key === "Escape") { if (ui.busy) stopGeneration(); else input.blur(); }
});
$("composer").addEventListener("submit", (e) => { e.preventDefault(); send(); });
$("send").addEventListener("click", () => { if (ui.busy) stopGeneration(); });

/* ───────── settings ───────── */
function fill(r) { r.style.setProperty("--p", ((r.value - r.min) / (r.max - r.min) * 100) + "%"); }
function syncSettings() {
  const t = $("temp"), n = $("maxNew");
  t.value = S.settings.temp; n.value = S.settings.max_new;
  $("tempOut").textContent = Number(t.value).toFixed(2); $("maxOut").textContent = n.value + " tok"; fill(t); fill(n);
}
function sheet(open) {
  $("sheet").classList.toggle("open", open); $("sheet").setAttribute("aria-hidden", String(!open));
  $("sheetBack").hidden = !open; if (open) syncSettings();
}
$("openSettings").addEventListener("click", () => sheet(true));
$("sheetClose").addEventListener("click", () => sheet(false));
$("sheetBack").addEventListener("click", () => sheet(false));
$("temp").addEventListener("input", (e) => { S.settings.temp = Number(e.target.value); $("tempOut").textContent = S.settings.temp.toFixed(2); fill(e.target); store.save(); });
$("maxNew").addEventListener("input", (e) => { S.settings.max_new = Number(e.target.value); $("maxOut").textContent = S.settings.max_new + " tok"; fill(e.target); store.save(); });
$("exportChat").addEventListener("click", () => {
  const c = current(); if (!c || !c.turns.length) return toast("Nothing to export yet.");
  const txt = c.turns.map((t) => `YOU: ${t.u}\nMAJOR: ${t.a}`).join("\n\n");
  const a = el("a"); a.href = URL.createObjectURL(new Blob([txt], { type: "text/plain" })); a.download = `major-chat-${new Date().toISOString().slice(0, 10)}.txt`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
});
$("clearAll").addEventListener("click", () => {
  if (!S.chats.length) return toast("No chats to delete.");
  if (!confirm("Delete all chats in this browser?")) return;
  store.clearAll(); ui.chat = null; renderChats(); renderThread(); sheet(false);
});

/* ───────── status, shortcuts, boot ───────── */
async function ping() {
  const s = $("status");
  try {
    const h = await api.health(); ui.health = h;
    s.className = "status mono ok";
    $("about").textContent = `engine ${h.engine} · ${h.threads} threads · ${h.chats} live chat${h.chats === 1 ? "" : "s"}`;
  } catch { s.className = "status mono bad"; s.lastElementChild.textContent = "engine offline"; }
}
document.addEventListener("keydown", (e) => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key.toLowerCase() === "k") { e.preventDefault(); newChat(); }
  else if (mod && e.key.toLowerCase() === "b") { e.preventDefault(); setSide(!S.side); }
  else if (e.key === "/" && document.activeElement === document.body) { e.preventDefault(); input.focus(); }
  else if (e.key === "Escape") { toggleMenu(false); sheet(false); }
});
$("newChat").addEventListener("click", newChat);
$("sideClose").addEventListener("click", () => setSide(false));
$("sideOpen").addEventListener("click", () => setSide(true));
$("scrim").addEventListener("click", () => setSide(false));

(async function boot() {
  $("sideClose").innerHTML = icons.sideClose; $("sideOpen").innerHTML = icons.sideOpen;
  $("openSettings").innerHTML = "<span>Settings</span>" + icons.settings; $("sheetClose").innerHTML = icons.x; $("jump").innerHTML = icons.down;
  $("send").innerHTML = icons.send;
  setSide(mobile.matches ? false : S.side !== false);
  renderChats();                                      // the shell paints immediately; the hero waits for the logo
  try {
    [LOGO, MARK] = await Promise.all([fetch("assets/logo/wordmark.svg").then((r) => r.text()), fetch("assets/logo/mark-parts.svg").then((r) => r.text())]);
    $("brand").innerHTML = LOGO;
  } catch { /* the page still works without the logo */ }
  renderThread();
  try {
    await api.init();
    const m = await api.models(); ui.models = m.models;
    buildModelMenu();
    setModel(ui.models.some((x) => x.id === S.model) ? S.model : m.default, true);
  } catch { toast("Could not reach the model server."); }
  ping(); setInterval(ping, 15000);
  if (!mobile.matches) input.focus();                 // no autofocus on phones (keyboard + scroll jump)
})();
