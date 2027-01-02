#!/usr/bin/env python3
"""데일리 툴 허브(running-hub) 페이지 스크립트 스모크 테스트.

브라우저 없이 각 페이지의 인라인 스크립트를 V8(py-mini-racer)에서 실행한다.
HTML에서 id/data-* 요소를 뽑아 최소 DOM 스텁을 만들고, 스크립트가 예외 없이
실행되는지 + 계산 결과가 화면 요소에 제대로 반영되는지 확인한다.

사용: python3 dev/test_running_hub_dom.py   (저장소 루트에서 실행)
      cd dev && python3 test_running_hub_dom.py  (dev/ 안에서 실행해도 동일)
"""
import json
import os
import sys
from datetime import date, timedelta

from lxml import html as LH
from py_mini_racer import py_mini_racer as mr

BASE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))  # 저장소 루트
SITE = BASE

FAIL = []
PASS = 0


def ok(label, cond, detail=""):
    global PASS
    if cond:
        PASS += 1
    else:
        FAIL.append(f"{label} {detail}".strip())


def ok_eq(label, got, want):
    """값 비교용 (ok() 는 참/거짓만 받는다)."""
    ok(label, got == want, f"(got={got!r} want={want!r})")


WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]


def dday_label(date_str):
    """오늘 기준 D-Day 표기 (테스트를 날짜에 독립적으로 만든다)."""
    days = (date.fromisoformat(date_str) - date.today()).days
    if days > 0:
        return "D-%d" % days
    if days == 0:
        return "D-DAY"
    return "D+%d" % -days


def date_ko(date_str):
    d = date.fromisoformat(date_str)
    return "%d/%d (%s)" % (d.month, d.day, WEEKDAYS_KO[d.weekday()])


def taper_start_ko(date_str):
    """대회 3주 테이퍼링 시작일 = 대회 20일 전."""
    d = date.fromisoformat(date_str) - timedelta(days=20)
    return date_ko(d.isoformat())


STUB_JS = r"""
var __store = {};
var __reg = [];
var __listeners = {};
function El(spec) {
  this.id = spec.id || null;
  this.tagName = (spec.tag || 'div').toUpperCase();
  this.className = spec.cls || '';
  this.dataset = spec.data || {};
  this.attributes = spec.attrs || {};
  this.style = {};
  this._first = { nodeValue: spec.text || '' };
  this._html = '';
  this._tail = '';
  this.value = spec.value === undefined || spec.value === null ? '' : spec.value;
  this.checked = false;
  this.textContent = spec.text || '';
  var self = this;
  this.classList = {
    add: function (c) { if (self.className.indexOf(c) < 0) self.className += ' ' + c; },
    remove: function (c) { self.className = self.className.split(/\s+/).filter(function (x) { return x && x !== c; }).join(' '); },
    toggle: function (c, force) {
      var has = self.className.split(/\s+/).indexOf(c) >= 0;
      var want = force === undefined ? !has : !!force;
      if (want && !has) self.classList.add(c);
      if (!want && has) self.classList.remove(c);
      return want;
    },
    contains: function (c) { return self.className.split(/\s+/).indexOf(c) >= 0; }
  };
}
Object.defineProperty(El.prototype, 'textContent', {
  get: function () { return this._first ? String(this._first.nodeValue) : ''; },
  set: function (v) { this._first = { nodeValue: String(v) }; this._html = ''; }
});
Object.defineProperty(El.prototype, 'innerHTML', {
  get: function () { return this._html; },
  set: function (v) { this._html = String(v); this._first = { nodeValue: '' }; }
});
Object.defineProperty(El.prototype, 'firstChild', {
  get: function () { return this._first; }
});
El.prototype.addEventListener = function (type, fn) {
  var key = (this.id || this._key || 'anon') + ':' + type;
  (__listeners[key] = __listeners[key] || []).push(fn);
};
El.prototype.__fire = function (type) {
  var key = (this.id || this._key || 'anon') + ':' + type;
  (__listeners[key] || []).forEach(function (fn) { fn({ target: this }); });
};
El.prototype.setAttribute = function (k, v) { this.attributes[k] = String(v); };
El.prototype.getAttribute = function (k) { return this.attributes[k] === undefined ? null : this.attributes[k]; };
El.prototype.removeAttribute = function (k) { delete this.attributes[k]; };
El.prototype.appendChild = function (child) { this._html += '<' + child.tagName + '>'; return child; };
El.prototype.insertAdjacentHTML = function (pos, html) { this._html += String(html); this._tail += String(html); };
El.prototype.querySelectorAll = function (sel) {
  return __query(sel, this);
};
El.prototype.querySelector = function (sel) {
  var r = __query(sel, this);
  return r.length ? r[0] : null;
};
El.prototype.focus = function () {};
El.prototype.blur = function () {};
El.prototype.select = function () {};
El.prototype.remove = function () {};
El.prototype.removeChild = function (c) { return c; };
El.prototype.closest = function () { return null; };

function __query(sel, root) {
  var m = sel.match(/^\[data-([a-z-]+)\]$/);
  if (m) return __reg.filter(function (el) { return el.dataset[m[1]] !== undefined; });
  return [];
}

var __docEl = new El({ tag: 'document' });
var document = {
  documentElement: __docEl,
  body: new El({ tag: 'body' }),
  readyState: 'complete',
  getElementById: function (id) { return __store[id] || null; },
  querySelectorAll: function (sel) { return __query(sel, null); },
  querySelector: function (sel) { var r = __query(sel, null); return r.length ? r[0] : null; },
  createElement: function (tag) { return new El({ tag: tag }); },
  addEventListener: function (type, fn) { if (fn) fn(); },
  execCommand: function () { return true; },
  createTextNode: function (t) { return { nodeValue: t }; }
};
var navigator = { clipboard: null };
var localStorage = {
  _d: {},
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(this._d, k) ? this._d[k] : null; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
// GTM/gtag 스니펫(<head>)이 브라우저처럼 동작하도록 dataLayer 를 준비한다.
var dataLayer = [];
var window = {
  dataLayer: dataLayer,
  matchMedia: function () { return { matches: false, addEventListener: function () {}, addListener: function () {} }; },
  confirm: function () { return true; },
  print: function () { window.__printed = true; },
  addEventListener: function () {},
  location: { search: '', pathname: '/', href: '' }
};
var setTimeout = function () { return 0; };
var clearTimeout = function () {};
function alert() {}
"""


SITE_JS_STUB = r"""
// assets/site.js 만 따로 돌리기 위한 최소 스텁(문서 리스너를 모았다가 직접 발화)
var __calls = [];
var __docListeners = {};
var dataLayer = [];
var window = {
  location: { pathname: '/' },
  dataLayer: dataLayer,
  matchMedia: function () {
    return { matches: false, addEventListener: function () {}, addListener: function () {} };
  }
};
var document = {
  readyState: 'complete',
  documentElement: { getAttribute: function () { return null; }, setAttribute: function () {} },
  querySelector: function () { return null; },
  addEventListener: function (type, fn) {
    (__docListeners[type] = __docListeners[type] || []).push(fn);
  }
};
var localStorage = {
  _d: {},
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(this._d, k) ? this._d[k] : null; },
  setItem: function (k, v) { this._d[k] = String(v); },
  removeItem: function (k) { delete this._d[k]; }
};
function __fire(type, ev) {
  (__docListeners[type] || []).forEach(function (fn) { fn(ev); });
}
function __installGtag(throws) {
  window.gtag = function (cmd, name, params) {
    if (throws) throw new Error('gtag blocked');
    __calls.push({ cmd: cmd, name: name, params: params === undefined ? null : params });
  };
}
function __link(href) {
  return { getAttribute: function (k) { return k === 'href' ? href : null; } };
}
"""


def collect(path):
    doc = LH.parse(path)
    ids, regs = {}, []
    for i, el in enumerate(doc.iter()):
        if not isinstance(el.tag, str):
            continue
        attrs = {k: v for k, v in el.attrib.items()}
        data = {k[5:]: v for k, v in attrs.items() if k.startswith("data-")}
        spec = {
            "tag": el.tag,
            "cls": attrs.get("class", ""),
            "id": attrs.get("id"),
            "text": (el.text or "").strip(),
            "data": data,
            "attrs": attrs,
            "value": attrs.get("value"),
        }
        key = "el%d" % i
        regs.append(dict(spec, key=key))
        if spec["id"]:
            ids[spec["id"]] = spec
    return ids, regs


def inline_scripts(path):
    doc = LH.parse(path)
    out = []
    for s in doc.xpath("//script[not(@src)]"):
        stype = (s.get("type") or "text/javascript").lower()
        if stype == "application/ld+json":
            continue
        if s.text and s.text.strip():
            out.append(s.text)
    return "\n".join(out)


