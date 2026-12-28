const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, parent, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
function rng(seed) { let s = seed % 2147483647; if (s <= 0) s += 2147483646; return () => (s = s * 16807 % 2147483647, (s - 1) / 2147483646); }

/* organic growth: dir = +1 roots (down), -1 branches (up) */
function grow(g, x, y, ang, len, w, depth, r, o) {
  if (depth <= 0 || len < (o.minLen || 3)) return;
  const target = o.dir > 0 ? Math.PI / 2 : -Math.PI / 2;
  let a2 = ang + (r() - .5) * (o.jitter || .55);
  a2 += (target - a2) * (o.pull || .06);
  const x2 = x + Math.cos(a2) * len, y2 = y + Math.sin(a2) * len;
  const cx = x + Math.cos(ang) * len * .55, cy = y + Math.sin(ang) * len * .55;
  const op = Math.max(o.minOp || .12, Math.min(1, (o.op || 1) * (w / (o.w0 || w)) ** .35));
  el('path', { d: `M${x.toFixed(1)},${y.toFixed(1)} Q${cx.toFixed(1)},${cy.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`, stroke: o.color, 'stroke-width': Math.max(o.minW || .5, w).toFixed(2), fill: 'none', 'stroke-linecap': 'round', 'stroke-opacity': op.toFixed(2) }, g);
  if (o.tips && depth <= 1 && r() < o.tips) el('circle', { cx: x2, cy: y2, r: o.tipR || 3, fill: o.tipColor || o.color, opacity: .9 }, g);
  grow(g, x2, y2, a2, len * (o.decay || .86), w * (o.wdecay || .8), depth - 1, r, o);
  if (r() < (o.branch || .38)) {
    const s = r() < .5 ? -1 : 1;
    grow(g, x2, y2, a2 + s * (.45 + r() * .6), len * (o.bdecay || .72), w * .6, depth - 1 - (r() < .5 ? 1 : 0), r, o);
  }
}

function defs(svg) { return el('defs', {}, svg); }
function lin(d, id, stops, x2 = 0, y2 = 1) {
  const g = el('linearGradient', { id, x1: 0, y1: 0, x2, y2 }, d);
  stops.forEach(([o, c, a]) => el('stop', { offset: o, 'stop-color': c, 'stop-opacity': a === undefined ? 1 : a }, g));
  return g;
}

/* ---------- COVER ---------- */
(function () {
  const s = document.getElementById('coverRoots'); if (!s) return;
  const d = defs(s);
  lin(d, 'fadeD', [[0, '#8CC2FF', .9], [1, '#8CC2FF', 0]]);
  const hy = 560;
  el('line', { x1: 1040, y1: hy, x2: 1920, y2: hy, stroke: '#8CC2FF', 'stroke-width': 1, opacity: .35 }, s);
  const g = el('g', { stroke: 'url(#fadeD)' }, s);
  const r = rng(11);
  for (let i = 0; i < 9; i++) {
    const x = 1480 + (r() - .5) * 60;
    grow(g, x, hy, Math.PI / 2 + (r() - .5) * 1.6, 40 + r() * 16, 5 - i * .35, 16, r, { dir: 1, color: '#8CC2FF', w0: 5, op: .9, branch: .42, pull: .05, jitter: .6, minOp: .08 });
  }
  // the trunk above ground: a single thin line and a small seed
  el('line', { x1: 1480, y1: hy, x2: 1480, y2: hy - 210, stroke: '#EAF2FF', 'stroke-width': 3, opacity: .9 }, s);
  const gb = el('g', {}, s);
  const r2 = rng(5);
  for (let i = 0; i < 5; i++) grow(gb, 1480, hy - 150 - i * 12, -Math.PI / 2 + (r2() - .5) * 1.8, 30, 2, 7, r2, { dir: -1, color: '#EAF2FF', w0: 2, op: .75, branch: .35, pull: .03, tips: .5, tipR: 3.4, tipColor: '#8CC2FF' });
  el('text', { x: 1504, y: hy - 14, fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .7 }, s, 'VISIBLE');
  el('text', { x: 1504, y: hy + 28, fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .7 }, s, 'INVISIBLE');
})();

