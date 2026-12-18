// Loads the SQL explorer on data.html in Chromium over a local HTTP server (WebAssembly and fetch
// do not work from file://), runs a query, checks that writes are refused and that no request
// leaves the site (T528). Usage: node tools/a11y/sql.js site
const http = require('http');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

function fail(msg) { console.error('FAIL ' + msg); process.exitCode = 1; }
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.css': 'text/css', '.sqlite': 'application/octet-stream' };

(async () => {
  const root = path.resolve(process.argv[2] || 'site');
  const server = http.createServer((req, res) => {
    const p = path.join(root, decodeURIComponent(req.url.split('?')[0]));
    if (!p.startsWith(root) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'content-type': TYPES[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(res);
  }).listen(0, '127.0.0.1');
  await new Promise((r) => server.on('listening', r));
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 390, height: 900 } })).newPage();
  const outside = [];
  page.on('request', (r) => { if (!r.url().startsWith(base) && !r.url().startsWith('data:')) outside.push(r.url()); });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(base + 'data.html');
  if (await page.locator('#sql-panel').isVisible()) fail('panel shown before the click');
  await page.click('#sql-load');
  await page.locator('#sql-panel').waitFor({ state: 'visible', timeout: 20000 });
  const msg = await page.locator('#sql-msg').textContent();
  if (!/row/.test(msg || '')) fail('no row count after the first run: ' + msg);
  await page.fill('#sql-input', 'SELECT count(*) AS n FROM forecasts');
  await page.click('#sql-run');
  if (!(await page.locator('#sql-out table').count())) fail('no result table');
  await page.fill('#sql-input', 'DROP TABLE forecasts');
  await page.click('#sql-run');
  if (!/SELECT/.test((await page.locator('#sql-msg').textContent()) || '')) fail('a write was not refused');
  await page.fill('#sql-input', 'SELECT count(*) FROM forecasts');
  await page.click('#sql-run');
  if (!(await page.locator('#sql-out table').count())) fail('table lost after a refused write');
  const stored = await page.evaluate(() => localStorage.length + sessionStorage.length + document.cookie.length);
  if (stored) fail('something was stored');
  if (errors.length) fail('page errors: ' + errors.join('; '));
  if (outside.length) fail('requests outside the site: ' + outside.join(', '));
  if (!process.exitCode) console.log('ok   SQL explorer: loaded on click, SELECT ran, write refused, nothing stored, no outside request');
  await browser.close();
  server.close();
})();
