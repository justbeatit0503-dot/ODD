#!/usr/bin/env python3
"""작업 상태 동기화(전역): 목표 표류·맥락 오염을 사람의 기억이 아니라 장치로 막는다.
- UserPromptSubmit: 작업 폴더의 작업 원장(이름에 '작업원장'·'지식동기화'가 든 .md)에서 목적 한 줄과 아직 안 끝난 일(🔵⬜⏳🔴)을 뽑아
  '지금 상태'로 넣는다. 파일에서 매번 새로 읽으므로 고정 문구가 아니고, 압축·긴 대화에도 목표가 사라지지 않는다.
- Stop: 이번 차례에 결과물 파일을 바꿨는데(원장 파일 제외) 작업 원장이 이번 차례에 갱신되지 않았으면 막는다(결정적 검사).
원장 파일이 없는 폴더에서는 아무것도 하지 않는다(분야 무관).
- 이 대화에 이어진 목표 파일(goalfile.py)이 있으면 그것을 먼저 넣는다."""
import glob, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hookroot import project_root, session_start
import goalfile

def ledgers(cwd):
    d, home, out = os.path.realpath(cwd), os.path.expanduser("~"), []
    while d not in ("/",):
        out += [p for p in glob.glob(os.path.join(d, "*.md")) if re.search(r"(작업원장|지식동기화)", os.path.basename(p))]
        if out or d == home:
            break
        d = os.path.dirname(d)
    return out

def turn_start(tp):
    t0 = 0
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                x = json.loads(line)
            except Exception:
                continue
            c = (x.get("message") or {}).get("content")
            if x.get("type") == "user" and isinstance(c, str) and c.strip() and not c.startswith("<"):
                ts = x.get("timestamp", "")
                try:
                    t0 = time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
                except Exception:
                    pass
    except OSError:
        pass
    return t0

def changed_files(tp, since):
    files = set()
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                x = json.loads(line)
            except Exception:
                continue
            if x.get("type") != "assistant":
                continue
            ts = x.get("timestamp", "")
            try:
                t = time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
            except Exception:
                continue
            if t < since:
                continue
            for c in (x.get("message") or {}).get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") in ("Write", "Edit", "NotebookEdit", "MultiEdit"):
                    files.add((c.get("input") or {}).get("file_path", ""))
    except OSError:
        pass
    return files

