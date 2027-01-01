#!/usr/bin/env python3
"""데일리 툴 허브(running-hub) 정적 사이트 검증 스크립트.

검사 항목
  1. HTML 파싱 오류(태그 불일치 등)
  2. 필수 메타 태그(title, description, canonical, viewport, lang)
  3. 내부 링크/리소스 경로 존재 여부 + 같은 페이지 앵커 대상 존재 여부
  4. 중복 id, h1 개수, 이미지 alt
  5. 인라인/외부 JS 문법(esprima)
  6. JSON-LD 파싱
  7. getElementById 로 참조하는 id 의 존재 여부
  8. sitemap.xml / robots.txt 정합성
  9. 전 페이지 애드센스 스크립트 + 루트 ads.txt
 10. 전 페이지(24개) JetBrains Mono 폰트 preload 2줄 + 서브셋 폰트 파일 존재
 11. FAQPage 가 있는 15개 페이지의 JSON-LD 파싱 + 본문 <details> FAQ 와
     개수·순서·질문·답변 평문 완전 일치 (2026-12-15 추가)

사용: python3 dev/check_running_hub.py   (저장소 루트에서 실행)
      cd dev && python3 check_running_hub.py  (dev/ 안에서 실행해도 동일)

경로는 이 파일 위치(__file__)를 기준으로 잡으므로 실행 위치(cwd)와 무관하게
저장소 루트(= dev/ 의 상위 폴더)를 검사한다.
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

from lxml import etree, html

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(SCRIPT_DIR, os.pardir))  # 저장소 루트 (= dev/ 의 상위)
SITE_ORIGIN = "https://collegeedang.github.io"
SITEMAP_FILES = ("sitemap.xml",)
# Search Console 소유권 확인 파일은 사이트 페이지가 아니므로 HTML 검사에서 제외한다.
VERIFICATION_RE = re.compile(r"^google[0-9a-zA-Z]+\.html$")


def is_verification_file(path):
    return (
        os.path.dirname(os.path.abspath(path)) == os.path.abspath(ROOT)
        and VERIFICATION_RE.match(os.path.basename(path)) is not None
    )

errors = []
warnings = []
checks = 0


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def rel(path):
    return os.path.relpath(path, ROOT)


def page_url_path(path):
    r = rel(path)
    if r == "index.html":
        return "/"
    if r.endswith("/index.html"):
        return "/" + r[: -len("index.html")]
    return "/" + r


def resolve(target, from_file):
    """내부 링크를 실제 파일 경로로 변환. 없으면 None."""
    parsed = urlparse(target)
    path = parsed.path
    if parsed.scheme or parsed.netloc:
        return None
    if path == "":
        return from_file  # 순수 앵커
    if path.startswith("/"):
        base = ROOT
        path = path.lstrip("/")
    else:
        base = os.path.dirname(from_file)
    full = os.path.normpath(os.path.join(base, path))
    if os.path.isdir(full):
        full = os.path.join(full, "index.html")
    return full


def check_html(path):
    global checks
    with open(path, "rb") as f:
        raw = f.read()

    text = raw.decode("utf-8")
    if not text.lstrip().lower().startswith("<!doctype html>"):
        err(f"{rel(path)}: <!DOCTYPE html> 누락")
    checks += 1

    parser = etree.HTMLParser(recover=True)
    doc = etree.fromstring(raw, parser)
    for entry in parser.error_log:
        if entry.level >= 2:  # error
            warn(f"{rel(path)}: HTML 파서 경고 [{entry.line}] {entry.message}")

    tree = doc.getroottree()

    # --- 메타 ---
    lang = doc.get("lang")
    if lang != "ko":
        err(f"{rel(path)}: <html lang> 이 'ko'가 아님 ({lang})")

    is_error_page = os.path.basename(path) == "404.html"

    titles = tree.xpath("//title/text()")
    if not titles or not titles[0].strip():
        err(f"{rel(path)}: <title> 누락")
    desc = doc.xpath("//meta[@name='description']/@content")
    if not desc or len(desc[0].strip()) < 50:
        if not is_error_page:
            err(f"{rel(path)}: meta description 누락 또는 너무 짧음")
    viewport = doc.xpath("//meta[@name='viewport']")
    if not viewport:
        err(f"{rel(path)}: viewport 메타 누락")
    canonical = doc.xpath("//link[@rel='canonical']/@href")
    if not canonical:
        if not is_error_page:
            err(f"{rel(path)}: canonical 누락")
    else:
        expected = SITE_ORIGIN + page_url_path(path)
        if canonical[0].rstrip("/") != expected.rstrip("/"):
            err(f"{rel(path)}: canonical 불일치 {canonical[0]} (기대 {expected})")

    # --- 구조 ---
    h1 = doc.xpath("//h1")
    if len(h1) != 1:
        err(f"{rel(path)}: h1 개수 {len(h1)} (1개여야 함)")

    ids = doc.xpath("//*[@id]/@id")
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        err(f"{rel(path)}: 중복 id {dup}")

    for img in doc.xpath("//img"):
        if "alt" not in img.attrib:
            err(f"{rel(path)}: alt 없는 이미지 {img.get('src')}")

    # --- 링크/리소스 ---
    targets = []
    for a in doc.xpath("//a[@href]"):
        targets.append((a.get("href"), "href"))
    for l in doc.xpath("//link[@href]"):
        targets.append((l.get("href"), "link"))
    for s in doc.xpath("//script[@src]"):
        targets.append((s.get("src"), "script"))
    for s in doc.xpath("//img[@src]"):
        targets.append((s.get("src"), "img"))

    for target, kind in targets:
        checks += 1
        if not target:
            err(f"{rel(path)}: 빈 {kind}")
            continue
        if target.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
            continue
        if target.startswith("#"):
            anchor = target[1:]
            if anchor and anchor not in ids:
                err(f"{rel(path)}: 앵커 대상 없음 {target}")
            continue
        resolved = resolve(target, path)
        if resolved is None or not os.path.exists(resolved):
            err(f"{rel(path)}: 깨진 링크 {target}")

        # 앵커가 붙은 내부 링크 검증
        parsed = urlparse(target)
        if parsed.fragment and resolved and resolved.endswith(".html"):
            if parsed.fragment not in ids and os.path.abspath(resolved) == os.path.abspath(path):
                err(f"{rel(path)}: 앵커 대상 없음 {target}")

    # --- JS 문법 ---
    import esprima

    for i, script in enumerate(doc.xpath("//script[not(@src)]")):
        stype = (script.get("type") or "text/javascript").lower()
        code = script.text or ""
        if not code.strip():
            continue
        if stype == "application/ld+json":
            try:
                json.loads(code)
            except json.JSONDecodeError as e:
                err(f"{rel(path)}: JSON-LD 파싱 실패 - {e}")
            continue
        try:
            esprima.parseScript(code)
        except Exception as e:  # noqa: BLE001
            err(f"{rel(path)}: 인라인 JS 문법 오류(#{i}) - {e}")

    # --- getElementById 참조 확인 ---
    code_all = "\n".join(s.text or "" for s in doc.xpath("//script[not(@src)]"))
    referenced = set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", code_all))
    for rid in sorted(referenced):
        if rid not in ids:
            err(f"{rel(path)}: getElementById('{rid}') 대상 없음")

    # --- data 속성 선택자 확인 (JS가 동적 생성하는 경우는 코드에 문자열이 있으면 통과) ---
    for attr in sorted(set(re.findall(r"querySelectorAll\(\s*['\"]\[data-([a-z-]+)\]", code_all))):
        if not doc.xpath(f"//*[@data-{attr}]"):
            if f"data-{attr}" not in code_all:
                err(f"{rel(path)}: [data-{attr}] 요소 없음")


def check_js_files():
    import esprima

    for name in ("calc.js", "site.js", "card.js"):
        p = os.path.join(ROOT, "assets", name)
        with open(p, encoding="utf-8") as f:
            code = f.read()
        try:
            esprima.parseScript(code)
        except Exception as e:  # noqa: BLE001
            err(f"assets/{name}: JS 문법 오류 - {e}")


ASSET_VERSION_RE = re.compile(r"\?v=([0-9a-zA-Z]+)")


def check_asset_versions():
    """모든 HTML의 ?v= 캐시 버전이 하나로 맞는지 확인한다."""
    global checks
    versions = {}
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            if is_verification_file(p):
                continue
            with open(p, encoding="utf-8") as f:
                text = f.read()
            for m in ASSET_VERSION_RE.finditer(text):
                versions.setdefault(m.group(1), set()).add(rel(p))

    checks += 1
    if not versions:
        err("assets ?v= 캐시 버전이 어느 HTML에도 없음")
        return
    if len(versions) != 1:
        detail = "; ".join(f"{v}: {len(files)}개" for v, files in sorted(versions.items()))
        err(f"assets 캐시 버전 불일치 ({detail}) - 20개 HTML 전체를 같이 올려야 함")


def check_features():
    """2026-12-07에 추가한 대회 프리셋·결과 카드 요소가 페이지에 있는지 확인한다."""
    global checks

    need_ids = {
        "pace/index.html": ["card-btn", "card-status"],
        "vdot/index.html": ["card-btn", "card-status"],
        "split/index.html": ["card-btn", "card-status"],
        "taper/index.html": [
            "race-select", "race-note", "dday-val", "taper-start", "carb-start", "race-plan-note",
        ],
        "checklist/index.html": ["race-select", "race-note", "race-info"],
        "treadmill/index.html": ["tm-speed", "tm-incline", "tm-grade-body", "tm-time-body"],
    }
    for rel_path, ids in need_ids.items():
        p = os.path.join(ROOT, rel_path)
        if not os.path.exists(p):
            err(f"{rel_path}: 파일 없음")
            continue
        doc = html.parse(p)
        found = set(doc.xpath("//*[@id]/@id"))
        for i in ids:
            checks += 1
            if i not in found:
                err(f"{rel_path}: #{i} 요소 없음")

    # 결과 카드 스크립트가 카드 버튼이 있는 페이지에 같이 실렸는지
    for slug in ("pace", "vdot", "split"):
        p = os.path.join(ROOT, slug, "index.html")
        if not os.path.exists(p):
            continue
        doc = html.parse(p)
        srcs = doc.xpath("//script[@src]/@src")
        checks += 1
        if not any("assets/card.js" in (s or "") for s in srcs):
            err(f"{slug}/: assets/card.js 로드 없음")

    # 대회 프리셋 데이터가 공용 스크립트에 있는지 (개수·확정/예상 비율)
    with open(os.path.join(ROOT, "assets", "calc.js"), encoding="utf-8") as f:
        calc = f.read()
    checks += 1
    if "var RACES = [" not in calc:
        err("assets/calc.js: RACES 대회 프리셋 없음")

    # 2026-12-08 홈 첫 화면 개편: 빠른 페이스 계산기 · 상황 필터 · 도구 먼저
    home = html.parse(os.path.join(ROOT, "index.html"))
    home_ids = set(home.xpath("//*[@id]/@id"))
    for i in ("qp-h", "qp-m", "qp-s", "qp-pace", "qp-five", "qp-speed", "qp-link"):
        checks += 1
        if i not in home_ids:
            err(f"index.html: #{i} 요소 없음 (빠른 페이스 계산기)")

    filters = home.xpath("//button[@data-filter]")
    checks += 1
    if len(filters) != 4:
        err(f"index.html: 상황 필터 탭 {len(filters)}개 (전체·평소 훈련·대회 준비·장비 날씨 4개여야 함)")

    cards = home.xpath("//*[@data-cats]")
    checks += 1
    if len(cards) != 11:
        err(f"index.html: 분류된 도구 카드 {len(cards)}개 (도구 11종이어야 함)")
    home_srcs = home.xpath("//script[@src]/@src")
    checks += 1
    if not any("assets/calc.js" in (s or "") for s in home_srcs):
        err("index.html: assets/calc.js 로드 없음 (빠른 계산기)")

    # 히어로 바로 다음이 도구 섹션이고, 소개(#about-hub)는 뒤로 내려갔는지
    section_ids = home.xpath("//main/section/@id")
    checks += 1
    if not section_ids or section_ids[0] != "tools":
        err(f"index.html: 히어로 다음 첫 섹션이 #tools가 아님 ({section_ids})")
    checks += 1
    if "about-hub" in section_ids and "tools" in section_ids:
        if section_ids.index("about-hub") < section_ids.index("tools"):
            err("index.html: #about-hub 이 #tools 보다 앞에 있음")

    checks += 1
    if home.xpath("//section[@id='faq']//details[@open]"):
        err("index.html: FAQ 가 기본으로 열려 있음 (details open 제거)")


INDEXNOW_KEY_RE = re.compile(r"^([0-9a-f]{32})\.txt$")


def check_indexnow_key():
    """루트의 IndexNow 키 파일({32자리 hex}.txt)이 파일명과 같은 키만 담는지 확인한다.

    IndexNow 는 keyLocation 파일 내용이 제출한 key 와 정확히 같아야 하므로,
    앞뒤 공백·BOM·CRLF 가 섞이면 검증이 실패한다.
    """
    global checks
    keys = sorted(fn for fn in os.listdir(ROOT) if INDEXNOW_KEY_RE.match(fn))
    checks += 1
    if not keys:
        warn("IndexNow 키 파일 없음 (루트에 {32자리 hex}.txt 필요)")
        return
    for fn in keys:
        expected = INDEXNOW_KEY_RE.match(fn).group(1)
        with open(os.path.join(ROOT, fn), "rb") as f:
            raw = f.read()
        checks += 1
        if raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw:
            err(f"{fn}: BOM 또는 CR 포함")
        checks += 1
        if raw.decode("utf-8", "replace").strip() != expected:
            err(f"{fn}: 내용이 파일명 키와 다름 ({raw!r})")


ADSENSE_CLIENT = "ca-pub-1105494992511341"
ADSENSE_EXPECTED_LINE = "google.com, pub-1105494992511341, DIRECT, f08c47fec0942fa0"

# 2026-12-14 P1-6 GA4: GTM 컨테이너로만 싣고 gtag('config', ...) 는 직접 넣지 않는다.
GTM_ID = "GTM-NRJ52KLJ"
GTAG_CONFIG_RE = re.compile(r"gtag\(\s*['\"]config['\"]")


def check_analytics(html_files):
    """모든 페이지 <head> 의 GTM 태그, gtag('config') 금지, 개인정보처리방침 고지, hubTrack 도우미."""
    global checks
    for path in html_files:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        head = text.split("</head>", 1)[0]
        checks += 1
        if GTM_ID not in head:
            err(f"{rel(path)}: <head>에 GTM 태그({GTM_ID}) 없음")
        checks += 1
        if GTAG_CONFIG_RE.search(text):
            err(f"{rel(path)}: gtag('config') 가 들어 있음 (GA4 설정은 GTM 컨테이너에서 한다)")

    privacy = os.path.join(ROOT, "privacy", "index.html")
    checks += 1
    if not os.path.exists(privacy):
        err("privacy/index.html: 파일 없음")
    else:
        with open(privacy, encoding="utf-8") as f:
            ptext = f.read()
        checks += 1
        if "Google 애널리틱스" not in ptext:
            err("privacy/index.html: 방문 통계(Google 애널리틱스) 항목 없음")
        checks += 1
        if "입력값은 수집하지 않으며" not in ptext:
            err("privacy/index.html: 계산기 입력값 미수집 고지 없음")
        checks += 1
        if not re.search(r'<h2>4\. 방문 통계', ptext):
            err("privacy/index.html: '4. 방문 통계' 항목이 없음")

    site_js = os.path.join(ROOT, "assets", "site.js")
    checks += 1
    if not os.path.exists(site_js):
        err("assets/site.js: 파일 없음")
    else:
        with open(site_js, encoding="utf-8") as f:
            js = f.read()
        checks += 1
        if "window.hubTrack = hubTrack" not in js:
            err("assets/site.js: window.hubTrack 전역 노출 없음")
        checks += 1
        if "typeof window.gtag !== 'function'" not in js:
            err("assets/site.js: gtag 존재 확인 없이 이벤트를 보냄")


def check_adsense():
    """모든 페이지 <head>의 애드센스 스크립트와 루트 ads.txt 를 확인한다."""
    global checks
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            if is_verification_file(p):
                continue
            with open(p, encoding="utf-8") as f:
                text = f.read()
            head = text.split("</head>", 1)[0]
            checks += 1
            if ADSENSE_CLIENT not in head or "adsbygoogle.js" not in head:
                err(f"{rel(p)}: <head>에 애드센스 스크립트 없음")

    ads_txt = os.path.join(ROOT, "ads.txt")
    checks += 1
    if not os.path.exists(ads_txt):
        err("ads.txt: 파일 없음")
        return
    lines = [l.strip() for l in open(ads_txt, encoding="utf-8") if l.strip()]
    if ADSENSE_EXPECTED_LINE not in lines:
        err(f"ads.txt: 게시자 라인 없음 ({ADSENSE_EXPECTED_LINE})")
    if len(lines) != 1:
        err(f"ads.txt: 줄 수 {len(lines)} (1줄이어야 함)")


def sitemap_locs(name):
    """사이트맵 파일의 loc 목록. 없거나 깨졌으면 빈 목록."""
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        err(f"{name}: 파일 없음")
        return []
    try:
        tree = etree.parse(p)
    except etree.XMLSyntaxError as e:
        err(f"{name}: XML 파싱 실패 - {e}")
        return []
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    return [e.text.strip() for e in tree.xpath("//sm:loc", namespaces=ns) if e.text]


def check_sitemap():
    global checks
    pages = set()
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            path = os.path.join(dirpath, fn)
            if fn.endswith(".html") and fn != "404.html" and not is_verification_file(path):
                pages.add(page_url_path(path))

    loc_sets = {}
    for name in SITEMAP_FILES:
        locs = sitemap_locs(name)
        loc_sets[name] = locs
        if not locs:
            err(f"{name}: loc 없음")
        for loc in locs:
            checks += 1
            if not loc.startswith(SITE_ORIGIN):
                err(f"{name}: 다른 도메인 URL {loc}")
                continue
            path = loc[len(SITE_ORIGIN):] or "/"
            if path not in pages:
                err(f"{name}: 실제 페이지 없음 {loc}")
        for page in sorted(pages - {urlparse(l).path or "/" for l in locs}):
            warn(f"{name}: 누락된 페이지 {page}")

    robots = open(os.path.join(ROOT, "robots.txt"), encoding="utf-8").read()
    for name in SITEMAP_FILES:
        if f"Sitemap: {SITE_ORIGIN}/{name}" not in robots:
            err(f"robots.txt: {name} 경로 누락")
    if "Disallow: /\n" in robots:
        err("robots.txt: 전체 차단 설정")


TOOL_PAGES = [
    "pace", "vdot", "hr-zone", "cadence", "weather-pace",
    "shoe-life", "taper", "fuel", "split", "checklist", "treadmill",
]
GUIDE_PAGES = [
    "guides", "guides/sub4-training", "guides/shoe-rotation",
    "guides/taper-carboloading", "guides/weather-running",
    "guides/winter-running-gear", "guides/half-marathon-first", "guides/interval-training-basics",
    "guides/marathon-pace-chart",
    "guides/spring-race-12-weeks",
    "guides/first-10k-8-weeks",
    "guides/cadence-drills-4-weeks",
]
INFO_PAGES = ["about", "privacy", "contact"]


def jsonld_types(path):
    """페이지의 JSON-LD @type 집합."""
    doc = html.parse(path)
    types = set()
    for script in doc.xpath("//script[@type='application/ld+json']"):
        try:
            data = json.loads(script.text or "")
        except json.JSONDecodeError:
            continue
        for item in data if isinstance(data, list) else [data]:
            t = item.get("@type")
            if isinstance(t, list):
                types.update(t)
            elif t:
                types.add(t)
    return types


def check_expected():
    """도구 10종·가이드 5개 페이지의 존재, 홈 링크, 구조화 데이터 유형을 확인."""
    global checks

    for slug in TOOL_PAGES:
        checks += 1
        path = os.path.join(ROOT, slug, "index.html")
        if not os.path.exists(path):
            err(f"필수 도구 페이지 없음: {slug}/")
            continue
        if "WebApplication" not in jsonld_types(path):
            err(f"{slug}/: WebApplication JSON-LD 없음")

    for slug in GUIDE_PAGES:
        checks += 1
        path = os.path.join(ROOT, slug, "index.html")
        if not os.path.exists(path):
            err(f"필수 가이드 페이지 없음: {slug}/")
            continue
        expected = "Article" if slug != "guides" else "CollectionPage"
        if expected not in jsonld_types(path):
            err(f"{slug}/: {expected} JSON-LD 없음")

    for slug in INFO_PAGES:
        checks += 1
        if not os.path.exists(os.path.join(ROOT, slug, "index.html")):
            err(f"필수 안내 페이지 없음: {slug}/")

    index_path = os.path.join(ROOT, "index.html")
    doc = html.parse(index_path)
    hrefs = {a.get("href") for a in doc.xpath("//a[@href]")}
    for slug in TOOL_PAGES:
        checks += 1
        if slug + "/" not in hrefs:
            err(f"index.html: 도구 링크 누락 {slug}/")
    for slug in GUIDE_PAGES:
        checks += 1
        if slug + "/" not in hrefs:
            err(f"index.html: 가이드 링크 누락 {slug}/")

    tool_cards = doc.xpath("//a[contains(concat(' ', normalize-space(@class), ' '), ' tool-card ')]")
    checks += 1
    if len(tool_cards) < 15:  # 도구 11 + 가이드 4
        err(f"index.html: tool-card {len(tool_cards)}개 (도구 11 + 가이드 4 이상이어야 함)")

    # 모든 HTML 페이지 내비에 가이드 링크가 있는지
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            if not fn.endswith(".html") or fn == "404.html":
                continue
            p = os.path.join(dirpath, fn)
            if is_verification_file(p):
                continue
            d = html.parse(p)
            nav_hrefs = {a.get("href") for a in d.xpath("//nav[@class='nav']//a[@href]")}
            checks += 1
            if not any((h or "").endswith("guides/") for h in nav_hrefs):
                err(f"{rel(p)}: 상단 내비에 가이드 링크 없음")


def check_breadcrumbs():
    """보이는 breadcrumb 이 있는 페이지는 BreadcrumbList JSON-LD 를 갖추고, 마지막 항목이 자기 URL 인지 확인."""
    global checks

    for dirpath, _, files in os.walk(ROOT):
        for fn in sorted(files):
            if not fn.endswith(".html") or fn == "404.html":
                continue
            path = os.path.join(dirpath, fn)
            if is_verification_file(path):
                continue
            doc = html.parse(path)
            if not doc.xpath(
                "//ol[contains(concat(' ', normalize-space(@class), ' '), ' breadcrumb ')]"
            ):
                continue
            canonical = doc.xpath("//link[@rel='canonical']/@href")
            expected = canonical[0] if canonical else None
            found = None
            for script in doc.xpath("//script[@type='application/ld+json']"):
                try:
                    data = json.loads(script.text or "")
                except json.JSONDecodeError:
                    continue
                for item in data if isinstance(data, list) else [data]:
                    if item.get("@type") == "BreadcrumbList":
                        found = item
            checks += 1
            if not found:
                err(f"{rel(path)}: BreadcrumbList JSON-LD 없음")
                continue
            elements = found.get("itemListElement") or []
            checks += 1
            if len(elements) < 2:
                err(f"{rel(path)}: BreadcrumbList 항목 {len(elements)}개 (2개 이상이어야 함)")
                continue
            for idx, element in enumerate(elements, start=1):
                if element.get("position") != idx:
                    err(f"{rel(path)}: BreadcrumbList position {element.get('position')} != {idx}")
                    break
            last = elements[-1]
            checks += 1
            if expected and last.get("item") != expected:
                err(f"{rel(path)}: BreadcrumbList 마지막 item {last.get('item')} != canonical {expected}")


FAQ_PAGES = [
    "index.html",
    "about/index.html",
    "treadmill/index.html",
    "pace/index.html",
    "vdot/index.html",
    "hr-zone/index.html",
    "cadence/index.html",
    "weather-pace/index.html",
    "shoe-life/index.html",
    "taper/index.html",
    "fuel/index.html",
    "split/index.html",
    "checklist/index.html",
    "guides/shoe-rotation/index.html",
    "guides/winter-running-gear/index.html",
]

QUESTION_MARKERS = ("+", "\u2212")  # <summary> 끝에 붙는 +/- 표시
FAQ_BODY_CLASS = "faq-body"


def plain_faq_text(el):
    """엘리먼트의 텍스트만 이어 붙여 공백을 한 칸으로 정규화한다."""
    return re.sub(r"[ \t\r\n\u00a0]+", " ", "".join(el.itertext())).strip()


def faq_question(summary_el):
    """<summary> 텍스트에서 끝의 +/- 기호를 떼고 앞뒤 공백을 정리한다."""
    q = plain_faq_text(summary_el)
    trimmed = True
    while trimmed:
        trimmed = False
        q = q.rstrip()
        for marker in QUESTION_MARKERS:
            if q.endswith(marker):
                q = q[: -len(marker)]
                trimmed = True
    return q


def body_faq_items(doc):
    """본문 <div class="faq"> 의 <details> FAQ 를 (질문, 답변 평문) 으로, 문서 순서대로."""
    items = []
    for details in doc.xpath("//div[contains(concat(' ',normalize-space(@class),' '),' faq ')]//details"):
        summaries = details.xpath("./summary")
        question = faq_question(summaries[0]) if summaries else ""
        answer = ""
        for div in details.xpath("./div"):
            classes = (div.get("class") or "").split()
            if FAQ_BODY_CLASS in classes:
                answer = plain_faq_text(div)
                break
        items.append((question, answer))
    return items


def check_faq_jsonld():
    """FAQPage 15개 페이지: 모든 JSON-LD 파싱 + 본문 FAQ 와 개수·순서·질문·답변 일치.

    2026-12-15 추가. 본문 FAQ 를 원본으로 JSON-LD mainEntity 를 만드는
    dev/sync_faq_jsonld.py 가 지켜지는지 자동으로 확인한다.
    """
    global checks

    found_pages = set()
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            path = os.path.join(dirpath, fn)
            if is_verification_file(path):
                continue
            with open(path, encoding="utf-8") as f:
                if '"FAQPage"' in f.read():
                    found_pages.add(rel(path))

    checks += 1
    expected = set(FAQ_PAGES)
    for missing in sorted(expected - found_pages):
        err(f"{missing}: FAQPage JSON-LD 없음 (FAQ 15개 페이지)")
    for extra in sorted(found_pages - expected):
        err(f"{extra}: FAQ_PAGES 목록에 없는 FAQPage (테스트 목록에 추가하세요)")

    for rel_path in FAQ_PAGES:
        path = os.path.join(ROOT, rel_path)
        checks += 1
        if not os.path.exists(path):
            err(f"{rel_path}: FAQ 검사 대상 파일 없음")
            continue

        doc = html.parse(path)

        # 1) 모든 JSON-LD 블록이 JSON 으로 파싱되는지
        faq_page = None
        for script in doc.xpath("//script[@type='application/ld+json']"):
            checks += 1
            try:
                data = json.loads(script.text or "")
            except json.JSONDecodeError as e:
                err(f"{rel_path}: JSON-LD 파싱 실패 - {e}")
                continue
            for item in data if isinstance(data, list) else [data]:
                if isinstance(item, dict) and item.get("@type") == "FAQPage":
                    faq_page = item

        checks += 1
        if faq_page is None:
            err(f"{rel_path}: FAQPage JSON-LD 를 찾지 못함")
            continue

        # 2) 본문 <details> FAQ 와 개수·순서·질문·답변 평문 비교
        body_items = body_faq_items(doc)
        entity = faq_page.get("mainEntity") or []
        checks += 1
        if not body_items:
            err(f"{rel_path}: 본문 FAQ(<div class=\"faq\"> <details>) 없음")
            continue
        checks += 1
        if len(entity) != len(body_items):
            err(
                f"{rel_path}: FAQ 개수 불일치 - 본문 {len(body_items)}개 / JSON-LD {len(entity)}개"
            )
        for idx, ((body_q, body_a), item) in enumerate(zip(body_items, entity), start=1):
            checks += 1
            if not isinstance(item, dict) or item.get("@type") != "Question":
                err(f"{rel_path}: FAQ {idx}번째 mainEntity @type 이 Question 이 아님")
                continue
            json_q = re.sub(r"[ \t\r\n\u00a0]+", " ", item.get("name") or "").strip()
            if json_q != body_q:
                err(
                    f"{rel_path}: FAQ {idx}번째 질문 불일치 - 본문 '{body_q}' / JSON-LD '{json_q}'"
                )
            answer = item.get("acceptedAnswer") or {}
            checks += 1
            if not isinstance(answer, dict) or answer.get("@type") != "Answer":
                err(f"{rel_path}: FAQ {idx}번째 acceptedAnswer @type 이 Answer 가 아님")
                continue
            json_a = re.sub(r"[ \t\r\n\u00a0]+", " ", answer.get("text") or "").strip()
            checks += 1
            if json_a != body_a:
                err(
                    f"{rel_path}: FAQ {idx}번째 답변 불일치 - "
                    f"본문 '{body_a[:40]}…' / JSON-LD '{json_a[:40]}…'"
                )


FONT_PRELOAD_FILES = ("JetBrainsMono-Bold.woff2", "JetBrainsMono-Regular.woff2")
STYLE_LINK_RE = re.compile(
    r'[ \t]*<link[^>]*rel="stylesheet"[^>]*href="(?P<prefix>[^"]*?)assets/style\.css[^"]*"[^>]*>'
)


def check_font_preload(html_files):
    """전 페이지(24개)에 JetBrains Mono preload 2줄이 style.css 바로 앞에 있는지 확인한다.

    2026-12-14 CLS 개선: 폰트를 서브셋(90KB → 9KB)하고 preload 해서 렌더 지연을 줄였다.
    preload 경로 접두사는 그 페이지 style.css 링크의 접두사와 같아야 한다.
    """
    global checks
    expected_count = 28
    checks += 1
    if len(html_files) != expected_count:
        err(f"폰트 preload 검사 대상 HTML {len(html_files)}개 != 기대 {expected_count}개")

    for name in FONT_PRELOAD_FILES:
        checks += 1
        if not os.path.isfile(os.path.join(ROOT, "assets", "fonts", name)):
            err(f"assets/fonts/{name} 파일 없음")

    for path in html_files:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        head = text.split("</head>", 1)[0]
        m = STYLE_LINK_RE.search(head)
        checks += 1
        if not m:
            err(f"{rel(path)}: style.css 링크를 찾지 못해 폰트 preload 확인 불가")
            continue
        prefix = m.group("prefix")
        block = "".join(
            f'<link rel="preload" href="{prefix}assets/fonts/{name}" as="font" type="font/woff2" crossorigin>\n'
            for name in FONT_PRELOAD_FILES
        )
        before = head[: m.start()]
        checks += 1
        if not before.endswith(block):
            err(f"{rel(path)}: style.css 바로 앞에 JetBrains Mono preload 2줄 없음(접두사 '{prefix}')")


def check_common_elements(html_files):
    """전 페이지(24개) 공통 요소 누락 여부를 검사한다."""
    global checks
    expected_count = 28
    checks += 1
    if len(html_files) != expected_count:
        err(f"전체 HTML 수 {len(html_files)}개 != 기대 {expected_count}개")

    required_head_tokens = (
        ("og:image", 'property="og:image"'),
        ("twitter:image", 'name="twitter:image"'),
        ("favicon.ico", 'href="/favicon.ico"'),
        ("favicon.svg", 'href="/assets/favicon.svg"'),
        ("apple-touch-icon", 'href="/apple-touch-icon.png"'),
    )
    for path in html_files:
        with open(path, encoding="utf-8") as f:
            head = f.read().split("</head>", 1)[0]
        for label, token in required_head_tokens:
            checks += 1
            if token not in head:
                err(f"{rel(path)}: <head>에 공통 요소 {label} 없음")


def main():
    if not os.path.isdir(ROOT):
        print(f"사이트 폴더를 찾을 수 없습니다: {ROOT}")
        return 2

    html_files = []
    for dirpath, _, files in os.walk(ROOT):
        for fn in sorted(files):
            path = os.path.join(dirpath, fn)
            if fn.endswith(".html") and not is_verification_file(path):
                html_files.append(path)

    for path in sorted(html_files):
        check_html(path)

    check_js_files()
    check_asset_versions()
    check_features()
    check_sitemap()
    check_expected()
    check_adsense()
    check_analytics(sorted(html_files))
    check_common_elements(sorted(html_files))
    check_font_preload(sorted(html_files))
    check_indexnow_key()
    check_breadcrumbs()
    check_faq_jsonld()

    print(f"검사한 HTML: {len(html_files)}개 / 링크·id 검사 {checks}건")
    for w in warnings:
        print("  [warn] " + w)
    if errors:
        print(f"\n오류 {len(errors)}건:")
        for e in errors:
            print("  [error] " + e)
        return 1
    print("\n모든 검사 통과 ✔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
