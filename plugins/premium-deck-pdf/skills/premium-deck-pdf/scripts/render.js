#!/usr/bin/env node
// Render each <section class="page"> of a deck to PNG for visual QA.
// usage: node render.js <index.html> <outdir> [id1,id2,...]
const { chromium } = require('playwright');
const path = require('path'); const fs = require('fs');
const [html, outdir, only] = process.argv.slice(2);
fs.mkdirSync(outdir, { recursive: true });
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const errs = [];
  p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  p.on('pageerror', e => errs.push(e.message));
  await p.goto('file://' + path.resolve(html));
  await p.waitForFunction(() => document.body.dataset.ready === '1', null, { timeout: 30000 }).catch(() => errs.push('data-ready never set'));
  await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(800);
  const ids = only ? only.split(',') : await p.$$eval('section.page', s => s.map(x => x.id));
  for (const id of ids) { const e = await p.$('#' + id); await e.screenshot({ path: `${outdir}/pv_${id}.png` }); }
  console.log(`rendered ${ids.length} pages -> ${outdir}`);
  console.log('console errors:', errs.join(' | ') || 'none');
  await b.close();
})();
