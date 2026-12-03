// Render every document of an SBP HTML build at desktop width and save review sheets (two screens side by side).
//
//   node scripts/sbp_render_review.mjs <work/<id>> [--width 1100] [--height 1300] [--html <folder>]
//
// Reviews the delivered HTML (exports/html-front, as built by sbp_deliver.py) unless --html names another build.
// Output: <work>/review/render/<doc>-NN.jpg and manifest.json (doc, sheets, page height, broken images,
// printed page anchors visible on each sheet, so a reviewer can open the matching original pages).
// Playwright: $SBP_PLAYWRIGHT_CORE, else tools.playwright_core in config/local.toml.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const conf = fs.readFileSync(path.join(ROOT, 'config', 'local.toml'), 'utf8');
const pw = process.env.SBP_PLAYWRIGHT_CORE || (conf.match(/^playwright_core\s*=\s*"([^"]+)"/m) || [])[1];
if (!pw) throw new Error('playwright_core missing in config/local.toml');
const {chromium} = await import(pathToFileURL(path.isAbsolute(pw) ? pw : path.join(ROOT, pw)).href);

const args = process.argv.slice(2);
const work = path.resolve(args[0]);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? Number(args[i + 1]) : d; };
const W = opt('--width', 1100), H = opt('--height', 1300);
const htmlArg = args.indexOf('--html');
const html = htmlArg >= 0 ? path.resolve(args[htmlArg + 1]) : path.join(work, 'exports', 'html-front');
const out = path.join(work, 'review', 'render');
fs.rmSync(out, {recursive: true, force: true});
fs.mkdirSync(out, {recursive: true});
// Reading order: the SBP spine (source/book.toml); builds without it fall back to name order.
const built = fs.readdirSync(html).filter(f => f.endsWith('.html') && f !== 'index.html');
const bookToml = path.join(work, 'source', 'book.toml');
const spine = fs.existsSync(bookToml)
  ? ((fs.readFileSync(bookToml, 'utf8').match(/^spine\s*=\s*\[([\s\S]*?)\]/m) || [])[1] || '')
      .match(/"[^"]+"|'[^']+'/g)?.map(s => s.slice(1, -1).replace(/\.xhtml$/, '.html')) || []
  : [];
const docs = spine.filter(f => built.includes(f)).concat(built.filter(f => !spine.includes(f)).sort());
const browser = await chromium.launch({channel: 'chrome', headless: true});
const page = await browser.newPage({viewport: {width: W, height: H}, deviceScaleFactor: 1});
const sheetPage = await browser.newPage({viewport: {width: W * 2 + 12, height: H}, deviceScaleFactor: 1});
const records = [];
for (const f of docs) {
  await page.goto(pathToFileURL(path.join(html, f)).href);
  await page.evaluate(async () => {
    document.querySelectorAll('img[loading]').forEach(i => i.removeAttribute('loading'));
    await document.fonts.ready;
    await Promise.all([...document.images].filter(i => i.src).map(i => i.decode().catch(() => {})));
  });
  const info = await page.evaluate(() => ({
    height: document.documentElement.scrollHeight,
    broken: [...document.images].filter(i => i.src && !i.naturalWidth).map(i => i.getAttribute('src')),
    overflow: [...document.images].filter(i => i.getBoundingClientRect().width > document.querySelector('main, article, body').clientWidth + 2).length,
  }));
  const shots = [];
  for (let y = 0; y < info.height; y += H - 60) {
    await page.evaluate(y => window.scrollTo(0, y), y);
    const pages = await page.evaluate((H) => [...document.querySelectorAll('[epub\\:type="pagebreak"], [role="doc-pagebreak"]')]
      .filter(e => { const r = e.getBoundingClientRect(); return r.top >= -H && r.top < H; }).map(e => e.getAttribute('title')), H);
    shots.push({buf: await page.screenshot({type: 'png'}), y, pages});
  }
  const sheets = [];
  for (let i = 0; i < shots.length; i += 2) {
    const pair = shots.slice(i, i + 2);
    const imgs = pair.map(s => `<img src="data:image/png;base64,${s.buf.toString('base64')}" style="width:${W}px;height:${H}px;border-right:12px solid #c00">`).join('');
    await sheetPage.setContent(`<body style="margin:0;display:flex;background:#c00">${imgs}</body>`);
    const name = `${f.replace('.html', '')}-${String(i / 2 + 1).padStart(2, '0')}.jpg`;
    await sheetPage.screenshot({path: path.join(out, name), type: 'jpeg', quality: 72});
    sheets.push({file: name, printed_pages: [...new Set(pair.flatMap(s => s.pages))]});
  }
  records.push({doc: f, height: info.height, broken: info.broken, overflow: info.overflow, sheets});
  console.log(f, 'sheets', sheets.length, 'broken', info.broken.length, 'overflow', info.overflow);
}
fs.writeFileSync(path.join(out, 'manifest.json'), JSON.stringify({width: W, height: H, records}, null, 1));
await browser.close();
console.log('total sheets', records.reduce((n, r) => n + r.sheets.length, 0), out);
