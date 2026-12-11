# 데일리 툴 허브 (Daily Tool Hub)

일상에 꼭 필요한 계산기·플래너를 카테고리별로 모으는 정적 도구 허브입니다.
첫 번째 카테고리로 러닝·마라톤 도구 10종(페이스, VDOT, 심박수 존, 케이던스, 날씨 보정, 신발 수명, 테이퍼링, 보급, 스플릿, 준비물)과 가이드 칼럼 4편을 운영하고 있습니다.
폴더 이름은 초기 `running-hub` 그대로이지만, 사이트 브랜드는 `데일리 툴 허브`입니다. 이 폴더의 내용이 그대로
`https://collegeedang.github.io/` (GitHub Pages 사용자 사이트 루트)에 배포되는 구조입니다.

## 구성

```
running-hub/
├── index.html            메인 허브 (러닝 도구 10종, 가이드 4편, 내 대회 D-Day 대시보드)
├── pace/index.html       러닝 페이스 · 마라톤 완주 계산기
├── vdot/index.html       VDOT 훈련 페이스 계산기
├── hr-zone/index.html    심박수 존(HR Zone) 계산기
├── cadence/index.html    케이던스·보폭·페이스 계산기
├── weather-pace/index.html 기온·습도 페이스 보정 계산기
├── shoe-life/index.html  러닝화 수명·교체 주기 계산기
├── taper/index.html      테이퍼링·10% 증량 플래너
├── fuel/index.html       에너지젤 · 수분 보급 플래너
├── split/index.html      레이스 스플릿 전략표 생성기
├── checklist/index.html  대회 준비물 체크리스트
├── guides/index.html     가이드 칼럼 목록
├── guides/sub4-training/index.html      서브4 12주 로드맵
├── guides/shoe-rotation/index.html      러닝화 로테이션·교체
├── guides/taper-carboloading/index.html 테이퍼링·카보로딩
├── guides/weather-running/index.html    기온별 페이스·수분
├── about/index.html      사이트 소개 (계산 기준)
├── privacy/index.html    개인정보처리방침 (+ AdSense/쿠키 안내)
├── contact/index.html    문의 (이메일 eogkr960@naver.com, 보조로 GitHub Issues)
├── 404.html              GitHub Pages 404 페이지
├── sitemap.xml           사이트맵 (루트 도메인 기준)
├── llms.txt              AI·검색 에이전트용 사이트 요약(도구 11종·가이드 5편·안내 페이지 링크)
├── robots.txt
├── .nojekyll             GitHub Pages Jekyll 처리 비활성화
└── assets/
    ├── style.css         공통 디자인 시스템 (라이트/다크, 인쇄)
    ├── calc.js           계산 라이브러리 (DOM 비의존, window.RH)
    ├── site.js           테마 전환
    ├── favicon.svg
    ├── og-image.png      SNS 공유 카드 1200×630 (make_og_image.py 로 생성)
    └── fonts/            JetBrains Mono (SIL OFL 1.1, OFL.txt 포함)
```

## 내 대회 D-Day 대시보드

홈 `#tools` 맨 위의 한 줄 대시보드입니다. 대회를 한 번 고정하면 D-Day, 목표 기록·페이스,
테이퍼링 시작일, 준비물 진행률이 홈에 남습니다.

- 저장 키: `dth_my_race_v1` — `{ id, name, date, dist, status, targetTime }` (localStorage)
- 체크리스트 진행률은 `rh-checklist-v1`(체크 상태)과 `rh-checklist-set`(마지막으로 그린 목록)을 그대로 읽어 계산합니다.
  두 화면의 숫자가 어긋나지 않도록 준비물 목록은 `assets/calc.js`의 `RH.checklistGroups` 한 곳에만 둡니다.
- 동기화: 체크리스트·테이퍼링에서 대회를 고르면 고정 대회가 바뀌고, 홈의 빠른 계산기와 `/pace/`에서
  같은 종목의 목표 기록을 계산하면 목표 기록이 갱신됩니다. 해제는 홈 대시보드의 `해제` 버튼입니다.

## 배포 메모

- 모든 경로는 상대 경로(`../pace/` 등)이며, 루트 사이트(`https://collegeedang.github.io/`) 기준입니다.
  404.html만 깊이에 관계없이 동작하도록 루트 절대 경로(`/pace/`)를 씁니다.
- 외부 CDN·폰트·라이브러리 의존성이 없습니다.
- 계산은 전부 브라우저에서 실행되며, 입력값을 전송하는 코드가 없습니다.
- canonical/OG URL과 sitemap은 `https://collegeedang.github.io/` 기준입니다.
- 저장소 루트에 그대로 올리면 `main` 브랜치 `/` 경로로 GitHub Pages를 켤 수 있습니다.
- 문의는 이메일 `eogkr960@naver.com` (`mailto:` 링크)으로 받습니다.
  도구별 버그 제보 보조 수단으로 `https://github.com/collegeedang/collegeedang.github.io/issues` 를 함께 안내합니다.
  (저장소가 만들어지기 전에는 이 링크가 404이므로, 저장소 생성 후 배포하세요.)
- Google AdSense(pub-1105494992511341) 스크립트를 모든 HTML 페이지 `<head>`에 넣었고,
  사이트 루트에 `ads.txt`(`google.com, pub-1105494992511341, DIRECT, f08c47fec0942fa0`)를 두었습니다.
  페이지를 새로 만들 때는 `build_shell.py`의 `ADSENSE_TAG`가 자동으로 들어갑니다.
- 공유 카드 메타: 모든 페이지 `<head>`에 `og:image`(`/assets/og-image.png`, 1200×630)·`og:image:width`·`og:image:height`·
  `twitter:card=summary_large_image`·`twitter:image`가 들어갑니다. `build_shell.py`의 `render()`가 자동으로 넣고,
  수작업 페이지(index·404·about·privacy·contact)는 `python3 web-tools/apply_og_image.py`로 맞춥니다(멱등, `--check`로 점검).
  카드 이미지를 바꿀 때는 `python3 web-tools/make_og_image.py`를 다시 돌립니다.

## 로컬 확인

```bash
cd running-hub
python3 -m http.server 8000
# 브라우저에서 http://localhost:8000/ 열기
```

## 계산식 요약

- 페이스 = 완주 기록(초) ÷ 거리(km)
- VDOT: `VO2 = -4.60 + 0.182258v + 0.000104v²`,
  `%VO2max = 0.8 + 0.1894e^(-0.0128t) + 0.2990e^(-0.1933t)`, `VDOT = VO2 ÷ %VO2max`
- 훈련 존: 이지 59~74%, 마라톤 75~84%, 역치 83~88%, 인터벌 95~100%, 리피티션은 100% 속도의 105~110%
- 보급: 탄수화물 30~90g/h(지속 시간 기준), 수분 = 체중 × 7ml × 기온 계수, 나트륨 500~600mg/L
- 스플릿: 네거티브 n% → 전반 페이스 = 평균 × (1 + n/100), 후반 = 평균 × (1 − n/100)
- 심박수 존: Tanaka HRmax(208 − 0.7×나이), Karvonen = RHR + (HRmax − RHR) × 강도%, %HRmax 병행
- 케이던스: 보폭(cm) = (60,000 ÷ 페이스초) ÷ spm × 100
- 날씨: Magnus 이슬점, 기온 15℃ 초과 0.4%/℃ · 이슬점 구간 1~8% 중 큰 값
- 신발: 유형 기준(700/800/350km) × 체중(0.8~1.1) × 노면(0.9~1.05)
- 테이퍼링: 3주 75/50/30%, 2주 65/35%, 10% 룰 복리 증량
