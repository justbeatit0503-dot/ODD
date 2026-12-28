#!/usr/bin/env python3
"""PreCompact 훅: 대화를 압축할 때 요약 지시를 준다(공식 문서: PreCompact의 stdout은 압축 요약 지시로 쓰임, 10,000자 이하).
목적(분야 무관): 압축 뒤에 요청자의 언어·기준이 사라져 기본값으로 미끄러지는 것을 막는다.
- 요약은 요청자가 쓴 언어로 쓴다(요청자 원문에서 판별).
- 요청자 원문 중 계속 지킬 기준·실패 판정·확인 대기를 원문 번호와 함께 그대로 보존하게 한다(작업 폴더의 *지식동기화*.md 에서 📌·🔴·⏳ 행).
"""
import json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goalfile

def user_texts(tp, n=40):
    out = []
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("type") == "user":
                c = (d.get("message") or {}).get("content")
                t = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text")
                if t.strip() and not t.startswith("<"):
                    out.append(t.strip())
            elif d.get("type") == "queue-operation" and d.get("operation") == "enqueue":
                out.append(str(d.get("content", "")).strip())
    except OSError:
        pass
    return out[-n:]

def ledger_rows(cwd, limit=6000):
    key = unicodedata.normalize("NFC", "지식동기화")
    d, home, rows = os.path.realpath(cwd), os.path.expanduser("~"), []
    while True:
        try:
            names = os.listdir(d)
        except OSError:
            names = []
        for nm in names:
            if key in unicodedata.normalize("NFC", nm) and nm.endswith(".md"):
                try:
                    for l in open(os.path.join(d, nm), encoding="utf-8"):
                        if l.startswith("|") and any(m in l for m in ("📌", "🔴", "⏳")):
                            rows.append(l.strip()[:140])
                except OSError:
                    pass
        if d in (home, "/") or not d.startswith(home):
            break
        d = os.path.dirname(d)
    out, used = [], 0
    for r in rows:
        b = len(r.encode())
        if used + b > limit:
            break
        out.append(r); used += b
    return out

def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        d = {}
    us = user_texts(d.get("transcript_path", ""))
    recent = [t for t in us if not t.startswith(("Base directory", "This session", "Caveat"))][-12:]
    votes = sum(1 if len(re.findall(r"[가-힣]", t)) >= len(re.findall(r"[A-Za-z]", re.sub(r"https?://\S+", "", t))) else -1 for t in recent)
    lang = "한국어" if votes >= 0 else "the requester's language"
    rows = ledger_rows(d.get("cwd") or os.getcwd())
    msg = [
        f"이 요약은 {lang}로 쓴다. 요약 뒤의 답변도 요청자의 언어로 이어 간다.",
        "요약에는 반드시 넣는다: 요청자 원문 중 계속 지킬 기준과 아직 끝나지 않은 지시를 원문 그대로(번호가 있으면 번호와 함께), 확인받지 않은 상위 결정, 진행 중인 작업과 그 완료 기준, 검증 결과(통과·불합격과 근거 경로).",
        "요약에서 하지 않는다: 요청자의 지적을 한 줄짜리 규칙으로 줄여 쓰기(그 뒤의 의중과 기준을 함께 적는다), 끝나지 않은 것을 끝났다고 쓰기.",
    ]
    goals = goalfile.for_session(d.get("session_id"))
    if goals:
        msg.insert(0, "요약의 맨 앞에 아래 목표를 그대로 옮긴다. 최근에 다룬 세부 지적이 이 목표를 밀어내지 않게 하고, 세부 목록은 목표 파일과 기록 경로로 대신한다:\n" + "\n\n".join(goalfile.brief(g, 2600) for g in goals[:2]))
    if rows:
        msg.append("다음 원장 행(계속 지킬 원칙·실패 판정·확인 대기)은 요약에 그대로 보존한다:")
        msg.extend(rows)
    print("\n".join(msg)[:9800])

if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
