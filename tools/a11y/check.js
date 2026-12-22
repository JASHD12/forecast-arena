// Accessibility lint of the built site: runs axe-core on every page in Chromium, at desktop
// and phone width, in light and dark colour schemes. Fails on "serious" or "critical"
// violations. Usage: node tools/a11y/check.js site
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { serve, visit } = require('./serve');
const axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');

function pages(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...pages(p));
    else if (e.name.endsWith('.html')) out.push(p);
  }
  return out;
}

(async () => {
  const root = path.resolve(process.argv[2] || 'site');
  const all = pages(root);
  // Every top-level page, plus a sample of question pages (they share one template).
  const qs = all.filter((p) => p.includes(`${path.sep}questions${path.sep}`) && !p.endsWith('index.html'));
  // 404.html loads its CSS through an absolute <base href> (it is served from any path), so opened as a
  // file it is unstyled and the colour checks would measure the browser defaults.
  const list = all.filter((p) => !qs.includes(p) && !p.endsWith('404.html')).concat(qs.slice(0, 5));
  const server = await serve(root);
  const browser = await chromium.launch();
  let serious = 0;
  for (const [w, scheme] of [[1200, 'light'], [390, 'dark']]) {
    // bypassCSP: the pages' CSP (script-src 'self') would block injecting axe itself.
    const ctx = await browser.newContext({ viewport: { width: w, height: 900 }, colorScheme: scheme, bypassCSP: true });
    for (const file of list) {
      const page = await ctx.newPage();
      await visit(page, server, root, file);
      await page.addScriptTag({ content: axeSource });
      const res = await page.evaluate(() => axe.run(document, { resultTypes: ['violations'] }));
      for (const v of res.violations) {
        const bad = v.impact === 'serious' || v.impact === 'critical';
        if (bad) serious += 1;
        console.log(`${bad ? 'FAIL' : 'warn'} [${v.impact}] ${path.relative(root, file)} (${w}px, ${scheme}): ${v.id} - ${v.help} (${v.nodes.length} nodes)`);
        if (bad) v.nodes.forEach((n) => console.log('   node: ' + n.html.slice(0, 160) + ' | ' + (n.any[0] && n.any[0].message || '').slice(0, 200)));
      }
      await page.close();
    }
    await ctx.close();
  }
  await browser.close();
  server.close();
  console.log(`a11y: ${list.length} pages x 2 views, ${serious} serious/critical violations`);
  process.exit(serious ? 1 : 0);
})();
