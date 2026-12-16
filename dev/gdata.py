#!/usr/bin/env python3
"""GA4 · Google Search Console 읽기 전용 리포트 (주간 리포트 · 일일 점검용).

서비스 계정 키는 이 저장소에 두지 않는다. 비공개 저장소 collegeedang/dth-ops 의
keys/dth-reader.json 을 --key 로 넘기거나, 기본 경로(../dth-ops/keys/dth-reader.json,
저장소 루트의 형제 폴더)에 둔다. 모든 호출은 읽기 전용 scope 만 쓴다.

  python3 dev/gdata.py weekly            # 지난 7일 vs 직전 7일 (마크다운 출력)
  python3 dev/gdata.py weekly --days 28
  python3 dev/gdata.py daily             # 일일 점검: 사이트 응답 + GA4 수집 + 색인 상태
  python3 dev/gdata.py daily --json      # 기계가 읽을 JSON

필요 패키지: google-auth requests lxml
허용 도메인: oauth2.googleapis.com, analyticsdata.googleapis.com,
            searchconsole.googleapis.com, collegeedang.github.io
종료코드: daily 에서 이상이 있으면 1, 정상이면 0.
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.parse

import requests
from google.auth.transport.requests import Request
from google.oauth2 import service_account
from lxml import etree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_KEY = os.path.join(os.path.dirname(ROOT), "dth-ops", "keys", "dth-reader.json")
GA4_PROPERTY = "569502651"
SITE = "https://collegeedang.github.io/"
SITE_HOST = "collegeedang.github.io"
BLOG_HOST = "collegee.tistory.com"
GA_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
TIMEOUT = 30


class Client:
    def __init__(self, key_path):
        if not os.path.exists(key_path):
            sys.exit(f"키 파일이 없습니다: {key_path} (dth-ops 저장소를 저장소 루트 옆에 clone 하거나 --key 지정)")
        self.key_path = key_path
        self._tokens = {}

    def _token(self, scope):
        if scope not in self._tokens:
            c = service_account.Credentials.from_service_account_file(self.key_path, scopes=[scope])
            c.refresh(Request())
            self._tokens[scope] = c.token
        return self._tokens[scope]

    def ga(self, body):
        r = requests.post(
            f"https://analyticsdata.googleapis.com/v1beta/properties/{GA4_PROPERTY}:runReport",
            headers={"Authorization": "Bearer " + self._token(GA_SCOPE)}, json=body, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()

    def gsc(self, method, path, body=None):
        url = "https://searchconsole.googleapis.com/" + path
        h = {"Authorization": "Bearer " + self._token(GSC_SCOPE)}
        r = requests.request(method, url, headers=h, json=body, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()


def site_path():
    return urllib.parse.quote(SITE, safe="")


def ga_rows(resp):
    out = []
    for row in resp.get("rows", []):
        dims = [d["value"] for d in row.get("dimensionValues", [])]
        mets = [m["value"] for m in row.get("metricValues", [])]
        out.append((dims, mets))
    return out


def host_filter(host, extra=None):
    f = {"filter": {"fieldName": "hostName", "stringFilter": {"value": host}}}
    if extra:
        return {"andGroup": {"expressions": [f, extra]}}
    return f


def ga_range(start, end):
    return {"startDate": str(start), "endDate": str(end)}


def sitemap_urls():
    tree = etree.parse(os.path.join(ROOT, "sitemap.xml"))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    return [e.text.strip() for e in tree.findall(".//s:loc", ns)]


# ---------------------------------------------------------------- weekly

def weekly(cl, days):
    today = dt.date.today()
    ga_end = today - dt.timedelta(days=1)
    ga_start = ga_end - dt.timedelta(days=days - 1)
    ga_prev_end = ga_start - dt.timedelta(days=1)
    ga_prev_start = ga_prev_end - dt.timedelta(days=days - 1)
    # 서치콘솔은 2~3일 늦게 집계되므로 3일 전까지를 기준으로 한다.
    sc_end = today - dt.timedelta(days=3)
    sc_start = sc_end - dt.timedelta(days=days - 1)
    sc_prev_end = sc_start - dt.timedelta(days=1)
    sc_prev_start = sc_prev_end - dt.timedelta(days=days - 1)

    L = [f"# 데일리 툴 허브 데이터 ({days}일)", "",
         f"- GA4 기간: {ga_start} ~ {ga_end} (비교: {ga_prev_start} ~ {ga_prev_end})",
         f"- 서치콘솔 기간: {sc_start} ~ {sc_end} (비교: {sc_prev_start} ~ {sc_prev_end})", ""]

    # GA4 totals
    tot = cl.ga({"dateRanges": [ga_range(ga_start, ga_end), ga_range(ga_prev_start, ga_prev_end)],
                 "dimensionFilter": host_filter(SITE_HOST),
                 "metrics": [{"name": n} for n in ("activeUsers", "sessions", "screenPageViews", "engagementRate")]})
    vals = {r[0][0] if r[0] else "": r[1] for r in ga_rows(tot)}
    cur = vals.get("date_range_0", ["0"] * 4)
    prev = vals.get("date_range_1", ["0"] * 4)
    L += ["## GA4 요약 (사이트 collegeedang.github.io)", "", "| 지표 | 이번 기간 | 직전 기간 |", "| --- | --- | --- |"]
    for i, name in enumerate(("활성 사용자", "세션", "페이지뷰", "참여율")):
        c, p = cur[i], prev[i]
        if name == "참여율":
            c, p = f"{float(c) * 100:.0f}%", f"{float(p) * 100:.0f}%"
        L.append(f"| {name} | {c} | {p} |")
    L.append("")

    def table(title, dims, metrics, limit=15, order_metric=None, filt=None, headers=None, host=SITE_HOST):
        body = {"dateRanges": [ga_range(ga_start, ga_end)],
                "dimensions": [{"name": d} for d in dims],
                "metrics": [{"name": m} for m in metrics], "limit": limit,
                "orderBys": [{"metric": {"metricName": order_metric or metrics[0]}, "desc": True}]}
        body["dimensionFilter"] = host_filter(host, filt) if host else filt
        if not body["dimensionFilter"]:
            del body["dimensionFilter"]
        rows = ga_rows(cl.ga(body))
        hs = headers or (dims + metrics)
        L.extend([f"## {title}", "", "| " + " | ".join(hs) + " |", "|" + " --- |" * len(hs)])
        for d, m in rows:
            L.append("| " + " | ".join(d + m) + " |")
        if not rows:
            L.append("| (데이터 없음) |" + " |" * (len(hs) - 1))
        L.append("")

    table("페이지별 조회", ["pagePath"], ["screenPageViews", "activeUsers"], headers=["페이지", "조회수", "사용자"])
    table("이벤트", ["eventName"], ["eventCount"], headers=["이벤트", "횟수"])
    ev = lambda name: {"filter": {"fieldName": "eventName", "stringFilter": {"value": name}}}
    table("tool_use (도구별)", ["customEvent:tool_name"], ["eventCount"], filt=ev("tool_use"), headers=["도구", "횟수"])
    table("tool_chain_click (이동 조합)", ["customEvent:from_tool", "customEvent:to_tool"], ["eventCount"],
          filt=ev("tool_chain_click"), headers=["출발", "도착", "횟수"])
    table("card_download", ["customEvent:tool_name"], ["eventCount"], filt=ev("card_download"), headers=["도구", "횟수"])
    table("race_pin", ["customEvent:race_id"], ["eventCount"], filt=ev("race_pin"), headers=["대회", "횟수"])
    table("유입 경로", ["sessionDefaultChannelGroup", "sessionSource"], ["sessions"], headers=["채널", "소스", "세션"])
    table("사이트 유입 중 티스토리에서 온 세션", ["sessionSource", "landingPage"], ["sessions"],
          filt={"filter": {"fieldName": "sessionSource", "stringFilter": {"matchType": "CONTAINS", "value": "tistory"}}},
          headers=["소스", "도착 페이지", "세션"])

    # 티스토리 블로그 (같은 GA4 속성, 2026-12-16 플러그인 연결)
    btot = ga_rows(cl.ga({"dateRanges": [ga_range(ga_start, ga_end), ga_range(ga_prev_start, ga_prev_end)],
                          "dimensionFilter": host_filter(BLOG_HOST),
                          "metrics": [{"name": n} for n in ("activeUsers", "sessions", "screenPageViews")]}))
    bv = {r[0][0] if r[0] else "": r[1] for r in btot}
    bc, bp = bv.get("date_range_0", ["0"] * 3), bv.get("date_range_1", ["0"] * 3)
    L += ["## 티스토리 요약 (collegee.tistory.com, GA4 연결 2026-12-16부터)", "",
          "| 지표 | 이번 기간 | 직전 기간 |", "| --- | --- | --- |"]
    for i, name in enumerate(("활성 사용자", "세션", "페이지뷰")):
        L.append(f"| {name} | {bc[i]} | {bp[i]} |")
    L.append("")
    table("티스토리 글별 조회", ["pagePath", "pageTitle"], ["screenPageViews", "activeUsers"],
          headers=["경로", "제목", "조회수", "사용자"], host=BLOG_HOST)
    table("티스토리 유입 경로", ["sessionDefaultChannelGroup", "sessionSource"], ["sessions"],
          headers=["채널", "소스", "세션"], host=BLOG_HOST)
    table("티스토리 → 외부 링크 클릭 (사이트로 넘어간 클릭 포함)", ["linkUrl"], ["eventCount"],
          filt={"filter": {"fieldName": "eventName", "stringFilter": {"value": "click"}}},
          headers=["링크", "클릭"], host=BLOG_HOST)

    # Search Console
    sp = site_path()
    q = lambda s, e, dims, n=10: cl.gsc("POST", f"webmasters/v3/sites/{sp}/searchAnalytics/query",
                                        {"startDate": str(s), "endDate": str(e), "dimensions": dims, "rowLimit": n})
    t_cur = q(sc_start, sc_end, []).get("rows", [{}])
    t_prev = q(sc_prev_start, sc_prev_end, []).get("rows", [{}])
    g = lambda rows, k: rows[0].get(k, 0) if rows else 0
    L += ["## 서치콘솔 요약", "", "| 지표 | 이번 기간 | 직전 기간 |", "| --- | --- | --- |"]
    for k, name in (("clicks", "클릭"), ("impressions", "노출")):
        L.append(f"| {name} | {g(t_cur, k)} | {g(t_prev, k)} |")
    L.append(f"| CTR | {g(t_cur, 'ctr') * 100:.1f}% | {g(t_prev, 'ctr') * 100:.1f}% |")
    L.append(f"| 평균 순위 | {g(t_cur, 'position'):.1f} | {g(t_prev, 'position'):.1f} |")
    L.append("")
    for dim, title, label in (("query", "검색어", "검색어"), ("page", "페이지", "페이지")):
        rows = q(sc_start, sc_end, [dim], 15).get("rows", [])
        L += [f"## 서치콘솔 {title} 상위", "", f"| {label} | 클릭 | 노출 | 순위 |", "| --- | --- | --- | --- |"]
        for r in rows:
            key = r["keys"][0].replace(SITE, "/")
            L.append(f"| {key} | {r['clicks']} | {r['impressions']} | {r['position']:.1f} |")
        if not rows:
            L.append("| (데이터 없음) | | | |")
        L.append("")

    L += sitemap_and_index_lines(cl)
    return "\n".join(L)


def sitemap_and_index_lines(cl, inspect=True):
    sp = site_path()
    L = ["## 사이트맵", "", "| 경로 | 마지막 제출 | 마지막 다운로드 | 오류 | 경고 | 제출 URL |", "| --- | --- | --- | --- | --- | --- |"]
    for s in cl.gsc("GET", f"webmasters/v3/sites/{sp}/sitemaps").get("sitemap", []):
        sub = sum(int(c.get("submitted", 0)) for c in s.get("contents", []))
        L.append(f"| {s['path']} | {s.get('lastSubmitted', '-')[:10]} | {s.get('lastDownloaded', '-')[:10]} | "
                 f"{s.get('errors', 0)} | {s.get('warnings', 0)} | {sub} |")
    L.append("")
    if inspect:
        L += ["## 색인 상태 (URL 검사, sitemap URL 전체)", "", "| URL | 판정 | 상태 | 마지막 크롤링 |", "| --- | --- | --- | --- |"]
        for st in inspect_all(cl):
            L.append(f"| {st['url'].replace(SITE, '/')} | {st['verdict']} | {st['coverage']} | {st['crawled']} |")
        L.append("")
    return L


def inspect_all(cl):
    out = []
    for url in sitemap_urls():
        try:
            r = cl.gsc("POST", "v1/urlInspection/index:inspect", {"inspectionUrl": url, "siteUrl": SITE, "languageCode": "ko"})
            ix = r.get("inspectionResult", {}).get("indexStatusResult", {})
            out.append({"url": url, "verdict": ix.get("verdict", "?"), "coverage": ix.get("coverageState", "?"),
                        "crawled": (ix.get("lastCrawlTime") or "-")[:10]})
        except requests.HTTPError as e:
            out.append({"url": url, "verdict": "ERROR", "coverage": str(e)[:60], "crawled": "-"})
    return out


# ---------------------------------------------------------------- daily

def daily(cl):
    problems, notes = [], []
    # 1) 사이트 응답
    urls = sitemap_urls()
    bad = []
    for u in urls:
        try:
            code = requests.get(u, timeout=TIMEOUT).status_code
        except requests.RequestException as e:
            code = f"ERR {type(e).__name__}"
        if code != 200:
            bad.append(f"{u} → {code}")
    if bad:
        problems.append("사이트 응답 이상: " + "; ".join(bad))
    r404 = requests.get(SITE + "__healthcheck-404/", timeout=TIMEOUT)
    if r404.status_code != 404 or "404" not in r404.text:
        problems.append(f"404 페이지 이상: HTTP {r404.status_code}")
    ads = requests.get(SITE + "ads.txt", timeout=TIMEOUT)
    if ads.status_code != 200 or "pub-1105494992511341" not in ads.text:
        problems.append(f"ads.txt 이상: HTTP {ads.status_code}")
    notes.append(f"사이트 응답: sitemap {len(urls)}개 중 200 아닌 것 {len(bad)}개, 404 페이지 {r404.status_code}, ads.txt {ads.status_code}")

    # 2) GA4 수집 (최근 3일 일별 이벤트 수, 실시간 30분)
    today = dt.date.today()
    rows = ga_rows(cl.ga({"dateRanges": [ga_range(today - dt.timedelta(days=3), today)],
                          "dimensions": [{"name": "date"}], "metrics": [{"name": "eventCount"}],
                          "orderBys": [{"dimension": {"dimensionName": "date"}}]}))
    by_day = {d[0]: int(m[0]) for d, m in rows}
    seq = [by_day.get((today - dt.timedelta(days=i)).strftime("%Y%m%d"), 0) for i in (3, 2, 1, 0)]
    notes.append("GA4 일별 이벤트(3일 전→오늘): " + " / ".join(map(str, seq)))
    if seq[1] == 0 and seq[2] == 0 and seq[3] == 0:
        problems.append("GA4 수집 중단 의심: 최근 2일 + 오늘 이벤트 0건")

    # 3) 서치콘솔: 사이트맵 오류, 색인 상태
    sp = site_path()
    for s in cl.gsc("GET", f"webmasters/v3/sites/{sp}/sitemaps").get("sitemap", []):
        if int(s.get("errors", 0)) > 0:
            problems.append(f"사이트맵 오류 {s['errors']}건: {s['path']}")
        notes.append(f"사이트맵 {s['path']}: 마지막 다운로드 {s.get('lastDownloaded', '-')[:10]}, 오류 {s.get('errors', 0)}")
    states = inspect_all(cl)
    not_pass = [s for s in states if s["verdict"] != "PASS"]
    notes.append(f"색인: {len(states)}개 중 PASS {len(states) - len(not_pass)}개")
    errors = [s for s in not_pass if s["verdict"] in ("FAIL", "ERROR")]
    if errors:
        problems.append("색인 오류: " + "; ".join(f"{s['url'].replace(SITE, '/')} {s['coverage']}" for s in errors))
    return {"ok": not problems, "problems": problems, "notes": notes,
            "not_indexed": [{"url": s["url"].replace(SITE, "/"), "verdict": s["verdict"], "coverage": s["coverage"]} for s in not_pass]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["weekly", "daily"])
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--key", default=os.environ.get("DTH_KEY", DEFAULT_KEY))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cl = Client(a.key)
    if a.mode == "weekly":
        print(weekly(cl, a.days))
        return 0
    res = daily(cl)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print("이상 없음" if res["ok"] else "이상 있음")
        for p in res["problems"]:
            print("- " + p)
        for n in res["notes"]:
            print("  · " + n)
        if res["not_indexed"]:
            print("  · 색인 안 됨/판정 대기: " + ", ".join(f"{x['url']}({x['coverage']})" for x in res["not_indexed"]))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
