import { icons } from "./icons.js";
import * as store from "./store.js";
import * as api from "./api.js";
import { format, renderReply, splitReply } from "./format.js";

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const S = store.get();
const ui = { chat: null, busy: false, ctrl: null, models: [], locked: [], stick: true, intro: true, listAnim: true, health: null, user: "", syncing: false };
const mobile = matchMedia("(max-width: 860px)");
let LOGO = "", MARK = "";

const STARTERS = ["Hi! What is your name?", "Tell me a short story about a cat", "Can you suggest something to do on a rainy day?", "Let us chat about food"];
let MODEL = "major-1";                                   // the selected model id; the server lists what exists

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
  if (!chats.length) { box.append(el("p", "empty-list", ui.user ? "No chats yet. Your chats are saved to your account." : "No chats yet. Sign in to keep your chats.")); return; }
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
  renderChats(); renderThread();
  if (mobile.matches) setSide(false);
}
function newChat() {
  if (ui.busy) return toast("Wait for the reply, or press Stop.");
  ui.chat = null; ui.stick = true; renderChats(); renderThread(); $("input").focus();
  if (mobile.matches) setSide(false);
}
/* in-page confirmation popup; resolves true only on the red button. Cancel is focused first so Enter never deletes by accident. */
function ask(title, text, yes = "Delete") {
  return new Promise((res) => {
    const box = $("cf"), back = $("cfBack"), ok = $("cfYes"), no = $("cfNo"), prev = document.activeElement;
    $("cfTitle").textContent = title; $("cfText").textContent = text; ok.textContent = yes;
    box.hidden = back.hidden = false; no.focus();
    const done = (v) => {
      box.hidden = back.hidden = true; ok.onclick = no.onclick = back.onclick = null; document.removeEventListener("keydown", key, true);
      if (prev && prev.focus) prev.focus(); res(v);
    };
    const key = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(false); }
      else if (e.key === "Tab") { e.preventDefault(); (document.activeElement === no ? ok : no).focus(); }
    };
    document.addEventListener("keydown", key, true);
    ok.onclick = () => done(true); no.onclick = back.onclick = () => done(false);
  });
}
async function deleteChat(id) {
  if (ui.busy && ui.chat === id) return toast("Stop the reply first.");
  const c = store.byId(id);
  if (!(await ask("Delete this chat?", `"${(c && c.title) || "New chat"}" will be deleted${ui.user ? " from your account too" : ""}. This can't be undone.`))) return;
  store.remove(id); if (ui.user) api.deleteChat(id).catch(() => {});
  if (ui.chat === id) { ui.chat = null; renderThread(); }
  renderChats();
}

