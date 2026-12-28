#!/usr/bin/env node
// 쪽(section.page)마다 글자·상자의 겹침과 넘침을 재고, 한 건이라도 있으면 종료 코드 1을 돌려준다.
// 눈으로는 수십 쪽의 겹침을 놓치므로, 사람에게 보이기 전에 0건을 확인하는 장치다.
// usage: NODE_PATH="$(npm root -g)" node layout_check.js <index.html> [--min-font 14.9] [--only p3,p7] [--box '.card,.cell']
// 약속(템플릿 kit.py가 이 이름을 쓴다): 꼬리말 .ft · 칸 .card/.step/.box/[data-box](글이 그 안에 있어야 하는 모든 상자. 다른 이름을 쓰면 --box로 알려 준다) · 이름표 상자 rect.tg(바로 다음 형제가 그 글자)
//   · 막대 rect.br · 근거 모양 .gl · 겹쳐도 되는 글자 data-ok="1"
const { chromium } = require('playwright'); const path = require('path');
const args = process.argv.slice(2); const file = args[0];
const opt = k => { const i = args.indexOf(k); return i > 0 ? args[i + 1] : null; };
const MINF = parseFloat(opt('--min-font') || '14.9'); const BOX = opt('--box') || '.card,.step,.box,[data-box]'; const ONLY = (opt('--only') || '').split(',').filter(Boolean);
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text()); });
  await p.goto('file://' + path.resolve(file)); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(800);
  const r = await p.evaluate(([MINF, ONLY, BOX]) => {
    const out = []; let nText = 0;
    const hit = (a, c, pad) => Math.min(a.right, c.right) - Math.max(a.left, c.left) > pad && Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top) > pad;
    for (const s of document.querySelectorAll('section.page')) {
      if (ONLY.length && !ONLY.includes(s.id)) continue;
      const S = s.getBoundingClientRect(); const id = s.id || ('#' + [...s.parentNode.children].indexOf(s));
      const ft = s.querySelector('.ft'); const ftTop = ft ? ft.getBoundingClientRect().top - S.top - 24 : S.height - 76;   // 본문은 꼬리말 위 24px 안으로 들어가지 않는다
      // 글자 조각(줄 단위). 위아래 여백을 깎아 줄 사이가 닿는 것은 겹침으로 세지 않는다.
      const T = [];
      const add = (q, txt, el, k) => { if (q.width > 1 && q.height > 1) T.push({ l: q.left, r: q.right, t: q.top + q.height * k, b: q.bottom - q.height * k, x: txt.trim().slice(0, 28), el }); };
      const w = document.createTreeWalker(s, NodeFilter.SHOW_TEXT); let n;
      while (n = w.nextNode()) {
        if (!n.textContent.trim()) continue; const pe = n.parentElement;
        if (pe.closest('svg')) { const te = pe.closest('text'); if (te && te.firstChild === n) add(te.getBoundingClientRect(), te.textContent, te, .2); continue; }
        const g = document.createRange(); g.selectNodeContents(n); for (const q of g.getClientRects()) add(q, n.textContent, pe, .18);
      }
      nText += T.length;
      for (const a of T) {
        if (a.l < S.left - 1 || a.r > S.right + 1 || a.t < S.top - 1 || a.b > S.bottom + 1) out.push([id, '쪽 밖', a.x]);
        const sv = a.el.closest('svg'); if (sv) { const v = sv.getBoundingClientRect(); if (a.l < v.left - 2 || a.r > v.right + 2 || a.t < v.top - 2 || a.b > v.bottom + 2) out.push([id, '그림 밖', a.x]); }
        const c = a.el.closest(BOX); if (c) { const v = c.getBoundingClientRect(); if (a.r > v.right - 4 || a.b > v.bottom - 4 || a.l < v.left + 2) out.push([id, '카드 넘침', a.x]); }
        if (!a.el.closest('.ft') && a.b - S.top > ftTop) out.push([id, '꼬리말 침범', a.x]);
      }
      for (let i = 0; i < T.length; i++) for (let j = i + 1; j < T.length; j++) {
        const a = T[i], c = T[j]; if (a.el === c.el || a.el.dataset.ok || c.el.dataset.ok) continue;
        if (hit({ left: a.l, right: a.r, top: a.t, bottom: a.b }, { left: c.l, right: c.r, top: c.t, bottom: c.b }, 2)) out.push([id, '글자 겹침', a.x + ' <> ' + c.x]);
      }
      // 상자끼리(포함 관계가 아닌데 겹침)
      const C = [...s.querySelectorAll(BOX)];
      for (let i = 0; i < C.length; i++) for (let j = i + 1; j < C.length; j++) {
        if (C[i].contains(C[j]) || C[j].contains(C[i])) continue;
        if (hit(C[i].getBoundingClientRect(), C[j].getBoundingClientRect(), 2)) out.push([id, '상자 겹침', C[i].textContent.trim().slice(0, 16) + ' <> ' + C[j].textContent.trim().slice(0, 16)]);
      }
      // 그림 속 사각형(칩·띠) 안에서 시작한 글이 오른쪽 밖으로 나감
      const R = [...s.querySelectorAll('svg rect')].map(e => e.getBoundingClientRect()).filter(q => q.width > 40 && q.height > 20 && q.width < S.width * .8);
      for (const e of s.querySelectorAll('svg text')) {
        const q = e.getBoundingClientRect(); if (!q.width) continue; const cx = q.left + 3, cy = q.top + q.height / 2;
        const home = R.filter(c => cx >= c.left && cx <= c.right && cy >= c.top && cy <= c.bottom && c.height < q.height * 4).sort((a, c) => a.width * a.height - c.width * c.height)[0];
        if (home && q.right - home.right > 2) out.push([id, '사각형 밖', e.textContent.trim().slice(0, 28)]);
      }
      // 이름표 상자가 남의 글자를 덮음
      for (const rc of s.querySelectorAll('rect.tg')) {
        const q = rc.getBoundingClientRect(), own = rc.nextElementSibling;
        for (const a of T) { if (a.el === own) continue; if (hit(q, { left: a.l, right: a.r, top: a.t, bottom: a.b }, 2)) out.push([id, '이름표가 덮음', (own ? own.textContent : '') + ' > ' + a.x]); }
      }
      // 근거 모양(.gl)이 글자를 덮음
      for (const gl of s.querySelectorAll('.gl')) {
        const q = gl.getBoundingClientRect();
        for (const a of T) if (!gl.contains(a.el) && hit(q, { left: a.l, right: a.r, top: a.t, bottom: a.b }, 1)) out.push([id, '모양이 글자를 덮음', a.x]);
      }
      // 글자가 막대 위에 얹힘
      const BR = [...s.querySelectorAll('rect.br')].map(e => e.getBoundingClientRect());
      for (const e of s.querySelectorAll('svg text')) {
        if (e.dataset.ok || (e.previousElementSibling && e.previousElementSibling.matches('rect.tg'))) continue; const q = e.getBoundingClientRect(); const qq = { left: q.left, right: q.right, top: q.top + q.height * .25, bottom: q.bottom - q.height * .25 };
        if (BR.some(bq => hit(qq, bq, 3))) out.push([id, '막대 위 글자', e.textContent.slice(0, 20)]);
      }
      // 작은 글자(화면 배율을 곱한 실제 크기)
      let small = 0;
      // 기호 한 글자(근거 모양 속 ? 등)는 읽는 글자가 아니므로 세지 않는다
      for (const e of s.querySelectorAll('svg text')) { if (e.closest('.gl') || e.textContent.trim().length <= 1) continue; const m = e.getCTM(); const f = parseFloat(getComputedStyle(e).fontSize) * (m ? m.a : 1); if (f < MINF) small++; }
      for (const e of s.querySelectorAll('div,span,p,li,td,th,b,i,em,strong')) { if (e.closest('svg') || !e.childNodes.length || ![...e.childNodes].some(c => c.nodeType === 3 && c.textContent.trim())) continue; if (parseFloat(getComputedStyle(e).fontSize) < MINF) small++; }
      if (small) out.push([id, '작은 글자', small + '개']);
    }
    return { nText, out: [...new Set(out.map(x => x.join('  |  ')))] };
  }, [MINF, ONLY, BOX]);
  console.log(`글자 조각 ${r.nText} · 문제 ${r.out.length}건 · 콘솔 오류 ${errs.length}건`);
  r.out.forEach(x => console.log('  ' + x)); errs.forEach(x => console.log('  콘솔 오류  |  ' + x.slice(0, 160)));
  await b.close(); process.exit(r.out.length || errs.length ? 1 : 0);
})();