def run_page(
    name,
    path,
    asserts,
    clicks=(),
    inputs=(),
    typing=(),
    query=None,
    selects=(),
    store=None,
    returns=False,
    clicks_after=(),
    track=False,
    track_js=False,
    block_gtag=False,
):
    ids, regs = collect(path)
    ctx = mr.MiniRacer()
    try:
        ctx.eval(STUB_JS)
        if track:
            # GTM 대신 호출만 모으는 도우미. 실제 site.js 의 hubTrack 과 같은 계약(이름, 매개변수)을 본다.
            ctx.eval(
                """
                window.__events = [];
                window.hubTrack = function (name, params) {
                  window.__events.push({ name: name, params: params || {} });
                };
                """
            )
        if track_js:
            # 실제 assets/site.js 의 hubTrack 을 싣는다(통계가 계산을 막지 않는지 확인용).
            with open(os.path.join(SITE, "assets", "site.js"), encoding="utf-8") as f:
                ctx.eval(f.read())
            ctx.eval("delete window.gtag;")
            if block_gtag:
                ctx.eval("window.gtag = function () { throw new Error('gtag blocked'); };")
        if store:
            # 이전 페이지(또는 새로고침 전)의 localStorage 를 그대로 물려준다.
            ctx.eval("localStorage._d = %s;" % json.dumps(store))
        ctx.eval(
            """
            (function(){
              var IDS = %s;
              var REGS = %s;
              function mk(spec){
                var el = new El(spec);
                el._key = spec.key || null;
                // 실제 DOM처럼 dataset 의 하이픈 키를 camelCase 로도 노출
                Object.keys(spec.data || {}).forEach(function(k){
                  var camel = k.replace(/-([a-z])/g, function(m, c){ return c.toUpperCase(); });
                  if (camel !== k) el.dataset[camel] = spec.data[k];
                });
                if (spec.id) __store[spec.id] = el;
                return el;
              }
              Object.keys(IDS).forEach(function(id){ mk(IDS[id]); });
              REGS.forEach(function(r){ if (!r.id) __reg.push(mk(r)); });
              __reg = __reg.filter(function(e){ return e; });
            })();
            """
            % (json.dumps(ids), json.dumps(regs))
        )
        with open(path, encoding="utf-8") as f:
            page_html = f.read()
        if "assets/calc.js" in page_html:
            with open(os.path.join(SITE, "assets", "calc.js"), encoding="utf-8") as f:
                ctx.eval(f.read())
        if query:
            # 주소창 쿼리 파라미터를 넘겨 도구 간 연결을 재현한다.
            ctx.eval("window.location.search = %s;" % json.dumps("?" + query))
        code = inline_scripts(path)
        ctx.eval(code)
    except Exception as e:  # noqa: BLE001
        FAIL.append(f"{name}: 스크립트 실행 예외 - {e}")
        return

    def fire_click(el):
        try:
            if isinstance(el, tuple):
                ctx.eval(
                    "__reg.filter(function(e){return e.dataset['%s']==='%s';})[0].__fire('click');"
                    % (el[0], el[1])
                )
            else:
                ctx.eval("document.getElementById('%s').__fire('click');" % el)
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"{name}: 클릭({el}) 예외 - {e}")

    for el in clicks:
        fire_click(el)

    for el_id, value in selects:
        try:
            ctx.eval(
                "var __s = document.getElementById('%s'); __s.value = '%s'; __s.__fire('change');"
                % (el_id, value)
            )
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"{name}: 선택({el_id}={value}) 예외 - {e}")

    for el_id, value in inputs:
        try:
            ctx.eval(
                "var __e = document.getElementById('%s'); __e.value = '%s'; __e.__fire('input');"
                % (el_id, value)
            )
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"{name}: 입력({el_id}={value}) 예외 - {e}")

    for el_id, chars in typing:
        try:
            ctx.eval("var __t = document.getElementById('%s'); __t.value = '';" % el_id)
            for ch in chars:
                ctx.eval("__t.value += '%s'; __t.__fire('input');" % ch)
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"{name}: 타이핑({el_id}={''.join(chars)}) 예외 - {e}")

    for el in clicks_after:
        fire_click(el)

    for label, expr, want in asserts:
        try:
            got = ctx.eval(expr)
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"{name}: {label} 평가 실패 - {e}")
            continue
        if isinstance(want, str):
            ok(f"{name}: {label}", isinstance(got, str) and want in got,
               f"(got={got!r} want contains {want!r})")
        else:
            ok(f"{name}: {label}", got == want, f"(got={got!r} want={want!r})")

    if not returns:
        return None
    try:
        return json.loads(ctx.eval("JSON.stringify(localStorage._d)"))
    except Exception as e:  # noqa: BLE001
        FAIL.append(f"{name}: localStorage 읽기 실패 - {e}")
        return {}


