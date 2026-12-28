# 미디어 수집 — 기사 캡처, 사진, 라이선스

## 네트워크 먼저 확인

클라우드 세션은 허용된 호스트에만 접근할 수 있다. 처음에 한 번에 확인한다.

```bash
for h in upload.wikimedia.org en.wikipedia.org <뉴스사> <기업사이트>; do printf "%-30s " $h; curl -s -o /dev/null -w "%{http_code}\n" -m 10 https://$h/; done
```

`000`이나 프록시 403이면 막힌 것이다. `get_environment`를 호출한 뒤 `update_environment`로 **정확한 호스트만** 추가를 요청한다
(사용자에게 한 문장으로 이유를 먼저 말한다). 와일드카드는 안 된다.

### 페이지는 열리는데 캡처가 깨질 때
CSS·이미지가 별도 CDN에서 온다. `scripts/shoot.js --failed`로 실패한 호스트 목록을 받아 그중 **필요한 자산 호스트만** 추가한다.
광고·추적 호스트(googletagmanager, doubleclick, amplitude, sentry 등)는 추가하지 않는다.

자주 필요한 CDN 예:
- 한국경제: `hkstatic.hankyung.com`, `img.hankyung.com`
- 다음 뉴스: `t1.daumcdn.net`, `img1.daumcdn.net`, `m1.daumcdn.net`
- 토스: `static.toss.im`, `resources-fe.toss.im`, `assets-fe.toss.im`, `framerusercontent.com`
- 뉴시스: `img1.newsis.com`

## 스크린샷 요령

- 뷰포트 1280~1440, deviceScaleFactor 2, locale ko-KR, 일반 데스크톱 UA.
- 로드 후 6~12초 기다린다(지연 로딩 이미지).
- 모달·쿠키 배너, `position: fixed|sticky` 요소(고정 헤더)를 제거한 뒤 기사 제목 위치로 스크롤해서 찍는다. 고정 헤더가 제목을 가리는 일이 흔하다.
- 크롭: 헤드라인 + 날짜 + 본문 첫 부분(또는 대표 사진). 사이드바·광고는 가능한 한 잘라낸다.
- 덱에 넣을 때는 카드 높이를 통일하고 `object-fit: cover; object-position: 0 0`으로 상단을 맞춘다.
- 점검 중 페이지, 깨진 페이지는 쓰지 않는다. 대신 텍스트 인용이나 다른 매체로 대체한다.

## 사진

- Wikimedia Commons 원본 경로: `https://upload.wikimedia.org/wikipedia/commons/<h1>/<h2>/<파일명>`.
  썸네일(`thumb.wikimedia.org`)은 막혀 있을 수 있다. 파일명은 위키백과 문서 페이지를 브라우저로 열어 `img` src에서 얻는다.
- API(`w/api.php`)는 공유 IP 때문에 레이트 리밋에 자주 걸린다. **우회 시도(다른 경로로 반복 요청 등)는 하지 않는다.**
  받은 것으로 진행하고 사용자에게 무엇을 못 받았는지 알린다.
- 파일 설명 페이지(`commons.wikimedia.org/wiki/File:...`)에서 작가·라이선스를 확인해 크레딧에 적는다.
  확인 못 한 것은 "Wikimedia Commons"까지만 적는다.
- 인물 사진은 흑백 + 오토 콘트라스트로 통일하면 다큐 톤이 산다.

## 저작권·표기

- 기사 캡처는 인용 목적임을 출처 페이지에 밝힌다. 외부 배포 시 사용 범위를 확인하라고 사용자에게 알린다.
- 실제 광고·로고 이미지를 구할 수 없을 때는 타이포그래피로 재구성할 수 있지만, 캡션에 "광고 헤드라인" 등 무엇을 인용했는지 밝힌다. 원본처럼 보이게 위조하지 않는다.
- 실존 인물·기업을 사칭하는 페이지(로고·브랜딩을 진짜처럼 흉내)는 만들지 않는다.
