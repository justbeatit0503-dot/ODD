#!/usr/bin/env node
// Screenshot web pages for a deck.
// usage: node shoot.js <outdir> <targets.json> [--failed]
//   targets.json: [["name","https://...", {"wait":8000,"scrollTo":"text in headline","width":1280}], ...]
//   --failed : also print hosts whose requests failed (usually blocked CDNs)
const { chromium } = require('playwright');
const fs = require('fs');
const [outdir, tfile] = process.argv.slice(2);
const showFailed = process.argv.includes('--failed');
const targets = JSON.parse(fs.readFileSync(tfile, 'utf8'));
fs.mkdirSync(outdir, { recursive: true });
(async () => {
  const b = await chromium.launch();
  const failed = new Set();
  for (const [name, url, opt = {}] of targets) {
    const ctx = await b.newContext({ viewport: { width: opt.width || 1280, height: opt.height || 900 }, deviceScaleFactor: 2, locale: 'ko-KR',
      userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36' });
    const p = await ctx.newPage();
    p.on('requestfailed', r => { try { failed.add(new URL(r.url()).host); } catch (e) {} });
    try {
      await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
      await p.waitForTimeout(opt.wait || 8000);
      // remove dialogs, cookie banners, fixed/sticky bars
      await p.evaluate(() => {
        document.querySelectorAll('[role=dialog],[class*=modal],[class*=Modal],[id*=cookie],[class*=cookie]').forEach(e => e.remove());
        for (const e of document.querySelectorAll('*')) { const s = getComputedStyle(e).position; if (s === 'fixed' || s === 'sticky') e.style.display = 'none'; }
        document.body.style.overflow = 'auto';
      });
      if (opt.scrollTo) {
        await p.evaluate(t => {
          const e = [...document.querySelectorAll('h1,h2,h3,p,div,span')].find(x => x.children.length < 3 && x.innerText && x.innerText.includes(t) && x.innerText.length < 160);
          if (e) window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 70);
        }, opt.scrollTo);
        await p.waitForTimeout(2500);
      }
      await p.screenshot({ path: `${outdir}/${name}.png` });
      console.log('ok  ', name, '|', (await p.title()).slice(0, 70));
    } catch (e) { console.log('FAIL', name, e.message.split('\n')[0]); }
    await ctx.close();
  }
  if (showFailed) console.log('\nfailed hosts (consider allowing only asset CDNs, not trackers):\n' + [...failed].sort().join('\n'));
  await b.close();
})();
