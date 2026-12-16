#!/usr/bin/env python3
"""데일리 툴 허브 IndexNow 즉시 색인 제출(ping).

루트의 IndexNow 키 파일(`{32자리 hex}.txt`)을 읽어,
저장소 루트의 `sitemap.xml` 의 URL 전체(또는 인자로 준 URL)를
`https://api.indexnow.org/indexnow` 로 JSON POST 한다.

사용:
    python3 dev/ping_indexnow.py                 # 사이트맵 21개 URL 전체
    python3 dev/ping_indexnow.py URL [URL ...]   # 지정한 URL만
    python3 dev/ping_indexnow.py --dry-run       # 전송 없이 페이로드만 확인
    (cd dev && python3 ping_indexnow.py 처럼 dev/ 안에서 실행해도 동일)

응답 200(제출 접수) / 202(키 검증 대기)이면 성공으로 본다.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from xml.etree import ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, os.pardir))  # 저장소 루트 (= dev/ 의 상위)
HOST = "collegeedang.github.io"
ORIGIN = "https://" + HOST
SITEMAP = os.path.join(ROOT, "sitemap.xml")
ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_RE = re.compile(r"^([0-9a-f]{32})\.txt$")


def find_key():
    for fn in sorted(os.listdir(ROOT)):
        m = KEY_RE.match(fn)
        if not m:
            continue
        with open(os.path.join(ROOT, fn), encoding="utf-8") as f:
            content = f.read().strip()
        if content != m.group(1):
            raise SystemExit(f"{fn}: 내용이 파일명 키와 다릅니다")
        return content
    raise SystemExit("IndexNow 키 파일이 없습니다: {key}.txt")


def sitemap_urls():
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    tree = ElementTree.parse(SITEMAP)
    return [e.text.strip() for e in tree.getroot().findall(".//sm:loc", ns) if e.text]


def post(payload, endpoint=ENDPOINT):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    dry = "--dry-run" in argv

    key = find_key()
    urls = args or sitemap_urls()
    payload = {
        "host": HOST,
        "key": key,
        "keyLocation": f"{ORIGIN}/{key}.txt",
        "urlList": urls,
    }

    print(f"key: {key}")
    print(f"keyLocation: {payload['keyLocation']}")
    print(f"URL {len(urls)}개")
    if dry:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    status, body = post(payload)
    print(f"POST {ENDPOINT} -> HTTP {status}")
    if body.strip():
        print(body.strip()[:500])
    return 0 if status in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
