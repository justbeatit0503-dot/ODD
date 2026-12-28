#!/usr/bin/env python3
"""스킬 관문(전역): 생각 도구가 필요한 상황에서 도구를 쓰지 않고 만들기·위임으로 넘어가는 것을 막는다.
두 단계:
1) UserPromptSubmit: 격리된 판정 모델이 요청자 메시지를 읽고 '계획·설계·위계·문제 정의·충돌 해소·방향 결정'처럼
   생각 도구가 필요한지, 필요하면 어떤 스킬인지 뜻으로 판정한다(낱말 목록 없음). 결과를 ~/.claude/harness/skill_need/<세션>.json 에 적는다.
2) PreToolUse(Write|Edit|Agent|NotebookEdit): 필요 판정이 있는데, 지금 맥락(마지막 압축 이후)에 해당 스킬 호출(Skill 도구)이 없으면 막는다.
   원장·계획·하네스 기록 파일 쓰기는 막지 않는다(생각을 적는 일이므로).
분야 무관. 실패하면 통과(교착 방지). 판정 기록은 ~/.claude/harness/skill_gate_log.jsonl.
"""
import glob, hashlib, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hookroot   # 사용자 직접 지시 예외

HOME = os.path.expanduser("~")
DIR = os.path.join(HOME, ".claude", "harness", "skill_need")
LOG = os.path.join(HOME, ".claude", "harness", "skill_gate_log.jsonl")
# feedback-altitude 는 관문 강제에 넣지 않는다. 같은 근간의 지적이 다시 나왔을 때 직접 부르는 스킬이다.
SKILLS = {"pyramid-thinking": "아직 정해지지 않은 방향·계획·설계·우선순위·문제 정의를 새로 정해야 하거나, 서로 충돌하는 요구를 풀거나, 남이 실행할 지시문을 써야 함",
          "pyramid-lens": "대상의 본질·구조를 다른 분야에 빗대어 깊이 분석",
          "intent-review": "결과물을 완료·통과로 보고하기 전 검수"}
ALLOW_WRITE = re.compile(r"(지시원장|원장|작업원장|harness/|/\.claude/|plans?/|결정나무|명세|진단|계획)")
SKIP_ASK = re.compile(r"(스킬|skill)\s*(없이|말고|빼고)|(바로|그냥)\s*(해|고쳐|만들|수정|진행)", re.I)   # 사용자가 바로 하라고 직접 시킴
SCHEMA = {"type": "object", "properties": {"need": {"type": "array", "items": {"type": "string", "enum": list(SKILLS)}}, "why": {"type": "string"}}, "required": ["need", "why"]}

def validated(name):
    """검증 관문: 이 장치의 지금 파일이 표본 시험을 통과해 validated.json 에 올랐을 때만 막는다. 아니면 경보(기록)만."""
    try:
        v = json.load(open(os.path.join(os.path.expanduser("~"), ".claude", "harness", "validated.json"), encoding="utf-8"))
        return v.get(name, {}).get("sha256") == hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
    except Exception:
        return False

def claude_bin():
    c = sorted(glob.glob(os.path.join(HOME, ".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")))
    return c[-1] if c else "claude"

def log(x):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    except OSError:
        pass

NON_USER = re.compile(r"^\s*(<agent-message|<task-notification|Another Claude session|Stop hook feedback|This session is being continued|\(Re-invocation of|\[Request interrupted)")