def main():
    # --- 홈: 빠른 페이스 계산기 기본값(10K 50:00) + 도구 카드 10장 ---
    run_page(
        "home",
        os.path.join(SITE, "index.html"),
        [
            ("기본 페이스", "document.getElementById('qp-pace').textContent", "5:00"),
            ("5km 구간", "document.getElementById('qp-five').textContent", "25:00"),
            ("속도", "document.getElementById('qp-speed').textContent", "12.0"),
            ("상세 링크", "document.getElementById('qp-link').getAttribute('href')", "pace/?dist=10k&time=3000"),
            ("보이는 카드 11장", "document.querySelectorAll('[data-cats]').filter(function(c){return !c.classList.contains('is-hidden');}).length", 11),
            ("한 탭 선택", "document.querySelectorAll('[data-filter]')[0].getAttribute('aria-pressed')", "true"),
            # --- 한눈에 시뮬레이션: 10K 50:00 → VDOT 40 ---
            ("시뮬 VDOT", "document.getElementById('sim-vdot').textContent", "VDOT 40"),
            ("시뮬 레벨", "document.getElementById('sim-tier').textContent", "중급 러너"),
            ("시뮬 레벨 안내", "document.getElementById('sim-badge').getAttribute('title')", "서브4"),
            ("시뮬 5K 예상", "document.getElementById('sim-races').innerHTML", "24:06"),
            ("시뮬 하프 예상", "document.getElementById('sim-races').innerHTML", "1:50:52"),
            ("시뮬 풀 예상", "document.getElementById('sim-races').innerHTML", "3:49:34"),
            ("시뮬 입력 표시", "document.getElementById('sim-races').innerHTML", "10K 입력"),
            ("시뮬 입력 칩은 상세로", "document.getElementById('sim-races').innerHTML", 'href="pace/?dist=10k&time=3000"'),
            ("시뮬 5K 칩은 스플릿으로", "document.getElementById('sim-races').innerHTML", 'href="split/?dist=5k&time=1446"'),
            ("시뮬 풀 칩은 스플릿으로", "document.getElementById('sim-races').innerHTML", 'href="split/?dist=full&time=13774"'),
            ("시뮬 이지런 범위", "document.getElementById('sim-easy').textContent", "5:51~6:59"),
            ("시뮬 역치 범위", "document.getElementById('sim-tempo').textContent", "5:05~5:20"),
            ("시뮬 링크: VDOT", "document.getElementById('sim-link-vdot').getAttribute('href')", "vdot/?dist=10k&time=3000"),
            ("시뮬 링크: 풀 스플릿", "document.getElementById('sim-link-split').getAttribute('href')", "split/?dist=full&time=13774"),
            ("시뮬 링크: 날씨", "document.getElementById('sim-link-weather').getAttribute('href')", "weather-pace/?pace=300"),
        ],
    )

    # --- 홈: 풀코스로 바꾸면 기본 기록(4:00:00)으로 보정 ---
    run_page(
        "home(풀코스)",
        os.path.join(SITE, "index.html"),
        [
            ("풀 페이스", "document.getElementById('qp-pace').textContent", "5:41"),
            ("풀 시간", "String(document.getElementById('qp-h').value)", "4"),
            ("5km 구간", "document.getElementById('qp-five').textContent", "28:26"),
            ("상세 링크", "document.getElementById('qp-link').getAttribute('href')", "pace/?dist=full&time=14400"),
        ],
        clicks=(("quick-dist", "full"),),
    )

    # --- 홈: 5K는 5km 구간 대신 400m 랩 ---
    run_page(
        "home(5K 400m 랩)",
        os.path.join(SITE, "index.html"),
        [
            ("5K 라벨", "document.getElementById('qp-five-label').textContent", "400m 랩"),
            ("5K 25분 400m 랩", "document.getElementById('qp-five').textContent", "2:00"),
            ("5K 25분 페이스", "document.getElementById('qp-pace').textContent", "5:00"),
        ],
        clicks=(("preset-dist", "5k"),),
    )

    # --- 홈: 프리셋 칩(하프 2시간) ---
    run_page(
        "home(하프 2시간)",
        os.path.join(SITE, "index.html"),
        [
            ("하프 페이스", "document.getElementById('qp-pace').textContent", "5:41"),
            ("하프 시간", "String(document.getElementById('qp-m').value)", "0"),
            ("하프 5km", "document.getElementById('qp-five').textContent", "28:26"),
            ("상세 링크", "document.getElementById('qp-link').getAttribute('href')", "pace/?dist=half&time=7200"),
        ],
        clicks=(("preset-dist", "half"),),
    )

    # --- 홈: 기록을 직접 고치면 숫자가 바로 따라온다 ---
    run_page(
        "home(시간 수정)",
        os.path.join(SITE, "index.html"),
        [
            ("40분 페이스", "document.getElementById('qp-pace').textContent", "4:00"),
            ("5km 20분", "document.getElementById('qp-five').textContent", "20:00"),
        ],
        inputs=(("qp-m", "40"),),
    )

    # --- 홈: 시뮬레이션도 입력에 따라 함께 갱신된다 (10K 40:00 → VDOT 52 · 상급) ---
    run_page(
        "home(시뮬레이션: 10K 40분)",
        os.path.join(SITE, "index.html"),
        [
            ("VDOT 상승", "document.getElementById('sim-vdot').textContent", "VDOT 52"),
            ("레벨 상승", "document.getElementById('sim-tier').textContent", "상급 러너"),
            ("레벨 안내", "document.getElementById('sim-badge').getAttribute('title')", "서브3:30"),
            ("5K 단축", "document.getElementById('sim-races').innerHTML", "19:18"),
            ("하프 단축", "document.getElementById('sim-races').innerHTML", "1:28:33"),
            ("풀 단축", "document.getElementById('sim-races').innerHTML", "3:04:38"),
            ("이지런 빨라짐", "document.getElementById('sim-easy').textContent", "4:45~5:41"),
            ("역치 빨라짐", "document.getElementById('sim-tempo').textContent", "4:07~4:19"),
            ("날씨 링크 갱신", "document.getElementById('sim-link-weather').getAttribute('href')", "weather-pace/?pace=240"),
            ("풀 스플릿 링크 갱신", "document.getElementById('sim-link-split').getAttribute('href')", "split/?dist=full&time=11078"),
            ("VDOT 링크 갱신", "document.getElementById('sim-link-vdot').getAttribute('href')", "vdot/?dist=10k&time=2400"),
        ],
        inputs=(("qp-m", "40"),),
    )

    # --- 홈: 입력 종목을 바꾸면 '입력' 표시가 따라 움직인다 (하프 2시간) ---
    run_page(
        "home(시뮬레이션: 하프 2시간)",
        os.path.join(SITE, "index.html"),
        [
            ("레벨", "document.getElementById('sim-tier').textContent", "기초 러너"),
            ("하프 입력 표시", "document.getElementById('sim-races').innerHTML", "하프 입력"),
            ("10K 입력 없음", "document.getElementById('sim-races').innerHTML.indexOf('10K 입력') < 0", True),
            ("하프 시간", "document.getElementById('sim-races').innerHTML", "2:00:00"),
            ("5K 예상", "document.getElementById('sim-races').innerHTML", "26:04"),
            ("10K 예상", "document.getElementById('sim-races').innerHTML", "54:07"),
            ("풀 예상", "document.getElementById('sim-races').innerHTML", "4:07:45"),
            ("이지런", "document.getElementById('sim-easy').textContent", "6:18~7:31"),
            ("VDOT 링크", "document.getElementById('sim-link-vdot').getAttribute('href')", "vdot/?dist=half&time=7200"),
            ("풀 칩 링크", "document.getElementById('sim-races').innerHTML", 'href="split/?dist=full&time=14865"'),
        ],
        clicks=(("preset-dist", "half"),),
    )

    # --- 홈: 장비·날씨 탭으로 필터 ---
    run_page(
        "home(필터: 장비·날씨)",
        os.path.join(SITE, "index.html"),
        [
            ("남은 카드 3장", "document.querySelectorAll('[data-cats]').filter(function(c){return !c.classList.contains('is-hidden');}).length", 3),
            ("페이스 카드 숨김", "document.querySelectorAll('[data-cats]')[0].classList.contains('is-hidden')", True),
            ("탭 선택 상태", "document.querySelectorAll('[data-filter]')[3].getAttribute('aria-pressed')", "true"),
        ],
        clicks=(("filter", "gear"),),
    )

    # --- 홈: 전체 탭으로 되돌리기 ---
    run_page(
        "home(필터: 전체)",
        os.path.join(SITE, "index.html"),
        [
            ("카드 11장 복귀", "document.querySelectorAll('[data-cats]').filter(function(c){return !c.classList.contains('is-hidden');}).length", 11),
        ],
        clicks=(("filter", "gear"), ("filter", "all")),
    )

    # --- 페이스 계산기: 기본 10K 50:00 ---
    run_page(
        "pace",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("기본 페이스", "document.getElementById('res-value').textContent", "5:00"),
            ("VDOT 표시", "document.getElementById('m3').innerHTML", "40"),
            ("스플릿 표", "document.getElementById('table-body').innerHTML", "25:00"),
            ("훈련 존", "document.getElementById('zone-list').innerHTML", "이지"),
            ("10K 완주 행", "document.getElementById('table-body').innerHTML", "완주 (10K)"),
            ("링크: 스플릿", "document.getElementById('link-split').getAttribute('href')", "?dist=10k&time=3000"),
            ("링크: VDOT", "document.getElementById('link-vdot').getAttribute('href')", "?dist=10k&time=3000"),
            ("링크: 보급", "document.getElementById('link-fuel').getAttribute('href')", "?dist=10k&time=3000"),
            ("링크: 날씨 페이스", "document.getElementById('link-weather-pace').getAttribute('href')", "?pace=300"),
            ("링크 라벨", "document.getElementById('link-split-val').textContent", "10K · 50:00"),
        ],
    )

    # --- 페이스: GTM(gtag)이 없거나 차단돼도 계산은 그대로 (P1-6 GA4) ---
    for label, blocked in (("gtag 없음", False), ("gtag 차단", True)):
        run_page(
            "pace(GA4 " + label + ")",
            os.path.join(SITE, "pace", "index.html"),
            [
                ("페이스 계산", "document.getElementById('res-value').textContent", "5:30"),
                ("스플릿 표", "document.getElementById('table-body').innerHTML", "27:30"),
                ("hubTrack 노출", "typeof window.hubTrack", "function"),
                ("hubTrack 안전",
                 "(function(){try{window.hubTrack('tool_use',{tool_name:'pace'});return 'ok';}catch(e){return 'err';}})()",
                 "ok"),
                ("이벤트 미전송",
                 "dataLayer.filter(function(a){return a && a[0] === 'event';}).length", 0),
            ],
            inputs=(("goal-m", "55"),),
            track_js=True,
            block_gtag=blocked,
        )

    # --- 페이스 계산기: 페이스 모드로 전환 ---
    run_page(
        "pace(페이스→기록)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("풀 예상", "document.getElementById('res-value').textContent", "3:30:59"),
            ("10K 예상", "document.getElementById('m1').textContent", "50:00"),
            ("거리별 표", "document.getElementById('table-body').innerHTML", "하프 21.1K"),
            ("훈련존 카드 숨김", "document.getElementById('zone-card').classList.contains('hidden')", True),
            ("링크: 풀코스 기준", "document.getElementById('link-split').getAttribute('href')", "?dist=full&time=12659"),
        ],
        clicks=("mode-pace",),
    )

    # --- 페이스: 거리를 풀코스로 바꾸면 시간이 현실값으로 보정 ---
    run_page(
        "pace(거리 변경)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("풀 기본 시간", "String(document.getElementById('goal-h').value) + ':' + String(document.getElementById('goal-m').value)", "4:0"),
            ("풀 페이스", "document.getElementById('res-value').textContent", "5:41"),
            ("풀 스플릿", "document.getElementById('table-body').innerHTML", "완주 42.2K"),
        ],
        clicks=(("km-key", "full"),),
    )

    # --- VDOT: 기본 10K 50:00 ---
    run_page(
        "vdot",
        os.path.join(SITE, "vdot", "index.html"),
        [
            ("VDOT", "document.getElementById('vdot-value').textContent", "40"),
            ("존 5개", "document.getElementById('zone-list').innerHTML.split('zone-item').length - 1", 5),
            ("이지 페이스", "document.getElementById('m-easy').innerHTML", "6:25"),
            ("마라톤 예상", "document.getElementById('pred-body').innerHTML", "3:49:34"),
            ("입력 행 표시", "document.getElementById('pred-body').innerHTML", "(입력)"),
            ("시간 입력 동기화", "String(document.getElementById('rec-m').value)", "50"),
        ],
    )

    # --- VDOT: 하프로 바꾸면 시간도 하프 기본값(1:45)으로 ---
    run_page(
        "vdot(거리 변경)",
        os.path.join(SITE, "vdot", "index.html"),
        [
            ("하프 기본 시간", "String(document.getElementById('rec-h').value)", "1"),
            ("VDOT 범위", "Number(document.getElementById('vdot-value').textContent) > 40 && Number(document.getElementById('vdot-value').textContent) < 50", True),
            ("존 렌더", "document.getElementById('zone-list').innerHTML", "리피티션"),
        ],
        clicks=(("km-key", "half"),),
    )

    # --- 보급: 풀 4시간 65kg 18도 ---
    run_page(
        "fuel",
        os.path.join(SITE, "fuel", "index.html"),
        [
            ("탄수화물", "document.getElementById('carb-value').textContent", "60"),
            ("젤 개수", "document.getElementById('m-gels').innerHTML", "10"),
            ("수분", "document.getElementById('m-fluid').innerHTML", "450"),
            ("나트륨", "document.getElementById('summary-body').innerHTML", "총 나트륨"),
            ("타임라인", "document.getElementById('timeline').innerHTML", "에너지젤 1개"),
            ("요약표", "document.getElementById('summary-body').innerHTML", "총 수분"),
        ],
    )

    # --- 보급: 30도 + 젤 30g으로 변경 ---
    run_page(
        "fuel(조건 변경)",
        os.path.join(SITE, "fuel", "index.html"),
        [
            ("더위 수분", "document.getElementById('m-fluid').innerHTML", "600"),
            ("젤 8개", "document.getElementById('m-gels').innerHTML", "8"),
            ("요약에 기온", "document.getElementById('summary-body').innerHTML", "무더위"),
            ("기온 입력 동기화", "String(document.getElementById('temp').value)", "30"),
        ],
        clicks=(("temp", "30"), ("gel", "30")),
    )

    # --- 스플릿: 풀 4시간 네거티브 2% ---
    run_page(
        "split",
        os.path.join(SITE, "split", "index.html"),
        [
            ("목표 시간", "document.getElementById('goal-value').textContent", "4:00:00"),
            ("전반 페이스", "document.getElementById('m-first').innerHTML", "5:48"),
            ("후반 페이스", "document.getElementById('m-second').innerHTML", "5:34"),
            ("하프 통과", "document.getElementById('m-half').textContent", "2:02:24"),
            ("표 첫 구간", "document.getElementById('split-body').innerHTML", "0K–5K"),
            ("표 총 9행", "document.getElementById('split-body').innerHTML.split('<tr').length - 1", 9),
            ("복사 텍스트", "document.getElementById('copy-btn').dataset.text", "네거티브 2%"),
            ("시간 입력 동기화", "String(document.getElementById('goal-h').value)", "4"),
        ],
    )

    # --- 스플릿: 이븐으로 전환 ---
    run_page(
        "split(이븐)",
        os.path.join(SITE, "split", "index.html"),
        [("전략 문구", "document.getElementById('strategy-note').textContent", "전 구간을 같은 페이스로")],
        clicks=(("pct", "0"),),
    )

    # --- 스플릿: 네거티브 3%로 변경 ---
    run_page(
        "split(네거티브 3%)",
        os.path.join(SITE, "split", "index.html"),
        [
            ("전략명", "document.getElementById('strategy-label').textContent", "네거티브 3%"),
            ("합계 유지", "document.getElementById('split-body').innerHTML", "4:00:00"),
        ],
        clicks=(("pct", "-3"),),
    )

    # --- 체크리스트 ---
    run_page(
        "checklist",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("목록 렌더", "document.getElementById('checklist').innerHTML", "참가번호"),
            ("그룹 수", "document.getElementById('checklist').innerHTML.split('check-group').length - 1", 7),
            ("제목 종목", "document.getElementById('list-title').textContent", "풀코스"),
            ("제목 접미", "document.getElementById('list-title').textContent", "준비물"),
            ("진행 표시", "document.getElementById('progress-label').textContent", "0 / "),
            ("젤 문구", "document.getElementById('checklist').innerHTML", "에너지젤 7~11개"),
            ("대회 선택 옵션", "document.getElementById('race-select').innerHTML", "서울마라톤"),
            ("확정 그룹", "document.getElementById('race-select').innerHTML", "2027 일정 확정"),
            ("예상 그룹", "document.getElementById('race-select').innerHTML", "일정 미확정"),
        ],
    )

    # --- 체크리스트: 하프 + 여름 ---
    run_page(
        "checklist(하프·여름)",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("제목", "document.getElementById('list-title').textContent", "하프 · 여름 준비물"),
            ("젤 3~6개", "document.getElementById('checklist').innerHTML", "에너지젤 3~6개"),
            ("여름 항목", "document.getElementById('checklist').innerHTML", "쿨링 타월"),
        ],
        clicks=(("dist", "half"), ("season", "summer")),
    )

    # --- 심박수 존: 기본 나이 35세 ---
    run_page(
        "hr-zone",
        os.path.join(SITE, "hr-zone", "index.html"),
        [
            ("최대심박수", "document.getElementById('hrmax-value').textContent", "184"),
            ("Z2 카르보넨", "document.getElementById('m-z2').innerHTML", "134~146"),
            ("존 5개", "document.getElementById('zone-list').innerHTML.split('zone-item').length - 1", 5),
            ("비교표", "document.getElementById('compare-body').innerHTML", "Zone 2"),
            ("나이 입력 동기화", "String(document.getElementById('age').value)", "35"),
        ],
    )

    # --- 심박수 존: 실측 HRmax 185로 전환 + 나이 45세 ---
    run_page(
        "hr-zone(실측/나이 변경)",
        os.path.join(SITE, "hr-zone", "index.html"),
        [
            ("실측 185", "document.getElementById('hrmax-value').textContent", "185"),
            ("나이 필드 숨김", "document.getElementById('field-age').classList.contains('hidden')", True),
            ("Z4 갱신", "document.getElementById('m-z4').innerHTML", "160~173"),
        ],
        clicks=(("hrmode", "max"),),
    )

    # --- 심박수 존: 숫자 키 입력이 중간에 덮어써지지 않는지 ---
    run_page(
        "hr-zone(타이핑)",
        os.path.join(SITE, "hr-zone", "index.html"),
        [
            ("타이핑 결과 190", "document.getElementById('hrmax-value').textContent", "190"),
            ("입력값 유지", "String(document.getElementById('hrmax').value)", "190"),
        ],
        clicks=(("hrmode", "max"),),
        typing=(("hrmax", ["1", "9", "0"]),),
    )

    # --- 러닝화 수명: 기본 40km/주, 250km 사용 ---
    run_page(
        "shoe-life",
        os.path.join(SITE, "shoe-life", "index.html"),
        [
            ("총 수명", "document.getElementById('life-value').textContent", "700"),
            ("남은 거리", "document.getElementById('m-remain').innerHTML", "450"),
            ("남은 주", "document.getElementById('m-weeks').innerHTML", "11"),
            ("사용률", "document.getElementById('wear-text').textContent", "사용 36%"),
            ("교체 안내", "document.getElementById('replace-note').textContent", "11주"),
        ],
    )

    # --- 러닝화 수명: 카본화 + 주 20km ---
    run_page(
        "shoe-life(카본/주간 변경)",
        os.path.join(SITE, "shoe-life", "index.html"),
        [
            ("카본 총 수명", "document.getElementById('life-value').textContent", "350"),
            ("남은 주", "document.getElementById('m-weeks').innerHTML", "5"),
            ("유형 표기", "document.getElementById('life-sub').textContent", "카본 레이싱화"),
        ],
        clicks=(("shoe", "carbon"),),
        inputs=(("weekly-km", "20"),),
    )

    # --- 케이던스: 기본 180spm, 5:30 ---
    run_page(
        "cadence",
        os.path.join(SITE, "cadence", "index.html"),
        [
            ("필요 보폭", "document.getElementById('main-value').textContent", "101"),
            ("단위", "document.getElementById('main-unit').textContent", "cm"),
            ("10K", "document.getElementById('m-10k').textContent", "55:00"),
            ("키 대비", "document.getElementById('ratio-note').textContent", "59%"),
            ("거리 표", "document.getElementById('time-body').innerHTML", "1:56:02"),
        ],
    )

    # --- 케이던스: 보폭→페이스 모드 ---
    run_page(
        "cadence(보폭→페이스)",
        os.path.join(SITE, "cadence", "index.html"),
        [
            ("예상 페이스", "document.getElementById('main-value').textContent", "5:03"),
            ("단위", "document.getElementById('main-unit').textContent", "/km"),
            ("페이스 필드 숨김", "document.getElementById('field-pace').classList.contains('hidden')", True),
            ("10K", "document.getElementById('m-10k').textContent", "50:30"),
        ],
        clicks=(("cadmode", "stride"),),
    )

    # --- 날씨 보정: 28℃ 70% ---
    run_page(
        "weather-pace",
        os.path.join(SITE, "weather-pace", "index.html"),
        [
            ("보정 페이스", "document.getElementById('adj-value').textContent", "5:47"),
            ("이슬점", "document.getElementById('m-dew').innerHTML", "22.0"),
            ("저하율", "document.getElementById('m-penalty').innerHTML", "5.2"),
            ("10K 차이", "document.getElementById('time-body').innerHTML", "+2:52"),
            ("권고", "document.getElementById('advice-note').innerHTML", "위험"),
        ],
    )

    # --- 날씨 보정: 30℃ 70%로 변경 ---
    run_page(
        "weather-pace(30℃)",
        os.path.join(SITE, "weather-pace", "index.html"),
        [
            ("보정 페이스", "document.getElementById('adj-value').textContent", "5:50"),
            ("저하율", "document.getElementById('m-penalty').innerHTML", "6.0"),
            ("입력 동기화", "String(document.getElementById('temp').value)", "30"),
        ],
        inputs=(("temp", "30"),),
    )

    # --- 테이퍼링: 기본 3주 전 ---
    run_page(
        "taper",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("3주 계획", "document.getElementById('plan-body').innerHTML.split('<tr').length - 1", 3),
            ("첫 주 37.5km", "document.getElementById('plan-body').innerHTML", "37.5km"),
            ("레이스 주", "document.getElementById('m-race').innerHTML", "15"),
            ("감소율", "document.getElementById('m-cut').innerHTML", "-70"),
            ("테이퍼 문구", "document.getElementById('table-sub').textContent", "테이퍼링"),
        ],
    )

    # --- 테이퍼링: 10% 증량 탭 ---
    run_page(
        "taper(증량)",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("4주 후", "document.getElementById('hero-value').textContent", "44"),
            ("증량 4행", "document.getElementById('plan-body').innerHTML.split('<tr').length - 1", 4),
            ("첫 주 33km", "document.getElementById('plan-body').innerHTML", "33km"),
            ("총 증가", "document.getElementById('hero-sub').textContent", "+46.7%"),
            ("테이퍼 패널 숨김", "document.getElementById('panel-taper').classList.contains('hidden')", True),
        ],
        clicks=(("tab", "build"),),
    )

    # --- 도구 간 연결: 페이스 → 하프 2:00:00 쿼리 ---
    run_page(
        "pace(쿼리: 하프 2:00)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("쿼리 페이스", "document.getElementById('res-value').textContent", "5:41"),
            ("쿼리 시간", "String(document.getElementById('goal-h').value)", "2"),
            ("쿼리 분", "String(document.getElementById('goal-m').value)", "0"),
            ("쿼리 VDOT", "document.getElementById('m3').innerHTML", "36"),
            ("쿼리 링크", "document.getElementById('link-vdot').getAttribute('href')", "?dist=half&time=7200"),
            ("쿼리 라벨", "document.getElementById('link-fuel-val').textContent", "하프 · 2:00:00"),
        ],
        query="dist=half&time=7200",
    )

    # --- 도구 간 연결: VDOT → 하프 2:00:00 쿼리 ---
    run_page(
        "vdot(쿼리: 하프 2:00)",
        os.path.join(SITE, "vdot", "index.html"),
        [
            ("쿼리 VDOT", "document.getElementById('vdot-value').textContent", "36"),
            ("쿼리 링크: 페이스", "document.getElementById('link-pace').getAttribute('href')", "?dist=half&time=7200"),
            ("쿼리 링크: 보급", "document.getElementById('link-fuel').getAttribute('href')", "?dist=half&time=7200"),
            ("쿼리 링크: 날씨", "document.getElementById('link-weather-pace').getAttribute('href')", "?pace="),
        ],
        query="dist=half&time=7200",
    )

    # --- 도구 간 연결: 스플릿 → 하프 2:00:00 쿼리 ---
    run_page(
        "split(쿼리: 하프 2:00)",
        os.path.join(SITE, "split", "index.html"),
        [
            ("쿼리 목표", "document.getElementById('goal-value').textContent", "2:00:00"),
            ("쿼리 거리", "document.getElementById('table-sub').textContent", "하프 · 2:00:00"),
        ],
        query="dist=half&time=7200",
    )

    # --- 도구 간 연결: 날씨 보정 → 5:00 · 30℃ ------------
    run_page(
        "weather-pace(쿼리: 5:00 · 30℃)",
        os.path.join(SITE, "weather-pace", "index.html"),
        [
            ("쿼리 페이스", "document.getElementById('adj-value').textContent", "5:18"),
            ("쿼리 저하율", "document.getElementById('m-penalty').innerHTML", "6.0"),
            ("쿼리 링크: 스플릿", "document.getElementById('link-split').getAttribute('href')", "?dist=full"),
            ("쿼리 링크: 보급 기온", "document.getElementById('link-fuel').getAttribute('href')", "temp=30"),
        ],
        query="pace=300&temp=30&hum=70",
    )

    # --- 도구 간 연결: 보급 → 하프 2:00:00 · 30℃ ----------
    run_page(
        "fuel(쿼리: 하프 2:00 · 30℃)",
        os.path.join(SITE, "fuel", "index.html"),
        [
            ("쿼리 거리", "document.getElementById('plan-sub').textContent", "하프 · 2:00:00"),
            ("쿼리 기온", "String(document.getElementById('temp').value)", "30"),
            ("쿼리 링크: 테이퍼", "document.getElementById('link-taper').getAttribute('href')", "?dist=half"),
        ],
        query="dist=half&time=7200&temp=30",
    )

    # --- 도구 간 연결: 테이퍼링 → 10K ------------
    run_page(
        "taper(쿼리: 10K)",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("쿼리 종목", "document.getElementById('table-sub').textContent", "테이퍼링 · 10K"),
            ("쿼리 링크", "document.getElementById('link-checklist').getAttribute('href')", "?dist=10k"),
        ],
        query="dist=10k",
    )

    # --- 도구 간 연결: 체크리스트 → 하프 -----------
    run_page(
        "checklist(쿼리: 하프)",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("쿼리 종목", "document.getElementById('list-title').textContent", "하프"),
            ("쿼리 링크: 보급", "document.getElementById('link-fuel').getAttribute('href')", "?dist=half"),
        ],
        query="dist=half",
    )

    # --- VDOT: 직접 입력 거리는 같은 VDOT의 표준 종목 기록으로 환산 ----------
    run_page(
        "vdot(쿼리: 직접 15K)",
        os.path.join(SITE, "vdot", "index.html"),
        [
            ("10K로 환산", "document.getElementById('vdot-sub').textContent", "10K · 45:29"),
            ("VDOT 유지", "document.getElementById('vdot-value').textContent", "45"),
            ("환산 링크", "document.getElementById('link-pace').getAttribute('href')", "?dist=10k&time=2729"),
        ],
        query="dist=15&time=4200",
    )

    # --- 잘못된 쿼리는 저장된 기본값을 유지 -------------
    run_page(
        "pace(잘못된 쿼리)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("기본 페이스 유지", "document.getElementById('res-value').textContent", "5:00"),
            ("기본 시간 유지", "String(document.getElementById('goal-h').value)", "0"),
        ],
        query="dist=999&time=abc",
    )

    # --- 대회 프리셋: 테이퍼링에서 서울마라톤 선택 ---
    run_page(
        "taper(대회: 서울마라톤)",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("대회일 자동 입력", "String(document.getElementById('race-date').value)", "2027-03-21"),
            ("D-Day", "document.getElementById('dday-val').textContent", "D-"),
            ("테이퍼링 시작", "document.getElementById('taper-start').textContent", "3/1 (월)"),
            ("카보로딩 시작", "document.getElementById('carb-start').textContent", "3/18 (목)"),
            ("카드 제목", "document.getElementById('race-plan-sub').textContent", "서울마라톤"),
            ("선택 유지", "String(document.getElementById('race-select').value)", "seoul"),
            ("대회 안내", "document.getElementById('race-note').textContent", "광화문광장"),
            ("체크리스트 링크(종목)", "document.getElementById('link-checklist').getAttribute('href')", "?dist=full"),
            ("체크리스트 링크(날짜)", "document.getElementById('link-checklist').getAttribute('href')", "date=2027-03-21"),
            ("체크리스트 링크(대회)", "document.getElementById('link-checklist').getAttribute('href')", "race=seoul"),
        ],
        selects=(("race-select", "seoul"),),
    )

    # --- 대회 프리셋: 미확정(예상) 대회는 예상임을 알린다 ---
    run_page(
        "taper(대회: 춘천 예상)",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("예상일 입력", "String(document.getElementById('race-date').value)", "2027-10-31"),
            ("선택 유지", "String(document.getElementById('race-select').value)", "chuncheon"),
            ("예상 안내", "document.getElementById('race-plan-note').textContent", "예상일입니다"),
        ],
        selects=(("race-select", "chuncheon"),),
    )

    # --- 도구 간 연결: 대회를 넘기면 D-Day와 날짜가 살아난다 ---
    run_page(
        "taper(쿼리: 서울마라톤)",
        os.path.join(SITE, "taper", "index.html"),
        [
            ("D-Day 표시", "document.getElementById('dday-val').textContent", "D-"),
            ("날짜 입력칸", "String(document.getElementById('race-date').value)", "2027-03-21"),
            ("카드 제목", "document.getElementById('race-plan-sub').textContent", "서울마라톤"),
            ("선택 유지", "String(document.getElementById('race-select').value)", "seoul"),
            ("날짜 링크", "document.getElementById('link-checklist').getAttribute('href')", "date=2027-03-21"),
        ],
        query="race=seoul",
    )

    # --- 대회 프리셋: 체크리스트에서 대회를 고르면 종목·계절이 바뀝되다 ---
    run_page(
        "checklist(대회: 서울마라톤)",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("제목", "document.getElementById('list-title').textContent", "풀코스 · 봄가을 준비물"),
            ("대회명", "document.getElementById('race-info').textContent", "서울마라톤"),
            ("D-Day", "document.getElementById('race-info').textContent", "D-"),
            ("날짜", "document.getElementById('race-info').textContent", "3월 21일"),
            ("테이퍼 링크", "document.getElementById('link-taper').getAttribute('href')", "?dist=full&date=2027-03-21"),
            ("선택 유지", "String(document.getElementById('race-select').value)", "seoul"),
        ],
        selects=(("race-select", "seoul"),),
    )

    run_page(
        "checklist(대회: 경기수원 하프)",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("종목 자동", "document.getElementById('list-title').textContent", "하프 · 겨울 준비물"),
            ("대회명", "document.getElementById('race-info').textContent", "경기수원국제하프마라톤"),
            ("테이퍼 링크", "document.getElementById('link-taper').getAttribute('href')", "?dist=half&date=2027-02-28"),
            ("테이퍼 링크(대회)", "document.getElementById('link-taper').getAttribute('href')", "race=suwon"),
        ],
        selects=(("race-select", "suwon"),),
    )

    # --- 날짜만 넘겨받으면 대회 이름을 지어내지 않고 ‘직접 입력’으로 둔다 ---
    run_page(
        "checklist(쿼리: 날짜만)",
        os.path.join(SITE, "checklist", "index.html"),
        [
            ("대회명 직접 입력", "document.getElementById('race-info').textContent", "직접 입력한 대회"),
            ("날짜 표시", "document.getElementById('race-info').textContent", "3월 21일"),
            ("D-Day", "document.getElementById('race-info').textContent", "D-"),
        ],
        query="dist=full&date=2027-03-21",
    )

    # ================= 내 대회 D-Day 미니 대시보드 =================
    HOME = os.path.join(SITE, "index.html")
    CHECK = os.path.join(SITE, "checklist", "index.html")
    TAPER = os.path.join(SITE, "taper", "index.html")

    def pinned(race_id, name, day, dist, status="confirmed", target=None):
        return json.dumps({
            "id": race_id, "name": name, "date": day, "dist": dist,
            "status": status, "targetTime": target, "updatedAt": "",
        }, ensure_ascii=False)

    # --- 홈: 고정한 대회가 없으면 한 줄 안내 + 대회 선택만 ---
    run_page(
        "home(D-Day: 빈 상태)",
        HOME,
        [
            ("안내 보임", "document.getElementById('dday-empty').hidden", False),
            ("상세 숨김", "document.getElementById('dday-live').hidden", True),
            ("직접 입력 숨김", "document.getElementById('dday-custom-row').hidden", True),
            ("안내 문구", "document.getElementById('dday-prompt').textContent", "D-Day와 준비 현황을 홈에 고정"),
            ("프리셋 목록", "document.getElementById('dday-race-select').innerHTML", "서울마라톤"),
            ("확정 그룹", "document.getElementById('dday-race-select').innerHTML", "2027 일정 확정"),
            ("예상 표시", "document.getElementById('dday-race-select').innerHTML", "예상"),
            ("직접 입력 선택지", "document.getElementById('dday-race-select').innerHTML", "직접 날짜 입력"),
            ("가까운 대회 기본 선택", "RH.raceById(document.getElementById('dday-race-select').value) ? 'ok' : 'none'", "ok"),
            ("빈 상태에서 핀 없음", "RH.readMyRace() === null", True),
            ("저장 안내 문구", "document.getElementById('dday-save-note').textContent",
             "이 브라우저에 저장돼요 · 다른 기기·시크릿 모드엔 안 남아요"),
        ],
    )

    # --- 홈: 대회를 고르면 D-Day·테이퍼링 시작일·준비물이 고정된다 ---
    store_daegu = run_page(
        "home(D-Day: 대구 고정)",
        HOME,
        [
            ("핀 저장", "RH.readMyRace().id", "daegu"),
            ("핀 날짜", "RH.readMyRace().date", "2027-02-28"),
            ("핀 종목", "RH.readMyRace().dist", "full"),
            ("핀 이름", "RH.readMyRace().name", "2027 대구마라톤"),
            ("안내 숨김", "document.getElementById('dday-empty').hidden", True),
            ("상세 보임", "document.getElementById('dday-live').hidden", False),
            ("대회명", "document.getElementById('dday-race-name').textContent", "2027 대구마라톤"),
            ("D-Day", "document.getElementById('dday-badge').textContent", dday_label("2027-02-28")),
            ("D-Day 날짜", "document.getElementById('dday-badge').textContent", "2027-02-28"),
            ("목표 기록 미정", "document.getElementById('dday-target').textContent", "미정"),
            ("목표 페이스 미정", "document.getElementById('dday-pace').textContent", "미정"),
            ("테이퍼링 시작일", "document.getElementById('dday-taper').textContent", taper_start_ko("2027-02-28")),
            ("테이퍼링 3주", "document.getElementById('dday-taper').textContent", "3주 전"),
            ("준비물 진행률", "document.getElementById('dday-check').textContent", "0/46 완료"),
            ("테이퍼 링크", "document.getElementById('dday-link-taper').getAttribute('href')",
             "taper/?dist=full&date=2027-02-28&race=daegu"),
            ("준비물 링크", "document.getElementById('dday-link-check').getAttribute('href')",
             "checklist/?dist=full&date=2027-02-28&race=daegu"),
            ("저장 안내 유지", "document.getElementById('dday-save-note').textContent",
             "이 브라우저에 저장돼요 · 다른 기기·시크릿 모드엔 안 남아요"),
            # P1-6 GA4: 대회를 고정하면 race_pin(대회 id만) 이벤트가 나가고 입력값은 빠진다
            ("race_pin 이벤트", "JSON.stringify(window.__events).indexOf('daegu') >= 0", True),
            ("race_pin 매개변수",
             "Object.keys(window.__events.filter(function(e){return e.name==='race_pin';})[0].params).join(',')",
             "race_id"),
            ("이벤트에 숫자 없음", "JSON.stringify(window.__events).match(/[0-9]/) === null", True),
        ],
        selects=(("dday-race-select", "daegu"),),
        clicks_after=("dday-pin-btn",),
        returns=True,
        track=True,
    )

    # --- 대회 목록에 연도 표시 (드림보트 강승희 님 피드백) ---
    for nm, pth in (("home", HOME), ("checklist", CHECK), ("taper", TAPER)):
        run_page(
            f"{nm}(대회 목록 연도)",
            pth,
            [
                ("연도 포함 날짜", "document.getElementById('%s').innerHTML" %
                 ("dday-race-select" if nm == "home" else "race-select"), "서울마라톤 · 2027.3.21 (일)"),
            ],
        )

    # --- 홈: 빠른 페이스 결과를 ‘내 대회’ 목표로 저장 (드림보트 강승희 님 피드백) ---
    run_page(
        "home(목표 저장: 고정 대회 없음 → 고르고 고정)",
        HOME,
        [
            ("안내 문구", "document.getElementById('qp-goal-note').textContent", "목표 기록 10K 50:00도 함께 저장"),
        ],
        clicks=("qp-goal-btn",),
    )
    run_page(
        "home(목표 저장: 고정 대회 없음 → 서울 고정)",
        HOME,
        [
            ("종목은 계산 중인 10K", "RH.readMyRace().dist", "10k"),
            ("목표 기록 저장", "RH.readMyRace().targetTime", 3000),
            ("D-Day 목표 기록", "document.getElementById('dday-target').textContent", "10K 50:00"),
            ("D-Day 목표 페이스", "document.getElementById('dday-pace').textContent", "5:00/km"),
            ("완료 문구", "document.getElementById('qp-goal-note').textContent", "목표 기록을 저장했어요 · 10K 50:00"),
        ],
        clicks=("qp-goal-btn",),
        selects=(("dday-race-select", "seoul"),),
        clicks_after=("dday-pin-btn",),
    )
    run_page(
        "home(목표 저장 안 누르면 기존대로 대표 종목)",
        HOME,
        [
            ("대표 종목 full", "RH.readMyRace().dist", "full"),
            ("목표 미정", "RH.readMyRace().targetTime", None),
        ],
        selects=(("dday-race-select", "seoul"),),
        clicks_after=("dday-pin-btn",),
    )
    run_page(
        "home(목표 저장: 고정한 대구 풀 → 10K 50분)",
        HOME,
        [
            ("종목 변경", "RH.readMyRace().dist", "10k"),
            ("목표 기록", "RH.readMyRace().targetTime", 3000),
            ("대회 유지", "RH.readMyRace().id", "daegu"),
            ("D-Day 목표 기록", "document.getElementById('dday-target').textContent", "50:00"),
            ("종목 변경 안내", "document.getElementById('qp-goal-note').textContent", "종목도 10K로 바꿨어요"),
        ],
        store={"dth_my_race_v1": pinned("daegu", "2027 대구마라톤", "2027-02-28", "full")},
        clicks=("qp-goal-btn",),
    )
    run_page(
        "home(목표 저장: 서울에 하프 없음)",
        HOME,
        [
            ("저장 안 함", "RH.readMyRace().dist", "full"),
            ("목표 그대로", "RH.readMyRace().targetTime", 14400),
            ("안내", "document.getElementById('qp-goal-note').textContent", "하프 종목이 없어요 (풀코스·10K)"),
        ],
        store={"dth_my_race_v1": pinned("seoul", "2027 서울마라톤 겸 제97회 동아마라톤", "2027-03-21", "full", target=14400)},
        clicks=(("preset-dist", "half"),),
        clicks_after=("qp-goal-btn",),
    )
    run_page(
        "home(목표 저장: 시간 0)",
        HOME,
        [
            ("안내", "document.getElementById('qp-goal-note').textContent", "목표 시간을 먼저 입력하세요"),
            ("핀 없음", "RH.readMyRace() === null", True),
        ],
        inputs=(("qp-m", "0"),),
        clicks_after=("qp-goal-btn",),
    )

    # --- 홈: 새로고침해도 저장된 대회가 그대로 보인다 ---
    run_page(
        "home(D-Day: 새로고침 유지)",
        HOME,
        [
            ("대회명 유지", "document.getElementById('dday-race-name').textContent", "2027 대구마라톤"),
            ("상세 보임", "document.getElementById('dday-live').hidden", False),
            ("안내 숨김", "document.getElementById('dday-empty').hidden", True),
        ],
        store=store_daegu,
    )

    # --- P1-6 GA4 race_pin: 같은 대회 재저장은 미발생, 대회를 바꿀 때만 발생 ---
    test_race_pin_dedupe(HOME, store_daegu)

    # --- 홈: 목표 기록·체크 상태가 이미 있으면 함께 보여 준다 ---
    store_seoul = {
        "dth_my_race_v1": pinned("seoul", "2027 서울마라톤 겸 제97회 동아마라톤", "2027-03-21", "full", target=14400),
        "rh-checklist-v1": json.dumps({"bib": True, "shoes": True}),
    }
    run_page(
        "home(D-Day: 서울 목표 4시간)",
        HOME,
        [
            ("대회명", "document.getElementById('dday-race-name').textContent", "서울마라톤"),
            ("D-Day", "document.getElementById('dday-badge').textContent", dday_label("2027-03-21")),
            ("목표 기록", "document.getElementById('dday-target').textContent", "4:00:00"),
            ("목표 페이스", "document.getElementById('dday-pace').textContent", "5:41"),
            ("테이퍼링 시작일", "document.getElementById('dday-taper').textContent", taper_start_ko("2027-03-21")),
            ("준비물 2건", "document.getElementById('dday-check').textContent", "2/43 완료"),
            ("진행 바", "document.getElementById('dday-bar').style.width", "5%"),
        ],
        store=store_seoul,
    )

    # --- 체크리스트: 체크한 목록·진행률을 홈과 같은 숫자로 남긴다 ---
    store_checked = run_page(
        "checklist(D-Day: 목록 저장)",
        CHECK,
        [
            ("진행률", "document.getElementById('progress-label').textContent", "2 / 43"),
            ("목록 날짜 저장", "localStorage.getItem('rh-checklist-set')", '"date":"2027-03-21"'),
            ("목록 종목 저장", "localStorage.getItem('rh-checklist-set')", '"dist":"full"'),
            ("항목 수", "JSON.parse(localStorage.getItem('rh-checklist-set')).ids.length", 43),
            ("핀 대회 유지", "RH.readMyRace().id", "seoul"),
        ],
        store=store_seoul,
        returns=True,
    )
    run_page(
        "home(D-Day: 체크 반영)",
        HOME,
        [
            ("준비물 반영", "document.getElementById('dday-check').textContent", "2/43 완료"),
            ("진행 바 반영", "document.getElementById('dday-bar').style.width", "5%"),
        ],
        store=store_checked,
    )

    # --- 체크리스트에서 계절을 바꾸면 홈 진행률도 같은 목록(46개)을 쓴다 ---
    store_winter = run_page(
        "checklist(D-Day: 겨울 목록)",
        CHECK,
        [("겨울 목록", "document.getElementById('progress-label').textContent", "2 / 46")],
        store=store_seoul,
        clicks=(("season", "winter"),),
        returns=True,
    )
    run_page(
        "home(D-Day: 겨울 목록 반영)",
        HOME,
        [("준비물 46개", "document.getElementById('dday-check').textContent", "2/46 완료")],
        store=store_winter,
    )

    # --- 홈: 해제하면 다시 안내 줄로 돌아간다 ---
    run_page(
        "home(D-Day: 해제)",
        HOME,
        [
            ("핀 삭제", "RH.readMyRace() === null", True),
            ("안내 보임", "document.getElementById('dday-empty').hidden", False),
            ("상세 숨김", "document.getElementById('dday-live').hidden", True),
        ],
        store=store_daegu,
        clicks=("dday-clear-btn",),
    )

    # --- 홈: 직접 날짜를 넣어 고정 ---
    run_page(
        "home(D-Day: 직접 입력)",
        HOME,
        [
            ("직접 입력 폼 닫힘", "document.getElementById('dday-custom-row').hidden", True),
            ("핀 날짜", "RH.readMyRace().date", "2027-05-02"),
            ("핀 이름", "RH.readMyRace().name", "우리 동네 하프"),
            ("핀 종목", "RH.readMyRace().dist", "half"),
            ("상세 보임", "document.getElementById('dday-live').hidden", False),
            ("D-Day", "document.getElementById('dday-badge').textContent", dday_label("2027-05-02")),
            ("테이퍼링 시작일", "document.getElementById('dday-taper').textContent", taper_start_ko("2027-05-02")),
            # P1-6 GA4: 직접 입력한 대회는 id 대신 'custom' 만, 대회명은 보내지 않는다
            ("race_pin custom", "JSON.stringify(window.__events).indexOf('custom') >= 0", True),
            ("대회명 미전송", "JSON.stringify(window.__events).indexOf('우리 동네 하프') < 0", True),
            ("입력 날짜 미전송", "JSON.stringify(window.__events).indexOf('2027-05-02') < 0", True),
        ],
        inputs=(("dday-custom-date", "2027-05-02"), ("dday-custom-name", "우리 동네 하프")),
        selects=(("dday-race-select", "__custom"), ("dday-custom-dist", "half")),
        clicks_after=("dday-custom-save",),
        track=True,
    )

    # --- 홈: 날짜 없이 직접 입력을 저장하면 폼에서 알려 준다 ---
    run_page(
        "home(D-Day: 날짜 없음)",
        HOME,
        [
            ("핀 없음", "RH.readMyRace() === null", True),
            ("날짜 안내", "document.getElementById('dday-custom-note').textContent", "날짜를 먼저 선택하세요"),
        ],
        selects=(("dday-race-select", "__custom"),),
        clicks_after=("dday-custom-save",),
    )

    # --- 홈: 빠른 계산기 목표가 고정 대회와 같은 종목이면 목표 기록이 따라온다 ---
    run_page(
        "home(D-Day: 빠른 계산기 목표)",
        HOME,
        [
            ("목표 기록", "document.getElementById('dday-target').textContent", "2:00:00"),
            ("목표 페이스", "document.getElementById('dday-pace').textContent", "5:41"),
            ("저장된 목표", "RH.readMyRace().targetTime", 7200),
        ],
        store={"dth_my_race_v1": pinned("suwon", "2027 경기수원국제하프마라톤", "2027-02-28", "half")},
        clicks=(("preset-dist", "half"),),
    )

    # --- 체크리스트에서 대회를 고르면 홈의 내 대회도 바뀐다 ---
    run_page(
        "checklist(D-Day: 대회 선택 동기화)",
        CHECK,
        [
            ("핀 대회", "RH.readMyRace().id", "suwon"),
            ("핀 종목", "RH.readMyRace().dist", "half"),
            ("핀 날짜", "RH.readMyRace().date", "2027-02-28"),
        ],
        selects=(("race-select", "suwon"),),
    )

    # --- 체크리스트 기본 방문(대회 자동 선택)만으로는 핀을 만들지 않는다 ---
    run_page(
        "checklist(D-Day: 기본 방문)",
        CHECK,
        [("핀 없음", "RH.readMyRace() === null", True)],
    )

    # --- 체크리스트에서 같은 대회를 다시 고르면 목표 기록은 유지 ---
    run_page(
        "checklist(D-Day: 목표 유지)",
        CHECK,
        [("목표 유지", "RH.readMyRace().targetTime", 14400)],
        store=store_seoul,
        selects=(("race-select", "seoul"),),
    )

    # --- 체크리스트에서 다른 대회를 고르면 목표 기록은 비운다 ---
    run_page(
        "checklist(D-Day: 목표 초기화)",
        CHECK,
        [
            ("핀 대회", "RH.readMyRace().id", "suwon"),
            ("목표 없음", "RH.readMyRace().targetTime === null", True),
        ],
        store=store_seoul,
        selects=(("race-select", "suwon"),),
    )

    # --- 테이퍼링에서 대회를 고르면 홈의 내 대회도 바뀐다 ---
    run_page(
        "taper(D-Day: 대회 선택 동기화)",
        TAPER,
        [
            ("핀 대회", "RH.readMyRace().id", "seoul"),
            ("핀 날짜", "RH.readMyRace().date", "2027-03-21"),
            ("핀 종목", "RH.readMyRace().dist", "full"),
        ],
        selects=(("race-select", "seoul"),),
    )
    run_page(
        "taper(D-Day: 종목 동기화)",
        TAPER,
        [
            ("종목 half", "RH.readMyRace().dist", "half"),
            ("목표 유지", "RH.readMyRace().targetTime", 14400),
        ],
        store=dict(store_seoul, **{"rh-taper-race-id": "seoul", "rh-taper-date": "2027-03-21"}),
        clicks=(("race", "half"),),
    )

    # --- 페이스 계산기에서 목표를 넣으면 같은 종목의 내 대회 목표가 갱신된다 ---
    run_page(
        "pace(D-Day: 목표 동기화)",
        os.path.join(SITE, "pace", "index.html"),
        [("목표 3시간", "RH.readMyRace().targetTime", 10800)],
        store={
            "dth_my_race_v1": pinned("seoul", "2027 서울마라톤 겸 제97회 동아마라톤", "2027-03-21", "full"),
            "rh-pace-dist": "full", "rh-pace-h": "3", "rh-pace-m": "0", "rh-pace-s": "0",
        },
    )

    # --- 홈: 저장값이 깨져 있으면 안내 줄로 안전하게 돌아간다 ---
    run_page(
        "home(D-Day: 깨진 저장값)",
        HOME,
        [
            ("안내 보임", "document.getElementById('dday-empty').hidden", False),
            ("상세 숨김", "document.getElementById('dday-live').hidden", True),
        ],
        store={"dth_my_race_v1": "{oops"},
    )

    # --- 결과 카드 이미지: 스펙이 화면 상태를 따라가는지 ---
    # --- 트레드밀: 기본값(12km/h·경사 5%) → 야외 4:16/km ---
    run_page(
        "treadmill(기본)",
        os.path.join(SITE, "treadmill", "index.html"),
        [
            ("라벨", "document.getElementById('tm-label').textContent", "야외 평지 환산 페이스"),
            ("환산 페이스", "document.getElementById('tm-value').firstChild.nodeValue", "4:16"),
            ("환산 속도", "document.getElementById('tm-eqspeed').innerHTML", "14.1"),
            ("경사 부담", "document.getElementById('tm-load').innerHTML", "+20.7"),
            ("VO2", "document.getElementById('tm-vo2').textContent", "52.5"),
            ("경사 0% 행", "document.getElementById('tm-grade-body').innerHTML", "5:14/km"),
            ("경사 10% 행", "document.getElementById('tm-grade-body').innerHTML", "3:36/km"),
            ("5K 환산", "document.getElementById('tm-time-body').innerHTML", "21:20"),
            ("트레드밀 기록", "document.getElementById('tm-time-body').innerHTML", "25:00"),
        ],
    )

    # --- 트레드밀: 경사 0%로 낮추면 공기 저항이 없어 5:14/km (벨트 5:00보다 쉬움) ---
    run_page(
        "treadmill(경사 0%)",
        os.path.join(SITE, "treadmill", "index.html"),
        [
            ("환산 페이스", "document.getElementById('tm-value').firstChild.nodeValue", "5:14"),
            ("경사 부담 0", "document.getElementById('tm-load').innerHTML", "+0.0"),
        ],
        inputs=(("tm-incline", "0"),),
    )

    # --- 트레드밀: 야외 5:30/km → 경사 5%에서 9.3km/h ---
    run_page(
        "treadmill(야외→트레드밀)",
        os.path.join(SITE, "treadmill", "index.html"),
        [
            ("라벨", "document.getElementById('tm-label').textContent", "트레드밀 속도"),
            ("속도", "document.getElementById('tm-value').firstChild.nodeValue", "9.3"),
            ("단위", "document.getElementById('tm-unit').textContent", "km/h"),
            ("설정 안내", "document.getElementById('tm-note').textContent", "6:27/km"),
            ("경사 0% 필요 속도", "document.getElementById('tm-grade-body').innerHTML", "11.4km/h"),
        ],
        clicks=(("tmmode", "outdoor"),),
    )

    run_page(
        "pace(결과 카드)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("버튼 사용 가능", "document.getElementById('card-btn').disabled", False),
            ("카드 헤드라인", "document.getElementById('card-btn').dataset.spec", '\"headline\":\"5:00\"'),
            ("카드 워터마크", "document.getElementById('card-btn').dataset.spec", "데일리 툴 허브 · collegeedang.github.io"),
            ("카드 종목", "document.getElementById('card-btn').dataset.spec", "10K"),
        ],
    )

    run_page(
        "pace(결과 카드 · 페이스 모드)",
        os.path.join(SITE, "pace", "index.html"),
        [
            ("풀 예상 헤드라인", "document.getElementById('card-btn').dataset.spec", '\"headline\":\"3:30:59\"'),
            ("페이스 단위 없음", "document.getElementById('card-btn').dataset.spec", '\"unit\":\"\"'),
        ],
        clicks=("mode-pace",),
    )

    run_page(
        "vdot(결과 카드)",
        os.path.join(SITE, "vdot", "index.html"),
        [
            ("VDOT 헤드라인", "document.getElementById('card-btn').dataset.spec", '\"headline\":\"40\"'),
            ("VDOT 단위", "document.getElementById('card-btn').dataset.spec", '\"unit\":\"VDOT\"'),
            ("존 행", "document.getElementById('card-btn').dataset.spec", "이지 (Easy)"),
        ],
    )

    run_page(
        "split(결과 카드)",
        os.path.join(SITE, "split", "index.html"),
        [
            ("목표 기록 헤드라인", "document.getElementById('card-btn').dataset.spec", '\"headline\":\"4:00:00\"'),
            ("전략", "document.getElementById('card-btn').dataset.spec", "네거티브 2%"),
            ("구간 행", "document.getElementById('card-btn').dataset.spec", "0K–5K"),
        ],
    )

    # --- 스플릿: 인쇄 버튼을 누르면 인쇄하고 split_print 이벤트만 보낸다(매개변수 없음) ---
    run_page(
        "split(인쇄 이벤트)",
        os.path.join(SITE, "split", "index.html"),
        [
            ("인쇄 호출", "window.__printed === true", True),
            ("split_print 이벤트", "JSON.stringify(window.__events)", '[{"name":"split_print","params":{}}]'),
        ],
        clicks=("print-btn",),
        track=True,
    )

    # --- GA4 도우미: gtag 가 없거나 차단돼도 오류 없이 넘어가고, 입력값은 보내지 않는다 ---
    test_site_tracking()

    test_card_js()

    print(f"통과 {PASS}건 / 실패 {len(FAIL)}건")
    if FAIL:
        print("\n실패:")
        for f in FAIL:
            print("  - " + f)
        return 1
    print("페이지 스크립트 스모크 테스트 통과 ✔")
    return 0


