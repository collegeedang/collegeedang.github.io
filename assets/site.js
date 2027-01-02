/* ==========================================================================
   데일리 툴 허브 · 공통 UI 스크립트 (테마 전환 · 방문 통계 도우미)
   ========================================================================== */
(function () {
  'use strict';

  var KEY = 'rh-theme';
  var root = document.documentElement;

  /* ---------------- 방문 통계(GA4 via GTM) 도우미 ----------------
     - 사용자 입력값(기록·체중·심박수·기온 등)은 어떤 매개변수에도 넣지 않는다.
     - gtag 가 없거나(차단·스크립트 실패) 예외가 나도 계산 기능은 그대로 동작한다.
  ---------------------------------------------------------------- */

  // 통계를 보내도 되는 도구 페이지(도구 11종 + 홈). about·privacy·contact·guides·404 는 제외.
  var TRACKED_TOOLS = {
    pace: 1, vdot: 1, fuel: 1, split: 1, checklist: 1, 'hr-zone': 1, 'shoe-life': 1,
    cadence: 1, 'weather-pace': 1, taper: 1, treadmill: 1, home: 1
  };

  function hubTrack(name, params) {
    try {
      if (!name) return;
      if (typeof window.gtag !== 'function') return;
      window.gtag('event', name, params || {});
    } catch (e) { /* 통계 차단·미설치 시 무시 */ }
  }
  window.hubTrack = hubTrack;

  // 경로의 첫 폴더명(쿼리·해시 제외). '/' 처럼 루트면 빈 문자열.
  function firstFolder(pathname) {
    var path = String(pathname || '/').replace(/[?#].*$/, '');
    var parts = path.split('/');
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i];
      if (p && p !== '.' && p !== '..') return p.toLowerCase();
    }
    return '';
  }

  // 현재 페이지의 tool_name. 루트('/')는 'home'.
  function toolName() {
    var path = '/';
    try {
      if (window.location && window.location.pathname) path = window.location.pathname;
    } catch (e) { path = '/'; }
    return firstFolder(path) || 'home';
  }

  function initTracking() {
    var fromTool = toolName();
    if (!TRACKED_TOOLS[fromTool]) return;

    // 1) tool_use — 사용자가 직접 입력(trusted)했을 때, 페이지 로드당 1회만.
    var sent = false;
    var onEdit = function (event) {
      try {
        if (sent) return;
        if (!event || event.isTrusted !== true) return; // 스크립트가 채운 값은 제외
        sent = true;
        hubTrack('tool_use', { tool_name: fromTool });
      } catch (e) { /* 무시 */ }
    };
    document.addEventListener('input', onEdit, true);
    document.addEventListener('change', onEdit, true);

    // 2) tool_chain_click — 도구 사이 연결 칩(a.link-chip) 클릭.
    document.addEventListener('click', function (event) {
      try {
        var target = event && event.target;
        var link = target && target.closest ? target.closest('a.link-chip') : null;
        if (!link) return;
        var href = link.getAttribute ? String(link.getAttribute('href') || '') : '';
        if (!href) return;
        var path = href.replace(/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\/[^/]*/, '');
        var toTool = firstFolder(path);
        if (!toTool) return;
        hubTrack('tool_chain_click', { from_tool: fromTool, to_tool: toTool });
      } catch (e) { /* 무시 */ }
    }, true);
  }

  // guide_cta_click — 가이드 본문의 계산기 바로가기(a.gc-btn) 클릭. 입력값 없이 버튼 id만 보낸다.
  function initGuideCta() {
    var path = '/';
    try { path = window.location.pathname || '/'; } catch (e) {}
    var parts = String(path).split('/').filter(function (p) { return p; });
    if (parts[0] !== 'guides' || !parts[1]) return;
    var guide = parts[1].toLowerCase();
    document.addEventListener('click', function (event) {
      try {
        var t = event && event.target;
        var link = t && t.closest ? t.closest('a.gc-btn') : null;
        if (!link) return;
        var href = String(link.getAttribute('href') || '').replace(/[?#].*$/, '');
        var toTool = href.split('/').filter(function (p) { return p && p !== '.' && p !== '..'; })[0] || '';
        hubTrack('guide_cta_click', { guide: guide, to_tool: toTool, cta_id: String(link.getAttribute('data-cta') || '') });
      } catch (e) { /* 무시 */ }
    }, true);
  }

  function storedTheme() {
    try {
      var v = localStorage.getItem(KEY);
      return v === 'light' || v === 'dark' ? v : null;
    } catch (e) {
      return null;
    }
  }

  function systemTheme() {
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light';
  }

  function currentTheme() {
    return root.getAttribute('data-theme') || systemTheme();
  }

  var saved = storedTheme();
  if (saved) {
    root.setAttribute('data-theme', saved);
  }

  function updateButton(btn) {
    var mode = currentTheme();
    var goingTo = mode === 'dark' ? '라이트' : '다크';
    btn.textContent = mode === 'dark' ? '☀️' : '🌙';
    btn.setAttribute('aria-label', goingTo + ' 모드로 전환');
    btn.setAttribute('title', goingTo + ' 모드로 전환');
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', mode === 'dark' ? '#0d1014' : '#0f9d6b');
    }
  }


  /* ---------------- 계산기로 돌아가기 버튼 ----------------
     계산기가 화면 밖으로 나가면 오른쪽 아래에 버튼을 띄운다(고정 위치라 화면 밀림 없음). */
  function initFabCalc() {
    var calc = document.querySelector('.calc-layout');
    if (!calc || !('IntersectionObserver' in window)) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'fab-calc';
    btn.textContent = '계산기로 ↑';
    btn.setAttribute('aria-label', '계산기로 돌아가기');
    btn.addEventListener('click', function () {
      var top = calc.getBoundingClientRect().top + window.pageYOffset - 72;
      window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
    });
    document.body.appendChild(btn);
    new IntersectionObserver(function (entries) {
      var e = entries[0];
      btn.classList.toggle('show', !e.isIntersecting && e.boundingClientRect.top < 0);
    }).observe(calc);
  }

  function init() {
    try { initFabCalc(); } catch (e) {}
    initTracking();
    try { initGuideCta(); } catch (e) {}

    var btn = document.querySelector('.theme-toggle');
    if (!btn) return;
    updateButton(btn);
    btn.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try {
        localStorage.setItem(KEY, next);
      } catch (e) { /* 저장 불가 시 현재 세션에만 적용 */ }
      updateButton(btn);
    });

    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onChange = function () {
        if (!storedTheme()) updateButton(btn);
      };
      if (mq.addEventListener) mq.addEventListener('change', onChange);
      else if (mq.addListener) mq.addListener(onChange);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
