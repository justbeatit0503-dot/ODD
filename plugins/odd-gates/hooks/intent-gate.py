#!/usr/bin/env python3
"""PreToolUse 훅: 사람이 볼 산출물을 만드는 쪽 밖에서 두 자리에 독립 판정을 건다.

집행하는 원리: 산출물의 모든 아래층(화면 꼴·낱장)은 위층(누가 어떤 처지에서 무엇을 얻으려 하나)에서 끌어낸다.
  위층이 바뀌면 아래층을 다시 끌어낸다. 그 연결은 만든 쪽이 아닌 쪽이 요청자 원문에 대조해 판정한다.

자리 1 — 만들기 전(설계안 판정). 걸리는 행동: 사람용 파일(html·pdf 등)을 쓰는 Write·Edit·Bash,
  그리고 이미 '산출물 폴더'로 등록된 폴더 아래 파일의 Write·Edit(산출물을 스크립트로 만드는 경우).
  요구: 만든 쪽이 목표 파일을 쓴다 → 이 훅이 격리된 판정자(claude -p, 요청자 원문 + 목표와 위계만)를 돌린다.
  합격 기록은 이 훅만 쓴다. 위계가 바뀌거나 요청자 메시지가 새로 오면 다시 판정한다.
자리 2 — 보이기 직전(실물 판정). 걸리는 행동: 이번 세션에 만든 html·pdf를 여는 Bash, Artifact 발행.
  요구: 하위 판정자(Agent)가 요청자 원문과 실물만 받아 실제로 열어 보고 쓴 합격 기록.
  지시문은 이 훅이 만든 고정 파일이고, 만든 쪽은 그 파일을 가리키는 한 줄만 넘길 수 있다. 기록은 하위 작업자만 쓴다.
세부만 고치다 목표를 잃는 일을 막는 규칙:
  ① 목표 파일(goalfile.py) 하나가 기준이다.
  ② 판정은 위에서 아래로(목표 → 위계 → 분량 → 작동). 위가 틀리면 아래는 보지 않는다. 세부 흠은 불합격 사유가 아니라 메모다.
  ③ 불합격 뒤에 위계가 그대로면 다시 판정하지 않고, 만든 것도 고치지 못한다. 위계를 먼저 고친다.
  ④ 세 번 이어지면 판정을 멈추고 위계 표를 요청자에게 보인다.
  ⑤ 큰 일(부분 셋 이상)은 최상단(목적과 부분의 질문)을 요청자에게 보이고 받은 답이 목표 파일에 옮겨져 있어야
     위임·조사·제작으로 내려간다. 옮긴 말이 진짜인지, 보인 뒤에 나온 말인지는 대화 기록과 대조한다.
  ⑥ 판정은 넘치는 것만이 아니라 빠진 것도 센다. 요청자가 담으라고 한 것이 하나라도 답이 없으면 불합격이다.
예외: 요청자의 마지막 메시지에 '강행'이 있으면 통과. 판정자 오류·시간 초과는 통과(교착 방지)하고 기록한다.
"""
import glob, hashlib, importlib.util, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goalfile

HOME = os.path.expanduser("~")
HOOKS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("INTENT_ROOT") or os.path.join(HOME, ".claude", "harness", "intent")
REC = os.path.join(ROOT, "records")
FOLDERS = os.path.join(ROOT, "folders.json")
LOG = os.path.join(ROOT, "gate_log.jsonl")
CLAUDE_DIR = os.path.join(HOME, ".claude") + "/"
EXEMPT_NAMES = {"plan.md", "CLAUDE.md", "MEMORY.md", "SKILL.md", "README.md", "지적장부.md", "지시기록.md", "그림장부.md"}
EXEMPT_SUB = ["/검증/", "/.claude/", "/memory/", "todo_", "/node_modules/", "/.venv/", "/__pycache__/", "/.git/"]
SHOW = re.compile(r"(Google Chrome|(?:^|[;&|]\s*|\s)open\s)", re.I)
SHOW_PATH = re.compile(r"""['"]?((?:/|~|\.{1,2}/)?[^\s'";|&<>()]+\.(?:html?|pdf))\b['"]?""", re.I)
CANON = re.compile(r"^\S*/harness/intent/records/\S+/지시\.md 를 읽고 그대로 수행하라\.$")


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HOOKS, fn))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def log(ev):
    try:
        os.makedirs(ROOT, exist_ok=True)
        ev["t"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except Exception:
        pass


class UT(str):
    """요청자 메시지. prev = 그 직전에 만든 쪽이 한 말의 끝부분(짧은 답이 무엇에 대한 답인지 알기 위한 참고)."""
    prev = ""


NOT_USER = ("This session is being continued from a previous conversation", "Another Claude session sent a message",
            "[SYSTEM NOTIFICATION", "[Request interrupted")


def user_texts(tp):
    """요청자가 직접 친 메시지만(시스템 주입·압축 요약·도구 결과·하위 보고 제외). 각 항목에 직전 만든 쪽 말을 prev로 단다."""
    out = []
    prev = ""

    def add(t):
        nonlocal prev
        u = UT(t[:3000]); u.prev = prev[-1500:]; prev = ""
        out.append(u)
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("isSidechain"):
                continue
            if d.get("type") == "assistant":
                c = (d.get("message") or {}).get("content")
                t = " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text").strip() if isinstance(c, list) else ""
                if t:
                    prev = (prev + "\n" + t) if prev else t
                continue
            if d.get("type") == "user":
                if d.get("isMeta") or d.get("isCompactSummary") or d.get("sourceToolUseID"):
                    continue
                c = (d.get("message") or {}).get("content")
                if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
                    continue
                t = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text")
                t = re.sub(r"<([a-zA-Z_-]+)[^>]*>.*?</\1>", " ", t, flags=re.S).strip()
                if t and not t.startswith(NOT_USER):
                    add(t)
            elif d.get("type") == "queue-operation" and d.get("operation") == "enqueue":
                q = str(d.get("content", "")).strip()
                if q and not q.startswith("<") and not q.startswith(NOT_USER):
                    add(q)
    except OSError:
        pass
    return out