def test_race_pin_dedupe(home_path, store_daegu):
    """assets/calc.js saveMyRace 의 race_pin 중복 집계 수정 확인.

    이미 대구(full)를 고정해 둔 브라우저에서
    - 같은 대회를 다시 고정하거나 목표 기록만 바꿔 저장하면 race_pin 이 나가지 않는다.
    - 다른 대회(프리셋/직접 입력)로 바꾸면 race_pin 이 1회, 바뀐 race_id 로 나간다.
    """
    pin_count = "window.__events.filter(function(e){return e.name==='race_pin';}).length"
    pin_ids = ("window.__events.filter(function(e){return e.name==='race_pin';})"
               ".map(function(e){return e.params.race_id;}).join(',')")

    # 1) 같은 대회 재저장 시 미발생 — 핀 버튼 재클릭 + 목표 기록만 수정해 재저장
    run_page(
        "home(race_pin: 같은 대회 재저장)",
        home_path,
        [
            ("같은 대회 재고정 race_pin 0회", pin_count, 0),
            ("목표 기록 재저장 race_pin 0회",
             "(function(){window.updateMyRaceTarget('full', 12600);return " + pin_count + ";})()", 0),
            ("목표 기록만 갱신", "RH.readMyRace().targetTime", 12600),
            ("고정 대회는 그대로", "RH.readMyRace().id", "daegu"),
        ],
        selects=(("dday-race-select", "daegu"),),
        clicks_after=("dday-pin-btn",),
        store=store_daegu,
        track=True,
    )

    # 2) 다른 대회로 바꿀 때 발생 — 프리셋 → 프리셋
    run_page(
        "home(race_pin: 다른 대회로 변경)",
        home_path,
        [
            ("race_pin 1회", pin_count, 1),
            ("race_id=seoul", pin_ids, "seoul"),
        ],
        selects=(("dday-race-select", "seoul"),),
        clicks_after=("dday-pin-btn",),
        store=store_daegu,
        track=True,
    )

    # 2-1) 프리셋 → 직접 입력(custom) 변경도 발생
    run_page(
        "home(race_pin: 직접 입력으로 변경)",
        home_path,
        [
            ("race_pin 1회", pin_count, 1),
            ("race_id=custom", pin_ids, "custom"),
        ],
        selects=(("dday-race-select", "__custom"), ("dday-custom-dist", "half")),
        inputs=(("dday-custom-date", "2027-05-02"),),
        clicks_after=("dday-custom-save",),
        store=store_daegu,
        track=True,
    )


