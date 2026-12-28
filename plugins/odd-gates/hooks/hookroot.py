"""훅 공용 경로 해석. 모든 훅은 경로를 여기서만 푼다.

문제: 세션 중 작업 폴더(cwd)는 계속 바뀐다(cd로 저장소·하위 폴더에 들어감). cwd 기준으로 경로를 풀면
  ① 같은 상대 경로가 때에 따라 다른 파일을 가리키고(존재 확인 오판),
  ② 기록(수신함·원장)이 cwd가 있던 곳마다 흩어진다(복제 저장소 안에까지).
해결: 세션이 시작된 폴더(session_start)를 기준으로 고정한다. 대화 기록 경로
  ~/.claude/projects/<시작 폴더를 '-'로 바꾼 이름>/<세션>.jsonl 에서 시작 폴더를 복원한다.
  복원하지 못하면 cwd를 쓴다(예전 동작).
"""
import json, os, re
HOME = os.path.expanduser("~")


def _enc(p):
    return re.sub(r"[^A-Za-z0-9]", "-", p)


def _ancestors(p):
    d = os.path.realpath(p)
    out = []
    while True:
        out.append(d)
        if d == "/":
            return out
        d = os.path.dirname(d)


def session_start(d):
    """세션이 시작된 폴더. d = 훅 입력(dict). 대화 기록 폴더 이름과 cwd 조상 경로를 맞춰 찾는다."""
    cwd = (d or {}).get("cwd") or os.getcwd()
    tp = (d or {}).get("transcript_path") or ""
    key = os.path.basename(os.path.dirname(tp)) if tp else ""
    if key:
        for a in _ancestors(cwd):
            if _enc(a) == key:
                return a
        # cwd가 시작 폴더 밖으로 나간 경우: 이름을 경로로 되돌려 존재하면 쓴다
        guess = "/" + key.lstrip("-").replace("-", "/")
        if os.path.isdir(guess):
            return guess
    return os.path.realpath(cwd)


