#!/usr/bin/env python3
"""데일리 툴 허브 전 페이지의 공용 자산 캐시 버전(?v=)을 한 값으로 올린다(멱등).

2026-12-15 트레드밀 경사 1% 이중 보정 수정 배포에서 calc.js 를 고쳤으므로
24개 HTML 의 ?v= 를 20261214d → 20261215a 로 올린다.
(2026-12-14 커밋 5425cb7 도 같은 방식으로 22개 페이지의 모든 ?v= 를 한 번에 올렸다.)

- 대상: 저장소 루트의 HTML 24개 (Search Console 소유권 확인용 google*.html 제외)
- style.css / site.js / calc.js 의 ?v= 를 모두 같은 값으로 맞춘다(페이지마다 값이 갈리지 않게).
- 사후 조건: 24개 페이지 모두 ?v= 토큰이 전부 --to 값 하나뿐 → 두 번 실행해도 24/24 로 같다.

사용: python3 dev/bump_asset_version.py --to 20261215a [--check]
  --check : 파일을 고치지 않고, --to 값이 아닌 ?v= 가 남은 페이지만 보고(0/1)
실행 후 '적용된 파일 수 / 대상 파일 수'를 출력하고 24/24 가 아니면 exit 1.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, os.pardir))  # 저장소 루트 (= dev/ 의 상위)

EXPECTED_FILES = 24
VERIFICATION_RE = re.compile(r"^google[0-9a-zA-Z]+\.html$")
VERSION_RE = re.compile(r"\?v=(?P<v>[0-9A-Za-z]+)")


def html_files():
    out = []
    for dirpath, _, files in os.walk(ROOT):
        for fn in sorted(files):
            if not fn.endswith(".html"):
                continue
            if dirpath == ROOT and VERIFICATION_RE.match(fn):
                continue
            out.append(os.path.join(dirpath, fn))
    return sorted(out)


def ok_postcondition(text, target):
    versions = VERSION_RE.findall(text)
    return bool(versions) and all(v == target for v in versions)


def patch(text, target):
    new = VERSION_RE.sub(lambda m: "?v=" + target, text)
    return None if new == text else new


def main():
    args = sys.argv[1:]
    if "--to" not in args:
        print("사용: python3 dev/bump_asset_version.py --to 20261215a [--check]")
        return 2
    target = args[args.index("--to") + 1]
    check_only = "--check" in args

    files = html_files()
    changed, pending = [], []

    for path in files:
        rel = os.path.relpath(path, ROOT)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        new = patch(text, target)
        if check_only:
            if not ok_postcondition(text, target):
                pending.append(rel)
            continue
        if new is None:
            # ?v= 토큰이 없어 손델 것이 없는 페이지(사후 조건도 만족 못 함)
            if not ok_postcondition(text, target):
                pending.append(rel)
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
        changed.append(rel)

    if check_only:
        if pending:
            print(f"?v={target} 가 아닌 페이지 {len(pending)}개:")
            for r in pending:
                print("  " + r)
            return 1
        print(f"모든 HTML({len(files)}개) ?v={target} ✔")
        return 0

    print(f"?v={target} 적용: {len(files) - len(pending)}/{len(files)}  (이번에 바뀐 파일 {len(changed)}개)")
    for r in changed:
        print("  " + r)
    if len(files) != EXPECTED_FILES:
        print(f"대상 파일 수가 {EXPECTED_FILES}개가 아닙니다: {len(files)}개")
        return 1
    if pending:
        print("?v=%s 가 아닌 페이지가 남았습니다: %d개" % (target, len(pending)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