def test_site_tracking():
    """assets/site.js 의 hubTrack: gtag 없음/차단 시 무해, trusted 입력 당 1회, 매개변수에 입력값 없음."""
    with open(os.path.join(SITE, "assets", "site.js"), encoding="utf-8") as f:
        site_js = f.read()

    def ctx_for(pathname, gtag=None):
        ctx = mr.MiniRacer()
        ctx.eval(SITE_JS_STUB)
        ctx.eval("window.location.pathname = %s;" % json.dumps(pathname))
        ctx.eval(site_js)
        if gtag == "ok":
            ctx.eval("__installGtag(false);")
        elif gtag == "throws":
            ctx.eval("__installGtag(true);")
        return ctx

    def fire(ctx, kind, trusted=True, value=None):
        ctx.eval(
            "__fire(%s, { isTrusted: %s, target: { value: %s } });"
            % (json.dumps(kind), "true" if trusted else "false", json.dumps(value))
        )

    # 1) gtag 가 아예 없을 때: 예외 없이 집계하지 않고 넘어간다
    ctx = ctx_for("/pace/")
    ok_eq("site.js: window.hubTrack 노출", ctx.eval("typeof window.hubTrack"), "function")
    ok_eq("site.js: gtag 없음에서 예외 없음",
       ctx.eval("(function(){try{window.hubTrack('tool_use',{tool_name:'pace'});return 'ok';}catch(e){return 'err';}})()"),
       "ok")
    ok_eq("site.js: gtag 없으면 호출 없음", ctx.eval("__calls.length"), 0)

    # 2) gtag 가 차단(예외)되는 경우에도 계산기 이벤트 핸들러가 막히지 않는다
    ctx = ctx_for("/pace/", gtag="throws")
    ok_eq("site.js: 차단된 gtag 예외 없음",
       ctx.eval("(function(){try{__fire('input',{isTrusted:true,target:{value:'1'}});return 'ok';}catch(e){return 'err';}})()"),
       "ok")
    ok_eq("site.js: 차단된 gtag 호출 없음", ctx.eval("__calls.length"), 0)

    # 3) tool_use: 직접 입력(trusted)에만, 페이지당 1회
    ctx = ctx_for("/pace/", gtag="ok")
    fire(ctx, "input", trusted=False, value="3000")
    ok_eq("site.js: 스크립트가 꽃은 값(isTrusted=false)은 무시", ctx.eval("__calls.length"), 0)
    fire(ctx, "input", trusted=True, value="3000")
    fire(ctx, "change", trusted=True, value="68")
    fire(ctx, "input", trusted=True, value="42.195")
    ok_eq("site.js: tool_use 1회만", ctx.eval("__calls.length"), 1)
    ok_eq("site.js: tool_use 이름", ctx.eval("__calls[0].name"), "tool_use")
    ok_eq("site.js: tool_name=pace", ctx.eval("__calls[0].params.tool_name"), "pace")
    ok_eq("site.js: tool_use 매개변수는 tool_name 뿐",
       ctx.eval("Object.keys(__calls[0].params).join(',')"), "tool_name")
    ok_eq("site.js: 입력값 미전송", ctx.eval("JSON.stringify(__calls).match(/[0-9]/) === null"), True)

    # 4) 홈(/)은 tool_name 'home'
    ctx = ctx_for("/", gtag="ok")
    fire(ctx, "input", trusted=True, value="10")
    ok_eq("site.js: 홈 tool_name", ctx.eval("__calls[0].params.tool_name"), "home")

    # 5) 대상 밖 페이지(about·privacy·guides)는 집계하지 않는다
    for path in ("/about/", "/privacy/", "/guides/sub4-training/", "/404.html"):
        ctx = ctx_for(path, gtag="ok")
        fire(ctx, "input", trusted=True, value="1")
        ctx.eval("__fire('click', { target: { closest: function () { return __link('../pace/'); } } });")
        ok_eq(f"site.js: {path} tool_use·tool_chain_click 없음",
              ctx.eval("__calls.filter(function(c){return c.name==='tool_use'||c.name==='tool_chain_click';}).length"), 0)
        if not path.startswith("/guides/"):
            ok_eq(f"site.js: {path} 집계 없음", ctx.eval("__calls.length"), 0)

    # 5-1) guide_cta_click: 가이드의 a.gc-btn 클릭은 가이드·도착 도구·버튼 id만 보낸다(입력값·쿼리 없음)
    ctx = ctx_for("/guides/sub4-training/", gtag="ok")
    ctx.eval("__fire('click', { target: { closest: function (sel) { if (sel !== 'a.gc-btn') return null; var l = __link('../../split/?dist=full&time=14400'); var g = l.getAttribute; l.getAttribute = function (k) { return k === 'data-cta' ? 'sub4-split-full' : g(k); }; return l; } } });")
    ok_eq("site.js: guide_cta_click 이름", ctx.eval("__calls.length && __calls[0].name"), "guide_cta_click")
    ok_eq("site.js: guide_cta_click 파라미터", ctx.eval("JSON.stringify(__calls[0].params)"),
          '{"guide":"sub4-training","to_tool":"split","cta_id":"sub4-split-full"}')

    # 6) tool_chain_click: a.link-chip 클릭의 도착 도구만(쿼리스트링 제외)
    ctx = ctx_for("/pace/", gtag="ok")
    ctx.eval("__fire('click', { target: { closest: function () { return __link('../vdot/'); } } });")
    ok_eq("site.js: tool_chain_click 이름", ctx.eval("__calls[0].name"), "tool_chain_click")
    ok_eq("site.js: from_tool", ctx.eval("__calls[0].params.from_tool"), "pace")
    ok_eq("site.js: to_tool", ctx.eval("__calls[0].params.to_tool"), "vdot")
    ctx.eval("__fire('click', { target: { closest: function () { return __link('../split/?dist=full&time=14400'); } } });")
    ok_eq("site.js: 쿼리 붙은 링크도 도구만", ctx.eval("__calls[1].params.to_tool"), "split")
    ok_eq("site.js: 쿼리값 미전송", ctx.eval("JSON.stringify(__calls).indexOf('14400') < 0"), True)
    ctx.eval("__fire('click', { target: { closest: function () { return null; } } });")
    ok_eq("site.js: 일반 링크는 집계 없음", ctx.eval("__calls.length"), 2)