def project_root(cwd_or_input):
    """기록(수신함·원장)을 둘 뿌리. 입력이 훅 입력(dict)이면 세션 시작 폴더 기준으로 찾는다.
    뿌리 = 기준 폴더에서 위로 올라가며 처음 만나는 CLAUDE.md 또는 .git 이 있는 폴더(홈 바로 아래까지)."""
    base = session_start(cwd_or_input) if isinstance(cwd_or_input, dict) else os.path.realpath(cwd_or_input or os.getcwd())
    d = base
    while d not in ("/", HOME):
        if os.path.isfile(os.path.join(d, "CLAUDE.md")) or os.path.isdir(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return base


def resolve_candidates(path, d):
    """사람이 글에 쓴 경로(절대·~·상대)를 실제 후보 절대 경로들로 푼다.
    상대 경로는 세션 시작 폴더·현재 cwd와 그 모든 조상 폴더를 기준으로 시도한다."""
    path = path.strip().strip("`'\"")
    if path.startswith("~"):
        return [os.path.expanduser(path)]
    if os.path.isabs(path):
        return [path]
    bases = []
    for b in [session_start(d), (d or {}).get("cwd") or os.getcwd(), HOME]:
        for a in _ancestors(b):
            if a not in bases:
                bases.append(a)
    return [os.path.join(b, path) for b in bases]


def path_exists(path, d):
    return any(os.path.exists(c) for c in resolve_candidates(path, d))


# ── 사용자 직접 지시 예외: 사용자가 메시지로 직접 시킨 것이 관문보다 앞선다 ──
# 막는 훅은 막기 직전에 user_ordered()를 묻고, 예면 통과시킨다.
OVERRIDE = re.compile(r"강행")   # 사용자 메시지에 이 말이 있으면 어떤 훅이든 통과
NEG = re.compile(r"(열지|켜지|키지|띄우지|쓰지|하지|열면|켜면)\s*(좀\s*)?(마|말|않)|don.?t|do not", re.I)


# 사용자 자리에 들어오지만 사용자가 친 것이 아닌 글의 머리(압축 요약, 하위 에이전트 보고, 작업 알림, 중단 표시)
NOT_USER = ("This session is being continued from a previous conversation", "Another Claude session sent a message",
            "[SYSTEM NOTIFICATION", "[Request interrupted")
# 사용자 메시지 앞뒤에 붙는 꼬리표(IDE에서 연 파일·고른 줄, 브라우저 안내, 붙여 넣은 글, 시스템 알림)는 걷어 내고 남은 사용자 말만 본다.
# 꼬리표로 시작한다고 메시지를 통째로 버리면 그 앞의 옛 메시지를 '마지막 말'로 읽는다.
# 붙여 넣은 글 안의 낱말은 사용자가 시킨 말이 아니다. 꼬리표만 있고 자기 말이 없는 차례는 '말 없음'으로 친다(옛 메시지로 넘어가지 않는다).
WRAPS = re.compile(r"<(ide_opened_file|ide_selection|ide_diagnostics|browser_instruction|pasted_content)\b[^>]*>.*?</\1>", re.S)


def last_user_text(path):
    """대화 기록에서 사용자가 직접 쓴 가장 최근 메시지(도구 결과·시스템 주입 제외)."""
    last = ""
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                if e.get("type") != "user" or e.get("isMeta") or e.get("isCompactSummary") or e.get("isSidechain") or e.get("sourceToolUseID"):
                    continue   # 압축 요약·하위 에이전트 기록은 사용자가 친 말이 아니다
                c = (e.get("message") or {}).get("content")
                if isinstance(c, str):
                    t = c
                elif isinstance(c, list):
                    t = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
                else:
                    continue
                t = re.sub(r"<system-reminder>.*?</system-reminder>", "", t, flags=re.S).strip()
                own = WRAPS.sub("", t).strip()
                if own != t and not own:
                    last = ""   # 꼬리표만 있는 사용자 차례(붙여 넣기만 함 등): 자기 말 없음
                elif own and not own.startswith("<") and "tool_use_id" not in own and not own.startswith(NOT_USER):
                    last = own
    except Exception:
        pass
    return last


def _ordered_by_words(d, *patterns):
    msg = last_user_text((d or {}).get("transcript_path") or "")
    if not msg:
        return False
    if OVERRIDE.search(msg):
        return True
    if not patterns or NEG.search(msg):
        return False
    return all(re.search(p, msg, re.I) for p in patterns)


def user_ordered(d, *patterns, gate=None, reason=""):
    """사용자의 가장 최근 메시지가 이 행동을 직접 시켰는가(지금 판단: 낱말 규칙).
    '강행'이 있으면 예. 아니면 patterns(정규식)가 모두 맞고 부정어가 없을 때 예. patterns가 없으면 '강행'만 본다.
    관문이 판단하는 자리에서만 부른다. 부를 때마다 새 방식(authority.py)의 판단을 그림자로 떼어 기록한다(결과에는 영향 없음)."""
    r = _ordered_by_words(d, *patterns)
    shadow(d, gate, "pass" if r else "block", reason)
    return r


# ── 그림자 운영(기본은 꺼짐. 환경변수 AUTHORITY_SHADOW=1 일 때만) ──
# 막고 통과시키는 판단은 위 낱말 규칙 그대로 두고, 새 방식(authority.py: 플랫폼 출처 장부 + 작은 모델 3번 만장일치)의 판단을
# 뒤에서 따로 돌려 ~/.claude/harness/authority/shadow_log.jsonl 에 기록만 한다. 사용자는 기다리지 않는다.
# 판단 한 건마다 작은 모델을 세 번 부르므로 비용이 든다. 두 방식을 견줘 보려는 때에만 켠다.
_GATE_BY_HOOK = {"skill-gate.py": "스킬 생략", "report-form-gate.py": "산출물 만들기", "hci-gate.py": "산출물 만들기", "intent-gate.py": "산출물 만들기"}


def shadow(d, gate, a, reason=""):
    try:
        import subprocess, sys, tempfile, time
        d = d or {}
        if os.environ.get("HARNESS_TEST") or not os.environ.get("AUTHORITY_SHADOW"):
            return
        sid = d.get("session_id") or ""
        if not sid or not any(os.path.exists(p) for p in [os.path.join(HOME, ".claude", "projects", k, sid + ".jsonl")
                                                          for k in os.listdir(os.path.join(HOME, ".claude", "projects"))]):
            return   # 실제 세션 기록이 없으면(시험 등) 기록하지 않는다
        hook = os.path.basename(sys.argv[0])
        pl = {"d": {k: d.get(k) for k in ("session_id", "transcript_path", "tool_name", "tool_input", "tool_use_id", "cwd",
                                          "agent_id", "agent_type", "hook_event_name")},
              "gate": gate or _GATE_BY_HOOK.get(hook, hook), "a": a, "reason": (reason or "")[:600], "t": time.time(), "hook": hook}
        fd, path = tempfile.mkstemp(prefix="auth_shadow_", suffix=".json")
        os.write(fd, json.dumps(pl, ensure_ascii=False).encode("utf-8")); os.close(fd)
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "authority.py"), "shadow", path],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception:
        pass


if __name__ == "__main__":
    # 셸 훅용: printf '%s' "$input" | python3 hookroot.py ordered '정규식1' ['정규식2' ...]  → 시켰으면 종료코드 0
    import sys
    if len(sys.argv) >= 2 and sys.argv[1] == "ordered":
        try:
            sys.exit(0 if user_ordered(json.load(sys.stdin), *sys.argv[2:]) else 1)
        except Exception:
            sys.exit(1)
