// Page budgets (T582): every top-level page stays under its height budget at laptop and phone
// width, and no page loads more than max_kb before a click. Budgets: tools/a11y/budgets.json.
// The pages are served over a local HTTP server so that every byte the browser fetches on
// load (HTML, CSS, scripts, images, data files) is counted.
// Usage: node tools/a11y/budget.js site
const fs = require('fs');
const http = require('http');
const path = require('path');
const { chromium } = require('playwright');

const BUDGETS = JSON.parse(fs.readFileSync(path.join(__dirname, 'budgets.json'), 'utf8'));
const TYPES = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png',
  '.xml': 'application/xml', '.txt': 'text/plain', '.wasm': 'application/wasm' };

function pages(dir, rel = '') {
  const out = [];
  for (const e of fs.readdirSync(path.join(dir, rel), { withFileTypes: true })) {
    const p = path.posix.join(rel, e.name);
    if (e.isDirectory()) out.push(...pages(dir, p));
    else if (e.name.endsWith('.html')) out.push(p);
  }
  return out.sort();
}

function serve(root) {
  const server = http.createServer((req, res) => {
    const rel = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '');
    const file = path.join(root, rel || 'index.html');
    if (!file.startsWith(root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
      res.writeHead(404); res.end(); return;
    }
    const body = fs.readFileSync(file);
    res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream',
      'content-length': body.length });
    res.end(body);
  });
  return new Promise((ok) => server.listen(0, '127.0.0.1', () => ok(server)));
}

(async () => {
  const root = path.resolve(process.argv[2] || 'site');
  const server = await serve(root);
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  const problems = [];
  const rows = [];
  // Sample generated page families. The question archive has its own template and
  // includes the full index so it also needs an independent load check.
  const seen = new Set();
  const all = pages(root).filter((rel) => {
    const folder = rel.includes('/') ? path.posix.dirname(rel) : '';
    if (!folder || rel === 'questions/index.html') return true;
    if (seen.has(folder)) return false;
    seen.add(folder);
    return true;
  });
  for (const [i, width] of [1280, 390].entries()) {
    const ctx = await browser.newContext({ viewport: { width, height: 800 } });
    // nothing leaves the machine: only the local server answers
    await ctx.route((url) => !url.href.startsWith(base), (route) => route.abort());
    const page = await ctx.newPage();
    let bytes = 0;
    page.on('response', async (r) => {
      try { bytes += (await r.body()).length; } catch (e) { /* aborted or redirected */ }
    });
    for (const rel of all) {
      const topLevel = !rel.includes('/');
      if (width === 390 && !topLevel) continue;
      bytes = 0;
      await page.goto(base + rel, { waitUntil: 'networkidle' });
      const height = await page.evaluate(() => document.documentElement.scrollHeight);
      if (topLevel) {
        const limit = (BUDGETS.pages[rel] || BUDGETS.default)[i];
        rows.push(`${rel} ${width}px: ${height} / ${limit}`);
        if (height > limit) problems.push(`HEIGHT ${rel} (${width}px): ${height} px > ${limit} px`);
      }
      if (width === 1280) {
        const kb = Math.round(bytes / 1024);
        if (kb > BUDGETS.max_kb) problems.push(`WEIGHT ${rel}: ${kb} KB > ${BUDGETS.max_kb} KB before a click`);
      }
    }
    await ctx.close();
  }
  await browser.close();
  server.close();
  if (process.env.BUDGET_VERBOSE) console.log(rows.join('\n'));
  for (const p of problems) console.log(p);
  console.log(problems.length
    ? `budget: ${problems.length} problem(s)` : `budget: PASS (${all.length} pages)`);
  process.exit(problems.length ? 1 : 0);
})();
