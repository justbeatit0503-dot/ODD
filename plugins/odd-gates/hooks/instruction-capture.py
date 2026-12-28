#!/usr/bin/env python3
"""전역 지시 수집 훅 (UserPromptSubmit · Stop).
대화 기록(transcript_path)에서 사용자 메시지(작업 중 끼어든 메시지 포함)를 뽑아
현재 작업 폴더의 .claude/instruction_inbox.jsonl 에 새 항목만 덧붙인다.
실패해도 아무것도 막지 않는다(항상 exit 0)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hookroot import project_root

MARK = re.compile(r'(왜|또|몇 ?번|다시|안 ?했|못 ?했|틀렸|아니라|하지 ?말|제발|기준|예를 ?들|예시|처럼|같은 ?느낌|최고|원칙|무슨|뭐하|어디까지|!!|\?\?)')


def texts(o):
    t = o.get('type')
    if t == 'user':
        c = o.get('message', {}).get('content')
        if isinstance(c, str):
            yield c
        elif isinstance(c, list):
            for x in c:
                if isinstance(x, dict) and x.get('type') == 'text':
                    yield x.get('text', '')
                elif isinstance(x, dict) and x.get('type') == 'tool_result':
                    # 질문 창 답변도 요청자 지시다(사용자 입력 훅을 거치지 않으므로 여기서 거둔다). 질문 문장은 답의 맥락으로 함께 남긴다.
                    r = x.get('content')
                    r = r if isinstance(r, str) else ' '.join(y.get('text', '') for y in (r or []) if isinstance(y, dict))
                    if r.startswith('The user answered') or r.startswith('User has answered'):
                        qa = re.findall(r'"(.*?)"="(.*?)"', r, flags=re.S)
                        yield ' / '.join(f'[질문 창] {q[:200]} → {a}' for q, a in qa) if qa else r
    elif t == 'queue-operation' and o.get('operation') == 'enqueue' and isinstance(o.get('content'), str):
        yield o['content']
    elif t == 'attachment' and isinstance(o.get('attachment'), dict) and o['attachment'].get('type') == 'queued_command':
        pr = o['attachment'].get('prompt')
        if isinstance(pr, str):
            yield pr
        elif isinstance(pr, list):
            yield ' '.join(x.get('text', '') for x in pr if isinstance(x, dict))


def clean(t):
    t = re.sub(r'^<ide_opened_file>.*?</ide_opened_file>\s*', '', (t or '').strip(), flags=re.S).strip()
    if not t or t.startswith('<') or t.startswith('[Image') or t.startswith('[Request interrupted') \
            or 'This session is being continued' in t or t.startswith('Your response above was cut off') or len(t) > 6000 \
            or t.startswith(('Another Claude session sent a message', 'Stop hook feedback', 'Goal check-in', '[SYSTEM', 'Base directory for this skill', '(Re-invocation')):
        # 요청자가 쓴 것이 아닌 것(하위 작업 보고·훅 피드백·시스템 알림·스킬 본문)은 거두지 않는다
        return ''
    return t


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    cwd = project_root(d)   # 하위 폴더로 옮겨 가도 같은 수신함
    tp = d.get('transcript_path')
    inbox_dir = os.path.join(cwd, '.claude')
    inbox = os.path.join(inbox_dir, 'instruction_inbox.jsonl')
    seen = set()
    if os.path.exists(inbox):
        for line in open(inbox, encoding='utf-8'):
            try:
                seen.add(json.loads(line)['key'])
            except Exception:
                pass
    new = []
    cand = []
    if tp and os.path.exists(tp):
        for line in open(tp, encoding='utf-8'):
            try:
                o = json.loads(line)
            except Exception:
                continue
            for t in texts(o):
                cand.append((o.get('timestamp', ''), o.get('sessionId', ''), t))
    if d.get('hook_event_name') == 'UserPromptSubmit' and isinstance(d.get('prompt'), str):
        cand.append(('now', d.get('session_id', ''), d['prompt']))
    for ts, sid, t in cand:
        t = clean(t)
        if not t:
            continue
        key = re.sub(r'\s+', '', t)[:80]
        if key in seen:
            continue
        seen.add(key)
        new.append({'key': key, 'ts': ts, 'session': sid, 'text': t, 'classified': False})
    if new:
        os.makedirs(inbox_dir, exist_ok=True)
        with open(inbox, 'a', encoding='utf-8') as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    # 이 훅은 원문 수집만 한다(낱말 감지로 알림을 넣지 않는다).


if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
