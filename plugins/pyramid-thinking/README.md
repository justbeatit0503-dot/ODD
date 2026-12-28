# pyramid-thinking

피라미드 사고법(L0 존재론 → L1 구조 → L2 선택·트레이드오프 → L3 실행)을 Claude의 기본 사고 프레임으로 심는 플러그인입니다.

- **pyramid-thinking 스킬** — 단순하지 않은 요청에서만 목적 → 구조 → 선택 → 실행으로 정렬합니다. 먼저 쓸지 판단하고 단순 질문은 바로 답합니다. 본문은 짧은 경량판이고, 같은 형태를 세 번 넘게 되풀이하거나 같은 지적이 두 번째일 때 한 층 위로 다시 올라가는 '되돌이' 절이 있습니다. 닫힌 계약 상세·충돌 해소·점검표는 `skills/pyramid-thinking/references/details.md`, 정의는 `references/ontology.md`에서 필요할 때만 엽니다. 모든 답은 삭제 시험을 거칩니다.
- **pyramid-lens 스킬** — 현상·전략·제품을 L0~L3로 분해하고 원리 렌즈(성경·신화·열역학·진화 등)에 교차 매핑해 방향층/작동층 결합 상태를 진단하는 심층 분석법.
- **SessionStart 훅** — Claude Code와 Cowork에서 세션 시작·재개·`/clear`·컨텍스트 압축 때마다 짧은 핵심(`references/core.md`)을 컨텍스트에 주입합니다. 웹 채팅에서는 훅이 돌지 않으므로 스킬이 그 역할을 대신합니다.

Claude Code 설치:

```bash
/plugin install pyramid-thinking --marketplace justbeatit0503-dot/ODD
```

Claude.ai·데스크톱·Cowork에서는 Customize → Plugins → Add marketplace에 `justbeatit0503-dot/ODD`를 입력합니다.

설치와 환경별 동작은 레포 루트의 README를 참고하세요: https://github.com/justbeatit0503-dot/ODD
