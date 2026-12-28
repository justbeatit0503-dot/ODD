#!/usr/bin/env python3
"""PreToolUse 훅: 사람이 보거나 받을 산출물을 처음 만들 때, 작업 폴더당 세션 한 번 HCI 검토(hci-review 스킬)를 강제한다.

규칙:
- 걸리는 행동: Write, Artifact 발행, 사람용 파일을 만드는 Bash. Edit/MultiEdit는 걸지 않는다(이미 있던 산출물 수정).
- 열쇠: (세션, 작업 폴더). 기록 파일이 있으면 조용히 통과.
- 제외: 정해진 형식의 작업 기록, 도구 입력용 md, ~/.claude 아래, 시험·벤더 폴더.
- 기록이 있어도 목표 파일의 목적이 바뀌었거나 부분 수가 30% 넘게 늘었으면 다시 묻는다(처음 검토가 본 것과 다른 물건이 됐기 때문).
오류가 나면 막지 않고 통과한다(작업을 멈추게 하지 않기 위해).
"""
import hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HOME = os.path.expanduser("~")
CLAUDE_DIR = os.path.join(HOME, ".claude") + "/"
REC_ROOT = os.path.join(os.environ.get("HCI_ROOT") or os.path.join(HOME, ".claude", "harness", "hci"), "records")
LOG = os.path.join(os.path.dirname(REC_ROOT), "gate_log.jsonl")

HF_EXT = {".html", ".htm", ".pdf", ".pptx", ".docx"}
EXCL = ["/node_modules/", "/test/", "/tests/", "/__tests__/", "fixture", "/vendor/", "/dist/", "/build/",
        "/.venv/", "/site-packages/", "/__pycache__/", "/coverage/"]
MD_KEYWORDS = ["보고", "브리핑", "리포트", "report", "summary", "요약", "제안"]
MD_NEVER_NAMES = {"CLAUDE.md", "MEMORY.md", "SKILL.md", "README.md"}
MD_NEVER_SUBSTR = ["/memory/", "지시기록", "todo_", "원장", "/devlog/"]
SCREEN_EXT = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"}
SCREEN_DIRS = ["/www/", "/components/", "/pages/", "/screens/", "/views/", "/static/", "/public/",
               "/app/", "/src/ui/", "/ui/"]
SCREEN_NEVER = ["/api/", "/lib/", "/store/", "/server/", "/hooks/", "/utils/"]

OUT = r"(?:html?|pdf|pptx|docx)"
PATH_TOK = r"""['"]?([^\s'";|&<>()]+\.""" + OUT + r""")\b['"]?"""
BASH_PATTERNS = [
    re.compile(r"(?<![0-9&])>{1,2}\s*" + PATH_TOK, re.I),
    re.compile(r"\btee\s+(?:-a\s+)?" + PATH_TOK, re.I),
    re.compile(r"(?:\s-o\s*|--output[=\s]+|--out[=\s]+)" + PATH_TOK, re.I),
    re.compile(r"--print-to-pdf(?:=|\s+)" + PATH_TOK, re.I),
    re.compile(r"open\(\s*(?:f?['\"])([^'\"]+\.(?:html?|pdf))['\"]\s*,\s*['\"][wa]", re.I),
    re.compile(r"\b(?:weasyprint|wkhtmltopdf|pandoc|libreoffice|soffice|marp)\b[^\n]*?" + PATH_TOK, re.I),
]
BACKUPISH = re.compile(r"(backup|_pre_|\.bak|_r\d+\b|/tmp_|_old\b)", re.I)


def norm(p):
    p = os.path.expanduser(p or "")
    if p.startswith("/private/tmp/"):
        p = p[len("/private"):]
    return os.path.normpath(p) if p else p


def human_facing(p):
    if not p or p.startswith(CLAUDE_DIR) or any(s in p for s in EXCL):
        return False
    e = os.path.splitext(p)[1].lower()
    base = os.path.basename(p)
    if e in HF_EXT:
        return True
    if e == ".md":
        if base in MD_NEVER_NAMES or any(s in p for s in MD_NEVER_SUBSTR):
            return False
        low = base.lower()
        return any(k in low for k in MD_KEYWORDS)
    if e in SCREEN_EXT and any(s in p for s in SCREEN_DIRS) and not any(s in p for s in SCREEN_NEVER):
        return True
    return False


