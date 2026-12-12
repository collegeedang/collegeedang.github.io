# 데일리 툴 허브 (Daily Tool Hub)

**러닝·마라톤 계산기 11종과 실전 가이드 5편을 한곳에 모은 웹 도구 허브입니다.**

👉 **https://collegeedang.github.io/**

설치도, 회원가입도, 앱 다운로드도 필요 없습니다. 페이스·VDOT·심박수 존·트레드밀 환산·날씨 보정·러닝화 수명·테이퍼링·보급·스플릿·대회 준비물까지 훈련 전에 필요한 숫자를 브라우저에서 바로 계산합니다. 모든 계산은 사용자의 브라우저 안에서만 실행되고, 입력값을 서버로 보내지 않습니다.

이 저장소의 `main` 브랜치 루트가 그대로 GitHub Pages(`https://collegeedang.github.io/`)로 배포됩니다.

## 러닝·마라톤 도구 11종

| 도구 | 설명 | 바로가기 |
| --- | --- | --- |
| 페이스 계산기 | 완주 기록·목표 페이스·구간 페이스 상호 계산 | https://collegeedang.github.io/pace/ |
| VDOT 훈련 페이스 | VDOT 지수로 이지·마라톤·역치·인터벌 훈련 페이스 산출 | https://collegeedang.github.io/vdot/ |
| 심박수 존 | Tanaka 최대심박수·Karvonen 방식으로 5개 존 계산 | https://collegeedang.github.io/hr-zone/ |
| 케이던스·보폭 | 케이던스(spm)와 보폭·페이스 환산 | https://collegeedang.github.io/cadence/ |
| 날씨 페이스 보정 | 기온·습도(이슬점) 기준 보정 페이스 계산 | https://collegeedang.github.io/weather-pace/ |
| 트레드밀 환산 | 경사·속도 ↔ 야외 페이스 환산 (ACSM 러닝 대사 방정식) | https://collegeedang.github.io/treadmill/ |
| 러닝화 수명 | 유형·체중·노면 기준 교체 시기 계산 | https://collegeedang.github.io/shoe-life/ |
| 테이퍼링·증량 | 대회 3주 테이퍼링과 주간 10% 증량 플래너 | https://collegeedang.github.io/taper/ |
| 보급 플래너 | 에너지젤·수분·나트륨 보급 계획 | https://collegeedang.github.io/fuel/ |
| 스플릿 전략표 | 네거티브 스플릿 전략과 구간별 기록표 생성 | https://collegeedang.github.io/split/ |
| 준비물 체크리스트 | 대회 전날·당일 준비물 체크리스트 | https://collegeedang.github.io/checklist/ |

## 가이드 5편

- [마라톤 서브4 12주 훈련 로드맵](https://collegeedang.github.io/guides/sub4-training/)
- [대회 2주 전 테이퍼링·카보로딩 실전 식단](https://collegeedang.github.io/guides/taper-carboloading/)
- [기온별 러닝 페이스 조절과 수분 보급법](https://collegeedang.github.io/guides/weather-running/)
- [겨울 러닝 복장: 기온별 옷차림과 레이어링](https://collegeedang.github.io/guides/winter-running-gear/)
- [러닝화 로테이션 주기와 교체 시기 판단 기준](https://collegeedang.github.io/guides/shoe-rotation/)

## 그 밖의 기능

- **내 대회 D-Day 대시보드** — 홈에서 대회를 고정하면 D-Day, 목표 기록·페이스, 테이퍼링 시작일, 준비물 진행률이 한 줄로 남습니다. (`localStorage` 키 `dth_my_race_v1`)
- **도구끼리 값 연동** — 체크리스트·테이퍼링에서 고른 대회와 목표 기록이 홈과 `/pace/` 계산에 이어집니다.
- **결과 카드 저장** — `/pace/`·`/vdot/`·`/split/`에서 1080×1350 PNG 결과 카드를 저장할 수 있습니다.
- **다크 모드**와 인쇄용 스타일, 외부 CDN·폰트 의존성 없음.

## 구성

```
├── index.html            메인 허브 (도구 11종, 가이드 5편, 내 대회 D-Day 대시보드)
├── pace/ vdot/ hr-zone/ cadence/ weather-pace/ treadmill/
├── shoe-life/ taper/ fuel/ split/ checklist/
├── guides/               가이드 목록 + 칼럼 5편
├── about/ privacy/ contact/   소개 · 개인정보처리방침 · 문의
├── assets/               공통 CSS·계산 라이브러리(calc.js)·아이콘·og-image
├── llms.txt              AI·검색 에이전트용 사이트 요약
├── sitemap.xml / robots.txt / ads.txt
├── 404.html
└── .nojekyll             GitHub Pages Jekyll 처리 비활성화
```

## 운영 메모

- 모든 링크는 상대 경로 기준이고, canonical·OG URL·`sitemap.xml`은 `https://collegeedang.github.io/` 기준입니다.
- 새 페이지는 `web-tools/build_shell.py`의 템플릿으로 만들고, 공용 자산(`assets/style.css`, `calc.js`)을 고치면 전체 HTML의 캐시 버전(`?v=`)을 함께 올립니다.
- 배포 전 `web-tools/check_running_hub.py`(링크·메타·사이트맵 검사)와 계산·DOM 테스트(`test_running_hub_calc.py`, `test_running_hub_dom.py`)를 통과시킵니다.
- Google AdSense(`pub-1105494992511341`) 스크립트가 모든 페이지 `<head>`에, 루트에 `ads.txt`가 들어 있습니다.
- 모든 페이지에 `og:image`(1200×630)·`twitter:card=summary_large_image` 공유 카드 메타가 들어 있습니다.
- 계산은 전부 브라우저에서 실행되며 입력값을 전송하는 코드가 없습니다.

## 문의

- 이메일: **eogkr960@naver.com**
- 버그 제보·제안: [Issues](https://github.com/collegeedang/collegeedang.github.io/issues)