/* ---------- TOC ---------- */
(function () {
  const box = document.getElementById('toc'); if (!box) return;
  const items = [
    ['01', '사람', '시장은 숫자가 아니라, 사람의 합이다', '05'],
    ['02', '흐름', '반짝이는 것은 트렌드가 아니다', '08'],
    ['03', '거울', '아는 만큼 보이고, 보이는 만큼 담긴다', '14'],
    ['04', '결정', '본질에서 내린 선택은 포기로 증명된다', '18'],
    ['05', '나에게로', '그러므로, 나를 먼저 안다', '24'],
  ];
  const s = document.getElementById('tocSvg');
  // ground line between 02 and 03
  items.forEach((it, i) => {
    const y = i * 150 + (i >= 2 ? 40 : 0);
    const row = document.createElement('div');
    row.style.cssText = `position:absolute;left:0;top:${y}px;width:960px;height:120px;display:flex;align-items:center;border-top:1px solid rgba(160,196,255,.18)`;
    row.innerHTML = `<div class="en" style="font-size:64px;width:140px;color:${i >= 2 ? '#8CC2FF' : '#EAF2FF'}">${it[0]}</div>
      <div style="width:200px;font-size:34px;font-weight:720;letter-spacing:-.02em">${it[1]}</div>
      <div style="flex:1;font-size:21px;color:rgba(214,229,255,.66)">${it[2]}</div>
      <div style="font-size:15px;letter-spacing:.12em;color:rgba(214,229,255,.5)">p.${it[3]}</div>`;
    box.appendChild(row);
  });
  const gy = 2 * 150 + 10;
  el('line', { x1: 0, y1: gy, x2: 960, y2: gy, stroke: '#8CC2FF', 'stroke-width': 1.2, 'stroke-dasharray': '2 6', opacity: .7 }, s);
  el('text', { x: 960, y: gy - 10, 'text-anchor': 'end', fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .8 }, s, '보이는 것');
  el('text', { x: 960, y: gy + 22, 'text-anchor': 'end', fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .8 }, s, '보이지 않는 것');
})();

