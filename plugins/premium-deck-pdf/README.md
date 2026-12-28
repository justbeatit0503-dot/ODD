# premium-deck-pdf

사람에게 보여 주고 판단하게 하는 보고서급 시각 PDF(16:9 가로형)를 만드는 스킬입니다. 두 갈래가 있습니다.

- **설득형 덱**: 키노트·브리핑·케이스 스터디·강의안. 하강·귀환 서사, 기사 캡처와 사진, 네 표면 디자인 시스템. 완성 예시 `assets/example/the-root-index.html`.
- **해설·검증형 보고서**: 얽힌 체계(계산·처리·측정·운영)를 전수 조사해 근거와 함께 보여 주는 문서. 자료 자격 판정 → 측면별 검증 → 전체 구성도에서 세부로 → 근거 한 표 → 조립 정지 검사.

들어 있는 것: 방법 문서(`references/`), 조판 틀(`assets/template/`, `assets/template-explain/`), 스크립트(`scripts/`: 겹침·넘침 자동 검사, 쪽 렌더, 한눈에 보기, PDF 출력, 웹 캡처, 서체 받기).

필요한 것: Node + Playwright, Python 3(그림 도구는 Pillow). 구조를 정하기 전에는 `hci-review`, 완료 보고 전에는 `intent-review`를 함께 쓰면 좋습니다.

예시 덱에 인용된 기사·인물·기업 사례는 공개 자료를 출처와 함께 인용한 것이며, 사진 파일은 들어 있지 않습니다.

Claude Code 설치:

```bash
/plugin marketplace add justbeatit0503-dot/ODD
/plugin install premium-deck-pdf@knowgram
```

Claude.ai·데스크톱·Cowork에서는 Customize → Plugins → Add marketplace에 `justbeatit0503-dot/ODD`를 입력한 뒤 목록에서 **premium-deck-pdf**을 설치합니다.
