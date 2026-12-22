// Plays one round of "Can you beat the AI?" in Chromium (T130), checks the page without
// JavaScript, and checks that no request leaves the site. Usage: node tools/a11y/play.js site
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
const { serve } = require('./serve');

function fail(msg) { console.error('FAIL ' + msg); process.exitCode = 1; }

(async () => {
  const root = path.resolve(process.argv[2] || 'site');
  const server = await serve(root);
  const site = `http://127.0.0.1:${server.address().port}/`;
  const url = site + 'play.html';
  const browser = await chromium.launch();

  const ctx = await browser.newContext({ viewport: { width: 390, height: 900 } });
  const page = await ctx.newPage();
  const outside = [];
  const sent = [];
  page.on('request', (r) => {
    sent.push(r.url() + ' ' + (r.postData() || '') + ' ' + JSON.stringify(r.headers()));
    if (!r.url().startsWith(site)) outside.push(r.url());
  });
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto(url, { waitUntil: 'networkidle' });
  if (!(await page.locator('#game').isVisible())) fail('game not shown with JavaScript on');
  const days = await page.locator('#game-day option').evaluateAll((os) => os.map((o) => o.value));
  if (!days.length) {
    console.log('skip game: no round in this build');
  } else {
    const rounds = days.map((d) => JSON.parse(fs.readFileSync(path.join(root, 'data/play', d + '.json'), 'utf8')));
    // a round with an answer and, if there is one, a round with an open question
    const played = [rounds.find((r) => r.questions.some((q) => q.outcome !== null)), rounds.find((r) => r.questions.some((q) => q.state === 'open'))];
    for (const round of [...new Set(played.filter(Boolean))]) {
      if (await page.locator('#game-day').inputValue() !== round.day) await page.selectOption('#game-day', round.day);
      await page.waitForFunction((t) => document.querySelector('.game-title').textContent === t, round.questions[0].title);
      const mine = round.questions.map((_, i) => 61 + 7 * i % 37);
      for (const [i, q] of round.questions.entries()) {
        const before = await page.locator('.game-card').innerText();
        if (!await page.locator('.game-chart svg:visible').count()) fail(`${q.id}: no chart before the guess`);
        if (/The answer was|Brier score/.test(before)) fail(`${q.id}: the answer shows before the guess`);
        await page.locator('#game-p').fill(String(mine[i]));
        await page.click('.game-lock');
        const reveal = await page.locator('.game-reveal').innerText();
        const want = q.state === 'void' ? /Void/ : q.outcome === null ? /Still open. The answer is due after \d{4}/ : q.outcome ? /The answer was YES/ : /The answer was NO/;
        if (!want.test(reveal)) fail(`${q.id}: reveal says ${reveal.slice(0, 80)}`);
        if (!reveal.includes(mine[i] + '%') || !reveal.includes('ML model')) fail(`${q.id}: reveal without the numbers`);
        await page.click('.game-next');
      }
      const link = await page.locator('#game-link').inputValue();
      if (!link.endsWith(`play.html#day=${round.day}&p=${mine.join('-')}`)) fail('personal link: ' + link);
      const head = await page.locator('#game-done-h').textContent();
      const again = await ctx.newPage();
      again.on('request', (r) => sent.push(r.url() + ' ' + JSON.stringify(r.headers())));
      await again.goto(link, { waitUntil: 'networkidle' });
      if (await again.locator('#game-done-h').textContent() !== head) fail('the personal link shows another result');
      if (!/cannot check who typed them/.test(await again.locator('.game-note').textContent())) fail('personal link without its label');
      await again.close();
      const text = await page.locator('#game-text').inputValue();
      if (text.includes('p=') || !text.includes('practice')) fail('result text: ' + text);
      if (sent.some((a) => a.includes(mine.join('-')) || a.includes('p=' + mine[0]))) fail('the numbers were sent in a request');
      console.log(`ok   game: round of ${round.day} played, personal link reopened, numbers in no request`);
    }
    await page.goto(url + '#day=1999-01-01&p=5-five', { waitUntil: 'networkidle' });
    await page.reload({ waitUntil: 'networkidle' });
    if (!await page.locator('.game-card').isVisible() || await page.locator('#game-day').inputValue() !== days[0]) fail('a wrong link does not open the newest round');
    await page.route('**/data/play/*', (r) => r.abort());
    await page.reload({ waitUntil: 'networkidle' });
    if (!await page.locator('.game-static').isVisible() || await page.locator('.game-card').isVisible()) fail('no plain list when a round does not load');
    await page.unroute('**/data/play/*');
    console.log('ok   game: a wrong link opens the newest round; the plain list shows when a round does not load');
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
      if (y !== '' && !(await proof.locator('.fa-proof a[href="#all-forecasts"]').count())) fail('missing score link');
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
  // A wider fallback font (no Inter on the visitor's system) must never put the nav on top of the search button.
  for (const w of [1200, 1280, 1366]) {
    await home.setViewportSize({ width: w, height: 800 });
    await home.addStyleTag({ content: '*{font-family:"DejaVu Sans",sans-serif!important}' });
    const hit = await home.evaluate(() => {
      const t = document.querySelector('.site-header .finder-open');
      if (!t) return 'none';
      const r = t.getBoundingClientRect();
      const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return e && (e === t || t.contains(e)) ? 'ok' : (e ? e.tagName : 'null');
    });
    const sw = await home.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (hit !== 'ok') fail('search button covered at ' + w + ' px with a wide fallback font by ' + hit);
    else if (sw > 0) fail('page scrolls sideways at ' + w + ' px with a wide fallback font');
    else console.log('ok   header at ' + w + ' px with a wide fallback font');
  }
  await home.setViewportSize({ width: 1200, height: 800 });
  // The archive (T620): the newest days are plain links, the search covers every question.
  const qs = await ctx.newPage();
  const asked = [];
  qs.on('request', (r) => asked.push(r.url()));
  const archive = site + 'questions/index.html';
  await qs.goto(archive);
  const listed = await qs.locator('.fa-days .qlist li').count();
  if (asked.some((u) => u.includes('questions-index.json'))) fail('the archive loads its index before a search');
  const index = JSON.parse(require('fs').readFileSync(path.join(root, 'data', 'questions-index.json'), 'utf8'));
  const every = index.days.flatMap(([, list]) => list);
  const total = every.length;
  const rows = qs.locator('.fa-results .qlist li');
  const status = qs.locator('.qsearch-count');
  const settled = async (text) => {
    try { await status.filter({ hasText: text }).waitFor({ timeout: 5000 }); return true; } catch { return false; }
  };
  const hash = () => new URLSearchParams(new URL(qs.url()).hash.slice(1));
  await qs.locator('#qsearch').fill('zzzz-no-match');
  if (!await settled('No matches') || await rows.count()) fail('search did not filter');
  await qs.locator('.fa-reset').click();
  if (await qs.locator('.fa-results').isVisible() || !await qs.locator('.fa-days').isVisible() || new URL(qs.url()).hash) fail('clear did not bring the list back');
  const id = every[total - 1][0];
  await qs.locator('#qsearch').fill(id);
  if (!await settled('1–1 of 1 question') || await rows.count() !== 1) fail('ID search for the oldest question');
  if (asked.some((u) => u.includes('zzzz') || u.split('/').pop().includes(id))) fail('the search text was sent in a request');
  if (hash().get('q') !== id) fail('the search is not in the address');
  if (!await qs.locator('.fa-topics a').first().evaluate((a, q) => new URLSearchParams(a.hash.slice(1)).get('q') === q, id)) fail('topic link dropped search');
  await qs.reload();
  if (!await settled('1–1 of 1 question') || (await qs.locator('#qsearch').inputValue()) !== id) fail('archive share link');
  const found = await rows.locator('a').first().evaluate((a) => a.href);
  if ((await qs.request.get(found)).status() !== 200) fail('a search result leads nowhere: ' + found);
  await qs.locator('.fa-reset').click();
  const answered = every.filter((q) => q[3] === 'yes' || q[3] === 'no').length;
  await qs.locator('.state-filter button[data-state="answered"]').click();
  if (!await settled(answered ? `of ${answered} question` : 'No matches')) fail('state filter');
  if (await qs.locator('.fa-results li:not([data-state="answered"])').count()) fail('state filter kept other states');
  // links shared before T620 kept the search after "?"
  await qs.goto(site + 'questions/index.html?q=e&state=answered');
  const old = every.filter((q) => (q[3] === 'yes' || q[3] === 'no')).length;
  if (!await settled(/of \d+ question/) || await rows.count() !== Math.min(25, old) || new URL(qs.url()).search || hash().get('state') !== 'answered') fail('old share link');
  if (total > 25) {
    const first = () => rows.locator('a').first().getAttribute('href');
    await qs.goto(site + 'questions/index.html?page=2');
    if (!await settled(`26–${Math.min(50, total)} of ${total}`) || hash().get('page') !== '2') fail('old link to page 2');
    const second = await first();
    await qs.locator('.fa-prev').click();
    if (!await settled(`1–25 of ${total}`) || (await first()) === second) fail('previous archive page');
    const pages = Math.ceil(total / 25);
    await qs.locator('.fa-pages select').selectOption(String(pages));
    if (!await settled(`–${total} of ${total}`) || await rows.count() !== (total % 25 || 25) || !await qs.locator('.fa-next').isDisabled()) fail('last archive page');
    console.log('ok   archive: pages, old links');
  }
  console.log(`ok   archive: ${listed} questions listed, search covers ${total}, ${answered} answered`);
  await qs.close();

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
  if (await n1.locator('.finder-open').isVisible()) fail('page search visible without JavaScript');
  if (!/09:30 UTC/.test(await n1.locator('.lock-countdown').textContent())) fail('static lock text missing');
  if (nExamples) {
    if (await n1.locator('.fa-pick').first().isVisible()) fail('unusable prediction control without JavaScript');
    await n1.locator('.fa-result summary').first().click();
    if (!await n1.locator('.fa-answers').first().isVisible()) fail('record not available without JavaScript');
  }
  await n1.goto('file://' + path.join(root, 'questions', 'index.html'));
  if (await n1.locator('#qsearch').isVisible()) fail('search visible without JavaScript');
  console.log('ok   without JavaScript: static lock text, no control that needs a script');
  const p2 = await noJs.newPage();
  await p2.goto(url);
  if (await p2.locator('#game').isVisible()) fail('game shown without JavaScript');
  if (!(await p2.locator('.game-static').isVisible())) fail('static fallback hidden without JavaScript');
  console.log('ok   without JavaScript: the static table is shown');

  // T624: the visitor forges a copy of one sealed day; the same rules as `ledger verify` judge it.
  const cheat = await ctx.newPage();
  const loaded = [];
  cheat.on('request', (r) => loaded.push(r.url()));
  cheat.on('pageerror', (e) => fail('record check error ' + String(e)));
  await cheat.goto(site + 'guide.html', { waitUntil: 'networkidle' });
  if (!await cheat.locator('#cheat-lab').count()) {
    console.log('skip record check: no sealed day with two later days in this build');
  } else {
    if (loaded.some((u) => u.includes('record-check'))) fail('the sealed day loads before a click');
    const expect = async (what, bad) => {
      const text = await cheat.locator('.rc-verdict').textContent();
      const failed = await cheat.locator('[data-check]').evaluateAll((cs) => cs.filter((c) => !c.textContent.includes('passes')).map((c) => c.dataset.check));
      if (failed.join() !== bad) fail(`record check, ${what}: failing "${failed.join()}", expected "${bad}"`);
      return text;
    };
    const press = async (sel) => {
      const before = await cheat.locator('.rc-verdict').textContent();
      await cheat.click(sel);
      await cheat.waitForFunction((t) => document.querySelector('.rc-verdict').textContent !== t, before);
    };
    await cheat.click('.rc-load');
    await cheat.waitForFunction(() => document.querySelector('.rc-verdict').textContent !== '');
    await expect('untouched', '');
    for (const what of ['probability', 'delete', 'add']) {
      await press(`[data-forge="${what}"]`); await expect(what, 'files');
      await press('.rc-seal'); await expect(what + ', day sealed again', 'next');
      await press('.rc-later');
      if (!/cannot stop someone who rewrites everything/.test(await expect(what + ', all rewritten', ''))) fail('record check: no honest end');
      await press('.rc-reset');
    }
    await press('[data-forge="time"]'); await expect('time', 'files,lock');
    await press('.rc-seal'); await press('.rc-later'); await expect('time, all rewritten', 'lock');
    console.log('ok   record check: each forgery fails the expected checks, and a full rewrite is explained');
  }
  await cheat.close();

  // T625: a recorded agent run steps forward; without a click every step is visible.
  const run = await ctx.newPage();
  run.on('pageerror', (e) => fail('agent run error ' + String(e)));
  await run.goto(site + 'llm-engineering.html', { waitUntil: 'networkidle' });
  if (!await run.locator('[data-run] .run-next').count()) {
    console.log('skip agent run: no featured run with two steps in this build');
  } else {
    const later = () => run.locator('[data-run]').first().locator('.run-later').count();
    const total = await run.locator('[data-run]').first().locator('.run-step').count();
    if (await later()) fail('agent run: steps are faded before a click');
    await run.click('.run-next');
    if (await later() !== total - 1) fail('agent run: Next does not start at the first step');
    await run.click('.run-play');
    await run.waitForFunction(() => /Step [3-9]|Step 2 of 2/.test(document.querySelector('.run-status').textContent));
    await run.emulateMedia({ reducedMotion: 'reduce' }); await run.reload();
    if (await run.locator('.run-play').first().isVisible()) fail('agent run: Play shows although motion is reduced');
    if (!await run.locator('.run-next').first().isVisible()) fail('agent run: no Next with reduced motion');
    console.log('ok   agent run: next, play and reduced motion');
  }
  await run.close();

  // T626: the what-if sliders start at the published number and follow the visitor.
  const wi = await ctx.newPage();
  wi.on('pageerror', (e) => fail('what-if error ' + String(e)));
  const slide = async (sel, value) => { await wi.locator(sel).evaluate((x, v) => { x.value = v; x.dispatchEvent(new Event('input')); }, String(value)); };
  const withTool = fs.readdirSync(path.join(root, 'questions')).find((f) => f.startsWith('power-') && fs.readFileSync(path.join(root, 'questions', f), 'utf8').includes('threshold-tool'));
  if (!withTool) console.log('skip threshold slider: no published distribution in this build');
  else {
    await wi.goto(site + 'questions/' + encodeURIComponent(withTool), { waitUntil: 'networkidle' });
    const p = () => wi.locator('#wi-p').textContent();
    const real = (await wi.locator('section:has(#what-if) tr.rowhl td').textContent()).trim();
    if (await p() !== real) fail(`threshold slider starts at ${await p()}, the table says ${real}`);
    await slide('#wi-x', await wi.locator('#wi-x').getAttribute('max'));
    if (await p() === real) fail('threshold slider does not move the chance');
    console.log('ok   threshold slider starts at the published chance and moves it');
  }
  await wi.goto(site + 'case-study.html', { waitUntil: 'networkidle' });
  if (!await wi.locator('#load-tool').count()) console.log('skip load slider: no run with an LLM in this build');
  else {
    await slide('#load-x', 0);
    if (!/1×/.test(await wi.locator('#load-n').textContent())) fail('load slider does not start at 1');
    await slide('#load-x', 300);
    if (!/limits? broken/.test(await wi.locator('#load-said').textContent())) fail('load slider: nothing breaks at 1,000 times');
    console.log('ok   load slider: ' + await wi.locator('#load-said').textContent() + ' at 1,000 times');
  }
  await wi.close();

  // T627: ask.html#q= asks a question; the text is inserted as text and appears in no request.
  const link = await ctx.newPage();
  const askedFor = [];
  link.on('request', (r) => askedFor.push(r.url()));
  link.on('pageerror', (e) => fail('ask link error ' + String(e)));
  await link.goto(site + 'ask.html#q=' + encodeURIComponent('How does the AI agent work? <img src=x onerror=zzqq()>'), { waitUntil: 'networkidle' });
  await link.waitForSelector('#ask-log .ask-msg.user');
  if (!(await link.locator('#ask-log .ask-msg.user').textContent()).includes('<img src=x')) fail('ask link: the question is not shown as text');
  if (await link.locator('#ask-log .user img').count()) fail('ask link: the question became HTML');
  if (askedFor.some((u) => /zzqq|agent%20work/.test(u))) fail('ask link: the question was sent in a request');
  await link.evaluate(() => { location.hash = '#q=Who+is+winning%3F'; });
  await link.waitForFunction(() => document.querySelectorAll('#ask-log .ask-msg.user').length === 2);
  await link.close();
  console.log('ok   ask link: asks, stays text, and is sent nowhere');

  // T203: no top-level page may scroll sideways at phone or laptop width.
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
    const docs = await ask('What is a day-block bootstrap interval?');
    if (!/Tier 1/.test(docs) || !/\[docs\//.test(docs)) fail('chat did not answer from the documents with a citation: ' + docs.slice(0, 120));
    else console.log('ok   chat answers a method question with a citation');
    // T617: a short answer leads to its page; an uncertain one offers close questions to click
    await ask('Is there an API?');
    const more = cp.locator('.ask-msg.bot').last().locator('a[href="api.html"]');
    if (await more.count() !== 1) fail('a short answer has no link to its page');
    await ask('Which GitHub Actions runner minutes are left?');
    const close = cp.locator('.ask-msg.bot').last().locator('.ask-examples button');
    if (!await close.count()) fail('an uncertain answer offers no close question');
    else {
      const title = await close.first().innerText();
      const n = await cp.locator('.ask-msg.bot').count();
      await close.first().click();
      await cp.waitForFunction((k) => document.querySelectorAll('.ask-msg.bot').length > k, n);
      if (!(await cp.locator('.ask-msg.bot').last().innerText()).includes('Short answer to "' + title + '"')) fail('a close question did not get its short answer');
      else console.log('ok   chat: short answers lead to a page, close questions are one click away');
    }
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
  server.close();
  console.log(process.exitCode ? 'play: FAIL' : 'play: PASS');
})();
