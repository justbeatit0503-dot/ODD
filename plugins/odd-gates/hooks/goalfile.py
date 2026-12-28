"""목표 파일(큰 일 하나 = 파일 하나)을 찾고 읽는 한 곳. 다른 훅은 목표를 여기서만 읽는다.

집행하는 원리: 처음 목표와 위계가 끝까지 기준으로 남는다. 채팅이 아니라 파일이 기준이고, 모든 단계(말을 들을 때,
  압축할 때, 만들기 전, 보이기 직전, 되돌아볼 때)가 같은 파일을 읽는다.

목표 파일의 꼴(이름에 '지식동기화'가 들어간 .md):
  **목적:** 한 문장
  ### 위계  → 맨 위 답: 한 문장  → 부분 표(부분마다 질문 하나, 답 한 문장)
  ## 2. 진행 → 상태 표(🔵⬜⏳🔴✅)
"""
import hashlib, json, os, re, subprocess, unicodedata

HOME = os.path.expanduser("~")
KEY = "지식동기화"
TASKS = os.environ.get("HARNESS_TASKS") or os.path.join(HOME, ".claude", "harness", "tasks")
BIG = 3                                              # 부분이 이만큼이면 최상단을 요청자에게 먼저 확인받는 일로 본다


def nfc(s):
    return unicodedata.normalize("NFC", s)


def named(p):
    b = nfc(os.path.basename(p or ""))
    return KEY in b and b.endswith(".md")


