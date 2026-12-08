// Avatars: an emoji on a colorful background, or (default) the first letter of the name. Saved on the account as "<emoji>:<background>", so only add to the ends of these lists.
const EMOJI = ["🦊", "🐼", "🐸", "🦁", "🐙", "🦄", "🐝", "🐢", "🦉", "🐳", "🐧", "🦖", "🐨", "🐯", "🐰", "🦋", "🐬", "🦜", "🐞", "🦩", "🌵", "🍄", "🌻", "🍉", "🍋", "🥑", "🍩", "🍕", "🍜", "🧁", "🚀", "🛸", "🪐", "🌈", "⚡", "🔥", "🌊", "🎸", "🎧", "🎮", "🎨", "🧩", "🪁", "🛹", "👾", "🤖", "👻", "🧊"];
const BG = [["#ff8a5c", "#ff4d79"], ["#ffd25e", "#ff8f3f"], ["#7ee8a2", "#17a67a"], ["#6fd6ff", "#2a7de1"], ["#a7b6ff", "#5b5bd6"], ["#f7a8e0", "#c04fd1"], ["#ff9a9e", "#b5386a"], ["#b8f07c", "#4f9d3a"], ["#79f0e0", "#118b98"], ["#ffe39a", "#e0a020"], ["#c9b2ff", "#7a45d8"], ["#8fb4c9", "#3c5a73"], ["#ffb199", "#d8452f"], ["#9df3c4", "#2c7be5"]];
const pick = (n, not) => { let i; do i = Math.floor(Math.random() * n); while (n > 1 && i === not); return i; };
const parse = (v) => { const m = /^(\d{1,2}):(\d{1,2})$/.exec(v || ""); return m && EMOJI[m[1]] && BG[m[2]] ? [+m[1], +m[2]] : null; };
export const isCustom = (v) => !!parse(v);
export const shuffle = (v) => { const p = parse(v) || [-1, -1]; return `${pick(EMOJI.length, p[0])}:${pick(BG.length, p[1])}`; };
export function avatar(name, v) {
  const e = document.createElement("span"), p = parse(v); e.className = "av" + (p ? " emoji" : ""); e.setAttribute("aria-hidden", "true");
  const hash = [...(name || "?").toLowerCase()].reduce((h, c) => (h * 31 + c.codePointAt(0)) >>> 0, 7), bg = BG[p ? p[1] : hash % BG.length];
  e.style.background = `linear-gradient(140deg,${bg[0]},${bg[1]})`; e.textContent = p ? EMOJI[p[0]] : ([...(name || "?")][0] || "?").toUpperCase();
  return e;
}
