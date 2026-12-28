#!/usr/bin/env python3
"""SessionStart 훅: 작업 폴더(cwd)부터 홈까지 올라가며 '*지식동기화*.md' 파일을 찾아
세션 컨텍스트로 주입한다. 바깥(상위) 파일이 먼저, 저장소 파일이 나중에 나온다.
파일이 하나도 없으면 아무것도 출력하지 않는다."""
import json, os, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goalfile

KEY = unicodedata.normalize("NFC", "지식동기화")
MAX_LINES = 400  # 파일 하나당 주입 상한
BUDGET = 8000    # 주입 전체 바이트 상한(UTF-8). 넘으면 하네스가 미리보기 2KB만 넘기므로(나머지 기준 소실) 핵심본으로 줄인다

def find_files(start: str):
    home = os.path.expanduser("~")
    found, d = [], os.path.realpath(start)
    while True:
        try:
            names = sorted(os.listdir(d))
        except OSError:
            names = []
        for n in names:
            nn = unicodedata.normalize("NFC", n)
            if KEY in nn and nn.endswith(".md") and os.path.isfile(os.path.join(d, n)):
                found.append(os.path.join(d, n))
        if d in (home, "/") or not d.startswith(home):
            break
        d = os.path.dirname(d)
    return list(reversed(found))  # 상위 → 하위

def main():
    try:
        inp = json.load(sys.stdin)
    except Exception:
        inp = {}
    cwd = inp.get("cwd") or os.getcwd()
    goals = goalfile.for_session(inp.get("session_id"))
    if goals:                                    # 지금 하는 일의 목표가 전체 현황보다 먼저
        print("## 지금 하는 일의 목표 (채팅 요약보다 이 파일이 기준)\n" + "\n\n".join(goalfile.brief(g, 2600) for g in goals[:2]) + "\n")
    files = [f for f in find_files(cwd) if f not in [g["path"] for g in goals]]
    if not files:
        return
    out = [
        "## 지식동기화 (사람이 주인인 파일 — SessionStart 훅이 자동으로 넣음)",
        "의무: ① 작업 전에 아래 내용과 실제 상태(git log·코드)가 어긋나는지 확인하고, 어긋나면 사용자에게 알린다.",
        "② 작업 후에는 바뀐 사실(진척·결정·큰 이슈)만 해당 파일에 짧게 반영하고, 무엇을 고쳤는지 답변에서 밝힌다.",
        "③ '개요(목적)'와 '진도표'는 사람이 정한다 — agent는 고치기 전에 제안만 한다.",
        "",
    ]
    docs = []
    for f in files:
        try:
            docs.append((f, open(f, encoding="utf-8").read().splitlines()))
        except OSError:
            continue
    full = sum(len("\n".join(l[:MAX_LINES]).encode()) for _, l in docs)
    for f, lines in docs:
        out.append(f"### 파일: {f}")
        if full <= BUDGET:
            out.extend(lines[:MAX_LINES])
            if len(lines) > MAX_LINES:
                out.append(f"… ({len(lines) - MAX_LINES}줄 생략 — 전체는 파일을 직접 읽을 것)")
        else:
            out.extend(digest(lines, max(1500, (BUDGET - 900) // max(1, len(docs)))))
            out.append(f"(핵심본: 목적·계속 지킬 원칙·실패 판정·확인 대기만 뽑음. 전체 {len(lines)}줄은 작업 전에 파일을 직접 읽을 것)")
        out.append("")
    print("\n".join(out))

def digest(lines, budget):
    """크기 상한 안에서 사람이 정한 기준을 잃지 않게: 목적 단락, 계속 지킬 원칙(📌), 실패 판정(🔴), 확인 대기(⏳)를 우선 남긴다."""
    keep, used = [], 0
    def add(t):
        nonlocal used
        t = t if len(t) <= 120 else t[:117] + "…"
        b = len(t.encode()) + 1
        if used + b > budget:
            return False
        keep.append(t); used += b; return True
    sec = ""
    for l in lines:                       # 목적: '목적' 이 든 제목 아래 첫 내용
        if l.startswith("#"):
            sec = l
        elif ("목적" in sec or "개요" in sec) and l.strip() and not l.startswith("|"):
            add(l)
    for mark in ("📌", "🔴", "⏳"):
        rows = [l for l in lines if l.startswith("|") and mark in l]
        if rows:
            add(f"[{mark} {len(rows)}개]")
            for r in rows:
                if not add(r):
                    add(f"… {mark} 나머지는 파일에서"); break
    return keep

if __name__ == "__main__":
    main()
