# dev/ — 데일리 툴 허브 운영 스크립트 (테스트 · 배포 · IndexNow)

데일리 툴 허브(`https://collegeedang.github.io/`)의 **수정 → 검증 → 배포 → 색인 제출**을
이 폴더의 스크립트만으로 끝낼 수 있게 모아 둔 곳입니다. 사이트 콘텐츠가 아니므로
`robots.txt`에서 `Disallow: /dev/`로 막아 두었고 `sitemap.xml`에는 넣지 않습니다.
(저장소가 GitHub Pages로 공개되므로 파일 자체는 URL로 열리지만, 검색 노출 대상은 아닙니다.)

## 1. 폴더 내용

| 파일 | 역할 | 기준 건수 (2026-12-16) |
| --- | --- | --- |
| `check_running_hub.py` | 정적 사이트 전체 검증 — HTML 22개, 메타·내부 링크·앵커·중복 id·JS 문법(esprima)·JSON-LD·sitemap/robots 정합성·애드센스·폰트 preload·FAQ JSON-LD 일치 | 링크·id 검사 2,004건 |
| `test_running_hub_calc.py` | `assets/calc.js` 계산식을 V8(py-mini-racer)에서 직접 실행해 검증 | 228건 |
| `test_running_hub_dom.py` | 각 페이지 인라인 스크립트를 최소 DOM 스텁 위에서 실행하는 스모크 테스트 | 388건 |
| `bump_asset_version.py` | 22개 HTML의 공용 자산 `?v=` 캐시 버전을 한 값으로 일괄 갱신(멱등) | 대상 22개 |
| `sync_faq_jsonld.py` | 본문 `<details>` FAQ → `FAQPage` JSON-LD(`mainEntity`) 동기화 | FAQPage 15개 페이지 |
| `ping_indexnow.py` | IndexNow 즉시 색인 제출(JSON POST) | sitemap URL 21개 |

**경로 규칙**: 6개 스크립트 모두 `__file__` 위치를 기준으로 저장소 루트(= `dev/`의 상위 폴더)를
잡습니다. 그래서 `python3 dev/<script>.py`(저장소 루트에서)와
`cd dev && python3 <script>.py`(`dev/` 안에서)가 똑같이 동작합니다. 실행 위치(cwd)는 상관없습니다.

> `web-tools/archive/`의 `build_tools.py`·`build_guides.py`·`build_shell.py`는 2026-12-14에
> 폐기한 생성 파이프라인입니다. **이 폴더에 가져오지 않았고, 앞으로도 올리지 마세요.**
> 22개 HTML은 직접 관리합니다.

## 2. 실행 환경 (2026-12-16 실제 확인)

- **Python 3.12.16** (Linux x86_64, glibc 2.41)
- **Node.js는 필요 없습니다.** 이 환경에는 `node`·`npm`이 설치돼 있지 않고, DOM 테스트도
  `py-mini-racer`에 내장된 V8로 돌아갑니다. (`jsdom`, `beautifulsoup4`는 쓰지 않습니다.)
- pip 패키지 (설치된 버전)

  | 패키지 | 버전 | 쓰는 스크립트 |
  | --- | --- | --- |
  | `lxml` | 6.1.3 | `check_running_hub.py`, `test_running_hub_dom.py`, `sync_faq_jsonld.py` |
  | `esprima` | 4.0.1 | `check_running_hub.py` (JS 문법 검사) |
  | `py-mini-racer` | 0.6.0 | `test_running_hub_calc.py`, `test_running_hub_dom.py` |

  ```bash
  pip install lxml esprima py-mini-racer
  ```

## 3. 테스트 실행 (3종)

실행 위치는 **저장소 루트**(아래 명령 기준)이며, `dev/` 안에서 실행해도 결과는 같습니다.

```bash
cd collegeedang.github.io            # 저장소 루트
python3 dev/check_running_hub.py     # 정적 사이트 검증
python3 dev/test_running_hub_calc.py # 계산식 검증
python3 dev/test_running_hub_dom.py  # 페이지 스크립트 스모크
```

정상일 때의 마지막 줄:

```
검사한 HTML: 22개 / 링크·id 검사 2004건

모든 검사 통과 ✔

통과 228건 / 실패 0건
계산식 검증 통과 ✔

통과 388건 / 실패 0건
페이지 스크립트 스모크 테스트 통과 ✔
```

문제가 있으면 각 스크립트가 `실패`/`오류` 목록과 함께 **종료코드 1**을 돌려줍니다.
CI나 자동화에서는 종료코드로 판정하세요.

보조 검증(수정 후 상태 확인용, 파일을 쓰지 않음):