/* ---------- PERSON TREE ---------- */
(function () {
  const s = document.getElementById('treeSvg'); if (!s) return;
  const d = defs(s);
  lin(d, 'rootFade', [[0, '#8CC2FF', 1], [1, '#8CC2FF', .05]]);
  lin(d, 'soil', [[0, '#0E2C66', .55], [1, '#030A18', 0]]);
  const cx = 420, gy = 470;
  el('rect', { x: 0, y: gy, width: 1040, height: 430, fill: 'url(#soil)' }, s);
  el('line', { x1: 0, y1: gy, x2: 1040, y2: gy, stroke: '#8CC2FF', 'stroke-width': 1, opacity: .5 }, s);
  // trunk
  el('path', { d: `M${cx - 16},${gy} C${cx - 10},${gy - 90} ${cx - 8},${gy - 150} ${cx - 3},${gy - 210} L${cx + 3},${gy - 210} C${cx + 8},${gy - 150} ${cx + 10},${gy - 90} ${cx + 16},${gy} Z`, fill: '#EAF2FF', opacity: .92 }, s);
  // branches
  const gb = el('g', {}, s); const r = rng(21);
  [[-2.3, 70], [-1.95, 80], [-1.55, 86], [-1.2, 80], [-.85, 70]].forEach(([a, l], i) =>
    grow(gb, cx, gy - 200 + Math.abs(i - 2) * 18, a, l * .62, 6, 6, r, { dir: -1, color: '#EAF2FF', w0: 6, op: .9, branch: .5, pull: .02, jitter: .35, tips: .85, tipR: 7, tipColor: '#8CC2FF', decay: .8 }));
  // roots
  const gr = el('g', {}, s); const r2 = rng(77);
  el('path', { d: `M${cx - 14},${gy} C${cx - 6},${gy + 120} ${cx + 4},${gy + 220} ${cx},${gy + 330}`, stroke: '#8CC2FF', 'stroke-width': 9, fill: 'none', 'stroke-linecap': 'round', opacity: .9 }, gr);
  for (let i = 0; i < 9; i++) grow(gr, cx + (r2() - .5) * 20, gy + 10 + r2() * 60, Math.PI / 2 + (i - 4) * .3, 34, 4.2, 12, r2, { dir: 1, color: '#8CC2FF', w0: 4.2, op: .85, branch: .45, pull: .04, jitter: .5, minOp: .1 });
  // labels
  const L = (y, x2, title, sub, col, dot) => {
    el('line', { x1: dot[0], y1: dot[1], x2: 690, y2: y, stroke: col, 'stroke-width': 1, opacity: .55 }, s);
    el('circle', { cx: dot[0], cy: dot[1], r: 4, fill: col }, s);
    el('line', { x1: 690, y1: y, x2: 730, y2: y, stroke: col, 'stroke-width': 1, opacity: .55 }, s);
    el('text', { x: 746, y: y - 4, fill: '#FFFFFF', 'font-size': 26, 'font-weight': 720, 'letter-spacing': -.5 }, s, title);
    el('text', { x: 746, y: y + 26, fill: 'rgba(214,229,255,.68)', 'font-size': 18 }, s, sub);
  };
  L(70, 0, '열매 — 말·행동·구매', '우리가 측정하는 유일한 것', '#8CC2FF', [520, 120]);
  L(200, 0, '가지 — 감정', '불안, 설렘, 외로움, 자부심', '#EAF2FF', [500, 230]);
  L(330, 0, '줄기 — 욕구', '살고, 사랑받고, 인정받고, 자라고 싶다', '#EAF2FF', [cx + 12, 360]);
  L(560, 0, '뿌리 — 믿음', '“나는 이래야 살아남는다”', '#8CC2FF', [cx + 4, 590]);
  L(720, 0, '잔뿌리 — 기억과 경험', '그 믿음을 만든 장면들', '#8CC2FF', [560, 740]);
  el('text', { x: 20, y: gy - 16, fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .75 }, s, '보이는 것');
  el('text', { x: 20, y: gy + 30, fill: '#8CC2FF', 'font-size': 13, 'letter-spacing': 3, opacity: .75 }, s, '보이지 않는 것');
  // sap arrow
  el('path', { d: `M${cx - 60},${gy + 150} C${cx - 80},${gy + 40} ${cx - 80},${gy - 120} ${cx - 50},${gy - 250}`, stroke: '#4C8DFF', 'stroke-width': 1.5, 'stroke-dasharray': '3 7', fill: 'none' }, s);
  el('text', { x: cx - 210, y: gy - 60, fill: '#4C8DFF', 'font-size': 15, 'letter-spacing': 1 }, s, '감정이라는 수액 ↑');
})();

/* ---------- MARKET RINGS ---------- */
(function () {
  const s = document.getElementById('ringsSvg'); if (!s) return;
  const c = 430;
  const rings = [[400, '#DCEBFF', '시장', '같은 뿌리를 가진 사람의 총합'], [270, '#A9CCFF', '공명하는 사람들', '같은 고민을 품은 사람들'], [130, '#2F6BFF', '', '']];
  rings.forEach(([rad, col]) => el('circle', { cx: c, cy: c, r: rad, fill: col }, s));
  // scattered people dots
  const r = rng(9);
  for (let i = 0; i < 160; i++) { const a = r() * Math.PI * 2, rr = 150 + r() * 240; el('circle', { cx: c + Math.cos(a) * rr, cy: c + Math.sin(a) * rr, r: 3.2, fill: rr < 270 ? '#2F6BFF' : '#7FAEF5', opacity: rr < 270 ? .55 : .5 }, s); }
  el('circle', { cx: c, cy: c, r: 22, fill: '#fff' }, s);
  el('text', { x: c, y: c + 66, 'text-anchor': 'middle', fill: '#fff', 'font-size': 26, 'font-weight': 740 }, s, '한 사람');
  el('text', { x: c, y: c - 44, 'text-anchor': 'middle', fill: 'rgba(255,255,255,.8)', 'font-size': 15, 'letter-spacing': 2 }, s, 'START');
  el('text', { x: c, y: c - 214, 'text-anchor': 'middle', fill: '#0A1838', 'font-size': 22, 'font-weight': 720 }, s, '같은 고민을 품은 사람들');
  el('text', { x: c, y: c - 340, 'text-anchor': 'middle', fill: '#0A1838', 'font-size': 22, 'font-weight': 720 }, s, '시장');
  el('text', { x: c, y: c - 314, 'text-anchor': 'middle', fill: '#5A6B89', 'font-size': 16 }, s, '= 그 뿌리를 공유한 사람의 수');
})();

