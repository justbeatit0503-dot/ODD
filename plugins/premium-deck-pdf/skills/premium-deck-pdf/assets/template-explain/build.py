"""조립: 쪽 모듈을 읽어 ORDER 순서로 build/index.html 을 쓴다. 근거 표 검사가 하나라도 걸리면 멈춘다.
usage: python build.py   (이 파일이 있는 src/ 옆에 build/ 와 build/img/ 가 생긴다)
다음: node <스킬>/scripts/layout_check.js ../build/index.html  → 0건이어야 사람에게 보인다."""
import importlib, re, shutil
from pathlib import Path
import kit, claims

H = Path(__file__).resolve().parent; B = H.parent / 'build'; B.mkdir(exist_ok=True)
shutil.copy(H / 'style.css', B / 'style.css')
if not (B / 'img').exists() and (H.parent / 'img').exists(): (B / 'img').symlink_to('../img')
if not (B / 'fonts').exists() and (H.parent / 'fonts').exists(): (B / 'fonts').symlink_to('../fonts')

TITLE = '문서 제목'
MODULES = ('pages_demo',)          # 쪽을 만드는 모듈들(묶음마다 하나: s1_overview, s2_source, ...)
ORDER = 'overview ledger'.split()   # 쪽 순서 = 정보 깊이: 전체 구성도 → 믿음 요약 → 전수 묶음들 → 근거 표 → 정할 것 → 모르는 것

for m in MODULES: importlib.import_module(m)
D = dict(kit.PAGES)
miss = [k for k in ORDER if k not in D]; extra = [k for k in D if k not in ORDER]
assert not miss and not extra, ('쪽 순서와 실제 쪽이 다름', '없는 쪽', miss, '순서에 없는 쪽', extra)
claims.check_table(); claims.check_pages(D)

NO = {k: i + 1 for i, k in enumerate(ORDER)}
body = '\n'.join(re.sub(r'@@(\w+)@@', lambda m: str(NO.get(m[1], '?')), D[k].replace('@@PG@@', str(NO[k]))) for k in ORDER)
assert '?쪽' not in body, '없는 쪽을 가리키는 쪽 번호 칩'
(B / 'index.html').write_text(f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>{TITLE}</title>'
                              f'<link rel="stylesheet" href="style.css"></head><body data-ready="1">{body}</body></html>')
print(len(ORDER), '쪽:', ' '.join(f'{i + 1}{k}' for i, k in enumerate(ORDER)))