def talk(tp):
    """[(그 직전에 요청자에게 보인 글 전부, 요청자의 말)]. 질문 창으로 묻고 답한 것도 센다."""
    out, said, asked = [], "", {}
    try:
        for line in open(tp, encoding="utf-8"):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("isSidechain"):
                continue
            c = (d.get("message") or {}).get("content")
            if d.get("type") == "assistant" and isinstance(c, list):
                for x in c:
                    if isinstance(x, dict) and x.get("type") == "text":
                        said += "\n" + x.get("text", "")
                    elif isinstance(x, dict) and x.get("type") == "tool_use" and x.get("name") == "AskUserQuestion":
                        said += "\n" + json.dumps(x.get("input"), ensure_ascii=False); asked[x.get("id")] = True
            elif d.get("type") == "user" and not (d.get("isMeta") or d.get("isCompactSummary") or d.get("sourceToolUseID")):
                if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
                    if any(x.get("tool_use_id") in asked for x in c if isinstance(x, dict)):
                        a = (d.get("toolUseResult") or {}).get("answers") if isinstance(d.get("toolUseResult"), dict) else None
                        for v in (a or {}).values():
                            out.append((said, str(v)))
                        said = "" if a else said
                    continue
                t = c if isinstance(c, str) else " ".join(x.get("text", "") for x in (c or []) if isinstance(x, dict) and x.get("type") == "text")
                t = re.sub(r"<([a-zA-Z_-]+)[^>]*>.*?</\1>", " ", t, flags=re.S).strip()
                if t and not t.startswith(NOT_USER):
                    out.append((said, t)); said = ""
            elif d.get("type") == "queue-operation" and d.get("operation") == "enqueue":
                q = str(d.get("content", "")).strip()
                if q and not q.startswith("<") and not q.startswith(NOT_USER):
                    out.append((said, q)); said = ""
    except OSError:
        pass
    return out


LOOKUPS = 5      # 최상단을 세우는 데 필요한 바깥 확인은 이만큼까지 막지 않는다(임의로 정한 수)


def top_first(data, g, what):
    """큰 일의 최상단이 확인되지 않았으면 막을 이유를, 아니면 None."""
    if not goalfile.needs_ok(g):
        return None
    why = goalfile.agreed(g, talk(data.get("transcript_path") or ""))
    if not why:
        return None
    return (f"[의도 관문 · 최상단 먼저] 막음: {what}. {why}\n"
            f"- 목표 파일: {g['path']}\n"
            "- 할 일: 목적, 맨 위 답, 부분마다의 질문과 답과 이어지는 까닭만 요청자에게 답으로 보이고 맞는지 묻는다. 조사·쪽 나눔·위임·제작은 하지 않는다.\n"
            "- 답을 받으면 목표 파일에 `**최상단 확인:** 요청자의 말 그대로` 한 줄을 적는다. 이 훅이 대화 기록과 대조한다.\n"
            "- 이 일과 상관없는 다른 일이면 그 일의 목표 파일을 먼저 열어 고쳐(예: 진행 표) 이 대화의 지금 일을 바꾼다.")


def originals(us, budget=16000):
    """최근 것부터 예산 안에서 담되, 맨 처음 요청은 항상 넣는다."""
    keep, used = [], 0
    for i in range(len(us) - 1, -1, -1):
        cost = len(us[i]) + len(getattr(us[i], "prev", ""))
        if used + cost > budget and keep:
            break
        keep.append((i, us[i])); used += cost
    if us and all(i != 0 for i, _ in keep):
        keep.append((0, us[0]))
    keep.sort()
    def one(i, t):
        pv = getattr(t, "prev", "")
        head = f"(참고 — 이 메시지 직전에 만든 쪽이 한 말의 끝부분. 요청자의 말이 아니다)\n{pv}\n\n" if pv else ""
        return f"{head}[{i + 1}번째 메시지 — 요청자]\n{t}"
    return "\n\n".join(one(i, t) for i, t in keep)


def folders():
    try:
        return json.load(open(FOLDERS, encoding="utf-8"))
    except Exception:
        return []


