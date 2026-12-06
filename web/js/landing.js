// Landing page motion. No libraries. Everything here is skipped when the visitor asks for reduced motion
// (the <html> element only gets the "js" class when motion is allowed, so the page is simply static for them).
const root = document.documentElement;
const motion = root.classList.contains("js");
const $ = (s, c = document) => c.querySelector(s);
const $$ = (s, c = document) => [...c.querySelectorAll(s)];

/* the ticker is plain content, so it is built either way */
const FACTS = ["43.4M parameters", "2-bit weights", "13.2 MB file", "ESP32-S3", "trained from scratch", "1.6B tokens", "512-token memory", "runs on a microcontroller"];
const track = $("#track");
if (track) {
  const one = FACTS.map((t) => `<span class="it">${t}</span>`).join("");
  track.innerHTML = one + one + one;
}
if (!motion) {                                                      // static page for reduced motion
  const say = $("#sayBody");
  if (say) say.innerHTML = '<i>you ›</i> yo whats up<br><i>major ›</i> Hey! What\'s on your mind?';
} else {

/* ───────── split headings into words that slide up out of a mask ───────── */
for (const h of $$("[data-split]")) {
  const words = h.textContent.trim().split(/\s+/);
  h.setAttribute("aria-label", words.join(" "));
  h.innerHTML = words.map((w, i) => `<span class="w" aria-hidden="true"><span class="wi" style="--i:${i}">${w}</span></span>`).join(" ");
}

/* ───────── reveal on scroll ─────────
   A plain position check, not IntersectionObserver: Chrome treats an element that is fully clipped by its own clip-path as not
   intersecting, so clipped elements would never reveal themselves. */
for (const g of $$("[data-stagger]")) $$(".rvy", g).forEach((el, i) => el.style.setProperty("--d", `${i * 0.12}s`));
let pending = $$(".rvy, .rv, [data-view]").filter((el) => !el.closest(".hero"));
const reveal = () => {
  const edge = innerHeight * 0.9;
  pending = pending.filter((el) => {
    if (el.getBoundingClientRect().top > edge) return true;
    el.classList.add("on");
    if (el.id === "say") startDemo();
    return false;
  });
};
addEventListener("scroll", reveal, { passive: true }); addEventListener("resize", reveal);
requestAnimationFrame(() => requestAnimationFrame(() => {        // hero: plays on load
  $("#mk").classList.add("on");
  $(".hero h1").classList.add("on");
  $$(".hero .rv").forEach((el) => el.classList.add("on"));
  reveal();
}));
$("#mk").addEventListener("click", () => {                          // click the mark to replay the assembly
  const m = $("#mk"); m.classList.remove("on"); void m.getBoundingClientRect(); requestAnimationFrame(() => m.classList.add("on"));
});

let startDemo = () => {};                                          // set by the demo block below

/* ───────── scroll progress line ───────── */
const bar = $("#bar");
let vel = 0, lastY = scrollY;
const onScroll = () => {
  const h = document.documentElement.scrollHeight - innerHeight;
  bar.style.transform = `scaleX(${h > 0 ? Math.min(1, scrollY / h) : 0})`;
};
addEventListener("scroll", onScroll, { passive: true }); onScroll();

/* ───────── numbers decode from bits ───────── */
function decode(el) {
  const final = el.dataset.final, born = performance.now(), keep = /[^0-9A-Za-z]/;
  const tick = (now) => {
    const t = now - born; let out = "", done = true;
    for (let i = 0; i < final.length; i++) {
      const c = final[i];
      if (keep.test(c) || t > 350 + i * 110) out += c;
      else { done = false; out += Math.random() < 0.5 ? "0" : "1"; }
    }
    el.textContent = out;
    if (!done) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
const dio = new IntersectionObserver((es) => {
  for (const e of es) if (e.isIntersecting) { $$("b[data-final]", e.target).forEach((b, i) => setTimeout(() => decode(b), i * 140)); dio.unobserve(e.target); }
}, { threshold: 0.6 });
for (const s of $$("[data-decode]")) { $$("b[data-final]", s).forEach((b) => (b.textContent = b.dataset.final.replace(/[0-9A-Za-z]/g, "·"))); dio.observe(s); }

/* ───────── ticker: drifts, and your scrolling pushes it ───────── */
{
  const t = track; let x = 0, dir = -1, boost = 0, last = performance.now();
  const loop = (now) => {
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    const dy = scrollY - lastY; lastY = scrollY;
    if (Math.abs(dy) > 0.5) { boost = Math.min(900, boost + Math.abs(dy) * 6); dir = dy > 0 ? -1 : 1; }
    boost *= Math.pow(0.04, dt);
    x += dir * (46 + boost) * dt;
    const w = t.scrollWidth / 3;
    if (x <= -w) x += w; if (x > 0) x -= w;
    t.style.transform = `translate3d(${x}px,0,0)`;
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}

/* ───────── magnetic buttons ───────── */
for (const b of $$(".mag")) {
  b.addEventListener("pointermove", (e) => {
    const r = b.getBoundingClientRect();
    b.style.transform = `translate(${((e.clientX - r.left) / r.width - 0.5) * 10}px,${((e.clientY - r.top) / r.height - 0.5) * 8}px)`;
  });
  b.addEventListener("pointerleave", () => (b.style.transform = ""));
}

/* ───────── the hero field: squares whose brightness is quantised to 2 bits, driven by drift and the pointer ───────── */
{
  const cv = $("#field"), hero = $("#hero"), ctx = cv.getContext("2d");
  const CELL = 22, LEVELS = 4;
  let W = 0, H = 0, cols = 0, rows = 0, heat = new Float32Array(0), dpr = 1, running = true;
  let px = -999, py = -999;
  const size = () => {
    dpr = Math.min(2, devicePixelRatio || 1);
    W = hero.clientWidth; H = hero.clientHeight; cv.width = W * dpr; cv.height = H * dpr;
    cols = Math.ceil(W / CELL) + 1; rows = Math.ceil(H / CELL) + 1; heat = new Float32Array(cols * rows);
  };
  size(); addEventListener("resize", size);
  hero.addEventListener("pointermove", (e) => { const r = hero.getBoundingClientRect(); px = e.clientX - r.left; py = e.clientY - r.top; });
  hero.addEventListener("pointerleave", () => { px = py = -999; });
  hero.addEventListener("pointerdown", (e) => {                     // a click sends a ring outward
    const r = hero.getBoundingClientRect(); ring = { x: e.clientX - r.left, y: e.clientY - r.top, t: 0 };
  });
  let ring = null;
  new IntersectionObserver((es) => (running = es[0].isIntersecting)).observe(hero);
  let t0 = performance.now();
  const frame = (now) => {
    requestAnimationFrame(frame);
    if (!running) return;
    const t = (now - t0) / 1000;
    if (ring) ring.t += 1 / 60;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const k = j * cols + i, cx = i * CELL + CELL / 2, cy = j * CELL + CELL / 2;
      // slow drifting field
      let v = 0.5 + 0.5 * Math.sin(i * 0.19 + t * 0.55) * Math.cos(j * 0.23 - t * 0.4);
      v = v * v * 0.62 + 0.14 * (0.5 + 0.5 * Math.sin((i + j) * 0.09 + t * 0.3));
      // pointer heat (leaves a trail that decays)
      const dx = cx - px, dy = cy - py, d = Math.sqrt(dx * dx + dy * dy);
      if (d < 150) heat[k] = Math.max(heat[k], Math.pow(1 - d / 150, 1.6));
      if (ring) { const rr = ring.t * 520, dd = Math.abs(Math.hypot(cx - ring.x, cy - ring.y) - rr); if (dd < 34) heat[k] = Math.max(heat[k], 1 - dd / 34); }
      heat[k] *= 0.93;
      const q = Math.min(LEVELS - 1, Math.floor((v * 0.7 + heat[k] * 1.1) * LEVELS));   // 0..3: two bits
      if (q <= 0) continue;
      const s = 2 + q * 2.4, a = [0, 0.1, 0.22, 0.95][q];
      ctx.fillStyle = `rgba(255,255,255,${a})`;
      ctx.fillRect(cx - s / 2, cy - s / 2, s, s);
    }
    if (ring && ring.t > 1.4) ring = null;
  };
  requestAnimationFrame(frame);
}

/* ───────── demo: real replies from Major 1, typed and then streamed word by word ───────── */
{
  const body = $("#sayBody");
  const SCRIPT = [   // verbatim replies from the live model (temperature 0.3)
    ["yo whats up", "Hey! What's on your mind?"],
    ["Hi! What is your name?", "I'm Major. I'm a small language model, happy to chat. What's on your mind?"],
    ["Can you suggest something to do on a rainy day?", "Sure! How about visiting a museum or an art gallery? It can be a relaxing activity."],
  ];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  let started = false, n = 0;
  const run = async () => {
    for (;;) {
      const [u, m] = SCRIPT[n++ % SCRIPT.length];
      body.innerHTML = '<div><i>you ›</i> <span class="u"></span><span class="caret"></span></div><div class="mline" style="margin-top:.6em"></div>';
      const us = $(".u", body), caret = $(".caret", body), ml = $(".mline", body);
      for (const ch of u) { us.textContent += ch; await sleep(45 + Math.random() * 55); }
      await sleep(450); caret.remove();
      ml.innerHTML = '<i>major ›</i> <span class="m"></span><span class="caret"></span>';
      const ms = $(".m", ml);
      for (const w of m.split(/(?<= )/)) { ms.textContent += w; await sleep(70 + Math.random() * 60); }
      await sleep(3200);
    }
  };
  startDemo = () => { if (!started) { started = true; run(); } };
}
}