def size_of(tp):
    """(사용자가 한 말의 수, 바꾼 파일 수). 임시 자리와 ~/.claude 는 세지 않는다."""
    n = 0
    try:
        for line in open(tp, encoding="utf-8"):
            if '"type":"user"' not in line and '"type": "user"' not in line:
                continue
            try:
                x = json.loads(line)
            except Exception:
                continue
            c = (x.get("message") or {}).get("content")
            if x.get("type") != "user" or x.get("isMeta") or x.get("isCompactSummary") or x.get("isSidechain"):
                continue
            t = c if isinstance(c, str) else " ".join(b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
            if re.sub(r"<([a-zA-Z_-]+)[^>]*>.*?</\1>", " ", t, flags=re.S).strip():
                n += 1
    except OSError:
        pass
    return n, len([f for f in changed_files(tp, 0) if f and "/tmp/" not in f and "/.claude/" not in f])

def lost_messages(root, hours=72):
    """수신함(요청자가 실제로 보낸 말)에 있는데 요청자 원문 원장(이름에 '원문'이 든 .md)에 없는 메시지. 글자 짝(한글 두 글자) 겹침으로 뜻이 같은지 본다(욕설·띄어쓰기를 다듬어 옮겨도 잡히게)."""
    ib = os.path.join(root, ".claude", "instruction_inbox.jsonl")
    led = [p for p in glob.glob(os.path.join(root, "*.md")) if "원문" in os.path.basename(p)]
    if not os.path.exists(ib) or not led:
        return []
    bg = lambda t: (lambda h: {h[i:i + 2] for i in range(len(h) - 1)})(re.sub(r"[^가-힣]", "", t))
    secs = [bg(x) for p in led for x in re.split(r"\n## ", open(p, encoding="utf-8").read())]
    cut = time.time() - hours * 3600
    out = []
    for l in open(ib, encoding="utf-8"):
        try:
            r = json.loads(l)
        except Exception:
            continue
        t, ts = r.get("text", ""), r.get("ts", "")
        if t.startswith(("Another Claude", "Stop hook", "Goal check", "[SYSTEM", "<")):
            continue
        try:
            if ts and ts != "now" and time.mktime(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone < cut:
                continue
        except Exception:
            pass
        if t.startswith("[질문 창]"):
            t = t.split("→")[-1]
        t = re.sub(r"<pasted_content.*?(</pasted_content>|$)", " ", t, flags=re.S)[:400]   # 붙여 넣은 자료는 요청자 말이 아니므로 빼고 앞부분 말만 견준다
        b = bg(t)
        if len(b) < 6:
            continue
        if max((len(b & x) / len(b) for x in secs), default=0) < 0.35:
            out.append((ts, t[:80].replace("\n", " ")))
    return out

def main():
    d = json.load(sys.stdin)
    ev, cwd = d.get("hook_event_name"), d.get("cwd") or os.getcwd()
    goals = goalfile.for_session(d.get("session_id"))
    L = ledgers(session_start(d)) + [g["path"] for g in goals]
    if not L and ev != "UserPromptSubmit":
        return 0
    if ev == "UserPromptSubmit":
        lines = []
        for g in goals[:2]:                      # 지금 하는 일의 목표가 맨 앞
            lines += [goalfile.brief(g), ""]
        for p in ledgers(session_start(d)):
            if p in [g["path"] for g in goals]:
                continue
            txt = open(p, encoding="utf-8").read().splitlines()
            pur = next((l for l in txt if l.startswith("**목적") or "최종 목적" in l), "") or (goalfile.read(p) or {}).get("purpose", "")
            if pur:
                lines.append("목적: " + pur.strip()[:200])
            rows = [l for l in txt if l.startswith("|") and re.search("(🔵|⬜|⏳|🔴)", l)]
            lines += [re.sub(r"\s+", " ", r)[:150] for r in rows[:14]]
        if not goals:                            # 큰 일인데 목표 파일이 없다: 채팅으로만 끌고 가지 않게 알린다
            n, files = size_of(d.get("transcript_path", ""))
            if n >= 3 and files >= 5:
                lines.insert(0, f"[목표 파일 없음] 이 대화는 {n}번째 말이고 파일 {files}개를 바꿨는데 이어진 목표 파일이 없다. 여러 단계로 이어지는 일이면 다음 작업 전에 '{goalfile.KEY}'가 이름에 든 md 하나에 목적(**목적:** 한 문장), 위계(맨 위 답과 부분 표), 진행 표를 쓴다. 쓰면 이 대화와 저절로 이어진다.\n")
        if lines:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
                  "[지금 상태 · 원장에서 자동 추출] 이 메시지는 아래 진행 중인 일과 목적 위에서 처리한다(새 지시는 더하고, 앞의 일을 지우지 않는다). 이 말이 목적이나 위계를 바꾸면 목표 파일의 위계부터 고치고, 세부는 그다음에 고친다:\n" + "\n".join(lines)[:3500]}}, ensure_ascii=False))
        return 0
    if ev == "Stop":
        if d.get("stop_hook_active"):
            return 0
        tp = d.get("transcript_path", "")
        lost = lost_messages(project_root(d))
        if lost:
            print(json.dumps({"decision": "block", "reason": "[지시 유실] 요청자가 보낸 말 " + str(len(lost)) + "건이 요청자 원문 원장에 없습니다. 원문 그대로(시각 포함) 원장에 옮기고, 그 지시를 지금 일에 반영한 뒤 끝내세요: " + " / ".join(f"{a} {b}" for a, b in lost[:3])}, ensure_ascii=False))
            return 0
        t0 = turn_start(tp)
        ch = [f for f in changed_files(tp, t0) if f and not re.search(r"(원장|지식동기화|/\.claude/|harness/)", f)]
        if not ch:
            return 0
        latest = max(os.path.getmtime(p) for p in L)
        if latest + 1 < t0:
            print(json.dumps({"decision": "block", "reason": "[상태 동기화] 이번 차례에 결과물을 바꿨는데(" + ", ".join(os.path.basename(x) for x in ch[:4]) + ") 작업 원장·지식동기화가 갱신되지 않았습니다. 바뀐 사실(진척·결정·남은 일)을 원장에 반영한 뒤 끝내세요."}, ensure_ascii=False))
        return 0
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