/* ───────── model menu (one model today: major-1) ───────── */
function setModel(id) {
  const m = ui.models.find((x) => x.id === id) || ui.models[0]; if (!m) return;
  MODEL = m.id; S.model = m.id; store.save();
  $("modelName").textContent = m.label || m.id;
  for (const o of $("modelMenu").children) o.setAttribute("aria-selected", String(o.dataset.id === MODEL));
}
function buildModelMenu() {
  const m = $("modelMenu"); m.innerHTML = "";
  for (const mod of ui.models) {
    const o = el("div", "opt");
    o.dataset.id = mod.id; o.setAttribute("role", "option"); o.tabIndex = 0;
    o.innerHTML = `<span class="n"></span><span class="d"></span><i class="tick"></i>`;
    o.querySelector(".n").textContent = mod.label || mod.id; o.querySelector(".d").textContent = mod.desc;
    const pick = () => { toggleMenu(false); if (mod.id !== MODEL) { setModel(mod.id); toast(`Model: ${mod.label || mod.id}`); } };
    o.addEventListener("click", pick); o.addEventListener("keydown", (e) => { if (e.key === "Enter") pick(); });
    m.append(o);
  }
  for (const mod of ui.locked) {                                        // needs an account: greyed out, and a click opens sign-in
    const o = el("div", "opt locked");
    o.setAttribute("role", "option"); o.setAttribute("aria-selected", "false"); o.tabIndex = 0;
    o.innerHTML = `<span class="n"></span><span class="s">Sign in to use</span><span class="d"></span>`;
    o.querySelector(".n").textContent = mod.label || mod.id; o.querySelector(".d").textContent = mod.desc;
    const ask = () => { toggleMenu(false); authShow(true, "in"); $("authSub").textContent = `Sign in or create an account to use ${mod.label || mod.id}.`; };
    o.addEventListener("click", ask); o.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ask(); } });
    m.append(o);
  }
  setModel(ui.models.some((x) => x.id === S.model) ? S.model : (ui.models[0] && ui.models[0].id));
}
/* "Introducing Major 1 Think": shown once to signed-in accounts (the server lists the model only for them) */
const PROMO_KEY = "major_promo_think1";
const seenPromo = () => { try { return !!localStorage.getItem(PROMO_KEY); } catch { return false; } };
function hidePromo() { $("promo").hidden = true; $("promoBack").hidden = true; try { localStorage.setItem(PROMO_KEY, "1"); } catch {} }
const hasThink = () => ui.models.some((x) => x.id === "major-1-think");
function showPromo() { $("promo").hidden = false; $("promoBack").hidden = false; }
function maybePromo() {
  $("newsField").hidden = !hasThink();                                  // Settings > Show popup
  if (!hasThink() || seenPromo() || !$("promo").hidden) return;
  setTimeout(() => { if (!seenPromo()) showPromo(); }, 600);
}
$("showPromo").addEventListener("click", () => { sheet(false); setTimeout(showPromo, 150); });
$("promoX").addEventListener("click", hidePromo);
$("promoBack").addEventListener("click", (e) => { if (!$("promo").hidden) hidePromo(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("promo").hidden) hidePromo(); });
$("promoGo").addEventListener("click", () => { setModel("major-1-think"); toast("Model: Major 1 Think"); hidePromo(); });

function toggleMenu(open) {
  const m = $("modelMenu"); open = open ?? m.hidden;
  m.hidden = !open; $("modelBtn").setAttribute("aria-expanded", String(open));
}
$("modelBtn").addEventListener("click", (e) => { e.stopPropagation(); toggleMenu(); });
document.addEventListener("click", (e) => { if (!$("modelMenu").hidden && !$("modelMenu").contains(e.target)) toggleMenu(false); });