def on_prompt(d):
    p = (d.get("prompt") or "").strip()
    if len(p) < 8:
        return
    if NON_USER.match(p):   # 사용자가 쓴 메시지가 아니면 판정하지 않는다(하위 에이전트 회신에 잘못 걸리는 일이 많았다)
        log({"t": time.strftime("%FT%T"), "ev": "skip_non_user", "head": p[:40]})
        return   # 앞선 사용자 메시지의 판정은 그대로 둔다(이미 부른 스킬은 막지 않음)
    if hookroot.OVERRIDE.search(p) or SKIP_ASK.search(p):   # 사용자가 '강행'·'바로 해'처럼 직접 시키면 이번 메시지는 관문 없음
        os.makedirs(DIR, exist_ok=True)
        json.dump({"t": time.time(), "need": [], "why": "사용자 직접 지시로 관문 생략", "prompt": p[:300]},
                  open(os.path.join(DIR, (d.get("session_id") or "x") + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        log({"t": time.strftime("%FT%T"), "ev": "skip_user_order", "head": p[:40]})
        hookroot.shadow(d, "스킬 생략", "pass", "(메시지를 받을 때 낱말로 스킬 관문을 끔)")
        return
    q = ("요청자가 AI 작업자에게 보낸 메시지다. 작업자가 이 메시지에 제대로 응하려면 아래 생각 도구 중 무엇을 먼저 써야 하는지 뜻으로 판정한다. "
         "단순 질문·확인·짧은 사실 조회·진행 상황 질문이면 빈 목록. 이미 정해진 방향 안에서 고치거나 만드는 일, 지적·불만만 있고 새로 정할 방향이 없는 메시지도 빈 목록. 아직 정해지지 않은 방향·구조·기준·계획을 새로 정해야 할 때만 pyramid-thinking.\n"
         + "\n".join(f"- {k}: {v}" for k, v in SKILLS.items()) + f"\n\n[메시지]\n{p[:4000]}")
    try:
        r = subprocess.run([claude_bin(), "-p", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                            "--model", "haiku", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), q],
                           cwd="/tmp", capture_output=True, text=True, timeout=40)
        out = json.loads(r.stdout); res = out.get("structured_output") or json.loads(out.get("result", "{}"))
    except Exception as e:
        log({"t": time.strftime("%FT%T"), "ev": "classify_error", "err": str(e)}); return
    os.makedirs(DIR, exist_ok=True)
    rec = {"t": time.time(), "need": res.get("need", []), "why": res.get("why", ""), "prompt": p[:300]}
    json.dump(rec, open(os.path.join(DIR, (d.get("session_id") or "x") + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    log({"t": time.strftime("%FT%T"), "ev": "need", **rec})
    if rec["need"] and validated("skill-gate.py"):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
              f"[스킬 관문] 독립 판정: 이 메시지에는 {', '.join(rec['need'])} 가 먼저 필요하다({rec['why'][:200]}). 이 스킬을 Skill 도구로 부르고 산출물을 남기기 전에는 결과물 파일 쓰기·편집·위임이 막힌다."}}, ensure_ascii=False))

def skills_in_context(tp):
    """지금 대화 맥락 안에 본문이 들어 있는 스킬. 한번 부른 스킬 본문은 압축 전까지 맥락에 남으므로 메시지마다 다시 부르게 하지 않는다
    (같은 본문이 맥락에 여러 번 쌓이지 않게). 압축 경계를 지나면 다시 센다."""
    called = set()
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                x = json.loads(line)
            except Exception:
                continue
            if x.get("type") == "system" and x.get("subtype") == "compact_boundary":
                called.clear()
                continue
            if x.get("type") == "assistant":
                for c in (x.get("message") or {}).get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill":
                        called.add(str((c.get("input") or {}).get("skill", "")).split(":")[-1])
                    elif isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") in ("Bash", "Read"):
                        t = json.dumps(c.get("input") or {}, ensure_ascii=False)
                        for m in re.findall(r"skills/([\w-]+)/SKILL\.md", t):   # 권한 창 없는 경로로 스킬 본문을 읽고 적용한 경우
                            called.add(m)
    except OSError:
        pass
    return called

def on_tool(d):
    tool = d.get("tool_name")
    if tool not in ("Write", "Edit", "NotebookEdit", "Agent", "MultiEdit"):
        return 0
    if d.get("agent_id") or d.get("agent_type"):   # 위임받은 하위 작업자의 편집은 그 위임 지시가 판정 대상(위임 자체가 Agent 관문을 지남)
        return 0
    inp = d.get("tool_input") or {}
    path = inp.get("file_path") or inp.get("notebook_path") or ""
    if path and ALLOW_WRITE.search(path):
        return 0
    try:
        rec = json.load(open(os.path.join(DIR, (d.get("session_id") or "x") + ".json"), encoding="utf-8"))
    except Exception:
        return 0
    need = [s for s in rec.get("need", []) if s in SKILLS and s != "intent-review"]
    if not need:
        return 0
    done = skills_in_context(d.get("transcript_path", ""))
    miss = [s for s in need if s not in done]
    if not miss:
        return 0
    if hookroot.user_ordered(d, gate="스킬 생략", reason=f"스킬 관문: {', '.join(miss)} 를 먼저 쓰라고 판정됨"):   # 작업 중에 들어온 사용자 메시지에 '강행'이 있으면 통과
        log({"t": time.strftime("%FT%T"), "ev": "pass_user_order", "tool": tool, "path": path, "miss": miss})
        return 0
    if not validated("skill-gate.py"):
        log({"t": time.strftime("%FT%T"), "ev": "advisory_only(미검증)", "tool": tool, "path": path, "miss": miss})
        return 0
    log({"t": time.strftime("%FT%T"), "ev": "block", "tool": tool, "path": path, "miss": miss})
    print(f"[스킬 관문] 막음: 마지막 요청자 메시지에 대해 독립 판정자가 {', '.join(miss)} 를 먼저 쓰라고 판정했는데 아직 부르지 않았다({rec.get('why','')[:160]}). Skill 도구로 부르고 산출물(계획·판정 기록)을 남긴 뒤 다시 하라.", file=sys.stderr)
    return 2

def main():
    d = json.load(sys.stdin)
    ev = d.get("hook_event_name")
    if ev == "UserPromptSubmit":
        on_prompt(d); return 0
    if ev == "PreToolUse":
        return on_tool(d)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
