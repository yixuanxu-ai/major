import { icons } from "./icons.js";
import * as store from "./store.js";
import * as api from "./api.js";
import { format, renderReply, splitReply } from "./format.js";
import { avatar, isCustom, shuffle } from "./avatar.js";

const $ = (id) => document.getElementById(id);
const root = document.documentElement;
const S = store.get();
const ui = { chat: null, busy: false, ctrl: null, models: [], locked: [], stick: true, intro: true, listAnim: true, health: null, user: "", avatar: "", q: "", syncing: false };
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
  $("sideIn").inert = !open; $("rail").inert = open || mobile.matches;                // only the visible half can be reached with the keyboard
}
mobile.addEventListener("change", () => setSide(!mobile.matches && S.side !== false));
function renderChats() {
  const box = $("chats"); box.innerHTML = "";
  box.classList.toggle("still", !ui.listAnim);
  const all = [...S.chats].sort((a, b) => b.updated - a.updated); railChats(all); const q = ui.q.trim().toLowerCase();
  const chats = q ? all.filter((c) => (c.title + " " + c.turns.map((t) => t.u + " " + t.a).join(" ")).toLowerCase().includes(q)) : all;
  $("chatCount").textContent = chats.length ? String(chats.length).padStart(2, "0") : ""; $("find").hidden = !all.length;
  if (q && !chats.length) { const p = el("p", "empty-list"); p.textContent = `No chats match "${ui.q.trim()}".`; box.append(p); return; }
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
/* the collapsed bar keeps the latest chats one click away, as tiles with their first letter */
function railChats(all) {
  $("railChats").replaceChildren(...all.slice(0, 6).map((c) => {
    const b = el("button", c.id === ui.chat ? "on" : ""), t = (c.title || "Chat").trim(); b.type = "button";
    b.textContent = ([...t.replace(/^[^\p{L}\p{N}\p{Extended_Pictographic}]+/u, "")][0] || "#").toUpperCase();
    b.dataset.tip = t.length > 42 ? t.slice(0, 41) + "…" : t; b.setAttribute("aria-label", "Open chat: " + t); b.addEventListener("click", () => openChat(c.id)); return b;
  }));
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
  ring();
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
/* Major 1 Flash news: shown once to everyone, to guests after they accept the terms. A new key shows it to people who closed the last one. */
const PROMO_KEY = "major_promo_flash1";
const seenPromo = () => { try { return !!localStorage.getItem(PROMO_KEY); } catch { return false; } };
function hidePromo() { $("promo").hidden = true; $("promoBack").hidden = true; try { localStorage.setItem(PROMO_KEY, "1"); } catch {} }
const hasFlash = () => ui.models.some((x) => x.id === "major-1");
function showPromo() { $("promo").hidden = false; $("promoBack").hidden = false; }
function maybePromo() {
  $("newsField").hidden = !hasFlash();                                  // Settings > Show popup
  if (!hasFlash() || seenPromo() || !$("promo").hidden) return;
  setTimeout(() => { if (!seenPromo() && $("terms").hidden) showPromo(); }, 600);
}
$("showPromo").addEventListener("click", () => { sheet(false); setTimeout(showPromo, 150); });
$("promoX").addEventListener("click", hidePromo);
$("promoBack").addEventListener("click", (e) => { if (!$("promo").hidden) hidePromo(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("promo").hidden) hidePromo(); });
$("promoGo").addEventListener("click", () => { setModel("major-1"); toast("Model: Major 1 Flash"); hidePromo(); });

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
  const { t, m } = turnEl("user"), b = el("div", "u-box"), e = el("button", "act u-edit", icons.edit); b.textContent = text;
  e.type = "button"; e.title = "Edit"; e.setAttribute("aria-label", "Edit message"); e.addEventListener("click", () => editMessage(t, text));
  m.append(b, e); return t;
}
function botTurn(turn, isLast) {
  const { t, m } = turnEl("bot"), text = turn.a, meta = turn.meta;
  const body = el("div", "body"); body.replaceChildren(renderReply(text || "", null, (body._st = { secs: meta && meta.think })));
  const mt = el("div", "meta");
  m.append(body, mt);
  fillMeta(mt, turn, isLast, t);
  t.classList.toggle("last", !!isLast);
  return t;
}
const answerOf = (a) => { const sp = splitReply(a); return sp && sp.hasAnswer ? sp.answer : a; };      // what the reader sees as the reply, without the plan
function touched() { const c = current(); if (!c) return; c.updated = Date.now(); store.save(); pushChat(c); }
function fillMeta(mt, turn, isLast, node) {
  mt.innerHTML = ""; turn.meta = turn.meta || {};
  const meta = turn.meta, acts = el("div", "acts");
  const act = (icon, label, fn) => { const b = el("button", "act", icons[icon]); b.type = "button"; b.title = label; b.setAttribute("aria-label", label + " reply"); b.addEventListener("click", fn); acts.append(b); return b; };
  const copy = act("copy", "Copy", async () => {
    const text = answerOf(turn.a);
    try { await navigator.clipboard.writeText(text); } catch { const ta = el("textarea"); ta.value = text; document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    copy.innerHTML = icons.check; copy.classList.add("done"); setTimeout(() => { copy.innerHTML = icons.copy; copy.classList.remove("done"); }, 1300);
  });
  const good = act("up", "Good", () => rate(1)), bad = act("downThumb", "Bad", () => rate(-1));
  const show = () => { for (const [b, v] of [[good, 1], [bad, -1]]) { b.classList.toggle("set", meta.fb === v); b.setAttribute("aria-pressed", String(meta.fb === v)); } acts.classList.toggle("keep", !!meta.fb); };
  const rate = (v) => { if (meta.fb === v) delete meta.fb; else meta.fb = v; show(); touched(); };
  show();
  if (isLast) act("redo", "Regenerate", regenerate);
  mt.append(acts);
  if (meta.stopped) { const s = el("span"); s.textContent = "Stopped"; mt.append(s); }
}
/* Edit one of your own messages: it is sent again, and everything after it is replaced by the new reply. */
function editMessage(node, text) {
  if (ui.busy) return toast("Wait for the reply, or press Stop.");
  const c = current(), i = [...$("thread").querySelectorAll(".turn.usr")].indexOf(node); if (!c || i < 0) return;
  const box = el("div", "editor"), ta = el("textarea"), row = el("div", "row-btns"), go = el("button", "auth-go", "Send"), no = el("button", "ghost", "Cancel"), msg = node.querySelector(".msg"), old = [...msg.childNodes];
  ta.value = text; ta.setAttribute("aria-label", "Edit message"); go.type = no.type = "button"; row.append(go, no); box.append(ta, row);
  if (i < c.turns.length - 1) { const h = el("span", "hint", "The messages after this one will be replaced."); row.append(h); }
  const size = () => { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight + 2, 340) + "px"; go.disabled = !ta.value.trim(); };
  const back = () => { node.classList.remove("editing"); msg.replaceChildren(...old); };
  const done = () => {
    const v = ta.value.trim(); if (!v) return; if (v === text) return back(); if (ui.busy) return toast("Wait for the reply, or press Stop.");
    c.turns = c.turns.slice(0, i); renderThread(); send(v);
  };
  go.addEventListener("click", done); no.addEventListener("click", back); ta.addEventListener("input", size);
  ta.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); back(); } else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); done(); } });
  node.classList.add("editing"); msg.replaceChildren(box); size(); ta.focus(); ta.setSelectionRange(ta.value.length, ta.value.length);
}
/* Context ring: how full the model's memory is, counted by the server with the model's own tokenizer. Hidden until something is sent. */
let ringN = 0;
async function ring(pending) {
  const c = current(), h = (c ? c.turns : []).map((t) => [t.u, t.a]), n = ++ringN, box = $("ctx"); if (pending) h.push([pending, ""]);
  if (!h.length) { box.hidden = true; return; }
  let pct; try { const r = await api.context(MODEL, h.slice(-40)); pct = Math.min(100, Math.max(1, Math.round(100 * r.used / r.max))); } catch { return; }
  if (n !== ringN) return;                                              // a newer count is on its way
  const t = `${pct}% context used`; box.hidden = false; box.classList.toggle("high", pct >= 85); box.querySelector(".v").style.strokeDasharray = `${pct} 100`; $("ctxTip").textContent = t; box.setAttribute("aria-label", t);
}
function renderThread() {
  const th = $("thread"); th.innerHTML = "";
  const c = current(); ring();
  if (!c || !c.turns.length) { th.append(hero()); $("jump").hidden = true; return; }
  c.turns.forEach((t, i) => {
    const u = userTurn(t.u), b = botTurn(t, i === c.turns.length - 1);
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
  if (!text) return;
  let chat = current();
  if (!chat) { chat = store.newChat(MODEL); ui.chat = chat.id; $("thread").innerHTML = ""; }
  else if (!chat.turns.length) $("thread").innerHTML = "";
  chat.model = MODEL;
  if (!chat.turns.length) chat.title = text.slice(0, 44);
  $("input").value = ""; autosize();

  const th = $("thread");
  th.querySelectorAll(".turn.last").forEach((n) => n.classList.remove("last"));
  th.querySelectorAll('.act[aria-label="Regenerate reply"]').forEach((b) => b.remove());
  th.querySelectorAll(".fail button").forEach((b) => b.remove());          // an older failed message can no longer be retried in place
  const mine = userTurn(text); th.append(mine);
  const bot = turnEl("bot"); const body = el("div", "body"); const meta = el("div", "meta");
  const think = el("div", "think", "<span>thinking</span>");
  body.append(think); bot.m.append(body, meta); th.append(bot.t); bot.t.classList.add("live");
  ui.stick = true; toBottom(); setBusy(true); renderChats(); ring(text);

  const caret = el("span", "caret");
  let acc = "", stats = null, errMsg = "", stopped = false, started = false;
  ui.ctrl = new AbortController();
  try {
    if (!ui.models.length) await connect();             // the page opened without a connection
    const payload = { chat_id: chat.id, model: MODEL, temp: S.settings.temp, max_new: S.settings.max_new,
      history: chat.turns.map((t) => [t.u, t.a]), message: text };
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
  if (errMsg && !acc) body.innerHTML = "";
  else if (!acc) body.textContent = stopped ? "(stopped)" : "(no reply)";
  else body.replaceChildren(renderReply(acc, null, (body._st = body._st || {})));
  if (errMsg) {                                         // say so, and offer the same message again
    const box = el("div", "fail"), m = el("span", "err"), b = el("button", "ghost"); m.textContent = errMsg; b.type = "button"; b.textContent = "Retry";
    b.addEventListener("click", () => { if (ui.busy) return; mine.remove(); bot.t.remove(); send(text); });
    box.append(m, b); body.append(box);
  }

  if (acc && !errMsg) {
    const m = { ...(stats || { stopped: true }) };
    if (body._st && body._st.secs !== undefined) m.think = Math.round(body._st.secs * 10) / 10;
    chat.turns.push({ u: text, a: acc, meta: m }); chat.updated = Date.now();
    fillMeta(meta, chat.turns[chat.turns.length - 1], true, bot.t); bot.t.classList.add("last");
  }
  ring();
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
async function connect() {
  await loadModels();
  if (api.token()) { try { const m = await api.me(); ui.user = m.user; ui.avatar = m.avatar || ""; } catch { ui.user = ""; } }
  renderAcct(); renderChats(); syncFromServer();
}
/* ───────── account: sign in, sync ───────── */
const toDoc = (c) => ({ id: c.id, title: c.title, model: MODEL, created: c.created || c.updated, updated: c.updated,
  turns: c.turns.map((t) => ({ u: t.u, a: t.a, meta: { tokens: t.meta?.tokens, ms: t.meta?.ms, think: t.meta?.think, fb: t.meta?.fb, stopped: t.meta?.stopped } })) });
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
function terms(force) {
  let ok = false; try { ok = !!localStorage.getItem(TERMS_KEY); } catch { /* storage blocked: ask each visit */ }
  const show = force === true || !ui.user && !ok && !ui.agreed;
  $("terms").hidden = $("termsBack").hidden = !show; $("app").inert = show;
  if (show) setTimeout(() => $("terms").focus({ preventScroll: true }), 30);
}
$("termsGo").addEventListener("click", () => { ui.agreed = true; try { localStorage.setItem(TERMS_KEY, "1"); } catch { /* remembered for this visit only */ } terms(); if (!mobile.matches) input.focus(); maybePromo(); });

/* Site style: only for the accounts that have the new look (js/theme.js) */
function look(set) {
  const t = window.majorTheme ? window.majorTheme(set) : { allowed: false };
  $("lookField").hidden = $("showTerms").hidden = !t.allowed;
  for (const b of document.querySelectorAll("[data-look]")) b.setAttribute("aria-checked", String(b.dataset.look === (t.look === "classic" ? "classic" : "new")));
}
for (const b of document.querySelectorAll("[data-look]")) b.addEventListener("click", () => look(b.dataset.look));

$("showTerms").addEventListener("click", () => { sheet(false); setTimeout(() => terms(true), 150); });

/* Profile: the avatar shows in Settings, the sidebar and the collapsed bar, and is saved on the account */
function renderAvatar() {
  const b = $("acct"), me = $("railMe"); $("profileField").hidden = !ui.user;
  b.innerHTML = "<span></span>"; b.firstChild.textContent = ui.user || "Sign in";
  if (ui.user) b.prepend(avatar(ui.user, ui.avatar)); else b.insertAdjacentHTML("beforeend", icons.user);
  me.replaceChildren(); if (ui.user) me.append(avatar(ui.user, ui.avatar)); else me.innerHTML = icons.user;
  me.dataset.tip = ui.user || "Sign in"; me.setAttribute("aria-label", ui.user ? `Profile: ${ui.user}` : "Sign in");
  $("profAv").replaceChildren(avatar(ui.user, ui.avatar)); $("profName").textContent = ui.user; $("profReset").hidden = !isCustom(ui.avatar);
}
let avT = 0;
function setAvatar(v) {                                                 // shows at once; saved when the shuffling stops
  ui.avatar = v; renderAvatar(); clearTimeout(avT); avT = setTimeout(() => api.setAvatar(ui.avatar).catch(() => toast("Could not save your avatar.")), 500);
}
$("profEdit").addEventListener("click", () => { setAvatar(shuffle(ui.avatar)); const a = $("profAv").firstChild; if (a.animate) a.animate([{ transform: "scale(.7) rotate(-18deg)" }, { transform: "none" }], { duration: 260, easing: "cubic-bezier(.34,1.56,.64,1)" }); });
$("profReset").addEventListener("click", () => setAvatar(""));

function renderAcct() {
  look(); terms(); renderAvatar();
  const b = $("acct");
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
    ui.user = name; ui.avatar = ""; try { ui.avatar = (await api.me()).avatar || ""; } catch { /* the letter is fine */ }
    $("authPass").value = ""; authShow(false); renderAcct(); toast(`Signed in as ${name}`); await syncFromServer(); await loadModels();
  } catch (err) { $("authErr").textContent = err.message || "Something went wrong."; }
  go.disabled = false;
});
$("acct").addEventListener("click", async () => {
  if (!ui.user) return authShow(true, "in");
  if (!(await ask("Sign out?", `You will be signed out of ${ui.user}. Your chats stay saved on your account.`, "Sign out"))) return;
  await api.logout(); ui.user = ui.avatar = ""; sheet(false); store.clearAll(); ui.chat = null; renderAcct(); renderChats(); renderThread(); await loadModels();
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
/* the collapsed sidebar is a bar of icons */
$("find").addEventListener("input", (e) => { ui.q = e.target.value; renderChats(); });
$("railOpen").addEventListener("click", () => setSide(true));
$("railNew").addEventListener("click", newChat);
$("railFind").addEventListener("click", () => { setSide(true); if ($("find").hidden) toast("No chats to search yet."); else setTimeout(() => $("find").focus(), 60); });
$("railSet").addEventListener("click", () => sheet(true));
$("railMe").addEventListener("click", () => (ui.user ? sheet(true) : authShow(true, "in")));
$("scrim").addEventListener("click", () => setSide(false));

(async function boot() {
  $("sideClose").innerHTML = icons.sideClose; $("sideOpen").innerHTML = icons.sideOpen;
  $("openSettings").innerHTML = "<span>Settings</span>" + icons.settings; $("sheetClose").innerHTML = icons.x; $("jump").innerHTML = icons.down;
  $("send").innerHTML = icons.send; $("authClose").innerHTML = icons.x; $("profReset").innerHTML = icons.x; $("profEdit").innerHTML = icons.edit;
  for (const [id, i] of [["railFind", "search"], ["railSet", "settings"], ["railMe", "user"]]) $(id).innerHTML = icons[i];
  setSide(mobile.matches ? false : S.side !== false);
  renderChats();                                      // the shell paints immediately; the hero waits for the logo
  try {
    [LOGO, MARK] = await Promise.all([fetch("assets/logo/wordmark-major.svg").then((r) => r.text()), fetch("assets/logo/mark-parts.svg").then((r) => r.text())]);
    $("brand").innerHTML = LOGO; $("railOpen").innerHTML = MARK + icons.sideOpen;
  } catch { /* the page still works without the logo */ }
  renderThread();
  try {
    await api.init();
    await connect();
  } catch { toast("Could not reach the model server."); renderAcct(); }
  ping(); setInterval(ping, 15000);
  if (!mobile.matches) input.focus();                 // no autofocus on phones (keyboard + scroll jump)
})();