def register(d):
    fs = folders()
    if d not in fs:
        fs.append(d)
        try:
            os.makedirs(ROOT, exist_ok=True)
            json.dump(fs, open(FOLDERS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass


def registered_parent(p):
    fs = set(folders())
    d = os.path.dirname(p)
    for _ in range(4):
        if d in fs:
            return d
        if d in ("/", HOME):
            break
        d = os.path.dirname(d)
    return None


def exempt(p):
    return (not p or p.startswith(CLAUDE_DIR) or p.startswith("/tmp/") or p.startswith("/private/tmp/")
            or os.path.basename(p) in EXEMPT_NAMES or any(s in p for s in EXEMPT_SUB))


def claude_bin():
    c = sorted(glob.glob(os.path.join(HOME, ".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")))
    return c[-1] if c else "claude"


LAYERS = """위에서 아래로 본다. 위 층이 틀리면 거기서 멈추고 아래 층은 보지 않는다.
1층 목표: 목적 문장이 요청자가 처음 부탁한 것, 그리고 그 뒤에 요청자가 목표 자체를 고쳐 말한 것과 맞는가. 만든 쪽이 세운 다른 목표로 바뀌지 않았는가. 뒤에 온 세부 지적이 처음 목표를 밀어내지 않았는가.
2층 위계: 맨 위 답이 목적에 통째로 답하는가. 부분마다 질문 하나와 답 하나인가. 부분들이 같은 높이이고, 겹치지 않고, 합치면 맨 위 답이 되는가. 한 부분에 큰 결론과 낱낱의 사실처럼 높이가 다른 것이 섞였는가. 목적에 든 질문이 통째로 빠졌는가.
3층 분량: 요청자가 바란 깊이보다 많거나 깊지 않은가, 반대로 얕거나 모자라지 않은가. 빼도 목적을 이루는 부분이 있는가. 줄이라거나 글이 많다는 말은 목적 없는 것을 빼고 겹쳐서 압축하라는 뜻이지, 담으라고 한 내용을 빼라는 뜻이 아니다. 받는 사람이 부분 하나를 보고 그 답을 바로 말할 수 있는가."""

COUNT = """판정하기 전에 먼저 센다. 느낌이 아니라 이 셈이 1~3층 판정의 근거다.
- core: 요청자가 처음 부탁에서 결국 알고 싶어 한 질문을 1~4개로 쓴다. 뒤에 온 말은 목표 자체를 바꾼 것만 넣는다. 꼴이나 세부를 고치라는 말, 만든 쪽이 스스로 더한 질문은 넣지 않는다.
- asks: 요청자가 이 산출물에 담으라고 한 내용을 첫 부탁부터 마지막 말까지 하나도 빼지 않고 뽑는다. 나중에 더한 요구도 처음 것과 같은 무게다. 같은 내용은 하나로 묶는다. 넣지 않는 것: 꼴(글자 수, 색, 말투)과 일하는 방식에 대한 말, 이 산출물이 아니라 다른 일을 시킨 말, 요청자가 스스로 거두었거나 다른 데 두기로 한 것, 만든 쪽이 스스로 더한 것. 요구마다
  · where: 답하는 부분의 이름. 없으면 빈 글자.
  · got: "있음" = 그 부분을 보면 요청자가 물은 만큼의 답을 말할 수 있다. "겉만" = 낱말이나 한 줄만 나오고, 그것으로는 물은 것을 알 수 없다. "없음" = 어디에도 없다.
- parts: 부분(쪽, 화면, 묶음)을 하나도 빼지 않고 차례로 쓴다. 표지·목차도 부분이다. 부분마다
  · need: 이 부분을 통째로 빼면 asks 하나가 답을 잃거나 맨 위 답의 근거가 사라지는가. 다른 부분과 같은 답을 되풀이하는 부분, 어느 요구와도 이어지지 않는 낱낱을 늘어놓는 부분은 false다. 후하게 주지 마라.
  · say: 받는 사람이 이 부분을 처음 5초 보고 말할 수 있는 답 한 문장. 높이가 다른 것이 섞였거나 글이 많아 한 문장으로 말할 수 없으면 빈 글자로 둔다. 목차·표지는 전체의 답이 한 문장으로 보여야 하고, 거기에 낱낱의 수나 이름이 함께 놓였으면 빈 글자다.
  · whole: 여러 부분을 한데 묶어 전체나 한 묶음을 보여 주는 것이 이 부분의 몫이면 true(표지, 목차, 묶음의 첫 부분, 맨 위 요약). 아니면 false."""

SCHEMA = {"type": "object", "properties": {
    "core": {"type": "array", "items": {"type": "string"}},
    "asks": {"type": "array", "items": {"type": "object", "properties": {"ask": {"type": "string"}, "where": {"type": "string"}, "got": {"type": "string", "enum": ["있음", "겉만", "없음"]}}, "required": ["ask", "where", "got"]}},
    "parts": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "need": {"type": "boolean"}, "say": {"type": "string"}, "whole": {"type": "boolean"}}, "required": ["name", "need", "say", "whole"]}},
    "ok": {"type": "boolean"},
    "layer": {"type": "string", "enum": ["목표", "위계", "분량", "없음"]},
    "drop": {"type": "array", "items": {"type": "string"}},
    "notes": {"type": "array", "items": {"type": "string"}},
    "reasons": {"type": "array", "items": {"type": "string"}},
    "ask_user": {"type": "array", "items": {"type": "string"}}},
    "required": ["core", "asks", "parts", "ok", "layer", "reasons", "drop", "notes", "ask_user"]}

SPREAD = 5                                               # 부분이 요구보다 이만큼 넘게 많으면 펼쳐 놓은 것으로 본다(임의로 정한 수)

