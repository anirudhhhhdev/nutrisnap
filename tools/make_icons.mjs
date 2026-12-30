// Renders the app icons and the social preview image from the logo. Run: node tools/make_icons.mjs
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
const { chromium } = createRequire(import.meta.url)("playwright");
const out = new URL("../frontend/public/", import.meta.url).pathname;
const shot = readFileSync(new URL("../docs/screenshots/snap-mobile.png", import.meta.url)).toString("base64");
const mark = (s, bg = "") => `<svg width="${s}" height="${s}" viewBox="0 0 32 32"><circle cx="16" cy="16" r="14.5" fill="${bg || "#c8442b"}"/>
<circle cx="16" cy="16" r="9.5" fill="none" stroke="#faf7f1" stroke-width="1.6"/><path d="M16.2 10.6c3.4.2 5.4 2.4 5.2 5.9-3.6.1-5.6-2-5.2-5.9Z" fill="#faf7f1"/>
<path d="M13 20.8c.6-2.6 1.9-4.4 4-5.6" stroke="#faf7f1" stroke-width="1.3" fill="none" stroke-linecap="round"/></svg>`;
const b = await chromium.launch();
const p = await b.newPage();
const draw = async (file, w, h, html, clear) => {
  await p.setViewportSize({ width: w, height: h });
  await p.setContent(`<style>*{margin:0}body{width:${w}px;height:${h}px;overflow:hidden}</style>${html}`);
  await p.screenshot({ path: out + file, omitBackground: clear });
};
for (const s of [192, 512]) await draw(`icon-${s}.png`, s, s, mark(s), true);
// maskable icons get cropped to a circle or squircle, so the logo stays inside the middle 80%
await draw("icon-maskable-512.png", 512, 512, `<div style="background:#c8442b;width:512px;height:512px;display:grid;place-items:center">${mark(400)}</div>`);
await draw("apple-touch-icon.png", 180, 180, `<div style="background:#c8442b;width:180px;height:180px;display:grid;place-items:center">${mark(150)}</div>`);
await draw("og.png", 1200, 630, `<div style="width:1200px;height:630px;background:#faf7f1;font-family:Georgia,serif;color:#231e19;position:relative">
<div style="position:absolute;left:80px;top:84px;display:flex;align-items:center;gap:18px;font-size:42px;font-weight:600">${mark(62)}NutriSnap</div>
<div style="position:absolute;left:80px;top:215px;width:640px;font-size:66px;line-height:1.1;font-weight:600;letter-spacing:-1.5px">Photograph your meal. Log what’s in it.</div>
<div style="position:absolute;left:80px;top:500px;font:28px Arial,sans-serif;color:#5d554c">The photo names the dish. You choose the amount.</div>
<img src="data:image/png;base64,${shot}" style="position:absolute;left:800px;top:70px;width:310px;border-radius:26px;border:1px solid #d4cabb"></div>`);
await b.close();