/* ---------- FAD vs TREND CURVE ---------- */
(function () {
  const s = document.getElementById('curveSvg'); if (!s) return;
  const W = 1728, H = 520, base = 440;
  const d = defs(s);
  lin(d, 'band', [[0, '#4C8DFF', .55], [1, '#4C8DFF', 0]]);
  lin(d, 'spike', [[0, '#FF9B8C', .5], [1, '#FF9B8C', 0]]);
  const X = yr => 40 + (yr - 2015) / 12 * (W - 80);
  // axis
  el('line', { x1: 0, y1: base, x2: W, y2: base, stroke: 'rgba(160,196,255,.3)' }, s);
  for (let y = 2015; y <= 2027; y++) { el('line', { x1: X(y), y1: base, x2: X(y), y2: base + 8, stroke: 'rgba(160,196,255,.4)' }, s); if (y % 1 === 0) el('text', { x: X(y), y: base + 34, 'text-anchor': 'middle', fill: 'rgba(214,229,255,.5)', 'font-size': 15 }, s, y); }
  // root band: gentle undulating
  let p = `M0,${base}`;
  const f = x => base - 120 - 26 * Math.sin(x / 150) - 14 * Math.sin(x / 61) - x * .03;
  for (let x = 0; x <= W; x += 8) p += ` L${x},${f(x).toFixed(1)}`;
  el('path', { d: p + ` L${W},${base} Z`, fill: 'url(#band)' }, s);
  let line = ''; for (let x = 0; x <= W; x += 8) line += (x ? ' L' : 'M') + `${x},${f(x).toFixed(1)}`;
  el('path', { d: line, stroke: '#8CC2FF', 'stroke-width': 3.5, fill: 'none' }, s);
  el('text', { x: X(2020.4), y: f(X(2020.4)) - 52, 'text-anchor': 'middle', fill: '#8CC2FF', 'font-size': 22, 'font-weight': 720 }, s, '일과 관계에 대한 고민 — 끊기지 않는 흐름');
  // spikes
  const spikes = [[2016.9, 2017.2, '대만 카스테라', 360], [2023.7, 2023.9, '탕후루', 380], [2026.05, 2026.0, '두바이쫀득쿠키', 400]];
  spikes.forEach(([pk, _, name, h]) => {
    const x = X(pk), w = 70;
    const top = base - h;
    const path = `M${x - w},${base} C${x - w * .35},${base} ${x - 14},${top} ${x},${top} C${x + 14},${top} ${x + w * .3},${base} ${x + w * 1.1},${base}`;
    el('path', { d: path + ' Z', fill: 'url(#spike)' }, s);
    el('path', { d: path, stroke: '#FF9B8C', 'stroke-width': 2.5, fill: 'none' }, s);
    el('circle', { cx: x, cy: top, r: 5, fill: '#FF9B8C' }, s);
    el('text', { x: x + 16, y: top + 6, fill: '#FFD3CC', 'font-size': 20, 'font-weight': 700 }, s, name);
  });
  el('text', { x: 0, y: 24, fill: 'rgba(214,229,255,.5)', 'font-size': 14, 'letter-spacing': 3 }, s, '사람들의 관심 →');
})();