def measured(res):
    """판정자가 센 것으로 다시 계산한다. 판정자가 흠을 보고도 메모로만 적고 합격시키는 일을 막는다."""
    P = [p for p in (res.get("parts") or []) if isinstance(p, dict)]
    A = [a for a in (res.get("asks") or []) if isinstance(a, dict)]
    if not P and not A:
        return res
    n, need, mute = len(P), sum(p.get("need") is True for p in P), [str(p.get("name")) for p in P if not str(p.get("say") or "").strip()]
    why = []
    gone, thin = [str(a.get("ask")) for a in A if a.get("got") == "없음"], [str(a.get("ask")) for a in A if a.get("got") == "겉만"]
    if gone:
        why.append(("위계", f"요청자가 담으라고 한 {len(A)}개 가운데 {len(gone)}개가 빠졌다: " + " / ".join(gone[:8])))
    if len(thin) > max(1, len(A) // 4):
        why.append(("위계", f"요청자가 담으라고 한 {len(A)}개 가운데 {len(thin)}개는 겉만 있어 물은 것을 알 수 없다: " + " / ".join(thin[:8])))
    if n > 2 * max(need, 1) + 1:
        why.append(("분량", f"부분이 {n}개인데 처음 질문에 답하려면 꼭 있어야 하는 것은 {need}개다. 나머지 {n - need}개가 큰 그림을 가린다."))
    blur = [str(p.get("name")) for p in P if p.get("whole") is True and not str(p.get("say") or "").strip()]
    if blur:                                             # 전체를 보여 주는 자리가 답을 못 하면, 아래가 다 맞아도 읽는 사람은 큰 그림을 못 본다
        why.append(("위계", "전체를 보여 주는 자리인데 5초 보고 답을 한 문장으로 말할 수 없다: " + ", ".join(blur[:8]) + ". 여기에는 묶음의 질문과 답만 두고 낱낱은 아래 부분으로 내린다."))
    if A and n > len(A) + SPREAD:
        why.append(("분량", f"담으라고 한 것은 {len(A)}개인데 부분은 {n}개다. 내용을 빼지 말고, 이어진 것끼리 한 부분에 겹쳐서 압축한다."))
    if len(mute) > max(1, n // 4):
        why.append(("위계", f"{n}개 부분 가운데 {len(mute)}개는 5초 보고 답을 한 문장으로 말할 수 없다: " + ", ".join(mute[:8])))
    if why:
        order = ["목표", "위계", "분량", "작동", "없음"]
        layer = min([res.get("layer") or "없음"] * (not res.get("ok")) + [w[0] for w in why], key=lambda x: order.index(x) if x in order else 9)
        res = dict(res, ok=False, layer=layer, reasons=[w[1] for w in why] + list(res.get("reasons") or [])[:3],
                   drop=list(res.get("drop") or []) or ([str(p.get("name")) for p in P if not p.get("need")][:12] if any(w[0] == "분량" for w in why) else []))
    return res


DESIGN_PROMPT = """당신은 만든 쪽과 무관한 독립 판정자다. 아직 만들기 전인 목표와 위계(무엇을 위해, 어떤 질문들에, 어떤 답을, 어떤 부분으로 보여 주나)가 요청자의 말과 이어져 있는지 판정한다. 만든 쪽의 해설은 없다. 도구는 쓰지 않아도 된다. 한국어로 답한다.

{layers}

불합격(ok=false): 1~3층에 이대로 만들면 통째로 다시 만들어야 하는 문제가 있을 때만. layer에 가장 위의 틀린 층 하나를, reasons에 그 층의 사유만 무거운 순으로 3개까지, 각각 한두 문장으로 쓴다.
담으라고 한 내용이 어느 부분에도 이어져 있지 않으면 세부가 아니라 위계의 불합격이다.
불합격이 아닌 것: 어떤 세부가 적혀 있지 않다, 더 자세히 적어야 한다, 표시나 표현이 아쉽다, 만들 때 정하면 되는 것이다. 이런 것은 notes에 3개까지만 쓴다. 이런 것을 모아 불합격시키지 마라. 고치는 쪽이 글을 더하게 만들어 큰 그림을 묻는다.
drop: 빼도 목적을 이루는 것이 있으면 쓴다(없으면 빈 배열). 무엇을 더 넣으라고 할 때는 목적의 질문 하나가 통째로 답을 못 받는 경우여야 하고, 대신 무엇을 뺄지도 여기 적는다.
ask_user: 요청자에게 물어야만 정해지는 목표·방향(없으면 빈 배열). 합격이면 layer는 "없음", reasons는 빈 배열.
요청이 작고 단순하면(한 화면, 한 처지) 가볍게 보고 합격시킨다. 봐주지 말되 없는 결함을 만들어 내지도 마라.

읽는 법: 아래 [요청자] 표시가 붙은 것만 요청자의 말이다. '참고'로 붙은 것은 그 직전에 만든 쪽이 한 말로, 요청자의 짧은 답("그대로 해", "둘 다", "1번 B")이 무엇에 대한 답인지 푸는 데만 쓴다. 만든 쪽의 주장을 사실이나 요청자의 뜻으로 받아들이지 마라. 다만 요청자가 만든 쪽의 제안을 받아들인다고 답했으면 그 제안은 요청자가 정한 것으로 읽는다.
요청자의 말이 여럿이면: 처음 부탁이 뼈대다. 뒤의 말은 목표를 바꾼 것인지, 꼴이나 세부를 고치라는 것인지 가려 읽는다. 앞의 것이면 목적에, 뒤의 것이면 해당 부분에만 비춘다.

{count}

[요청자가 한 말, 원문 그대로]
{orig}

[목표와 위계]
{chain}
"""

CHAIN_HELP = """[의도 관문 · 만들기 전] 막음: 이 일의 목표 파일이 없다. 큰 일은 채팅이 아니라 목표 파일에서 시작한다.
- 대상: {p}
- 할 일: 아래 파일을 쓴 뒤 같은 동작을 다시 한다. 다시 할 때 이 훅이 독립 판정자를 돌린다(1~3분).
- 목표 파일: {goal}
- 쓰는 법(앞 판이나 가진 자료에 맞추지 말고 요청자의 첫 부탁부터 다시 읽고 위에서부터):
  # 일 이름
  ## 1. 개요
  **목적:** 누가 이것으로 무엇을 알거나 정하나, 한 문장. 바로 아래에 근거가 되는 요청자의 말을 그대로 옮긴다.
  ### 위계
  **최상단 확인:** 부분이 셋 이상이면, 목적과 부분의 질문을 요청자에게 먼저 보이고 받은 답을 그대로 적는다
  맨 위 답: 목적에 통째로 답하는 한 문장. 부분들을 자르는 기준 하나도 적는다.
  | 부분 | 질문 하나 | 답 한 문장 | 꼴 |  ← 부분들은 같은 높이, 겹치지 않고, 합치면 맨 위 답
  ### 요구와 부분  ← 요청자가 담으라고 한 것을 원문에서 모두 뽑아 부분에 잇는다. 이을 데가 없으면 위계가 틀린 것이다
  ### 싣지 않는 것  ← 세부를 어디에 두는지
  ## 2. 진행  ← 상태(🔵⬜✅) | 할 일 | 끝난 증거
- 한 화면짜리 작은 일이면 위계 표는 한 줄이면 된다."""


def trail(hist):
    """마지막 합격 뒤로 이어진 불합격들."""
    out = []
    for h in reversed(hist or []):
        if h.get("ok"):
            break
        out.append(h)
    return list(reversed(out))


def climb(hist, g, n_user, what):
    """불합격이 이어질 때 위로 올라가게 하는 규칙. 막을 이유가 있으면 그 글을, 없으면 None."""
    f = trail(hist)
    if not f:
        return None
    last = f[-1]
    spoke, moved = n_user > last.get("n_user", 0), g["sha"] != last.get("sha")
    if not moved and not spoke and last.get("layer") != "작동":      # 새 말이 왔으면 그 말로 한 번 다시 본다
        return (f"[의도 관문] 막음: {what}에서 '{last.get('layer') or '위계'}' 층이 불합격인데 목표 파일의 위계가 그대로다. 아래를 고치기 전에 위를 고친다.\n"
                "- 사유: " + " / ".join(last.get("reasons") or [])[:700] + ("\n- 덜어 낼 것: " + " / ".join(last["drop"])[:300] if last.get("drop") else "")
                + f"\n- 할 일: {g['path']} 의 목적·맨 위 답·위계 표를 고치고 '위계를 고친 기록'에 한 줄 남긴 뒤 다시 한다. 넘치면 요구와 이어지지 않는 것을 빼고, 빠졌으면 그 요구가 들어갈 부분을 세운다. 요구된 것을 빼서 줄이지 않는다.")
    if len(f) >= 3 and not spoke:
        return (f"[의도 관문] 멈춤: {what} 불합격이 {len(f)}번 이어졌다. 더 판정하지 않는다.\n"
                "- 할 일: 목표 파일의 목적·맨 위 답·위계 표만 요청자에게 보이고, 어디가 틀렸는지 듣는다. 세부는 보이지 않는다.\n"
                f"- 목표 파일: {g['path']}\n- 마지막 사유: " + " / ".join(last.get("reasons") or [])[:600])
    return None


def judge_design(orig, chain, table=True):
    if os.environ.get("HARNESS_TEST") and os.environ.get("INTENT_FAKE"):
        return measured(json.loads(os.environ["INTENT_FAKE"]))
    prompt = DESIGN_PROMPT.replace("{layers}", LAYERS).replace("{count}", COUNT).replace("{orig}", orig).replace("{chain}", chain[:14000])
    t0 = time.time()
    try:
        r = subprocess.run([claude_bin(), "-p", "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "Read",
                            "--output-format", "json", "--json-schema", json.dumps(SCHEMA), prompt],
                           cwd="/tmp", capture_output=True, text=True, timeout=165, env=dict(os.environ, INTENT_GATE_JUDGE="1"))
        out = json.loads(r.stdout)
        res = out.get("structured_output") or json.loads(out.get("result", "{}"))
        if not isinstance(res.get("ok"), bool):
            raise ValueError("판정 형식 아님")
        if table:                                       # 부분 표가 있는 목표 파일만 센다. 옛 사슬 글은 부분이 섞여 있어 세면 받아들일 것도 떨어뜨린다
            res = measured(res)
    except Exception as e:
        res = {"ok": True, "reasons": [], "ask_user": [], "error": str(e)[:200]}
    res["sec"] = round(time.time() - t0, 1)
    return res


def jload(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


def jsave(p, v):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(v, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass


def gate_design(data, p, d, hf):
    """자리 1. 통과면 None, 막으면 이유 문자열."""
    sid = data.get("session_id") or "nosession"
    key = hashlib.sha1(d.encode("utf-8")).hexdigest()[:12]
    base = os.path.join(REC, sid)
    chain_p = os.path.join(base, key + ".chain.md")
    state_p = os.path.join(base, key + ".design.json")
    st = jload(state_p, {})
    g = goalfile.for_dir(sid, d)
    if g:
        goalfile.link(sid, g["path"])
        why = top_first(data, g, "산출물 만들기")
        if why:
            log({"ev": "block_top", "sid": sid, "dir": d, "goal": g["path"]})
            return why
        chain, src = g["head"], g["path"]
    else:                                               # 이 장치를 고치기 전에 사슬로 시작한 일은 그대로 잇는다
        try:
            chain, src = open(chain_p, encoding="utf-8").read().strip(), chain_p
        except OSError:
            chain, src = "", ""
        if len(chain) < 200:
            log({"ev": "block_nogoal", "sid": sid, "dir": d, "file": os.path.basename(p)})
            return CHAIN_HELP.format(p=p, goal=goalfile.suggest(sid, d))
        g = {"path": chain_p, "sha": hashlib.sha256(chain.encode("utf-8")).hexdigest()[:16]}
    us = user_texts(data.get("transcript_path") or "")
    csha = hashlib.sha256(chain.encode("utf-8")).hexdigest()
    hist = st.get("hist") or []
    same_talk = st.get("n_user") == len(us)
    if st.get("chain_sha") == csha and same_talk:
        res = st.get("res") or {}
    elif st.get("sha") == g["sha"] and same_talk and (st.get("res") or {}).get("ok"):
        return None                                     # 위계는 합격한 그대로고 다른 글만 바뀌었다
    else:
        why = climb(hist, g, len(us), "설계")
        if why:
            log({"ev": "climb_design", "sid": sid, "dir": d, "n": len(trail(hist))})
            return why
        res = judge_design(originals(us), chain, src != chain_p)
        if not res.get("error"):                        # 판정하지 못한 것은 합격으로 세지 않는다(막지는 않는다)
            hist = (hist + [{"ok": bool(res.get("ok")), "layer": res.get("layer"), "sha": g["sha"], "n_user": len(us), "reasons": res.get("reasons"), "drop": res.get("drop"), "t": time.strftime("%m-%d %H:%M")}])[-20:]
        jsave(state_p, {"chain_sha": csha, "sha": g["sha"], "n_user": len(us), "res": res, "dir": d, "goal": src, "hist": hist})
        log({"ev": "judge_design", "sid": sid, "dir": d, "ok": res.get("ok"), "layer": res.get("layer"), "sec": res.get("sec"), "err": res.get("error"),
             "reasons": res.get("reasons"), "notes": res.get("notes"), "ask": res.get("ask_user")})
    if res.get("ok"):
        return None
    msg = [f"[의도 관문 · 만들기 전] 막음: '{res.get('layer') or '위계'}' 층이 불합격이다.", f"- 대상: {p}", f"- 기준 파일: {src}", "- 사유:"]
    msg += [f"  {i + 1}. {r}" for i, r in enumerate(res.get("reasons") or [])]
    if res.get("drop"):
        msg.append("- 덜어 낼 것: " + " / ".join(res["drop"]))
    if res.get("layer") == "목표":
        msg.append(f"- 이 파일이 다른 일의 목표면 고치지 말고 이 일의 것을 따로 쓴다: {goalfile.own_place(sid, d)}")
    if res.get("ask_user"):
        msg.append("- 요청자에게 먼저 물을 것(추정으로 채우지 말 것):")
        msg += [f"  · {a}" for a in res["ask_user"]]
    msg.append("- 할 일: 불합격한 층부터 고친다(목적 → 맨 위 답 → 위계 표). 글을 더해서 고치지 않는다. 위계가 그대로면 다시 판정하지 않는다.")
    return "\n".join(msg)


def show_state(sid, d):
    p = os.path.join(REC, sid, hashlib.sha1(d.encode("utf-8")).hexdigest()[:12] + ".show.json")
    s = jload(p, {"hist": [], "wait": None})
    w = s.get("wait")
    if w and w["fh"] not in [h["fh"] for h in s["hist"]]:   # 맡긴 판정이 끝났으면 기록에 올린다
        v = jload(os.path.join(REC, sid, "show_" + w["fh"], "판정.json"), None)
        if v is not None:
            v = measured(v)
            s["hist"] = (s["hist"] + [dict(w, ok=v.get("ok") is True, layer=v.get("layer"), reasons=v.get("reasons"), drop=v.get("drop"))])[-20:]
            s["wait"] = None
            jsave(p, s)
    return p, s


def edit_lock(data, d):
    """실물이 위층에서 불합격했으면, 위계를 고치기 전에는 만든 것을 고치지 못한다."""
    sid = data.get("session_id") or "nosession"
    g = goalfile.for_dir(sid, d)
    if not g:
        return None
    _, s = show_state(sid, d)
    f = trail(s["hist"])
    if f and f[-1].get("layer") in ("목표", "위계", "분량"):
        return climb(s["hist"], g, len(user_texts(data.get("transcript_path") or "")), "실물 판정")
    return None


SHOW_PROMPT = """당신은 만든 쪽과 무관한 독립 판정자다. 요청자가 한 말과 완성된 산출물만 받고, 산출물이 요청자의 의도와 이어져 있는지 판정한다. 만든 쪽의 설명은 없다. 아래 두 파일과 당신이 만든 캡처 말고 다른 프로젝트 문서·기록은 읽지 마라(판정이 오염된다). 산출물은 고치지 마라. 한국어로 쓴다.

입력
- 요청 원문: {orig}
- 산출물: {target}

보는 방법
- PDF: Read 도구로 쪽을 그림으로 본다(pages 지정, 전 쪽).
- HTML: 통째로 Read하지 말고 브라우저로 실제 띄워 캡처한 그림을 Read로 본다. playwright가 전역에 있으면 `NODE_PATH="$(npm root -g)" node 스크립트.js`. 스크립트와 캡처는 {work} 아래에만 쓴다. 페이지는 `page.setContent(fs.readFileSync(경로,'utf8'))`로 올린다(명령 문자열에 로컬 파일 주소 표기를 쓰면 보호 장치에 막힌다). 누를 수 있는 것은 실제로 눌러, 요청자가 거칠 경로를 처음부터 끝까지 밟는다. 들어가는 곳이 여럿이면 모두 들어가 본다.

판정하는 차례 (각각 화면에서 본 것을 근거로. 근거를 못 대면 '판정 못 함')
{layers}
4층 작동: 목적의 답을 뒤집는 틀린 사실이나 서로 어긋나는 수, 열리지 않거나 잘리거나 겹쳐서 읽을 수 없는 곳, 요청자가 싫다고 한 것이 그대로 남은 곳.

{count}

보는 요령: 목적 문장은 산출물의 첫 화면이 스스로 말하는 목적으로 본다. 첫 화면만 보고 이것이 무엇이고 맨 위 답이 무엇인지 말해 본다. 그다음 부분마다 5초만 보고 그 부분의 답을 한 문장으로 말해 본다. 말할 수 없으면 까닭이 위계(높이가 섞임)인지 분량(너무 많음)인지 가른다.

불합격(ok=false): 1~4층에 요청자가 통째로 다시 만들라고 하거나 잘못 판단하게 만들 문제가 있을 때만. layer에 가장 위의 틀린 층 하나를, reasons에 그 층의 사유만 3개까지.
불합격이 아닌 것: 요구에는 답했지만 세부 하나가 빠졌다, 표현이나 표시가 아쉽다, 부분끼리 말이 조금 다르지만 답은 같다. notes에 5개까지만 쓴다. 이런 것을 모아 불합격시키지 마라. 담으라고 한 내용이 통째로 없거나 겉만 있으면 단순하고 보기 좋아도 불합격이고, 다 담았더라도 너무 많아 큰 그림이 안 보이면 불합격이다.
봐주지 말되 없는 결함을 만들어 내지도 마라.

마지막에 반드시 아래 파일을 Write로 쓴다(이 파일이 판정 기록이다).
- 경로: {verdict}
- 내용(JSON): {{"core": ["질문"], "asks": [{{"ask": "담으라고 한 내용", "where": "3쪽 또는 빈 글자", "got": "있음|겉만|없음 가운데 하나"}}], "parts": [{{"name": "1쪽", "need": true, "say": "답 한 문장 또는 빈 글자", "whole": true 또는 false}}], "ok": true 또는 false, "layer": "목표|위계|분량|작동|없음 가운데 하나", "reasons": ["불합격 사유, 무거운 순, 어느 화면에서 봤는지 포함"], "drop": ["빼도 되는 것"], "notes": ["세부 흠"], "seen": "캡처·쪽 수와 보지 못한 부분"}}
그리고 같은 내용을 층별 판정과 함께 짧게 보고한다.
"""


def gate_show(data, p):
    """자리 2. 통과면 None."""
    sid = data.get("session_id") or "nosession"
    try:
        raw = open(p, "rb").read()
    except OSError:
        return None
    fh = hashlib.sha256(raw).hexdigest()[:16]
    base = os.path.join(REC, sid, "show_" + fh)
    verdict = os.path.join(base, "판정.json")
    v = jload(verdict, None)
    d = os.path.dirname(p)
    sp, s = show_state(sid, d)
    n_user = len(user_texts(data.get("transcript_path") or ""))
    if v is not None:
        v = measured(v)
        if v.get("ok") is True:
            return None
        log({"ev": "block_show_failed", "sid": sid, "file": p})
        rs = "\n".join(f"  {i + 1}. {r}" for i, r in enumerate(v.get("reasons") or []))
        return ("[의도 관문 · 보이기 직전] 막음: 독립 판정자가 이 판을 불합격시켰다.\n" + f"- 대상: {p}\n- 사유:\n{rs}\n"
                + ("- 덜어 낼 것: " + " / ".join(v["drop"]) + "\n" if v.get("drop") else "")
                + ("- 할 일: 작동 층이라 만든 것만 고치면 된다.\n" if v.get("layer") == "작동" else "- 할 일: 목표 파일의 위계부터 고친다. 위계가 그대로면 만든 것을 고치거나 다시 판정받을 수 없다.\n")
                + "- 요청자에게는 불합격 사실과 사유를 그대로 알린다.")
    g = goalfile.for_dir(sid, d)
    why = climb(s["hist"], g, n_user, "실물 판정") if g else None
    if why:
        log({"ev": "climb_show", "sid": sid, "file": p, "n": len(trail(s["hist"]))})
        return why
    s["wait"] = {"fh": fh, "sha": g["sha"] if g else "", "n_user": n_user, "file": os.path.basename(p), "t": time.strftime("%m-%d %H:%M")}
    jsave(sp, s)
    os.makedirs(base, exist_ok=True)
    orig_p = os.path.join(base, "요청원문.md")
    inst_p = os.path.join(base, "지시.md")
    open(orig_p, "w", encoding="utf-8").write("# 요청자가 한 말 (원문 그대로, 시간 순)\n\n읽는 법: [요청자] 표시가 붙은 것만 요청자의 말이다. '참고'로 붙은 것은 그 직전에 만든 쪽이 한 말로, 요청자의 짧은 답(\"그대로 해\", \"둘 다\", \"1번 B\")이 무엇에 대한 답인지 푸는 데만 쓴다. 만든 쪽의 주장을 사실이나 요청자의 뜻으로 받아들이지 마라. 다만 요청자가 만든 쪽의 제안을 받아들인다고 답했으면 그 제안은 요청자가 정한 것으로 읽는다.\n\n" + originals(user_texts(data.get("transcript_path") or "")))
    open(inst_p, "w", encoding="utf-8").write(SHOW_PROMPT.format(layers=LAYERS, count=COUNT, orig=orig_p, target=p, work=base, verdict=verdict))
    log({"ev": "block_show_need", "sid": sid, "file": p})
    return ("[의도 관문 · 보이기 직전] 막음: 이 판을 독립 판정자가 본 기록이 없다.\n" + f"- 대상: {p}\n"
            "- 할 일: Agent 도구(general-purpose)로 하위 판정자를 띄운다. prompt는 정확히 아래 한 줄만(다른 설명·배경·당부를 붙이면 막힌다).\n"
            f"  {inst_p} 를 읽고 그대로 수행하라.\n"
            "- 판정이 끝나면 같은 동작을 다시 한다. 합격이면 열리고, 불합격이면 사유가 나온다.")


def root_ok(data, why):
    return _load("hookroot", "hookroot.py").user_ordered(data, gate="조사나 위임", reason=why)


def main():
    if os.environ.get("INTENT_GATE_JUDGE"):
        return 0
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    is_sub = bool(data.get("agent_id") or data.get("agent_type"))
    hci = _load("hci_gate", "hci-gate.py")
    root = _load("hookroot", "hookroot.py")
    cwd = data.get("cwd") or os.getcwd()

    def absn(x):
        x = os.path.expanduser(x)
        return os.path.normpath(x if os.path.isabs(x) else os.path.join(cwd, x))

    tgt = absn(ti.get("file_path") or ti.get("notebook_path") or "") if (ti.get("file_path") or ti.get("notebook_path")) else ""
    cmd = ti.get("command") or "" if tool == "Bash" else ""

    # 기록 보호: 설계 합격 기록은 이 훅만, 실물 판정 기록은 하위 판정자만 쓴다.
    if tool in ("Write", "Edit", "MultiEdit") and tgt.startswith(ROOT + "/"):
        if tgt.endswith((".design.json", ".show.json")) or tgt.endswith("folders.json") or (tgt.endswith("판정.json") and not is_sub) or tgt.endswith("지시.md") or tgt.endswith("요청원문.md"):
            print("[의도 관문] 막음: 판정 기록·지시문은 만든 쪽이 쓰지 못한다.", file=sys.stderr)
            return 2
        return 0
    quiet = re.sub(r"\btee\s+/dev/\w+|\d?>{1,2}\s*/dev/\w+|\d>&\d", " ", cmd)      # 화면·버림으로 가는 것은 쓰기가 아니다
    if tool == "Bash" and "harness/intent" in quiet and re.search(r"(>>?|\btee\b|\bcp\b|\bmv\b|\brm\b|\bsed\s+-i|open\([^)]*['\"][wa])", quiet) \
            and re.search(r"((?:design|show)\.json|판정\.json|지시\.md|요청원문\.md|folders\.json)", quiet):
        print("[의도 관문] 막음: 판정 기록·지시문은 셸로도 고치지 못한다.", file=sys.stderr)
        return 2
    if tool == "Agent":
        pr = (ti.get("prompt") or "").strip()
        if "harness/intent/records" in pr and not CANON.match(pr):
            print("[의도 관문] 막음: 하위 판정자에게는 지시 파일을 가리키는 한 줄만 넘긴다. 형식: `<…/지시.md 경로> 를 읽고 그대로 수행하라.`", file=sys.stderr)
            return 2
        if CANON.match(pr) or ti.get("subagent_type") == "Explore":      # 판정과 읽기만 하는 찾기는 내려가는 일이 아니다
            return 0
    if tool in ("Agent", "Workflow", "WebSearch", "WebFetch"):
        if is_sub:
            return 0
        sid = data.get("session_id") or "nosession"
        g = next((x for x in goalfile.for_session(sid) if x["task"]), None)     # 이 대화가 지금 하는 일(전체 현황 파일은 치지 않는다)
        why = top_first(data, g, "조사나 위임으로 내려가기") if g else None
        if why and tool in ("WebSearch", "WebFetch"):
            cp = os.path.join(REC, re.sub(r"[^\w-]", "", sid), "lookups.json"); c = jload(cp, {}); k = g["path"]
            c[k] = c.get(k, 0) + 1; jsave(cp, c)
            if c[k] <= LOOKUPS:
                return 0
        if why:
            log({"ev": "block_top", "sid": sid, "tool": tool, "goal": g["path"]})
            if root_ok(data, why):
                return 0
            print(why, file=sys.stderr)
            return 2
        return 0

    if tool in ("Write", "Edit", "MultiEdit") and goalfile.named(tgt):
        goalfile.link(data.get("session_id"), tgt)
        return 0
    if tool == "Bash":                                                    # 셸로 쓴 목표 파일도 이 대화의 일로 잇는다
        m0 = re.match(r"\s*cd\s+(\"[^\"]+\"|'[^']+'|\S+)\s*(?:;|&&)", cmd)
        base0 = absn(m0.group(1).strip("\"'")) if m0 else cwd
        for m in re.finditer(r">\s*(\"[^\"\n]+\.md\"|'[^'\n]+\.md'|[^\s;|&<>]+\.md)", cmd):
            q = os.path.normpath(os.path.join(base0, os.path.expanduser(m.group(1).strip("\"'"))))
            if goalfile.named(q):
                goalfile.link(data.get("session_id"), q)

    # 자리 2: 보이기 직전
    show = []
    if tool == "Bash" and SHOW.search(cmd):
        show = [absn(m.group(1)) for m in SHOW_PATH.finditer(cmd)]
    elif tool == "Artifact" and tgt and (ti.get("action") in (None, "publish")) and not ti.get("asset"):
        show = [tgt]
    if show:
        try:
            born = os.stat(data.get("transcript_path") or "").st_birthtime
        except Exception:
            born = 0
        for p in show:
            if not os.path.isfile(p) or p.startswith(CLAUDE_DIR) or os.path.getmtime(p) < born:
                continue   # 이번 세션에 만들거나 고친 것만
            d = os.path.dirname(p)
            if tool != "Artifact" and not (p.startswith("/tmp/") or p.startswith("/private/tmp/")):
                register(d)
            why = gate_design(data, p, d, True) or gate_show(data, p)
            if why:
                if root.user_ordered(data, gate="보여 주기", reason=why):   # 사용자 직접 지시(막기 직전에만 판단)
                    return 0
                print(why, file=sys.stderr)
                return 2
        return 0

    # 자리 1: 만들기 전
    paths = []
    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit") and tgt:
        paths.append(tgt)
    elif tool == "Bash":
        for pat in hci.BASH_PATTERNS:
            for m in pat.finditer(cmd):
                q = hci.norm(absn(m.group(1)))
                if not hci.BACKUPISH.search(q):
                    paths.append(q)
    for p in paths:
        if exempt(p):
            continue
        if hci.human_facing(p):
            d = hci.work_key_dir(p)
            if tool != "Bash":
                register(d)
        else:
            d = registered_parent(p) if tool != "Bash" else None
            if not d:
                continue
        why = edit_lock(data, d) or gate_design(data, p, d, True)
        if why:
            if root.user_ordered(data, gate="산출물 만들기", reason=why):
                return 0
            print(why, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        log({"ev": "error", "err": str(e)[:300]})
        sys.exit(0)
