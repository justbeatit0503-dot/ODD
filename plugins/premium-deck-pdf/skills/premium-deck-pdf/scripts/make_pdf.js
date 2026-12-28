#!/usr/bin/env node
// Print the deck to a 1920x1080 PDF after fonts and SVG drawings are ready.
// usage: node make_pdf.js <index.html> <out.pdf>
const { chromium } = require('playwright');
const path = require('path');
const [html, out] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto('file://' + path.resolve(html));
  await p.waitForFunction(() => document.body.dataset.ready === '1', null, { timeout: 30000 });
  await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(1000);
  await p.pdf({ path: out, width: '1920px', height: '1080px', printBackground: true, preferCSSPageSize: true });
  console.log('pdf ->', out);
  await b.close();
})();