def work_key_dir(p):
    """문서는 그 폴더, 화면 코드는 앱 뿌리(화면 폴더 표시가 처음 나오기 전까지) 하나로 묶는다."""
    e = os.path.splitext(p)[1].lower()
    if e in SCREEN_EXT and e not in HF_EXT or (e in (".html", ".htm") and any(s in p for s in SCREEN_DIRS)):
        idx = [p.find(s) for s in SCREEN_DIRS if s in p]
        if idx:
            return p[:min(idx)] or os.path.dirname(p)
    return os.path.dirname(p)


def log(ev):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except Exception:
        pass


def outgrown(rec, sid, d):
    """처음 검토 때의 목적·부분 수와 지금 목표 파일을 견준다. 달라졌으면 이유, 아니면 None."""
    try:
        import goalfile
        g = goalfile.for_dir(sid, d)
        if not g:
            return None
        now = {"purpose": re.sub(r"\s+", "", g["purpose"]), "parts": len(g["parts"])}
        side = rec + ".goal.json"
        old = json.load(open(side, encoding="utf-8")) if os.path.exists(side) else None
        if old and os.path.getmtime(rec) <= os.path.getmtime(side):
            if old["purpose"] != now["purpose"]:
                return "목적이 바뀌었다"
            if now["parts"] > max(old["parts"] * 1.3, old["parts"] + 1):
                return f"부분이 {old['parts']}개에서 {now['parts']}개로 늘었다"
            return None
        json.dump(now, open(side, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    sid = data.get("session_id") or "nosession"

    tgt = norm(ti.get("file_path") or ti.get("notebook_path") or "")

    paths = []
    if tool in ("Write", "Artifact"):
        if tgt:
            paths.append(tgt)
    elif tool == "Bash":
        cmd = ti.get("command") or ""
        for pat in BASH_PATTERNS:
            for m in pat.finditer(cmd):
                p = m.group(1)
                if not p.startswith("/") and not p.startswith("~"):
                    p = os.path.join(data.get("cwd") or os.getcwd(), p)
                p = norm(p)
                if not BACKUPISH.search(p):
                    paths.append(p)
    else:
        return 0

    for p in paths:
        if not human_facing(p):
            continue
        d = work_key_dir(p)
        key = hashlib.sha1(d.encode("utf-8")).hexdigest()[:12]
        rec = os.path.join(REC_ROOT, sid, key + ".md")
        if os.path.exists(rec):
            why = outgrown(rec, sid, d)
            if why:
                log({"ev": "block_outgrown", "sid": sid, "dir": d, "why": why})
                print(f"[HCI 검토] 막음: 처음 검토한 뒤 {why}. 받는 사람이 겪을 것이 달라졌으므로 검토를 다시 한다.\n"
                      f"- 할 일: 아래 기록의 판단(3개 이하)을 목표 파일의 목적에서 다시 가져오고, 단계 수를 다시 세어 고쳐 쓴 뒤 다시 한다. 부분을 늘리지 않고 되는지 먼저 본다.\n- 기록 파일: {rec}", file=sys.stderr)
                return 2
            continue
        log({"ev": "block", "sid": sid, "tool": tool, "dir": d, "file": os.path.basename(p), "rec": rec})
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import hookroot as _hr
            _hr.shadow(data, "산출물 만들기", "block", "HCI 검토 관문: 이 작업 폴더에서 사람용 산출물을 처음 만듦(hci-review 기록 없음)")
        except Exception:
            pass
        print("[HCI 검토] 막음: 사람이 보거나 받을 산출물을 이 작업 폴더에서 이번 세션 처음 만든다.\n"
              f"- 대상: {p}\n"
              "- 할 일: `hci-review` 스킬을 Skill 도구로 불러 그 절차(받는 사람·판단은 목표 파일에서 그대로 가져온다 → 지금 경로 단계 수 → 걸리는 단계 → "
              "한눈에 옮길 것 → 새 경로 비교 → 보이는 결정은 예상 화면으로 고르게)를 따르고, 결과를 아래 파일에 쓴 뒤 다시 하라.\n"
              f"- 기록 파일: {rec}\n"
              "- 사람이 볼 산출물이 아니면(내부 시험·도구 입력·중간 산출물) 그 파일에 `해당 없음: <이유>` 한 줄만 쓴다.\n"
              "이 폴더는 이번 세션에서 한 번만 묻는다.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)