```bash
python3 dev/sync_faq_jsonld.py --check                    # 본문과 JSON-LD가 어긋난 페이지만 보고
python3 dev/bump_asset_version.py --to 20261215a --check  # ?v= 가 목표 값이 아닌 페이지만 보고
python3 dev/ping_indexnow.py --dry-run                    # IndexNow 페이로드만 확인(전송 안 함)
```

## 4. 배포 순서

1. **수정** — HTML/`assets/`를 직접 고칩니다. 공용 자산(`style.css`·`site.js`·`calc.js` 등)을
   건드렸다면 캐시 버전을 올려야 합니다.
2. **캐시 버전 갱신** — 22개 HTML의 `?v=` 를 새 값 하나로 맞춥니다(멱등, 22/22가 아니면 종료코드 1).
   ```bash
   python3 dev/bump_asset_version.py --to 20261216a
   ```
   값을 생략하면 아무것도 하지 않고 사용법만 출력합니다. `--check`로 사후 확인할 수 있습니다.
3. **테스트 3종** — 3번 항목의 명령으로 `check_running_hub.py` → `test_running_hub_calc.py` →
   `test_running_hub_dom.py` 를 모두 통과시킵니다. 하나라도 실패하면 배포하지 않습니다.
   (FAQ 본문을 고쳤다면 그 전에 `python3 dev/sync_faq_jsonld.py` 로 JSON-LD를 맞춰 두면
   `check_running_hub.py`의 FAQ 검사가 통과합니다.)
4. **커밋·푸시** — `main` 브랜치에 커밋하고 푸시합니다.
   ```bash
   git add -A && git commit -m "..." && git push origin main
   ```
5. **GitHub Pages 배포 확인** — 푸시 후 페이지 빌드가 성공했는지 확인합니다.
   ```bash
   gh api repos/collegeedang/collegeedang.github.io/pages/builds/latest --jq '.status'
   gh run list --repo collegeedang/collegeedang.github.io --limit 3
   ```
   `status`가 `built`(또는 workflow `success`)가 되면 라이브 URL을 한 번 열어 확인합니다.
6. **IndexNow 제출** — 콘텐츠 URL이 바뀌었거나 새 페이지가 늘었을 때만 5번 항목으로 제출합니다.
   이번처럼 `dev/`·`robots.txt`만 바뀐 배포는 생략해도 됩니다.

## 5. IndexNow 제출 방법

| 항목 | 값 |
| --- | --- |
| 엔드포인트 | `https://api.indexnow.org/indexnow` (JSON `POST`) |
| host | `collegeedang.github.io` |
| 키 파일 | `685576663b0c44ffa14e80dc20aedabb.txt` (저장소 루트, 32자리 hex, 파일 내용 = 파일명과 같은 키) |
| keyLocation | `https://collegeedang.github.io/685576663b0c44ffa14e80dc20aedabb.txt` |
| 보내는 URL 범위 | 기본값은 `sitemap.xml`의 **21개 URL 전체**. 인자로 주면 그 URL만 보냅니다. |

```bash
python3 dev/ping_indexnow.py                 # sitemap.xml 21개 URL 전체
python3 dev/ping_indexnow.py https://collegeedang.github.io/pace/   # 지정한 URL만 (여러 개 가능)
python3 dev/ping_indexnow.py --dry-run       # 전송 없이 페이로드만 확인
```

- 성공 판정: HTTP **200**(제출 접수) 또는 **202**(키 검증 대기). 그 밖의 코드는 실패로 보고 출력 본문을 확인합니다.
- `--dry-run` 실제 출력 예: `key: 685576663b0c44ffa14e80dc20aedabb`, `URL 21개`.
- 키 파일은 루트에 있어야 합니다(`find_key()`가 저장소 루트에서 `^[0-9a-f]{32}\.txt$`를 찾습니다).
  파일 내용이 파일명과 다르면 즉시 중단합니다.

## 6. 일일 점검 예약 작업 (유지)

- 위치: `scheduled-actions/📈-데일리-툴-허브-일일-seo-점검·개선/` (`action.md`, `notes.md`, `runs/`)
- 실행 시각: **매일 14:00 (Asia/Seoul)** — `repeat: daily`, `at: "14:00"`, `flexible: true`
- 이 작업은 **끄지 말고 그대로 유지**합니다. 개선 작업은 하지 않고 4가지 항목만 점검합니다.

프롬프트 전문(`action.md` 본문):

```text
매일 오후 2시에 **데일리 툴 허브 (`https://collegeedang.github.io/`)** 의 운영 이상 여부를 4가지 항목만 점검합니다. **일일 점검에서는 코드 수정이나 개선 작업을 하지 않습니다.** (개선 작업은 매주 월요일 주간 리포트를 보고 대학님이 정한 것만 진행합니다.)

