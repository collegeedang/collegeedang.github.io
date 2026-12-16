#!/usr/bin/env python3
"""FAQ 본문(<details>) ↔ FAQPage JSON-LD(mainEntity) 동기화 스크립트.

본문 `<div class="faq">` 안의 `<details>` FAQ 를 원본으로 삼아, 페이지의
FAQPage JSON-LD `mainEntity` 를 질문·답변·개수·순서까지 본문과 똑같이
다시 만든다. 본문 HTML 은 고치지 않고 JSON-LD 스크립트 블록만 바꾼다.

  - 질문(name): `<summary>` 텍스트 그대로 (끝의 +/- 기호와 앞뒤 공백 정리)
  - 답변(acceptedAnswer.text): `<div class="faq-body">` 에서 HTML 태그만 뺀
    평문 그대로 (줄이거나 바꾸지 않음, 공백/줄바꿈은 한 칸으로 정규화)
  - 개수·순서: 본문과 동일. 본문에 없는 질문은 JSON-LD 에서 제거된다.
  - 직렬화: json.dumps(ensure_ascii=False, indent=2) — 기존 들여쓰기와 동일

사용:
  python3 dev/sync_faq_jsonld.py            # FAQPage JSON-LD 갱신
  python3 dev/sync_faq_jsonld.py --check    # 변경 필요 여부만 확인 (있으면 종료코드 1)
  (cd dev && python3 sync_faq_jsonld.py 처럼 dev/ 안에서 실행해도 동일)

멱등성: 본문이 그대로면 두 번째 실행에서 바뀌는 파일이 없다.
"""
import argparse
import json
import os
import re
import sys

from lxml import html

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))  # 저장소 루트 (= dev/ 의 상위)
VERIFICATION_RE = re.compile(r"^google[0-9a-zA-Z]+\.html$")

# <script type="application/ld+json"> ... </script> 블록 (내용 캡처)
LD_SCRIPT_RE = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.S
)
FAQ_XPATH = "//div[contains(concat(' ',normalize-space(@class),' '),' faq ')]//details"
FAQ_BODY_XPATH = "./div[contains(concat(' ',normalize-space(@class),' '),' faq-body ')]"
FAQ_MARKERS = ("+", "\u2212")  # + , − (U+2212)


def norm_space(text):
    """공백류(NBSP·줄바꿈·탭)를 한 칸으로 정규화하고 앞뒤를 자른다."""
    return re.sub(r"[ \t\r\n\u00a0]+", " ", text).strip()


def plain_text(el):
    """엘리먼트 안의 텍스트만 이어 붙여 평문으로 만든다 (태그 제거)."""
    return norm_space("".join(el.itertext()))


def clean_question(text):
    """<summary> 텍스트에서 끝의 +/- 기호와 앞뒤 공백을 정리한다."""
    q = norm_space(text)
    changed = True
    while changed:
        changed = False
        q = q.rstrip()
        for marker in FAQ_MARKERS:
            if q.endswith(marker):
                q = q[: -len(marker)]
                changed = True
    return q


def body_faq(doc):
    """본문 FAQ 를 (질문, 답변 평문) 목록으로, 문서 순서대로 돌려준다."""
    items = []
    for details in doc.xpath(FAQ_XPATH):
        summaries = details.xpath("./summary")
        question = clean_question(summaries[0].text_content()) if summaries else ""
        bodies = details.xpath(FAQ_BODY_XPATH)
        answer = plain_text(bodies[0]) if bodies else ""
        items.append((question, answer))
    return items


def build_main_entity(items):
    return [
        {
            "@type": "Question",
            "name": question,
            "acceptedAnswer": {"@type": "Answer", "text": answer},
        }
        for question, answer in items
    ]


def sync_page(path):
    """한 페이지를 동기화한다. (변경 여부, 본문 개수, 이전 JSON-LD 개수, 새 텍스트) 반환."""
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()

    doc = html.fromstring(text)
    items = body_faq(doc)

    new_text = text
    old_count = None
    changed = False

    for match in list(LD_SCRIPT_RE.finditer(text)):
        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue  # 파싱 오류는 check_running_hub.py 가 잡는다
        if not isinstance(data, dict) or data.get("@type") != "FAQPage":
            continue

        old_entity = data.get("mainEntity") or []
        old_count = len(old_entity)
        data["mainEntity"] = build_main_entity(items)
        if old_entity == data["mainEntity"]:
            continue  # 내용이 이미 같으면 포맷만 바꾸지 않는다
        block = (
            '<script type="application/ld+json">\n'
            + json.dumps(data, ensure_ascii=False, indent=2)
            + "\n</script>"
        )
        if block != match.group(0):
            changed = True
            new_text = new_text.replace(match.group(0), block, 1)

    return changed, len(items), old_count, new_text


def html_files():
    paths = []
    for dirpath, _, files in os.walk(ROOT):
        for fn in sorted(files):
            if not fn.endswith(".html"):
                continue
            path = os.path.join(dirpath, fn)
            if VERIFICATION_RE.match(fn) and os.path.dirname(path) == ROOT:
                continue
            paths.append(path)
    return sorted(paths)


def rel(path):
    return os.path.relpath(path, ROOT)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="파일을 쓰지 않고, JSON-LD 가 본문과 다른 페이지만 보고한다(다르면 종료코드 1).",
    )
    args = parser.parse_args(argv)

    if not os.path.isdir(ROOT):
        print(f"사이트 폴더를 찾을 수 없습니다: {ROOT}")
        return 2

    checked = 0
    changed_pages = []
    for path in html_files():
        with open(path, encoding="utf-8") as f:
            if '"FAQPage"' not in f.read():
                continue
        checked += 1
        changed, body_count, old_count, new_text = sync_page(path)
        if old_count is None:
            print(f"  [skip] {rel(path)}: FAQPage JSON-LD 없음")
            continue
        if changed:
            changed_pages.append(rel(path))
            print(
                f"  [{'diff' if args.check else 'fix '}] {rel(path)}: "
                f"본문 {body_count}개 / JSON-LD {old_count}개 → {body_count}개"
            )
            if not args.check:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new_text)
        else:
            print(f"  [ ok ] {rel(path)}: 본문 {body_count}개 = JSON-LD {body_count}개")

    print(f"\nFAQPage 페이지 {checked}개 검사, 변경 {'필요' if args.check else '적용'} {len(changed_pages)}개")
    if args.check:
        if changed_pages:
            print("본문과 JSON-LD 가 다른 페이지: " + ", ".join(changed_pages))
            return 1
        print("모든 페이지의 FAQ 본문과 JSON-LD 가 일치합니다 ✔")
    return 0


if __name__ == "__main__":
    sys.exit(main())
