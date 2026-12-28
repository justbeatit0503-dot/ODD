#!/usr/bin/env python3
"""보고서 형식 관문: 사람(요청자)이 읽을 보고서를 만들기 전에, 형식을 질문창으로 묻게 강제한다.

이유: 글만 가득한 보고서가 되풀이되는데, 매번 시각 보고서로 강제하면 시간과 토큰이 너무 든다. 그래서 매번 요청자가 고른다.

동작
- UserPromptSubmit: 요청자가 직접 친 메시지 시각을 적는다(답의 유효 범위 = 그 메시지 이후).
- PreToolUse(Write·Artifact·Bash·Agent·Skill):
  1) 후보 거르기(계산): 문서 확장자(html·pdf·pptx·docx) 또는 보고서 낱말이 든 md를 만드는 쓰기, 보고서 낱말이 든 하위 에이전트 위임,
     시각 보고서 스킬(premium-deck-pdf) 부르기.
     제품 화면 코드 폴더, ~/.claude 아래, 시험·빌드 폴더는 후보가 아니다. 하위 에이전트 자신의 쓰기는 보지 않는다(위임 때 판정).
  2) 이미 답이 묶인 작업 폴더면 통과(세션·폴더당 한 번). 마지막 요청자 메시지 뒤에 받은 답이 있으면 이 폴더에 묶고 통과
     (답 하나가 그 요청 안의 보고서 전부에 통한다).
  3) 뜻 판정(격리된 작은 모델): 요청자의 마지막 메시지 + 만들려는 것을 보고 "요청자가 읽을 보고서·정리 문서인가". 아니면 기억하고 통과.
  4) 보고서인데 답이 없으면 막고, 정해진 질문(머리 '보고서 형식')을 띄우라고 알린다.
  5) 답이 '시각 보고서'인데 premium-deck-pdf 스킬을 부르지 않았으면 막는다.
- PostToolUse(AskUserQuestion): 머리가 '보고서 형식'인 질문의 답을 기록한다(답은 요청자가 질문창에서 고른 것이라 위조할 수 없다).
- 요청자가 '강행'처럼 직접 시키면 통과(hookroot.user_ordered). 오류는 막지 않고 통과한다.
- 검증 관문: ~/.claude/harness/validated.json 에 이 파일의 지금 해시가 올라 있을 때만 막는다. 아니면 기록만 한다(README 참고).
"""
import hashlib, importlib.util, json, os, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import hookroot
except Exception:
    sys.exit(0)

HOME = os.path.expanduser("~")
ST = os.path.join(HOME, ".claude", "harness", "report_form")
LOG = os.path.join(ST, "gate_log.jsonl")
HEADER = "보고서 형식"
VISUAL_SKILL = "premium-deck-pdf"

_spec = importlib.util.spec_from_file_location("hcigate", os.path.join(os.path.dirname(os.path.abspath(__file__)), "hci-gate.py"))
hci = importlib.util.module_from_spec(_spec)
try:
    _spec.loader.exec_module(hci)
except Exception:
    sys.exit(0)
REPORT_SKILLS = {"premium-deck-pdf"}   # 시각 보고서로 들어가는 입구
AGENT_HINT = re.compile(r"보고서|리포트|브리핑|정리\s*(문서|자료|본)|요약본|\.(pdf|html?|docx|pptx)\b|\bPDF\b|덱|발표 ?자료|report", re.I)

DOC_EXT = {".html", ".htm", ".pdf", ".pptx", ".docx"}
MD_EXTRA = ["정리", "분석", "검토", "조사", "결과", "설명", "해설", "현황", "비교", "review", "analysis"]   # hci 관문보다 넓게: 뜻은 판정기가 가른다
SCHEMA = {"type": "object", "properties": {"report": {"type": "boolean"}, "why": {"type": "string"}}, "required": ["report", "why"]}
NON_USER = re.compile(r"^\s*(<agent-message|<task-notification|Another Claude session|Stop hook feedback|This session is being continued|\(Re-invocation of|\[Request interrupted|<system-reminder>)")


def log(x):
    try:
        os.makedirs(ST, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.strftime("%FT%T"), **x}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def validated():
    try:
        v = json.load(open(os.path.join(HOME, ".claude", "harness", "validated.json"), encoding="utf-8"))
        return v.get("report-form-gate.py", {}).get("sha256") == hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()
    except Exception:
        return False


def load(sid):
    try:
        return json.load(open(os.path.join(ST, sid + ".json"), encoding="utf-8"))
    except Exception:
        return {"last_prompt_t": 0, "answers": [], "keys": {}, "cls": {}}


def save(sid, s):
    os.makedirs(ST, exist_ok=True)
    json.dump(s, open(os.path.join(ST, sid + ".json"), "w", encoding="utf-8"), ensure_ascii=False)