실행 전 같은 폴더의 `notes.md`와 `memory/topics/daily-tool-hub/TOPIC.md`를 먼저 읽어 직전 상태를 확인하고, 실행 후 `notes.md`를 최신 상태로 갱신하세요. 이 파일의 지시가 `notes.md`·`TOPIC.md`의 이전 운영 방식(매일 개선 등)과 다르면 이 파일을 따른다.

점검 항목 (아래 4가지만 확인):
1. **사이트 응답**: `sitemap.xml`의 21개 URL이 모두 HTTP 200인지 확인하고, 존재하지 않는 주소(예: `/__healthcheck-404/`)가 HTTP 404 상태로 사이트의 404 안내 페이지를 보여 주는지 확인한다.
2. **Google Search Console 색인 오류·수동 조치** (`https://search.google.com/search-console?resource_id=https://collegeedang.github.io/`, 계정 `jeondaehak@gmail.com`)
   - 색인 생성 오류나 보안·수동 조치(Manual actions) 경고가 새로 발생했는지 확인합니다.
   - Google 로그인 만료로 본인 인증이 막히면 무리하게 추측하지 말고 사용자에게 재인증이 필요함을 알립니다.
3. **애드센스 승인 상태 변화**
   - Google AdSense(`ca-pub-1105494992511341`) 및 Gmail에서 심사 승인·거절·추가 조치 요청 등 상태 변화가 있는지 확인합니다.
4. **GA4 수집 중단 여부** (`https://analytics.google.com/`, 속성 `데일리 툴 허브`, 측정 ID `G-900WF6FKQ9`)
   - 최근 24~48시간 데이터 수집이 완전히 중단되었거나 측정 태그 오류가 발생했는지 확인합니다.

전달 규칙:
- 4가지 항목 모두 정상이면 **"이상 없음"** 한 줄로만 보고합니다.
- 이상이 있거나(사이트 오류, 색인 오류·수동 조치, GA4 수집 중단), 애드센스 승인 상태에 변화가 있거나, 로그인 만료로 확인이 막힌 경우에만 해당 사실을 간결히 보고합니다.
```

## 7. 주의

- `dev/`에는 HTML을 두지 않습니다. `check_running_hub.py`·`bump_asset_version.py`·
  `sync_faq_jsonld.py`가 저장소 루트 아래 HTML을 전부 훑기 때문에, `dev/`에 HTML을 넣으면
  22개 페이지 기준 검사(애드센스·`?v=`·sitemap)가 깨집니다.
- `__pycache__`, `node_modules` 같은 생성물은 커밋하지 않습니다.
- 이 폴더의 스크립트가 사이트 운영의 정본입니다. 개인 작업 사본(`web-tools/`)과 내용이
  갈라지면 이쪽(`dev/`) 기준으로 맞춥니다.

## 8. GA4·서치콘솔 데이터 (`gdata.py`, 2026-12-16 추가)

브라우저 로그인 없이 서비스 계정(`dth-reader@dth-reporting.iam.gserviceaccount.com`)으로
GA4 Data API와 Search Console API를 **읽기 전용 scope**로 호출합니다.

- 키는 이 저장소에 두지 않습니다. 비공개 저장소 `collegeedang/dth-ops`의 `keys/dth-reader.json`을
  저장소 루트 옆(`../dth-ops/`)에 clone 하거나 `--key` / 환경변수 `DTH_KEY`로 지정합니다.
- 패키지: `pip install google-auth requests lxml`
- 허용 도메인: `oauth2.googleapis.com`, `analyticsdata.googleapis.com`, `searchconsole.googleapis.com`, `collegeedang.github.io`

```bash
python3 dev/gdata.py weekly        # 지난 7일 vs 직전 7일 마크다운 (GA4 요약·페이지·이벤트·도구별, 서치콘솔 요약·검색어·페이지, 사이트맵, URL별 색인 상태)
python3 dev/gdata.py daily         # 일일 점검: 사이트 응답·404·ads.txt, GA4 수집, 사이트맵 오류, 색인 상태 (이상 시 종료코드 1)
```

티스토리(collegee.tistory.com)도 같은 GA4 속성(G-900WF6FKQ9, 플러그인)으로 수집되며, weekly 출력에서 사이트와 블로그를 hostName으로 나눠 보여 줍니다(2026-12-16부터).

애드센스 상태와 서치콘솔 수동 조치는 API로 확인할 수 없습니다(애드센스 승인·거절은 메일로 옵니다).