/* ---------- MIRROR ---------- */
(function () {
  const s = document.getElementById('mirrorSvg'); if (!s) return;
  const gy = 170, W = 1600;
  const d = defs(s);
  lin(d, 'soil2', [[0, '#0E2C66', .5], [1, '#030A18', 0]]);
  el('rect', { x: 0, y: gy, width: W, height: 260, fill: 'url(#soil2)' }, s);
  el('line', { x1: 0, y1: gy, x2: W, y2: gy, stroke: '#8CC2FF', opacity: .45 }, s);
  const tree = (x, seed, label, sub, toward) => {
    const r = rng(seed);
    el('line', { x1: x, y1: gy, x2: x, y2: gy - 110, stroke: '#EAF2FF', 'stroke-width': 6, 'stroke-linecap': 'round' }, s);
    const g = el('g', {}, s);
    for (let i = 0; i < 4; i++) grow(g, x, gy - 95, -Math.PI / 2 + (i - 1.5) * .45, 28, 3, 5, r, { dir: -1, color: '#EAF2FF', w0: 3, op: .9, branch: .45, pull: .02, tips: .8, tipR: 5, tipColor: '#8CC2FF' });
    const gr = el('g', {}, s);
    for (let i = 0; i < 5; i++) grow(gr, x, gy + 4, Math.PI / 2 + toward * (.5 + i * .17), 30, 3.5, 12, r, { dir: 1, color: '#8CC2FF', w0: 3.5, op: .9, branch: .38, pull: -.012, jitter: .4, minOp: .15 });
    const lx = x - toward * 150; const an = toward > 0 ? 'end' : 'start';
    el('text', { x: lx, y: gy - 40, 'text-anchor': an, fill: '#fff', 'font-size': 34, 'font-weight': 760 }, s, label);
    el('text', { x: lx, y: gy - 14, 'text-anchor': an, fill: 'rgba(214,229,255,.6)', 'font-size': 14, 'letter-spacing': 3 }, s, sub);
  };
  tree(420, 3, '나', 'MARKETER', -1);
  tree(1180, 8, '고객', 'PERSON', 1);
  // resonance in the middle
  const mx = 800, my = gy + 150;
  [70, 46, 24].forEach((rr, i) => el('circle', { cx: mx, cy: my, r: rr, fill: 'none', stroke: '#8CC2FF', opacity: .25 + i * .25 }, s));
  el('circle', { cx: mx, cy: my, r: 8, fill: '#fff' }, s);
  el('text', { x: mx, y: my - 92, 'text-anchor': 'middle', fill: '#8CC2FF', 'font-size': 20, 'font-weight': 700 }, s, '공명 — 같은 뿌리를 알아보는 순간');
})();

/* ---------- TOSS BARS ---------- */
(function () {
  const s = document.getElementById('tossBars'); if (!s) return;
  const data = [['2025.10', 200, '출시 100일'], ['2026.02', 1000, ''], ['2026.06', 5000, ''], ['2026.08', 10000, '출시 1년']];
  const W = 764, H = 200, bw = 120, gap = (W - bw * 4) / 3, max = 10000, top = 30, bottom = 160;
  data.forEach(([t, v, n], i) => {
    const x = i * (bw + gap), h = Math.max(4, (bottom - top) * v / max);
    el('rect', { x, y: bottom - h, width: bw, height: h, rx: 6, fill: i === 3 ? '#8CC2FF' : 'rgba(140,194,255,.35)' }, s);
    el('text', { x: x, y: bottom - h - 10, fill: '#fff', 'font-size': 20, 'font-weight': 720 }, s, v.toLocaleString() + '개');
    el('text', { x: x, y: bottom + 26, fill: 'rgba(214,229,255,.6)', 'font-size': 15 }, s, t + (n ? ' · ' + n : ''));
  });
  el('line', { x1: 0, y1: bottom, x2: W, y2: bottom, stroke: 'rgba(160,196,255,.3)' }, s);
})();