def candidate(p):
    """문서로 읽힐 파일인가(계산). 화면 코드·~/.claude·시험 폴더는 아니다."""
    if not p or p.startswith(hci.CLAUDE_DIR) or any(s in p for s in hci.EXCL):
        return False
    e = os.path.splitext(p)[1].lower()
    if e in (".html", ".htm") and any(s in p for s in hci.SCREEN_DIRS) and not any(s in p for s in ("/report", "보고")):
        return False   # 제품 화면 코드
    if e in DOC_EXT:
        return True
    if e == ".md":
        b = os.path.basename(p)
        if b in hci.MD_NEVER_NAMES or any(x in p for x in hci.MD_NEVER_SUBSTR):
            return False
        return hci.human_facing(p) or any(k in b.lower() for k in MD_EXTRA)
    return False


def last_user_text(tp):
    return hookroot.last_user_text(tp)[-2500:]   # 공용 판독(압축 요약·에이전트 보고 제외, IDE·붙여 넣기 꼬리표 걷어 냄)


def skill_called(tp, name):
    hit = False
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                x = json.loads(line)
            except Exception:
                continue
            if x.get("type") == "system" and x.get("subtype") == "compact_boundary":
                hit = False
            if x.get("type") == "assistant":
                for c in (x.get("message") or {}).get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        i = c.get("input") or {}
                        if c.get("name") == "Skill" and str(i.get("skill", "")).split(":")[-1] == name:
                            hit = True
                        elif c.get("name") in ("Read", "Bash") and f"skills/{name}/SKILL.md" in json.dumps(i, ensure_ascii=False):
                            hit = True
    except OSError:
        pass
    return hit


def judge(user_text, what):
    q = ("AI 작업자가 요청자를 위해 무언가를 만들려 한다. 이것이 '요청자(사람)가 읽고 이해·판단하도록 건넬 보고서·정리 문서'인지 판정한다.\n"
         "보고서다: 조사·분석·검토·실험 결과 보고, 브리핑, 구조·로직·흐름 설명 자료, 정리 PDF·HTML·md, 제안서, 결정 자료, 발표 자료.\n"
         "보고서가 아니다: 앱·웹 제품 화면 코드나 그 기능 구현, 디자인 시안·예상 화면(고르기용 화면 모양), 내려받은 파일 저장, "
         "시험·검사·렌더 확인용 중간 파일, 도구 입력·템플릿, 정해진 형식의 정기 기록(작업 기록·일일 보고 등), 실험용 산출물.\n"
         "하위 에이전트에게 맡기는 지시일 때: 요청자의 마지막 메시지가 사람이 읽을 보고서·정리 자료·발표 자료를 요구하고 이 위임이 그 자료를 만드는 일의 일부면 보고서다. "
         "요청자가 질문·확인·조사·코드 작업을 시켰고 하위 작업자의 결과(조사 노트·검토 결과·페이지 요약)가 상위 작업자에게만 돌아가면 보고서가 아니다.\n"
         "요청자의 마지막 메시지와 만들려는 것을 함께 보고 판단한다.\n\n"
         f"[요청자의 마지막 메시지]\n{user_text[:2500]}\n\n[만들려는 것]\n{what[:2500]}")
    try:
        r = subprocess.run([hci_claude_bin(), "-p", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                            "--model", "haiku", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), q],
                           cwd="/tmp", capture_output=True, text=True, timeout=45)
        out = json.loads(r.stdout); res = out.get("structured_output") or json.loads(out.get("result", "{}"))
        return bool(res.get("report")), str(res.get("why", ""))[:200]
    except Exception as e:
        log({"ev": "judge_error", "err": str(e)[:200]})
        return None, ""


def hci_claude_bin():
    import glob
    c = sorted(glob.glob(os.path.join(HOME, ".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")))
    return c[-1] if c else "claude"


ASK = ("질문창(AskUserQuestion)을 이 모양으로 띄운다 — header: '" + HEADER + "', 질문: '<무엇에 대한 보고서인지 한 구절> — 어떤 형식으로 만들까요?', "
       "선택지 둘: ① '시각 보고서' — premium-deck-pdf 스킬로 전체 구성도·실물 사진·실제 화면·도식, 주장 검증까지. 시간·토큰이 많이 듦(예상 쪽 수·시간을 한 구절로) "
       "② '간단한 텍스트' — 표와 짧은 글 위주(md·채팅), 그림 없음, 빠르고 쌈. "
       "얽힌 차원(대상 수 × 단계 수 × 근거 종류 등)이 셋 이상이면 ①, 아니면 ②를 첫 자리에 두고 '(추천)'을 붙인다. 답을 받은 뒤 다시 하라.")


def on_prompt(d):
    p = (d.get("prompt") or "").strip()
    if not p or NON_USER.match(p):
        return
    sid = d.get("session_id") or "x"; s = load(sid); s["last_prompt_t"] = time.time(); save(sid, s)


