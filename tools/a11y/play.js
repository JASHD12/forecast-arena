// Plays one round of "Can you beat the AI?" in Chromium (T130), checks the page without
// JavaScript, and checks that no request leaves the site. Usage: node tools/a11y/play.js site
const path = require('path');
const { chromium } = require('playwright');

function fail(msg) { console.error('FAIL ' + msg); process.exitCode = 1; }

(async () => {
  const root = path.resolve(process.argv[2] || 'site');
  const url = 'file://' + path.join(root, 'play.html');
  const browser = await chromium.launch();

  const ctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
  const page = await ctx.newPage();
  const outside = [];
  page.on('request', (r) => { if (!r.url().startsWith('file://')) outside.push(r.url()); });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(url);
  if (!(await page.locator('#game').isVisible())) fail('game not shown with JavaScript on');
  for (const deck of ['live', 'practice']) {
    await page.click(`.deck[data-deck="${deck}"]`);
    if ((await page.locator('.game-lock').isVisible())) {
      await page.locator('#game-p').fill('80');
      if ((await page.locator('#game-out').textContent()) !== '80%') fail('slider output');
      await page.click('.game-lock');
      const reveal = await page.locator('.game-reveal').textContent();
      if (!/The answer was (YES|NO)/.test(reveal)) fail(`${deck}: no reveal (${reveal})`);
      const score = await page.locator('.game-score').textContent();
      if (!score.includes('You')) fail(`${deck}: no session score`);
      await page.click('.game-next');
      console.log(`ok   ${deck}: played one round`);
    } else {
      console.log(`skip ${deck}: deck is empty in this build`);
    }
  }
  if (errors.length) fail('page errors: ' + errors.join('; '));
  if (outside.length) fail('requests outside the site: ' + outside.join(', '));

  const lb = await ctx.newPage();
  await lb.goto('file://' + path.join(root, 'leaderboard.html'));
  await lb.evaluate(() => document.querySelectorAll('details.lb-more').forEach((d) => { d.open = true; }));  // the heatmap sits in a disclosure
  const sortBtn = lb.locator('table.sortable thead th button').nth(1);
  if (await sortBtn.count()) {
    await sortBtn.click();
    const sorted = await lb.locator('table.sortable thead th').nth(1).getAttribute('aria-sort');
    if (sorted !== 'ascending') fail('leaderboard: sort did not set aria-sort');
    else console.log('ok   leaderboard: sortable heatmap');
  } else {
    console.log('skip leaderboard: no sortable table in this build');
  }

  const home = await ctx.newPage();
  await home.goto('file://' + path.join(root, 'index.html'));
  home.on('pageerror', (e) => fail('forecast error ' + String(e)));
  const demos = home.locator('.fa-demo');
  const nExamples = await demos.count();
  if (nExamples) {
    for (const width of [320, 390]) {
      await home.setViewportSize({ width, height: 844 });
      const rect = await demos.first().locator('.fa-reveal').boundingBox();
      if (!rect || rect.y + rect.height > 844) fail('forecast action below first screen at ' + width);
      if (await home.evaluate(() => document.documentElement.scrollWidth > innerWidth)) fail('forecast overflow at ' + width);
    }
    for (let i = 0; i < nExamples; i++) {
      if (i) await home.locator('.fa-switch button').nth(i).click();
      const demo = demos.nth(i);
      if (!(await demo.isVisible()) || await demo.locator('.fa-result').isVisible()) fail('forecast shown before estimate');
      await demo.locator('.fa-pick input').fill('80');
      if ((await demo.locator('.fa-pct').textContent()) !== '80%') fail('forecast slider');
      await demo.locator('.fa-reveal').click();
      const feedback = await demo.locator('.fa-feedback').innerText();
      const y = await demo.getAttribute('data-y');
      if (!feedback.includes('80% YES') || (y === '' ? feedback.includes('Brier') : !feedback.includes(y === '1' ? '0.0400' : '0.6400'))) fail('incorrect forecast feedback ' + feedback);
      if (await demo.locator('.fa-answers li').count() < 2) fail('no competing forecasts');
      await demo.locator('.fa-mini input').fill('30');
      const illustration = await demo.locator('.fa-loss').innerText();
      if (!illustration.includes('0.4900') || !illustration.includes('0.0900')) fail('incorrect Brier illustration');
      if ((await demo.locator('.fa-feedback').innerText()) !== feedback) fail('trial changed original estimate');
      const proof = await ctx.newPage();
      const href = await demo.locator('.fa-actions a[href$="#verify-forecast"]').getAttribute('href');
      await proof.goto(new URL(href, home.url()).href);
      if ((await proof.locator('#verify-forecast .fa-sequence > li').count()) !== 6) fail('missing verification steps');
      if (!(await proof.locator('.fa-files a[href*="/blob/ledger/"]').count())) fail('no ledger link');
      if (y !== '' && !(await proof.locator('.fa-proof a[href="#forecast-scores"]').count())) fail('missing score link');
      await proof.close();
      await demo.locator('.fa-again').click();
      if (!(await demo.locator('.fa-pick input').isVisible()) || await demo.locator('.fa-result').isVisible()) fail('estimate did not reset');
    }
    console.log('ok   home: estimate, replay when available, Brier and ledger trail');
  }
  const cd = await home.locator('.lock-countdown').textContent();
  // the wording depends on the time of day: "lock in" before 09:30 UTC, "are locked ... lock is in" after
  if (!/lock[^]*\d+ h \d+ min/.test(cd)) fail('countdown not running: ' + cd);
  else console.log('ok   home: lock countdown');
  await home.setViewportSize({ width: 1200, height: 800 });  // on a phone the toggle lives inside the menu
  const tg = home.locator('.theme-toggle').first();
  if (!(await tg.isVisible())) fail('theme toggle hidden with JavaScript');
  await tg.click();
  if ((await home.evaluate(() => document.documentElement.getAttribute('data-theme'))) !== 'light') fail('theme toggle did not set light');
  await tg.click();
  const bg = await home.evaluate(() => getComputedStyle(document.body).backgroundColor);
  if ((await home.evaluate(() => document.documentElement.getAttribute('data-theme'))) !== 'dark') fail('theme toggle did not set dark');
  else console.log('ok   theme toggle: auto -> light -> dark (' + bg + ')');
  // A wider fallback font (no Inter on the visitor's system) must never put the nav on top of the toggle.
  for (const w of [1200, 1280, 1366]) {
    await home.setViewportSize({ width: w, height: 800 });
    await home.addStyleTag({ content: '*{font-family:"DejaVu Sans",sans-serif!important}' });
    const hit = await home.evaluate(() => {
      const t = document.querySelector('.site-header .theme-toggle');
      if (!t) return 'none';
      const r = t.getBoundingClientRect();
      const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return e && (e === t || t.contains(e)) ? 'ok' : (e ? e.tagName : 'null');
    });
    const sw = await home.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (hit !== 'ok') fail('theme toggle covered at ' + w + ' px with a wide fallback font by ' + hit);
    else if (sw > 0) fail('page scrolls sideways at ' + w + ' px with a wide fallback font');
    else console.log('ok   header at ' + w + ' px with a wide fallback font');
  }
  await home.setViewportSize({ width: 1200, height: 800 });
  const qs = await ctx.newPage();
  await qs.goto('file://' + path.join(root, 'questions', 'index.html'));
  const total = await qs.locator('.qlist li').count();
  // folded days are not 'visible' to the browser, so count the rows the filter has not hidden
  const shown = () => qs.evaluate(() => document.querySelectorAll('.qlist li:not([hidden])').length);
  const firstPage = Math.min(25, total);
  if ((await shown()) !== firstPage) fail('archive page size');
  if (total > 25) {
    const first = await qs.locator('.qlist li:not([hidden]) a').first().getAttribute('href');
    await qs.locator('.fa-next').click();
    const second = await qs.locator('.qlist li:not([hidden]) a').first().getAttribute('href');
    if (first === second || new URL(qs.url()).searchParams.get('page') !== '2') fail('next archive page');
    await qs.reload();
    if ((await qs.locator('.qlist li:not([hidden]) a').first().getAttribute('href')) !== second) fail('archive URL did not restore page');
    await qs.locator('.fa-prev').click();
    if ((await qs.locator('.qlist li:not([hidden]) a').first().getAttribute('href')) !== first) fail('previous archive page');
    const pages = Math.ceil(total / 25);
    await qs.locator('.fa-pages select').selectOption(String(pages));
    if ((await shown()) !== (total % 25 || 25) || !await qs.locator('.fa-next').isDisabled()) fail('last archive page');
    const id = second.replace(/\.html$/, '');
    await qs.locator('#qsearch').fill(id);
    if ((await shown()) !== 1 || new URL(qs.url()).searchParams.has('page')) fail('ID search and page reset');
    await qs.locator('.state-filter button[data-state="all"]').click();
    if (!await qs.locator('.fa-topics a').first().evaluate((a) => new URL(a.href).searchParams.has('q'))) fail('topic link dropped search');
    await qs.reload();
    if ((await qs.locator('#qsearch').inputValue()) !== id || (await shown()) !== 1) fail('archive query share URL');
    await qs.locator('.fa-reset').click();
    if ((await shown()) !== firstPage) fail('clear archive filters');
    console.log('ok   archive: pagination, ID search and shareable filters');
  }
  await qs.locator('#qsearch').fill('zzzz-no-match');
  if ((await shown()) !== 0) fail('search did not filter');
  await qs.locator('#qsearch').fill('');
  if ((await shown()) !== firstPage) fail('search did not reset');
  else console.log('ok   archive search filters ' + total + ' questions');
  // the state filter narrows the list and opens the days it keeps
  await qs.locator('.state-filter button[data-state="answered"]').click();
  const answered = await shown();
  if (answered > total || (await qs.evaluate(() => document.querySelectorAll('.qlist li:not([hidden]):not([data-state="answered"])').length)) !== 0) fail('state filter did not filter');
  await qs.locator('.state-filter button[data-state="all"]').click();
  if ((await shown()) !== firstPage) fail('state filter did not reset');
  else console.log('ok   archive state filter: ' + answered + ' answered of ' + total);

  // Long reference pages fold into sections on a phone; the contents link opens its section.
  const fp = await ctx.newPage();
  await fp.goto('file://' + path.join(root, 'methods.html'));
  const btns = await fp.locator('.fold-btn').count();
  const closed = await fp.locator('.fold-btn[aria-expanded="false"]').count();
  if (btns < 4 || closed < 1) fail('methods.html did not fold into sections on a phone');
  else {
    await fp.locator('.toc summary').click();
    await fp.locator('.toc a').last().click();
    const opened = await fp.evaluate(() => { const h = document.getElementById(location.hash.slice(1)); const n = h && h.nextElementSibling; return !!n && !n.hidden; });
    if (!opened) fail('contents link did not open its folded section');
    else console.log('ok   methods: ' + btns + ' folded sections on a phone, contents link opens one');
  }

  const noJs = await browser.newContext({ javaScriptEnabled: false });
  const n1 = await noJs.newPage();
  await n1.goto('file://' + path.join(root, 'index.html'));
  if (await (await n1.locator('.theme-toggle').count()) > 0 && (await n1.locator('.theme-toggle').first().isVisible())) fail('toggle visible without JavaScript');
  if (!/09:30 UTC/.test(await n1.locator('.lock-countdown').textContent())) fail('static lock text missing');
  if (nExamples) {
    if (await n1.locator('.fa-pick').first().isVisible()) fail('unusable prediction control without JavaScript');
    await n1.locator('.fa-result summary').first().click();
    if (!await n1.locator('.fa-answers').first().isVisible()) fail('record not available without JavaScript');
  }
  await n1.goto('file://' + path.join(root, 'questions', 'index.html'));
  if (await n1.locator('#qsearch').isVisible()) fail('search visible without JavaScript');
  console.log('ok   without JavaScript: static lock text, no toggle, no search box');
  const p2 = await noJs.newPage();
  await p2.goto(url);
  if (await p2.locator('#game').isVisible()) fail('game shown without JavaScript');
  if (!(await p2.locator('.game-static').isVisible())) fail('static fallback hidden without JavaScript');
  console.log('ok   without JavaScript: the static table is shown');

  // T203: no top-level page may scroll sideways at phone or laptop width.
  const fs = require('fs');
  const tops = fs.readdirSync(root).filter((f) => f.endsWith('.html') && f !== '404.html');
  // one question page too: its line chart has a phone layout of its own (names with % need no escaping here)
  const qdir = path.join(root, 'questions');
  const qpage = fs.existsSync(qdir) && fs.readdirSync(qdir).find((f) => f.endsWith('.html') && f !== 'index.html' && !f.includes('%'));
  if (qpage) tops.push('questions/' + qpage);
  for (const width of [390, 1366]) {
    const wctx = await browser.newContext({ viewport: { width, height: 800 } });
    const wp = await wctx.newPage();
    const wide = [];
    for (const f of tops) {
      await wp.goto('file://' + path.join(root, f));
      const [sw, iw] = await wp.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
      if (sw > iw) wide.push(`${f} (${sw} > ${iw})`);
    }
    // chart text: inside its own picture, and readable (at least 11 px as rendered)
    const bad = [];
    for (const f of tops) {
      await wp.goto('file://' + path.join(root, f));
      const issues = await wp.evaluate(() => {
        const out = [];
        document.querySelectorAll('svg').forEach((svg) => {
          const box = svg.getBoundingClientRect();
          if (box.width === 0) return; // the layout the CSS hides
          const vb = svg.viewBox.baseVal;
          if (!vb || !vb.width) return;
          const scale = box.width / vb.width;
          svg.querySelectorAll('text').forEach((t) => {
            const px = parseFloat(getComputedStyle(t).fontSize) * scale;
            const b = t.getBBox();
            if (px < 10.5) out.push(`${t.textContent.slice(0, 18)} is ${px.toFixed(1)}px`);
            if (!t.hasAttribute('transform') && (b.x < -1 || b.x + b.width > vb.width + 1)) out.push(`${t.textContent.slice(0, 18)} leaves the picture`);
          });
        });
        return out;
      });
      if (issues.length) bad.push(`${f}: ${issues.slice(0, 3).join('; ')}`);
    }
    if (bad.length) fail(`chart text at ${width}px: ${bad.join(' | ')}`);
    else console.log(`ok   chart text readable and inside its picture at ${width}px`);
    if (wide.length) fail(`page wider than the viewport at ${width}px: ${wide.join(', ')}`);
    else console.log(`ok   no horizontal page scroll at ${width}px (${tops.length} pages)`);
    await wctx.close();
  }

  // T313: Ask the Arena over http (fetch of chat/pack.json does not work from file://): a refusal,
  // a document answer, and no request outside the site's own origin.
  {
    const http = require('http');
    const fsx = require('fs');
    const server = http.createServer((req, res) => {
      const f = path.join(root, decodeURIComponent(req.url.split('?')[0]));
      if (!f.startsWith(root) || !fsx.existsSync(f) || fsx.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
      res.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.json') ? 'application/json' : 'text/html' });
      res.end(fsx.readFileSync(f));
    });
    await new Promise((r) => server.listen(0, '127.0.0.1', r));
    const base = 'http://127.0.0.1:' + server.address().port;
    const cctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
    const cp = await cctx.newPage();
    const foreign = [];
    cp.on('request', (r) => { if (!r.url().startsWith(base)) foreign.push(r.url()); });
    const cerrors = [];
    cp.on('pageerror', (e) => cerrors.push(String(e)));
    await cp.goto(base + '/ask.html');
    await cp.waitForSelector('#ask-examples button');
    const ask = async (text) => {
      const before = await cp.locator('.ask-msg.bot').count();
      await cp.fill('#ask-input', text);
      await cp.keyboard.press('Enter');
      await cp.waitForFunction((n) => document.querySelectorAll('.ask-msg.bot').length > n, before);
      return (await cp.locator('.ask-msg.bot').last().innerText());
    };
    const refusal = await ask('What will be the price of Google stock on 24 Nov?');
    if (!/not advice/.test(refusal)) fail('chat did not refuse a stock question: ' + refusal.slice(0, 80));
    else console.log('ok   chat refuses a stock question');
    const docs = await ask('How is the Brier score computed?');
    if (!/Tier 1/.test(docs) || !/\[docs\//.test(docs)) fail('chat did not answer from the documents with a citation: ' + docs.slice(0, 120));
    else console.log('ok   chat answers a method question with a citation');
    // tier 2 box: hidden without WebGPU, shown with it; nothing is fetched before the click
    await cp.waitForTimeout(500);
    if (await cp.locator('#ask-llm').isVisible()) fail('tier 2 box is visible without a WebGPU adapter');
    else console.log('ok   tier 2 box stays hidden without WebGPU');
    const gctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
    await gctx.addInitScript(() => { Object.defineProperty(navigator, 'gpu', { value: { requestAdapter: async () => ({}) }, configurable: true }); });
    const gp = await gctx.newPage();
    const gforeign = [];
    gp.on('request', (r) => { if (!r.url().startsWith(base)) gforeign.push(r.url()); });
    await gp.goto(base + '/ask.html');
    await gp.waitForSelector('#ask-examples button');
    await gp.waitForSelector('#ask-llm-load', { state: 'visible', timeout: 3000 }).catch(() => undefined);
    if (!(await gp.locator('#ask-llm-load').isVisible())) fail('tier 2 button not shown with WebGPU');
    else console.log('ok   tier 2 button shown with WebGPU');
    if (gforeign.length) fail('tier 2 fetched before the click: ' + gforeign.join(', '));
    else console.log('ok   tier 2 downloads nothing before the click');
    await gctx.close();
    if (foreign.length) fail('chat made requests outside the site: ' + foreign.join(', '));
    else console.log('ok   chat makes no request outside the site');
    if (cerrors.length) fail('chat page errors: ' + cerrors.join(' | '));
    const live = await cp.locator('#ask-log').getAttribute('aria-live');
    if (live !== 'polite') fail('chat log is not a polite live region');
    await cctx.close();
    server.close();
  }

  await browser.close();
  console.log(process.exitCode ? 'play: FAIL' : 'play: PASS');
})();
