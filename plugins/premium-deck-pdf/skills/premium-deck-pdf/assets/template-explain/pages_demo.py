"""틀 예시 두 쪽: 전체 구성도의 뼈대, 근거 표. 도구 쓰는 법을 보이기 위한 것이고 내용은 실제 값이 아니다.
실제 보고서에서는 이 파일을 지우고 묶음마다 모듈을 만든다(s1_overview.py, s2_..., 마지막 s9_ledger.py)."""
import kit, claims
from kit import *

kit.ENT.update(a='#2563EB', b='#C98500', c='#9333EA')
kit.STEPS = ('입력', '변환', '판정', '화면')
NAME = dict(a='대상 A', b='대상 B', c='대상 C')

# 1) 전체 구성도: 대상마다 한 줄(대상색), 열 = 단계. 실제 보고서에서 각 칸은 실물 사진 → 실제 원신호 → 실제 변환 곡선 → 결과 숫자 → 실제 화면 조각.
X = (80, 520, 960, 1400); W = 380; Y0 = 170; RH = 250
b = ''
for j, s in enumerate(kit.STEPS):
    b += at(X[j], Y0 - 48, f'<span class="lab" style="color:{MUT}">{j + 1}. {s}</span>')
for i, (k, c) in enumerate(kit.ENT.items()):
    y = Y0 + i * RH
    for j in range(4):
        inner = (f'<div class="lab" style="color:{c}">{NAME[k]}</div><div class="cap">이 칸에 들어갈 실제 자료: '
                 + ('실물 사진', '원신호 그래프', '변환 곡선 + 예시 점', '실제 화면 조각')[j] + '</div>')
        b += card(X[j], y, W, RH - 40, inner)
        if j < 3: b += S(X[j] + W, y + (RH - 40) / 2 - 12, 60, 24, arrow(6, 12, 56, 12, c, 3))
    b += S(X[3] + W + 20, y + 20, 60, 30, gm(claims.marks(k)[:1] or 'p', 15, 15))
page('overview', '틀 예시: 입력 셋이 네 단계를 거쳐 화면의 숫자가 된다', b, on=kit.STEPS,
     src='틀 예시 — 실제 값 아님. 실제 보고서의 꼬리말에는 자료 출처·표본·날짜·조건을 적는다.')

# 2) 근거 표: 행 = 근거 종류(모양), 열 = 대상, 칸 = 이름 칩 + 정할 것 번호
b = at(80, 130, legend())
cols = list(kit.ENT); cw = 1760 / len(cols)
for j, k in enumerate(cols):
    b += at(80 + j * cw, 190, f'<span class="lab" style="color:{kit.ENT[k]}">{NAME[k]}</span>')
for r, gk in enumerate('pcbhq'):
    y = 240 + r * 140; red = gk in 'bq'
    b += S(80, y, 30, 30, gm(gk, 15, 15))
    for j, k in enumerate(cols):
        cells = [c for c in claims.CONST if c[1] == k and c[2] == gk]
        html = ''.join(f'<div class="cap" style="color:{kit.RD if red else INK}">{c[3]} · {c[4]}'
                       + (' ' + dec(c[5]) if c[5] else '') + '</div>' for c in cells)
        if html: b += at(120 + j * cw, y, html, cw - 60)
page('ledger', '틀 예시: 숫자마다 근거가 무엇인지 한 표에서 본다', b, on=(),
     src='틀 예시 — 칸의 내용은 claims.py 의 CONST 에서만 나온다.')
