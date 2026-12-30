// Print one built page to a PDF. Usage: node tools/a11y/pdf.js SITE_DIR PAGE OUT.pdf
// The site header, navigation and footer are hidden so the PDF is just the page's content.
// The closed "Details" parts are left out too: they stay on the page, and the PDF stays one page.
const path = require('path');
const { chromium } = require('playwright');
(async () => {
  const [root, page, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const p = await browser.newPage();
  await p.goto('file://' + path.resolve(root, page));
  await p.addStyleTag({ content: 'header.site-header, footer, nav, .skip-link, main details.faq, main h2:has(+ details.faq) { display: none !important; } body { background: #fff !important; }' });
  await p.pdf({ path: out, format: 'A4', printBackground: true, scale: 0.62, margin: { top: '16mm', bottom: '16mm', left: '14mm', right: '14mm' } });
  await browser.close();
})();