def on_post(d):
    if d.get("tool_name") != "AskUserQuestion":
        return
    qs = (d.get("tool_input") or {}).get("questions") or []
    if not any(HEADER in str(q.get("header", "")) for q in qs):
        return
    resp = d.get("tool_response")
    if isinstance(resp, dict) and isinstance(resp.get("answers"), dict):
        qh = {q.get("question"): q.get("header", "") for q in qs}
        txt = " ".join(str(v) for k, v in resp["answers"].items() if HEADER in str(qh.get(k, HEADER)))
    else:
        txt = resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False)
        txt = txt.split("answered", 1)[-1]
    choice = "시각" if "시각" in txt else "텍스트" if ("텍스트" in txt or "간단" in txt) else "기타"
    sid = d.get("session_id") or "x"; s = load(sid)
    s["answers"].append({"t": time.time(), "choice": choice, "raw": txt[:400]}); save(sid, s)
    log({"ev": "answer", "sid": sid, "choice": choice})


def on_pre(d):
    tool = d.get("tool_name", ""); ti = d.get("tool_input") or {}
    if d.get("agent_id") or d.get("agent_type"):
        return 0   # 하위 작업자의 쓰기는 위임(Agent) 때 판정했다
    sid = d.get("session_id") or "x"; tp = d.get("transcript_path", "")
    items = []   # (열쇠, 판정에 보일 설명)
    if tool in ("Write", "Artifact"):
        p = hci.norm(ti.get("file_path") or "")
        if candidate(p):
            items.append(("dir:" + os.path.dirname(p), f"{tool} {p}\n내용 앞부분:\n{str(ti.get('content', ''))[:1500]}"))
    elif tool == "Bash":
        cmd = ti.get("command") or ""
        for pat in hci.BASH_PATTERNS:
            for m in pat.finditer(cmd):
                p = m.group(1)
                if not p.startswith(("/", "~")):
                    p = os.path.join(d.get("cwd") or os.getcwd(), p)
                p = hci.norm(p)
                if candidate(p) and not hci.BACKUPISH.search(p):
                    items.append(("dir:" + os.path.dirname(p), f"Bash 명령으로 {p} 를 만듦\n명령 앞부분:\n{cmd[:1200]}"))
    elif tool == "Agent":
        pr = str(ti.get("prompt", ""))
        if AGENT_HINT.search(pr):
            items.append(("agent:" + hashlib.sha1(pr[:600].encode()).hexdigest()[:12], f"하위 에이전트에게 위임하는 지시:\n{pr[:2000]}"))
    elif tool == "Skill":
        nm = str(ti.get("skill", "")).split(":")[-1]
        if nm in REPORT_SKILLS:
            items.append(("skill:" + (d.get("cwd") or ""), None))
    if not items:
        return 0
    s = load(sid)
    for key, what in items:
        if key in s["keys"]:
            continue
        fresh = [a for a in s["answers"] if a["t"] > s.get("last_prompt_t", 0)]
        if fresh:
            a = fresh[-1]; s["keys"][key] = a["choice"]; save(sid, s)
            log({"ev": "bind", "sid": sid, "key": key, "choice": a["choice"]})
            continue
        c = s["cls"].get(key) if what is not None else {"report": True, "why": "시각 보고서 스킬을 부름"}
        if c is None:
            rep, why = judge(last_user_text(tp), what)
            if rep is None:
                continue   # 판정 실패 → 통과
            c = {"report": rep, "why": why}; s["cls"][key] = c; save(sid, s)
            log({"ev": "judge", "sid": sid, "key": key, "report": rep, "why": why})
        if not c["report"]:
            continue
        if hookroot.user_ordered(d, gate="산출물 만들기", reason=f"보고서 형식 관문: 형식을 아직 묻지 않음({c['why'][:120]})"):
            log({"ev": "pass_user_order", "sid": sid, "key": key}); continue
        if not validated():
            log({"ev": "advisory_only(미검증)", "sid": sid, "key": key}); continue
        log({"ev": "block", "sid": sid, "key": key, "tool": tool})
        print(f"[보고서 형식 관문] 막음: 요청자가 읽을 보고서를 만들려 하는데({c['why'][:120]}), 이번 요청에서 형식을 아직 묻지 않았다.\n"
              f"- {ASK}\n- 시각 보고서인지 간단한 텍스트인지는 매번 요청자가 고른다(시간·토큰 때문에).", file=sys.stderr)
        return 2
    # 시각 보고서를 골랐으면 스킬을 먼저
    for key, what in items:
        if what is not None and s["keys"].get(key) == "시각" and not skill_called(tp, VISUAL_SKILL) and validated():
            log({"ev": "block_skill", "sid": sid, "key": key})
            print(f"[보고서 형식 관문] 막음: 요청자가 '시각 보고서'를 골랐다. `{VISUAL_SKILL}` 스킬을 Skill 도구로 불러 그 절차를 따른 뒤 다시 하라.", file=sys.stderr)
            return 2
    return 0


def main():
    d = json.load(sys.stdin)
    ev = d.get("hook_event_name")
    if ev == "UserPromptSubmit":
        on_prompt(d); return 0
    if ev == "PostToolUse":
        on_post(d); return 0
    if ev == "PreToolUse":
        return on_pre(d)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