def read(path):
    """목표 파일을 읽는다. 목적 문장과 위계 표가 둘 다 있어야 '한 일의 목표 파일'이다(task=True)."""
    try:
        t = nfc(open(path, encoding="utf-8").read())
    except OSError:
        return None
    m = re.search(r"^\*\*목적:?\*\*:?\s*(.+)$", t, re.M)
    purpose = m[1].strip() if m else ""
    if not purpose:                                   # 전부터 쓰던 꼴: "## 1. 개요" 바로 아래 첫 문장(저장소 설명·빈칸 안내·옮긴 말은 건너뛴다)
        m = re.search(r"^## 1\.[^\n]*(?:개요|목적)[^\n]*\n(.*?)(?=^## |\Z)", t, re.M | re.S)
        for l in (m[1].split("\n") if m else []):
            s = re.sub(r"^[-*]\s+|\*\*", "", l.strip())
            if s and not s.startswith(("#", ">", "|", "저장소:", "(")) and "(작성 필요)" not in s:
                purpose = re.sub(r"^내가 여기서 하려는 것:\s*", "", s); break
    m = re.search(r"맨 위 답[^:\n]{0,20}:\s*(.+)$", t, re.M)
    top = re.sub(r"\*\*", "", m[1]).strip() if m else ""
    sec = re.search(r"^###[^\n]*위계[^\n]*\n(.*?)(?=^##\s|^###\s|\Z)", t, re.M | re.S)
    rows = [r for r in (sec[1].split("\n") if sec else []) if r.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", r)]
    parts = [[c.strip() for c in r.strip("|").split("|")] for r in rows[1:]]      # 첫 줄은 칸 이름
    todo = [re.sub(r"\s+", " ", r) for r in t.split("\n") if r.startswith("|") and re.search("🔵|⬜|⏳|🔴", r)]
    checks = [re.sub(r"\s+", " ", l.strip()) for l in t.split("\n") if re.match(r"\s*- \[ \]", l)]
    norm = lambda s: re.sub(r"[\s*`]+", "", s)
    sha = hashlib.sha256(norm(purpose + "#" + top + "#" + "#".join("|".join(p) for p in parts)).encode()).hexdigest()[:16]
    head = re.split(r"^## 2", t, maxsplit=1, flags=re.M)[0].strip()               # 판정이 보는 부분: 목적과 위계까지
    m = re.search(r"^\*\*최상단 확인:?\*\*:?[ \t]*(.*)$", t, re.M)
    ok_line = m[1].strip() if m else None                                         # 요청자가 최상단을 받아들인 말, 원문 그대로
    crown = purpose + " " + " ".join(" ".join(p[:2]) for p in parts)              # 요청자가 확인하는 것: 목적과 부분의 질문(답은 조사로 바뀔 수 있다)
    return {"path": path, "purpose": purpose, "top": top, "parts": parts, "todo": todo, "checks": checks, "sha": sha, "head": head, "ok_line": ok_line, "crown": crown,
            "task": bool(re.search(r"^\*\*목적:?\*\*", t, re.M) and purpose and parts)}


def _links(sid):
    return os.path.join(TASKS, "links", re.sub(r"[^\w-]", "", sid or "nosession") + ".json")


def link(sid, path):
    """이 대화가 하고 있는 일의 목표 파일로 잇는다(가장 최근 것이 맨 뒤)."""
    try:
        L = [p for p in linked(sid) if p != path] + [path]
        os.makedirs(os.path.dirname(_links(sid)), exist_ok=True)
        json.dump(L[-6:], open(_links(sid), "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass


def linked(sid):
    try:
        return [p for p in json.load(open(_links(sid), encoding="utf-8")) if os.path.isfile(p)]
    except Exception:
        return []


def for_session(sid):
    """이 대화에 이어진 목표 파일들, 가장 최근 것부터."""
    return [g for g in (read(p) for p in reversed(linked(sid))) if g]


def own_place(sid, d):
    """저장소나 임시 폴더처럼 파일을 둘 수 없는 곳의 일은 여기에 목표 파일을 둔다."""
    return os.path.join(TASKS, f"{re.sub(r'[^0-9A-Za-z]', '', sid or '')[:8]}_{hashlib.sha1(d.encode()).hexdigest()[:8]}_{KEY}.md")


def in_repo(d):
    while d not in ("/", HOME):
        if os.path.isdir(os.path.join(d, ".git")):
            return True
        d = os.path.dirname(d)
    return False


def suggest(sid, d):
    return own_place(sid, d) if in_repo(d) or "/tmp/" in d + "/" or not d.startswith(HOME) else os.path.join(d, f"todo_{KEY}.md")


def for_dir(sid, d):
    """이 폴더에서 만드는 것의 목표 파일: 따로 둔 자리 → 이 폴더 → 위 폴더 셋까지. 전체 현황 파일(위계 표 없음)은 치지 않는다."""
    g = read(own_place(sid, d))
    if g and g["task"]:
        return g
    for _ in range(4):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            names = []
        found = [g for g in (read(os.path.join(d, n)) for n in names if named(n)) if g and g["task"]]
        if found:
            now = linked(sid)
            return max(found, key=lambda g: (now.index(g["path"]) if g["path"] in now else -1, os.path.getmtime(g["path"])))
        if d in ("/", HOME):
            break
        d = os.path.dirname(d)
    return None


def before():
    """이 규칙을 켜기 전부터 있던 목표 파일들. 이미 하던 일을 갑자기 막지 않는다."""
    try:
        return set(json.load(open(os.path.join(TASKS, "before_confirm.json"), encoding="utf-8")))
    except Exception:
        return set()


def needs_ok(g):
    """최상단을 요청자에게 확인받아야 내려갈 수 있는 일인가."""
    return bool(g and g["task"] and len(g["parts"]) >= BIG and (g["ok_line"] is not None or nfc(g["path"]) not in before()))


def _two(s):
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "", nfc(s))
    return {s[i:i + 2] for i in range(len(s) - 1)}


def seen_share(crown, said):
    """최상단의 글자 두 개씩 가운데 요청자에게 보인 글에 들어 있던 몫(0~1). 표현을 조금 다듬은 것은 같은 것으로 본다."""
    a = _two(crown)
    return len(a & _two(said)) / len(a) if a else 0.0


def agreed(g, talk):
    """talk = [(그 직전에 요청자에게 보인 글, 요청자의 말), …]. 최상단을 보인 뒤에 요청자가 실제로 한 말인가. 아니면 까닭을 돌려준다."""
    q = re.sub(r"\s+", " ", nfc(g["ok_line"] or "")).strip(" \"'“”")
    if not q or q in ("-", "대기", "확인 전"):
        return "최상단을 요청자가 아직 확인하지 않았다."
    for i, (_, u) in enumerate(talk):
        u = re.sub(r"\s+", " ", nfc(u)).strip()
        if not u.startswith(q[:120]) or len(q) < min(len(u), 120):     # 앞이나 뒤를 떼고 좋은 말만 옮기지 못하게
            continue
        if max(seen_share(g["crown"], s) for s, _ in talk[max(0, i - 2):i + 1]) >= 0.6:
            return None
    if any(re.sub(r"\s+", " ", nfc(u)).strip().startswith(q[:120]) for _, u in talk):
        return "옮긴 말의 일부만 있거나, 그 말 앞에 지금의 최상단(목적과 부분의 질문)을 요청자에게 보인 적이 없다."
    return "확인 줄에 옮긴 말을 요청자가 한 적이 없다."


def brief(g, limit=1600):
    """말을 들을 때마다 넣는 몇 줄: 목적, 맨 위 답, 부분, 남은 일."""
    if not g["purpose"]:
        return f"[목표를 못 읽음] {g['path']} 에 '**목적:** 한 문장' 줄이 없다. 다른 일을 잇기 전에 먼저 채운다."
    out = ["[최상단 확인 전] 목적과 부분의 질문을 요청자에게 보이고 답을 받을 때까지 조사·위임·제작을 하지 않는다."] if needs_ok(g) and not g["ok_line"] else []
    out.append(f"목적: {g['purpose']}")
    if g["top"]:
        out.append(f"맨 위 답: {g['top']}")
    if g["parts"]:
        out.append("부분: " + " / ".join(" · ".join(c for c in p[:4] if c and c != "-")[:70] for p in g["parts"][:12]))
    out += [r[:140] for r in (g["todo"] or g["checks"])[:8]]
    out.append(f"목표 파일: {g['path']}")
    return "\n".join(out)[:limit]
