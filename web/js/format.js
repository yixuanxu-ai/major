// Small, safe formatter for replies: escapes everything, then supports **bold**, `code`, "- " / "1. " lists, paragraphs.
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");

export function format(text) {
  const lines = text.replace(/\r/g, "").split("\n");
  const out = [];
  let list = null;
  const flush = () => { if (list) { out.push(`<${list.t}>${list.items.join("")}</${list.t}>`); list = null; } };
  for (const raw of lines) {
    const m = raw.match(/^\s*(?:([-*•])|(\d+)[.)])\s+(.*)$/);
    if (m) {
      const t = m[1] ? "ul" : "ol";
      if (!list || list.t !== t) { flush(); list = { t, items: [] }; }
      list.items.push(`<li>${inline(m[3])}</li>`);
    } else if (raw.trim() === "") {
      flush();
    } else {
      flush();
      out.push(`<p>${inline(raw)}</p>`);
    }
  }
  flush();
  return out.join("") || "";
}

// "Thinking: <working> Answer: <result>" -> {think, answer, open}; null for ordinary replies
export function splitReply(text) {
  const m = text.match(/^\s*Thinking:\s*([\s\S]*?)(?:\s*\bAnswer:\s*([\s\S]*))?$/);
  if (!m) return null;
  return { think: m[1].trim(), answer: (m[2] || "").trim(), hasAnswer: m[2] !== undefined };
}

// st = per-message state {userOpen}: the thinking block is open while the model is still thinking, folds once the answer starts, and a click overrides both.
export function renderReply(text, caret, st = {}) {
  const sp = splitReply(text);
  const box = document.createDocumentFragment();
  if (!sp) { const d = document.createElement("div"); d.innerHTML = format(text); box.append(...d.childNodes); return box; }
  const open = st.userOpen !== undefined ? st.userOpen : !sp.hasAnswer && !!caret;
  const r = document.createElement("div"); r.className = "reason" + (open ? " open" : "");
  const h = document.createElement("button"); h.type = "button"; h.className = "rl"; h.setAttribute("aria-expanded", String(open));
  h.innerHTML = '<i class="chev" aria-hidden="true"></i><span>Thinking</span><em></em>';
  h.querySelector("em").textContent = sp.think.replace(/\s+/g, " ").slice(0, 70);
  h.addEventListener("click", () => {
    const now = !r.classList.contains("open"); r.classList.toggle("open", now); h.setAttribute("aria-expanded", String(now)); st.userOpen = now;
  });
  const w = document.createElement("div"); w.className = "rw";
  const t = document.createElement("div"); t.className = "rt"; t.textContent = sp.think; w.append(t);
  r.append(h, w); box.append(r);
  if (sp.hasAnswer || !caret) {
    const a = document.createElement("div"); a.className = "ans"; a.innerHTML = format(sp.answer || "");
    box.append(a);
  }
  if (caret) (box.querySelector(".ans p:last-child") || box.querySelector(".rt") || box).append(caret);
  return box;
}
