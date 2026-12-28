"""근거 한 표. 문서에 나오는 상수·근거·정할 것·자료 조건은 여기에만 적고, 쪽은 이 표를 읽어 그린다.
그래서 근거 쪽·요약 쪽·정할 것 쪽이 서로 어긋날 수 없다. 아래 check_* 는 build.py 가 조립 때 부르며, 하나라도 걸리면 조립이 멈춘다.
아래 값은 모양을 보이기 위한 틀 예시다. 실제 보고서에서는 검증 기록에서 확인한 것으로 모두 바꾼다."""
import re

# 정할 것: 키 → 무엇을 정하는지 한 구절. 순서대로 번호가 붙고, 쪽에는 kit.dec('키')로 '정할 것 1 · 한 구절'처럼 나온다.
DEC = dict(예시_기준='이 상수를 무엇으로 정할지')
DN = {k: i + 1 for i, k in enumerate(DEC)}

# 숫자(상수): (키, 대상, 근거 종류, 이름, 누가·어디서, 정할 것 키 또는 None, 검증 기록 경로)
#   쪽에서는 C['키']로 가리킨다(손으로 같은 값을 다시 쓰지 않는다).
#   근거 종류: p 원전·표준 / c 자료로 계산 / b 약한 자료로 계산 / h 우리가 정함 / q 근거 못 찾음
CONST = (
    ('def_a', 'a', 'p', '틀 예시: 공개 정의 식', '표준 문서', None, '검증/2_원전.md'),
    ('const_a', 'a', 'q', '틀 예시: 출처 못 찾은 상수', '코드 주석만 있음', '예시_기준', '검증/4_계산.md'),
)
C = {c[0]: c for c in CONST}

# 조건부 자료: 이 자료에서 나온 숫자·그림을 쓰는 쪽은 아래 말을 반드시 같이 적는다(자료 자격 판정의 '조건').
SRC = dict(
    예시자료=('수집 조건 기록',),
)
# 쪽 키 → 그 쪽이 쓰는 조건부 자료
USES = dict()

# '못 찾았다'를 '없다'로 쓴 문장. 원자료를 직접 열어 빈칸을 확인한 표현만 OKAY 에 넣는다.
NONE = re.compile(r'(적|기록|이유|자료|원자료|사람|값|곳|근거|출처)(이|은|는|가|도)?\s*없(음|다|었|는 것)')
OKAY = ()


def _text(h): return re.sub(r'<[^>]+>', '', h)


def check_table():
    assert len(C) == len(CONST), ('키가 겹침', [c[0] for c in CONST])
    for c in CONST:
        k, ent, kind, name, who, dec, rec = c
        assert kind in 'pcbhq', ('근거 종류가 다섯 가지 밖', c)
        assert dec is None or dec in DN, ('없는 정할 것을 가리킴', c)
        assert kind not in 'bq' or dec, ('약한 근거에 정할 것이 없음', c)
        assert rec, ('검증 기록 경로가 없음', c)


def check_pages(pages):
    """pages: {쪽 키: html}"""
    for k, ss in USES.items():
        assert k in pages, ('USES 에 적힌 쪽이 없음', k)
        tx = _text(pages[k]); bad = [(s, w) for s in ss for w in SRC[s] if w not in tx]
        assert not bad, ('자료 조건이 빠진 쪽', k, bad)
    for k, h in pages.items():
        tx = _text(h)
        bad = [tx[max(0, m.start() - 26):m.end() + 6] for m in NONE.finditer(tx)
               if not any(w in tx[max(0, m.start() - 10):m.end() + 3] for w in OKAY)]
        assert not bad, ('못 찾은 것을 없다고 쓴 쪽', k, bad)


def marks(ent): return ''.join(c[2] for c in CONST if c[1] == ent)