/* ───────── thread rendering ───────── */
function hero() {
  const h = el("div", "hero simple" + (ui.intro ? "" : " quick"));
  const mark = el("div", "logo-mark", MARK); mark.setAttribute("role", "img"); mark.setAttribute("aria-label", "Major");
  const title = el("h2", "greet", "How can I help?");
  const st = el("div", "chips");
  STARTERS.forEach((t, i) => {
    const b = el("button", "chip"); b.type = "button"; b.style.setProperty("--i", i); b.textContent = t;
    b.addEventListener("click", () => send(t));
    st.append(b);
  });
  h.append(mark, title, st);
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
  const body = el("div", "body"); body.replaceChildren(renderReply(text || "", null, (body._st = { secs: meta && meta.think })));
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
    const s = el("span"); s.textContent = [`${meta.tokens} tokens`, tps ? `${tps} tok/s` : ""].filter(Boolean).join(" · ");
    mt.append(s);
  } else if (meta?.stopped) { const s = el("span"); s.textContent = "stopped"; mt.append(s); }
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
  if (!chat) { chat = store.newChat(MODEL); ui.chat = chat.id; $("thread").innerHTML = ""; }
  else if (!chat.turns.length) $("thread").innerHTML = "";
  chat.model = MODEL;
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
  const payload = { chat_id: chat.id, model: MODEL, temp: S.settings.temp, max_new: S.settings.max_new,
    history: chat.turns.map((t) => [t.u, t.a]), message: text };
  try {
    await api.stream(payload, (ev) => {
      if (ev.queued) think.querySelector("span").textContent = "waiting for another chat";
      else if (ev.start) think.querySelector("span").textContent = ev.restored ? "restoring context" : "thinking";
      else if (ev.t) {
        if (!started) { started = true; think.remove(); body.append(caret); }
        acc += ev.t;
        if (/^\s*Thinking:/.test(acc)) { body.replaceChildren(renderReply(acc, caret, (body._st = body._st || {}))); toBottom(); }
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
  else body.replaceChildren(renderReply(acc, null, (body._st = body._st || {})));

  if (acc && !errMsg) {
    const m = { ...(stats || { stopped: true }) };
    if (body._st && body._st.secs !== undefined) m.think = Math.round(body._st.secs * 10) / 10;
    chat.turns.push({ u: text, a: acc, meta: m }); chat.updated = Date.now();
    fillMeta(meta, acc, m, true, bot.t); bot.t.classList.add("last");
    if (stats?.ms) $("speed").textContent = `${Math.round(stats.tokens * 1000 / stats.ms)} tok/s`;
  }
  store.save(); pushChat(chat); setBusy(false); renderChats(); toBottom(); if (!mobile.matches) $("input").focus();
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
$("clearAll").addEventListener("click", async () => {
  if (!S.chats.length) return toast("No chats to delete.");
  if (!(await ask("Delete all chats?", ui.user ? "Every chat will be deleted, including the ones saved to your account. This can't be undone." : "Every chat in this browser will be deleted. This can't be undone.", "Delete all"))) return;
  store.clearAll(); if (ui.user) api.deleteAllChats().catch(() => {}); ui.chat = null; renderChats(); renderThread(); sheet(false);
});

async function loadModels() {
  const m = await api.models(); ui.models = m.models; ui.locked = m.locked || []; buildModelMenu(); maybePromo();
}
/* ───────── account: sign in, sync ───────── */
const toDoc = (c) => ({ id: c.id, title: c.title, model: MODEL, created: c.created || c.updated, updated: c.updated,
  turns: c.turns.map((t) => ({ u: t.u, a: t.a, meta: { tokens: t.meta?.tokens, ms: t.meta?.ms, think: t.meta?.think } })) });
function pushChat(c) {
  if (!ui.user || !c || !c.turns.length) return;
  api.putChat(toDoc(c)).catch((e) => { if (e.status === 409 || e.status === 413) toast(e.message); });
}
async function syncFromServer() {
  if (!ui.user || ui.syncing) return;
  ui.syncing = true;
  try {
    const remote = await api.listChats();
    const local = new Map(S.chats.map((c) => [c.id, c]));
    for (const r of remote) {
      const l = local.get(r.id);
      if (!l || (r.updated || 0) > (l.updated || 0)) {
        const doc = { id: r.id, title: r.title || "Chat", model: MODEL, created: r.created, updated: r.updated || Date.now(), turns: (r.turns || []).map((t) => ({ u: t.u, a: t.a, meta: t.meta || {} })) };
        if (l) Object.assign(l, doc); else S.chats.push(doc);
      }
    }
    const have = new Set(remote.map((r) => r.id));
    for (const c of S.chats) { const r = remote.find((x) => x.id === c.id); if (c.turns.length && (!have.has(c.id) || (c.updated || 0) > (r.updated || 0))) pushChat(c); }
    store.save(); renderChats(); if (ui.chat && !current()) { ui.chat = null; renderThread(); }
  } catch (e) { if (e.status !== 401) toast("Could not sync your chats."); } finally { ui.syncing = false; }
}
/* Terms: every guest agrees once per browser before chatting. Signed-in people do not see it. */
const TERMS_KEY = "major_terms_v1";
function terms() {
  let ok = false; try { ok = !!localStorage.getItem(TERMS_KEY); } catch { /* storage blocked: ask each visit */ }
  const show = !ui.user && !ok && !ui.agreed;
  $("terms").hidden = $("termsBack").hidden = !show; $("app").inert = show;
  if (show) setTimeout(() => $("terms").focus({ preventScroll: true }), 30);
}
$("termsGo").addEventListener("click", () => { ui.agreed = true; try { localStorage.setItem(TERMS_KEY, "1"); } catch { /* remembered for this visit only */ } terms(); if (!mobile.matches) input.focus(); });

/* Site style: only for the accounts that have the new look (js/theme.js) */
function look(set) {
  const t = window.majorTheme ? window.majorTheme(set) : { allowed: false };
  $("lookField").hidden = !t.allowed;
  for (const b of document.querySelectorAll("[data-look]")) b.setAttribute("aria-checked", String(b.dataset.look === (t.look === "classic" ? "classic" : "new")));
}
for (const b of document.querySelectorAll("[data-look]")) b.addEventListener("click", () => look(b.dataset.look));

function renderAcct() {
  look(); terms();
  const b = $("acct");
  b.innerHTML = `<span></span>${icons.user || ""}`; b.firstChild.textContent = ui.user || "Sign in";
  b.title = ui.user ? "Signed in. Click to sign out." : "Sign in to save your chats";
  $("dataHint").textContent = ui.user ? "Your chats are saved to your account." : "Chats are stored in this browser. Sign in to save them to an account.";
}
let authMode = "in";
function authShow(open, mode) {
  if (mode) authMode = mode;
  const up = authMode === "up";
  $("auth").hidden = $("authBack").hidden = !open; if (!open) return;
  $("authTitle").textContent = up ? "Create an account" : "Sign in";
  $("authSub").textContent = up ? "Pick a username and a password. There is no email, so a lost password cannot be recovered." : "Sign in to save your chats and open them on any device.";
  $("authGo").textContent = up ? "Create account" : "Sign in";
  $("authAsk").textContent = up ? "Already have an account?" : "No account?"; $("authToggle").textContent = up ? "Sign in" : "Create one";
  $("authPass").autocomplete = up ? "new-password" : "current-password"; $("authErr").textContent = "";
  setTimeout(() => $("authUser").focus(), 30);
}
$("authToggle").addEventListener("click", () => authShow(true, authMode === "in" ? "up" : "in"));
$("authClose").addEventListener("click", () => authShow(false));
$("authBack").addEventListener("click", () => authShow(false));
$("auth").addEventListener("submit", async (e) => {
  e.preventDefault();
  const go = $("authGo"); go.disabled = true; $("authErr").textContent = "";
  try {
    const name = await (authMode === "up" ? api.signup : api.login)($("authUser").value.trim(), $("authPass").value);
    ui.user = name; $("authPass").value = ""; authShow(false); renderAcct(); toast(`Signed in as ${name}`); await syncFromServer(); await loadModels();
  } catch (err) { $("authErr").textContent = err.message || "Something went wrong."; }
  go.disabled = false;
});
$("acct").addEventListener("click", async () => {
  if (!ui.user) return authShow(true, "in");
  if (!(await ask("Sign out?", `You will be signed out of ${ui.user}. Your chats stay saved on your account.`, "Sign out"))) return;
  await api.logout(); ui.user = ""; store.clearAll(); ui.chat = null; renderAcct(); renderChats(); renderThread(); await loadModels();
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
  else if (e.key === "Escape") { toggleMenu(false); sheet(false); authShow(false); }
});
$("newChat").addEventListener("click", newChat);
$("sideClose").addEventListener("click", () => setSide(false));
$("sideOpen").addEventListener("click", () => setSide(true));
$("scrim").addEventListener("click", () => setSide(false));

(async function boot() {
  $("sideClose").innerHTML = icons.sideClose; $("sideOpen").innerHTML = icons.sideOpen;
  $("openSettings").innerHTML = "<span>Settings</span>" + icons.settings; $("sheetClose").innerHTML = icons.x; $("jump").innerHTML = icons.down;
  $("send").innerHTML = icons.send; $("authClose").innerHTML = icons.x;
  setSide(mobile.matches ? false : S.side !== false);
  renderChats();                                      // the shell paints immediately; the hero waits for the logo
  try {
    [LOGO, MARK] = await Promise.all([fetch("assets/logo/wordmark-major.svg").then((r) => r.text()), fetch("assets/logo/mark-parts.svg").then((r) => r.text())]);
    $("brand").innerHTML = LOGO;
  } catch { /* the page still works without the logo */ }
  renderThread();
  try {
    await api.init();
    await loadModels();
    if (api.token()) { try { ui.user = await api.me(); } catch { ui.user = ""; } }
    renderAcct(); renderChats(); syncFromServer();
  } catch { toast("Could not reach the model server."); renderAcct(); }
  ping(); setInterval(ping, 15000);
  if (!mobile.matches) input.focus();                 // no autofocus on phones (keyboard + scroll jump)
})();