def test_card_js():
    """assets/card.js 를 모의 canvas 로 실행해 1080×1350 카드를 예외 없이 그리는지 확인."""
    card_path = os.path.join(SITE, "assets", "card.js")
    calc_path = os.path.join(SITE, "assets", "calc.js")
    ctx = mr.MiniRacer()
    ctx.eval(
        r"""
        var __fillText = 0, __fillRect = 0;
        var __ctx = {
          fillStyle: '', strokeStyle: '', lineWidth: 1, font: '', textAlign: 'left',
          textBaseline: 'alphabetic',
          beginPath: function () {}, moveTo: function () {}, lineTo: function () {},
          quadraticCurveTo: function () {}, closePath: function () {},
          stroke: function () {}, clearRect: function () {},
          fill: function () {},
          save: function () {}, restore: function () {}, translate: function () {},
          fillRect: function () { __fillRect += 1; },
          fillText: function (t, x, y) {
            __fillText += 1;
            if (typeof x !== 'number' || x !== x || typeof y !== 'number' || y !== y) {
              throw new Error('fillText 좌표 오류');
            }
          },
          measureText: function (t) { return { width: String(t).length * 12 }; },
          createLinearGradient: function () { return { addColorStop: function () {} }; },
          createRadialGradient: function () { return { addColorStop: function () {} }; }
        };
        var document = {
          createElement: function (tag) {
            return {
              tagName: String(tag).toUpperCase(),
              width: 0, height: 0,
              getContext: function () { return __ctx; },
              toDataURL: function () { return 'data:image/png;base64,'; },
              toBlob: function () {}
            };
          },
          body: { appendChild: function () {}, removeChild: function () {} }
        };
        var window = {
          URL: { createObjectURL: function () { return 'blob:mock'; }, revokeObjectURL: function () {} },
          location: { pathname: '/' },
          hubTrack: function (name, params) { __events.push({ name: name, params: params || {} }); }
        };
        var __events = [];
        var setTimeout = function () { return 0; };
        """
    )
    with open(calc_path, encoding="utf-8") as f:
        ctx.eval(f.read())
    with open(card_path, encoding="utf-8") as f:
        ctx.eval(f.read())

    ok("card.js: RHCard 노출", ctx.eval("typeof RHCard"), "object")
    ok("card.js: 크기 1080×1350", ctx.eval("RHCard.W + 'x' + RHCard.H"), "1080x1350")

    for name, expr in (
        ("pace", "RH.paceCardSpec({pace:300,vdot:40,sub:'10K · 50:00',rows:[{label:'5K',km:5},{label:'10K',km:10}]})"),
        ("vdot", "RH.vdotCardSpec({vdot:40,sub:'10K · 50:00'})"),
        ("split", "RH.splitCardSpec({plan:RH.buildSplitPlan(42.195,14400,-2,5),sub:'풀코스 · 네거티브 2%'})"),
    ):
        try:
            ctx.eval("var __spec = %s;" % expr)
            ctx.eval("var __cv = RHCard.draw(__spec);")
            size = ctx.eval("__cv ? __cv.width + 'x' + __cv.height : ''")
            ok(f"card.js: {name} 카드 크기", size, "1080x1350")
            ok(f"card.js: {name} 글자 그리기", ctx.eval("__fillText") > 8, True)
            ok(f"card.js: {name} 배경 그리기", ctx.eval("__fillRect") > 0, True)
        except Exception as e:  # noqa: BLE001
            FAIL.append(f"card.js: {name} 카드 그리기 예외 - {e}")

    ok("card.js: 스펙 없음", ctx.eval("RHCard.draw(null) === null"), True)
    ok("card.js: 파일명", ctx.eval("RHCard.fileName('pace').indexOf('daily-tool-hub-pace-') === 0"), True)

    # --- P1-6 GA4: 카드 저장(saveCanvas) 때 card_download{tool_name} 만 보낸다 ---
    ctx.eval("__events.length = 0;")
    ctx.eval("window.location = { pathname: '/pace/' };")
    ctx.eval(
        "RHCard.download(RH.paceCardSpec({pace:300,vdot:40,sub:'10K · 50:00',"
        "rows:[{label:'5K',km:5},{label:'10K',km:10}]}), 'card.png');"
    )
    ok("card.js: card_download 이벤트",
       ctx.eval("JSON.stringify(__events)"),
       '[{"name":"card_download","params":{"tool_name":"pace"}}]')
    ok("card.js: 이벤트에 숫자 입력값 없음", ctx.eval("JSON.stringify(__events).match(/[0-9]/) === null"), True)


if __name__ == "__main__":
    sys.exit(main())
