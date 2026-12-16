// Render tools/og/card.html to src/arena/site/static/og.png at 1200x630 (T592).
// Usage: NODE_PATH=tools/a11y/node_modules node tools/og/render.js
const path = require('path');
const { chromium } = require('playwright');
(async () => {
  const root = path.resolve(__dirname, '..', '..');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
  await page.goto('file://' + path.join(__dirname, 'card.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(root, 'src/arena/site/static/og.png') });
  await browser.close();
})();
