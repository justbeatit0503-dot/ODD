"""해설·검증형 보고서 조판 도구. 모든 함수는 HTML·SVG 문자열을 돌려준다.
쪽은 1920×1080 절대 배치. 숫자·근거는 claims.py 한 표에서만 가져온다(쪽에 숫자를 손으로 쓰지 않는다).
이름 약속(scripts/layout_check.js가 이 이름으로 잰다): .ft 꼬리말 · .card 카드 · rect.tg 이름표 · rect.br 막대 · g.gl 근거 모양."""
import math
from pathlib import Path
H = Path(__file__).resolve().parent

# ── 색: 속성 하나에 뜻 하나. 대상색(ENT)은 대상마다 하나, 약함색(RD)은 '약한 근거·경고'에만 쓴다.
#    다루는 대상(화면·제품)이 이미 빨강을 다른 뜻으로 쓰면 RD를 겹치지 않는 색으로 바꾼다(예: kit.RD = '#A91E76').
INK = '#0B1733'; MUT = '#5A6883'; GRID = '#D5DEEC'; REF = '#8795AE'; RD = '#D92D20'
ENT = {}          # 예: ENT = dict(a='#2563EB', b='#C98500') — 대상 수만큼, 검증된 범주색 순서로 채운다
STEPS = ()        # 예: ('입력', '변환', '판정', '화면') — 전체 구성도의 열과 같은 이름

PAGES = []


def page(key, title, body, on=(), src='', cls='', steps=None):
    """한 쪽. title = 그 쪽의 결론 한 문장. on = 이 쪽이 다루는 단계(오른쪽 위 띠에서 켜짐). src = 꼬리말(출처·표본·날짜·자료 조건)."""
    steps = STEPS if steps is None else steps
    st = '<b></b>'.join(f'<i class="{"on" if s in on else ""}">{s}</i>' for s in steps)
    PAGES.append((key, f'<section class="page {cls}" id="p@@PG@@"><h1>{title}</h1><div class="st">{st}</div>{body}'
                       f'<div class="ft"><span>{src}</span><span class="pg">@@PG@@</span></div></section>'))


def ref(key):
    """다른 쪽 번호 칩. 조립 때 실제 쪽 번호로 바뀐다."""
    return f'<span class="pgref">@@{key}@@쪽</span>'


def at(x, y, html, w=None, h=None, st='', cls=''):
    return f'<div class="abs {cls}" style="left:{x}px;top:{y}px;{f"width:{w}px;" if w else ""}{f"height:{h}px;" if h else ""}{st}">{html}</div>'


def card(x, y, w, h, html, pad=28):
    return at(x, y, f'<div style="padding:{pad}px">{html}</div>', w, h, cls='card')


def img(x, y, w, name, h=None, cls='pic', st=''):
    """실물 사진·실제 화면. name은 build/img/ 아래 파일. 그림을 더하면 그림장부.md에도 한 줄 더한다."""
    return f'<img class="abs {cls}" src="img/{name}" style="left:{x}px;top:{y}px;width:{w}px;{f"height:{h}px;" if h else ""}{st}">'


# ── SVG 조각
def svg(w, h, b): return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{b}</svg>'
def S(x, y, w, h, b): return at(x, y, svg(w, h, b), w, h)
def t(x, y, s, size=18, fill=INK, a='start', w=500, x_=''): return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{a}" font-weight="{w}" {x_}>{s}</text>'
def ln(x1, y1, x2, y2, c=GRID, w=1, x_=''): return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}" {x_}/>'
def rect(x, y, w, h, f, r=0, x_=''): return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" rx="{r}" fill="{f}" {x_}/>'
def path(p, c, w=2, f='none', x_=''): return '<path d="M' + ' L'.join(f'{a:.1f} {b:.1f}' for a, b in p) + f'" fill="{f}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" {x_}/>'


def arrow(x1, y1, x2, y2, c=INK, w=3, head=11):
    a = math.atan2(y2 - y1, x2 - x1); bx, by = x2 - head * math.cos(a), y2 - head * math.sin(a)
    p = [(x2, y2), (bx - head * .62 * math.sin(a), by + head * .62 * math.cos(a)), (bx + head * .62 * math.sin(a), by - head * .62 * math.cos(a))]
    return ln(x1, y1, bx, by, c, w) + path(p + [p[0]], c, 1, c)


class Sc:
    """값 → 화면 좌표"""
    def __init__(s, dom, rng): s.d, s.r = dom, rng
    def __call__(s, v, clip=True):
        v = min(max(v, min(s.d)), max(s.d)) if clip else v
        return s.r[0] + (v - s.d[0]) / (s.d[1] - s.d[0]) * (s.r[1] - s.r[0])


def fmt(v): return f'{v:,.0f}' if abs(v) >= 1000 else f'{v:g}'.replace('-', '−')


def axis(sc, y, ticks, size=17, c=REF):
    o = ln(sc.r[0], y, sc.r[1], y, c, 1.2)
    for k in ticks:
        x = sc(k); o += ln(x, y, x, y + 6, c, 1.2) + t(x, y + 23, fmt(k), size, MUT, 'middle')
    return o


