// Avatars: an emoji on a dark, tinted background, or (default) the first letter of the name. Saved on the account as "<emoji>:<background>", so only add to the ends of these lists.
const EMOJI = ["🦊", "🐼", "🐸", "🦁", "🐙", "🦄", "🐝", "🐢", "🦉", "🐳", "🐧", "🦖", "🐨", "🐯", "🐰", "🦋", "🐬", "🦜", "🐞", "🦩", "🌵", "🍄", "🌻", "🍉", "🍋", "🥑", "🍩", "🍕", "🍜", "🧁", "🚀", "🛸", "🪐", "🌈", "⚡", "🔥", "🌊", "🎸", "🎧", "🎮", "🎨", "🧩", "🪁", "🛹", "👾", "🤖", "👻", "🧊"];
const BG = [["#4a1d2c", "#240d16"], ["#4a3313", "#231807"], ["#12402f", "#081f17"], ["#123457", "#08182b"], ["#262a5e", "#11132f"], ["#451b4c", "#200b25"], ["#4d1730", "#260916"], ["#2c4015", "#141f08"], ["#0e4148", "#061f23"], ["#453a12", "#211b07"], ["#33205c", "#180e2e"], ["#2b3640", "#14191f"], ["#4f2416", "#270f08"], ["#0f3d4f", "#071d27"]];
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