/* ---------- SELF TREE ---------- */
(function () {
  const s = document.getElementById('selfTree'); if (!s) return;
  const d = defs(s);
  lin(d, 'soil3', [[0, '#0E2C66', .55], [1, '#030A18', 0]]);
  const cx = 230, gy = 430;
  el('rect', { x: 0, y: gy, width: 960, height: 450, fill: 'url(#soil3)' }, s);
  el('line', { x1: 0, y1: gy, x2: 960, y2: gy, stroke: '#8CC2FF', opacity: .45 }, s);
  el('line', { x1: cx, y1: gy, x2: cx, y2: gy - 190, stroke: '#EAF2FF', 'stroke-width': 9, 'stroke-linecap': 'round' }, s);
  const r = rng(4); const g = el('g', {}, s);
  for (let i = 0; i < 5; i++) grow(g, cx, gy - 170, -Math.PI / 2 + (i - 2) * .42, 40, 4, 6, r, { dir: -1, color: '#EAF2FF', w0: 4, op: .9, branch: .45, pull: .02, tips: .8, tipR: 6, tipColor: '#8CC2FF' });
  const gr = el('g', {}, s);
  for (let i = 0; i < 7; i++) grow(gr, cx, gy + 4, Math.PI / 2 + (i - 3) * .3, 34, 4, 12, r, { dir: 1, color: '#8CC2FF', w0: 4, op: .9, branch: .4, pull: .04, minOp: .12 });
  const P = (y, n, q, dot) => {
    el('circle', { cx: dot[0], cy: dot[1], r: 4.5, fill: '#8CC2FF' }, s);
    el('line', { x1: dot[0], y1: dot[1], x2: 470, y2: y, stroke: '#8CC2FF', opacity: .45 }, s);
    el('text', { x: 490, y: y - 8, fill: '#8CC2FF', 'font-size': 14, 'letter-spacing': 3, 'font-weight': 700 }, s, n);
    el('text', { x: 490, y: y + 22, fill: '#fff', 'font-size': 23, 'font-weight': 680 }, s, q);
    el('line', { x1: 490, y1: y + 62, x2: 940, y2: y + 62, stroke: 'rgba(214,229,255,.35)', 'stroke-dasharray': '1 6', 'stroke-width': 1.5, 'stroke-linecap': 'round' }, s);
  };
  P(60, '열매', '내가 반복하는 말과 행동은?', [340, 110]);
  P(200, '가지', '그때 자주 올라오는 감정은?', [300, 230]);
  P(330, '줄기', '그 감정은 무엇을 지키려는 신호인가?', [cx + 6, 330]);
  P(520, '뿌리', '나는 무엇을 믿어야 산다고 배웠나?', [cx + 4, 540]);
  P(690, '잔뿌리', '그 믿음을 만든 기억은?', [330, 700]);
})();

/* ---------- CH4 + CLOSING ROOTS ---------- */
function rootField(id, seed, x0, y0, n, color, opac) {
  const s = document.getElementById(id); if (!s) return;
  const d = defs(s);
  lin(d, id + 'f', [[0, color, opac], [1, color, 0]]);
  const g = el('g', {}, s); const r = rng(seed);
  for (let i = 0; i < n; i++) grow(g, x0 + (r() - .5) * 40, y0, Math.PI / 2 + (r() - .5) * 2.0, 44, 3.5, 16, r, { dir: 1, color: `url(#${id}f)`, w0: 3.5, op: 1, branch: .42, pull: .05, jitter: .6, minOp: .05 });
}
(function () {
  const s = document.getElementById('ch4Roots');
  if (s) { el('line', { x1: 0, y1: 860, x2: 1920, y2: 860, stroke: '#8CC2FF', opacity: .25 }, s); }
  rootField('ch4Roots', 31, 1500, 860, 7, '#8CC2FF', .6);
  const c = document.getElementById('closeRoots');
  if (c) { el('line', { x1: 560, y1: 760, x2: 1360, y2: 760, stroke: '#8CC2FF', opacity: .35 }, c); el('line', { x1: 960, y1: 760, x2: 960, y2: 690, stroke: '#EAF2FF', 'stroke-width': 3 }, c); el('circle', { cx: 960, cy: 684, r: 6, fill: '#8CC2FF' }, c); }
  rootField('closeRoots', 47, 960, 760, 9, '#8CC2FF', .75);
})();
document.body.setAttribute('data-ready', '1');