def hist(vals, sc, y, h, c, bins=40, op=.4):
    """실제 자료의 분포 막대. 자료 없이 평균·표준편차로 그린 곡선은 그림 안에 '계산한 곡선'이라고 적는다."""
    lo, hi = sc.d; n = [0] * bins
    for v in vals:
        k = int((min(max(v, lo), hi - 1e-9) - lo) / (hi - lo) * bins); n[k] += 1
    mx = max(max(n), 1); w = (sc.r[1] - sc.r[0]) / bins; o = ''
    for i, k in enumerate(n):
        if k: o += rect(sc.r[0] + i * w + 1, y - h * k / mx, w - 2, h * k / mx, c, 1.5, f'fill-opacity="{op}" class="br"')
    return o


# ── 근거 모양: 모양 = 근거 강도(색만으로 가르지 않는다). 약한 두 종류는 빨강 + 모양.
GT = dict(p='원전·표준', c='자료로 계산', b='약한 자료로 계산', h='우리가 정함', q='근거 못 찾음')


def gm(k, x=0, y=0, r=9):
    q = r - 1.2
    box = lambda c, f='#fff': f'<rect x="{x - q:.1f}" y="{y - q:.1f}" width="{2 * q:.1f}" height="{2 * q:.1f}" rx="3.5" fill="{f}" stroke="{c}" stroke-width="2.4"/>'
    half = lambda c: box(c) + f'<rect x="{x - q:.1f}" y="{y - q:.1f}" width="{q:.1f}" height="{2 * q:.1f}" rx="2" fill="{c}"/>'
    R = globals()['RD']   # 쪽 모듈에서 kit.RD를 바꾸면 따라간다
    o = dict(p=box(INK, INK), c=half(INK), h=box(INK), b=half(R),
             q=box(R, R) + f'<text x="{x}" y="{y + r * .62}" font-size="{r * 1.75}" font-weight="800" text-anchor="middle" fill="#fff">?</text>')
    return f'<g class="gl">{o[k]}</g>'


def g(k, s=22): return f'<svg width="{s}" height="{s}" viewBox="-11 -11 22 22" style="display:inline-block;vertical-align:-4px">{gm(k)}</svg>'
def legend(keys='pcbhq'): return '<span class="legend">' + ''.join(f'<span>{g(k, 19)} {GT[k]}</span>' for k in keys) + '</span>'


def dec(k, short=True):
    """정할 것 칩: 번호 + 무엇을 정하는지 한 구절(번호만 남기지 않는다)"""
    import claims
    return f'<span class="dec">정할 것 {claims.DN[k]}{" · " + claims.DEC[k] if short else ""}</span>'


# ── 사람 기호: '몇 명·누구'는 숫자만이 아니라 기호로. 한 기호가 무엇을 세는지(1명 / n명 / 1회) 범례에 적는다.
def pic(x, y, s_=1, c=MUT):
    return (f'<circle cx="{x:.1f}" cy="{y - 5 * s_:.1f}" r="{4.6 * s_:.1f}" fill="{c}"/>'
            f'<path d="M{x - 8 * s_:.1f} {y + 9 * s_:.1f} a{8 * s_:.1f} {8.6 * s_:.1f} 0 0 1 {16 * s_:.1f} 0 Z" fill="{c}"/>')


def who(s_, c=MUT, size=18):
    """'누가·언제·조건' 한 줄 앞에 사람 기호"""
    return f'<span class="who" style="font-size:{size}px;color:{c}"><svg width="18" height="20" viewBox="-9 -11 18 21">{pic(0, 0, 1, c)}</svg>{s_}</span>'


def _w(s, size): return sum(size * (.98 if ord(ch) > 0x2e80 else .30 if ch in ' .,·:' else .58) for ch in s)


def tag(x, y, s, c=INK, size=19, a='middle', pad=11):
    """그림 위 이름표(흰 바탕). 막대·곡선 위에 글을 얹을 때는 이것을 쓴다."""
    w = _w(s, size) + 2 * pad; x0 = {'middle': x - w / 2, 'start': x, 'end': x - w}[a]
    return rect(x0, y - size * .95, w, size * 1.55, '#fff', size * .5, f'stroke="{c}" stroke-width="1.6" class="tg"') + t(x0 + w / 2, y + size * .18, s, size, INK, 'middle', 720)


def op(x1, x2, y, label, k=''):
    """숫자 사슬의 화살표: 위에 식, 그 앞에 근거 모양. 사슬 = 원시값 → 중간값 → 결과(큰 숫자)."""
    w = _w(label, 19); n = len(k); W = w + n * 24; x = (x1 + x2) / 2 - W / 2
    o = arrow(x1, y, x2, y, INK, 3.5, 13)
    for i, q in enumerate(k): o += gm(q, x + 10 + i * 24, y - 22, 9)
    return o + t(x + n * 24 + 2, y - 15, label, 19, INK, 'start', 680)


def node(x, y, big, small, c=None, s=32):
    return t(x, y + 4, big, s, c or INK, 'middle', 800) + t(x, y + 30, small, 17, MUT, 'middle')
